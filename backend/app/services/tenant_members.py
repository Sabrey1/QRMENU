from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.tenant_members import Tenant_Member
from app.models.tenants import Tenant
from app.models.users import User
from app.schemas.tenant_members import TenantMemberAccountCreate, TenantMemberCreate, TenantMemberListEntry, TenantMemberUpdate
from app.services.auth import password_hash
from app.services.common import commit
from app.services.tenants import has_unlimited_plan, require_membership

MAX_MEMBERS_PER_SHOP = 3


def require_owner(db: Session, tenant_id: int, user: User) -> None:
    require_membership(db, tenant_id, user)
    if user.role == "developer":
        return
    member = db.scalar(select(Tenant_Member).where(Tenant_Member.tenant_id == tenant_id, Tenant_Member.user_id == user.id))
    if member.role != "owner":
        raise HTTPException(status_code=403, detail="Tenant owner access required")


def require_manager(db: Session, tenant_id: int, user: User) -> None:
    require_membership(db, tenant_id, user)
    if user.role == "developer":
        return
    member = db.scalar(select(Tenant_Member).where(Tenant_Member.tenant_id == tenant_id, Tenant_Member.user_id == user.id))
    if member.role not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="Tenant owner or admin access required")


def get(db: Session, tenant_id: int, member_id: int) -> Tenant_Member:
    member = db.scalar(select(Tenant_Member).where(Tenant_Member.tenant_id == tenant_id, Tenant_Member.id == member_id))
    if not member:
        raise HTTPException(status_code=404, detail="Member not found")
    return member


def validate_role(role: str) -> None:
    if role not in {"admin", "member"}:
        raise HTTPException(status_code=422, detail="Role must be admin or member")


def list_for_tenant(db: Session, tenant_id: int) -> list[TenantMemberListEntry]:
    query = (
        select(Tenant_Member.__table__, User.name, User.email)
        .join(User, Tenant_Member.user_id == User.id)
        .where(Tenant_Member.tenant_id == tenant_id)
        .order_by(Tenant_Member.id)
    )
    return [TenantMemberListEntry(**row) for row in db.execute(query).mappings()]


def create(db: Session, tenant_id: int, data: TenantMemberCreate) -> Tenant_Member:
    if data.tenant_id != tenant_id:
        raise HTTPException(status_code=422, detail="Body tenant_id must match the URL")
    validate_role(data.role)
    if not db.get(User, data.user_id):
        raise HTTPException(status_code=404, detail="User not found")
    count = db.scalar(select(func.count()).select_from(Tenant_Member).where(Tenant_Member.tenant_id == tenant_id))
    tenant = db.get(Tenant, tenant_id)
    if (not tenant or not has_unlimited_plan(tenant)) and count >= MAX_MEMBERS_PER_SHOP:
        raise HTTPException(status_code=409, detail=f"Shop member limit reached: maximum {MAX_MEMBERS_PER_SHOP} members per shop")
    member = Tenant_Member(**data.model_dump())
    db.add(member)
    commit(db)
    db.refresh(member)
    return member


def create_account(db: Session, tenant_id: int, data: TenantMemberAccountCreate) -> Tenant_Member:
    if data.tenant_id != tenant_id:
        raise HTTPException(status_code=422, detail="Body tenant_id must match the URL")
    validate_role(data.role)
    count = db.scalar(select(func.count()).select_from(Tenant_Member).where(Tenant_Member.tenant_id == tenant_id))
    tenant = db.get(Tenant, tenant_id)
    if (not tenant or not has_unlimited_plan(tenant)) and count >= MAX_MEMBERS_PER_SHOP:
        raise HTTPException(status_code=409, detail=f"Shop member limit reached: maximum {MAX_MEMBERS_PER_SHOP} members per shop")
    email = data.email.strip()
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise HTTPException(status_code=409, detail="Email is already registered")
    user = User(
        name=data.name,
        email=email,
        password_hash=password_hash.hash(data.password.get_secret_value()),
        is_active=True,
        is_approved=True,
        role="user",
    )
    db.add(user)
    try:
        db.flush()
        member = Tenant_Member(tenant_id=tenant_id, user_id=user.id, role=data.role)
        db.add(member)
        commit(db)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email is already registered") from exc
    db.refresh(member)
    return member


def update(db: Session, member: Tenant_Member, data: TenantMemberUpdate) -> Tenant_Member:
    if member.role == "owner":
        raise HTTPException(status_code=403, detail="The owner cannot be changed here")
    if "role" in data.model_fields_set:
        validate_role(data.role)
        member.role = data.role
    user = db.get(User, member.user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if "name" in data.model_fields_set:
        user.name = data.name
    if "email" in data.model_fields_set:
        email = data.email.strip()
        conflict = db.scalar(select(User.id).where(User.email == email, User.id != user.id))
        if conflict is not None:
            raise HTTPException(status_code=409, detail="Email is already registered")
        user.email = email
    if "password" in data.model_fields_set:
        user.password_hash = password_hash.hash(data.password.get_secret_value())
    try:
        commit(db)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Email is already registered") from exc
    db.refresh(member)
    return member


def delete(db: Session, member: Tenant_Member) -> None:
    if member.role == "owner":
        raise HTTPException(status_code=403, detail="The owner cannot be removed")
    user_id = member.user_id
    db.delete(member)
    db.flush()
    user = db.get(User, user_id)
    if user is not None and user.role != "developer":
        remaining = db.scalar(select(Tenant_Member.id).where(Tenant_Member.user_id == user_id).limit(1))
        if remaining is None:
            db.delete(user)
    commit(db)
