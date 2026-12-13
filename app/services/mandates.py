from datetime import datetime, timezone

from sqlalchemy import distinct, select
from sqlalchemy.orm import Session

from app import policy
from app.errors import BadRequestError, NotFoundError, UnauthorizedError
from app.models import CartItem, Mandate, MandateStatus, Product
from app.schemas import MandateCreate
from app.security import hash_agent_key, new_agent_key
from app.services import audit


def create_mandate(db: Session, user_id: int, data: MandateCreate) -> Mandate:
    now = datetime.now(timezone.utc)
    if data.expires_at <= now:
        raise BadRequestError("expires_at must be in the future")

    if data.max_item_price is not None and data.max_item_price > data.budget:
        raise BadRequestError("max_item_price can't be bigger than the budget")

    categories = sorted({c.strip() for c in data.allowed_categories if c.strip()})
    known = set(db.scalars(select(distinct(Product.category))).all())
    unknown = [c for c in categories if c not in known]
    if unknown:
        raise BadRequestError(f"Unknown category: {', '.join(unknown)}")

    mandate = Mandate(
        user_id=user_id,
        name=data.name.strip(),
        budget=data.budget,
        allowed_categories=categories,
        max_item_price=data.max_item_price,
        expires_at=data.expires_at,
        mode=data.mode,
    )
    db.add(mandate)
    db.flush()  # NEW: gives the mandate its id, so the diary can mention it
    audit.record(db, user_id, "mandate.created", f"'{mandate.name}', budget {mandate.budget}", mandate.id)
    db.commit()
    db.refresh(mandate)
    return mandate


def list_mandates(db: Session, user_id: int) -> list[Mandate]:
    query = select(Mandate).where(Mandate.user_id == user_id).order_by(Mandate.id.desc())
    return list(db.scalars(query).all())


def get_mandate(db: Session, user_id: int, mandate_id: int) -> Mandate:
    mandate = db.get(Mandate, mandate_id)
    if mandate is None or mandate.user_id != user_id:
        raise NotFoundError(f"Mandate {mandate_id} not found")
    return mandate


def revoke_mandate(db: Session, user_id: int, mandate_id: int) -> Mandate:
    mandate = get_mandate(db, user_id, mandate_id)
    if mandate.status != MandateStatus.REVOKED:
        mandate.status = MandateStatus.REVOKED
        mandate.revoked_at = datetime.now(timezone.utc)
        audit.record(db, user_id, "mandate.revoked", f"'{mandate.name}' torn up", mandate.id)
        db.commit()
        db.refresh(mandate)
    return mandate

def check_cart(db: Session, user_id: int, mandate_id: int) -> policy.Decision:
    mandate = get_mandate(db, user_id, mandate_id)
    rows = db.execute(
        select(CartItem, Product)
        .join(Product, CartItem.product_id == Product.id)
        .where(CartItem.user_id == user_id)
        .order_by(CartItem.id)
    ).all()
    lines = [
        policy.Line(name=p.name, category=p.category, price=p.price, quantity=c.quantity)
        for c, p in rows
    ]
    return policy.evaluate(lines, mandate, datetime.now(timezone.utc))


def issue_key(db: Session, user_id: int, mandate_id: int) -> tuple[Mandate, str]:
    mandate = get_mandate(db, user_id, mandate_id)
    if mandate.effective_status != "ACTIVE":
        raise BadRequestError("Can't make a key for a revoked or expired mandate")

    key = new_agent_key()
    mandate.key_hash = hash_agent_key(key)  # only the fingerprint is saved
    mandate.key_prefix = key[:10]           # a short label so you can tell keys apart
    audit.record(db, user_id, "key.issued", f"key {mandate.key_prefix}...", mandate.id)
    db.commit()
    db.refresh(mandate)
    return mandate, key  # the real key leaves the server once, right here


def mandate_for_key(db: Session, key: str) -> Mandate:
    mandate = db.scalars(
        select(Mandate).where(Mandate.key_hash == hash_agent_key(key))
    ).first()
    if mandate is None:
        raise UnauthorizedError("Invalid agent key")

    status = mandate.effective_status
    if status != "ACTIVE":
        audit.record(db, mandate.user_id, "key.rejected",
                     f"key {mandate.key_prefix}... used but mandate is {status}",
                     mandate.id, actor="agent")
        db.commit()
        raise UnauthorizedError(f"This key's mandate is {status.lower()}")
    return mandate
