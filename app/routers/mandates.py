from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from app.schemas import AgentKeyOut, DecisionOut, MandateCreate, MandateOut
from app.database import get_db
from app.deps import get_current_user
from app.models import User

from app.services import mandates as mandate_service

router = APIRouter(prefix="/api/mandates", tags=["mandates"])


@router.post("", response_model=MandateOut, status_code=status.HTTP_201_CREATED)
def create(body: MandateCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return mandate_service.create_mandate(db, user.id, body)


@router.get("", response_model=list[MandateOut])
def my_mandates(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return mandate_service.list_mandates(db, user.id)


@router.get("/{mandate_id}", response_model=MandateOut)
def one(mandate_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return mandate_service.get_mandate(db, user.id, mandate_id)


@router.post("/{mandate_id}/revoke", response_model=MandateOut)
def revoke(mandate_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return mandate_service.revoke_mandate(db, user.id, mandate_id)

@router.post("/{mandate_id}/check", response_model=DecisionOut)
def check(mandate_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return mandate_service.check_cart(db, user.id, mandate_id)


@router.post("/{mandate_id}/key", response_model=AgentKeyOut, status_code=status.HTTP_201_CREATED)
def make_key(mandate_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    mandate, key = mandate_service.issue_key(db, user.id, mandate_id)
    return AgentKeyOut(mandate_id=mandate.id, key=key, key_prefix=mandate.key_prefix)
