from datetime import datetime, timezone

from sqlalchemy import distinct, select
from sqlalchemy.orm import Session

from app import policy
from app.errors import BadRequestError, NotFoundError
from app.models import CartItem, Mandate, MandateStatus, Product
from app.schemas import MandateCreate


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