import jwt
from fastapi import Depends
from fastapi.security import APIKeyHeader, OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.errors import UnauthorizedError
from app.models import Mandate, User
from app.security import decode_access_token
from app.services.mandates import mandate_for_key

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")
agent_key_scheme = APIKeyHeader(name="X-Agent-Key", auto_error=False)


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    try:
        user_id = decode_access_token(token)
    except jwt.PyJWTError:
        raise UnauthorizedError("Invalid or expired token")

    user = db.get(User, user_id)
    if user is None:
        raise UnauthorizedError("User no longer exists")
    return user


def get_agent_mandate(
    key: str | None = Depends(agent_key_scheme),
    db: Session = Depends(get_db),
) -> Mandate:
    if not key:
        raise UnauthorizedError("Missing X-Agent-Key header")
    return mandate_for_key(db, key)