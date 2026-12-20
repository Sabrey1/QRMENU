from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.dependencies import CurrentUser, Db
from app.models.users import User
from app.schemas.users import UserRead
from app.services.common import commit

router = APIRouter(prefix="/api/admin/users", tags=["Admin users"])


def require_developer(user: User) -> None:
    if user.role != "developer":
        raise HTTPException(status_code=403, detail="Developer access required")


@router.get("/pending", response_model=list[UserRead])
def list_pending_users(db: Db, user: CurrentUser):
    require_developer(user)
    return list(db.scalars(select(User).where(User.is_approved.is_(False)).order_by(User.created_at, User.id)))


@router.post("/{user_id}/approve", response_model=UserRead)
def approve_user(user_id: int, db: Db, user: CurrentUser):
    require_developer(user)
    pending_user = db.get(User, user_id)
    if not pending_user:
        raise HTTPException(status_code=404, detail="User not found")
    if not pending_user.is_approved:
        pending_user.is_approved = True
        commit(db)
        db.refresh(pending_user)
    return pending_user
