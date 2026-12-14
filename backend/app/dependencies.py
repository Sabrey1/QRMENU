from typing import Annotated
import re

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.users import User
from app.services.auth import user_from_token

Db = Annotated[Session, Depends(get_db)]
bearer = HTTPBearer(auto_error=False)


def get_current_user(db: Db, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> User:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Authentication required", headers={"WWW-Authenticate": "Bearer"})
    return user_from_token(db, credentials.credentials)


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_auth_for_writes(
    request: Request,
    db: Db,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> None:
    """Require a valid user for mutations, except for obtaining a token."""
    if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
        return
    if request.method == "POST" and re.fullmatch(r"/(?:v1/)?api/tenants/\d+/generate-expire", request.url.path):
        return
    if request.method == "POST" and request.url.path in {"/api/auth/login", "/v1/api/auth/login", "/api/auth/register", "/v1/api/auth/register"}:
        return
    get_current_user(db, credentials)
