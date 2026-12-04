from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db.database import get_session
from app.db.models import UserRow
from app.models.auth import UserRole
from app.security import decode_access_token


_bearer = HTTPBearer(auto_error=False)


def unauthorized() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail="Invalid credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    session: Annotated[Session, Depends(get_session, scope="function")],
) -> UserRow:
    if credentials is None:
        raise unauthorized()
    user_id = decode_access_token(credentials.credentials)
    if user_id is None:
        raise unauthorized()
    user = session.get(UserRow, user_id)
    if user is None or not user.is_active:
        raise unauthorized()
    return user


def require_admin(user: Annotated[UserRow, Depends(get_current_user)]) -> UserRow:
    if user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Administrator permissions required")
    return user
