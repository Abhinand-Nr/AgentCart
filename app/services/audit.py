from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditLog


def record(
    db: Session,
    user_id: int,
    action: str,
    detail: str = "",
    mandate_id: int | None = None,
    actor: str = "user",
) -> None:
    """Write one line in the diary. The caller commits, so the line is saved
    together with the thing it describes, or not at all."""
    db.add(AuditLog(
        user_id=user_id,
        mandate_id=mandate_id,
        actor=actor,
        action=action,
        detail=detail,
    ))


def list_entries(db: Session, user_id: int, limit: int = 50) -> list[AuditLog]:
    query = (
        select(AuditLog)
        .where(AuditLog.user_id == user_id)
        .order_by(AuditLog.id.desc())
        .limit(limit)
    )
    return list(db.scalars(query).all())