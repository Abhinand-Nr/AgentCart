from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import User
from app.schemas import AuditEntryOut
from app.services import audit as audit_service

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("", response_model=list[AuditEntryOut])
def my_audit_log(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return audit_service.list_entries(db, user.id)