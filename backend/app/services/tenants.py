import re
import unicodedata
import calendar
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.tenant_members import Tenant_Member
from app.models.system_config import SystemConfig
from app.models.tenants import Tenant
from app.models.users import User
from app.schemas.tenants import TenantCreate, TenantExpiryGenerate, TenantUpdate
from app.services.common import commit

RESERVED_SLUGS = {"www", "api", "admin", "app", "mail", "ftp", "support"}
SLUG_PATTERN = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
MAX_SHOPS_PER_USER = 2
PREMIUM_PLANS = frozenset({"monthly", "forever"})


def has_unlimited_plan(tenant: Tenant) -> bool:
    return tenant.never_expires or tenant.plan in PREMIUM_PLANS


def validate_slug(slug: str) -> str:
    if not SLUG_PATTERN.fullmatch(slug) or slug in RESERVED_SLUGS:
        raise HTTPException(status_code=422, detail="Slug must be 1-63 lowercase letters, numbers, or hyphens, start and end with a letter or number, and not be reserved")
    return slug


def generate_slug(db: Session, name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    base = re.sub(r"[^a-z0-9]+", "-", ascii_name).strip("-")[:63].rstrip("-")
    if not base:
        base = f"shop-{uuid4().hex[:8]}"
    if base in RESERVED_SLUGS:
        base = f"{base}-shop"
    candidate = base
    suffix = 2
    while db.scalar(select(Tenant.id).where(Tenant.slug == candidate)) is not None:
        ending = f"-{suffix}"
        candidate = base[:63 - len(ending)].rstrip("-") + ending
        suffix += 1
    return candidate


def has_access(tenant: Tenant, now: datetime) -> bool:
    return tenant.never_expires or max(tenant.trial_ends_at, tenant.paid_until) > now


def trial_expired() -> HTTPException:
    return HTTPException(status_code=402, detail="The trial has expired.")


def require_account_access(db: Session, user: User) -> None:
    if user.role == "developer":
        return
    memberships = db.scalars(select(Tenant).join(Tenant_Member).where(Tenant_Member.user_id == user.id)).all()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if memberships and not any(has_access(tenant, now) for tenant in memberships):
        raise trial_expired()


def require_membership(db: Session, tenant_id: int, user: User, *, manage: bool = False) -> Tenant:
    tenant = db.get(Tenant, tenant_id)
    if tenant and user.role == "developer":
        return tenant
    member = db.scalar(select(Tenant_Member).where(Tenant_Member.tenant_id == tenant_id, Tenant_Member.user_id == user.id))
    if not tenant or not member:
        raise HTTPException(status_code=404, detail="Tenant not found")
    if not has_access(tenant, datetime.now(timezone.utc).replace(tzinfo=None)):
        raise trial_expired()
    if manage and member.role not in {"owner", "admin"}:
        raise HTTPException(status_code=403, detail="Tenant manager access required")
    return tenant


def ensure_slug_available(db: Session, slug: str | None, tenant_id: int | None = None) -> None:
    if slug is None:
        return
    query = select(Tenant.id).where(Tenant.slug == slug)
    if tenant_id is not None:
        query = query.where(Tenant.id != tenant_id)
    if db.scalar(query) is not None:
        raise HTTPException(status_code=409, detail="Slug is already in use")


def add_for_owner(db: Session, data: TenantCreate, user: User) -> Tenant:
    values = data.model_dump()
    values["slug"] = validate_slug(data.slug) if data.slug is not None else generate_slug(db, data.name)
    ensure_slug_available(db, values["slug"])
    premium_plan = None
    premium_paid_until = None
    trial_start = datetime.now(timezone.utc).replace(tzinfo=None)
    if user.role != "developer":
        owned_tenants = list(db.scalars(select(Tenant).join(Tenant_Member, Tenant.id == Tenant_Member.tenant_id).where(
            Tenant_Member.user_id == user.id, Tenant_Member.role == "owner"
        )))
        premium = [tenant for tenant in owned_tenants if has_access(tenant, trial_start) and has_unlimited_plan(tenant)]
        if any(tenant.never_expires or tenant.plan == "forever" for tenant in premium):
            premium_plan = "forever"
        elif premium:
            premium_plan = "monthly"
            premium_paid_until = max(tenant.paid_until for tenant in premium)
        elif len(owned_tenants) >= MAX_SHOPS_PER_USER:
            raise HTTPException(status_code=409, detail=f"Shop limit reached: maximum {MAX_SHOPS_PER_USER} shops per account")
    tenant = Tenant(**values, plan=premium_plan or "trial", never_expires=premium_plan == "forever", trial_started_at=trial_start, trial_ends_at=trial_start + timedelta(days=30))
    if premium_paid_until is not None:
        tenant.paid_until = premium_paid_until
    db.add(tenant)
    db.flush()
    db.add(Tenant_Member(tenant_id=tenant.id, user_id=user.id, role="owner"))
    db.add(SystemConfig(tenant_id=tenant.id))
    return tenant


def create(db: Session, data: TenantCreate, user: User) -> Tenant:
    try:
        tenant = add_for_owner(db, data, user)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Tenant data conflicts with an existing record; try another slug") from exc
    commit(db)
    db.refresh(tenant)
    return tenant


def list_for_user(db: Session, user: User) -> list[Tenant]:
    if user.role == "developer":
        return list(db.scalars(select(Tenant).order_by(Tenant.id)))
    return list(db.scalars(select(Tenant).join(Tenant_Member, Tenant.id == Tenant_Member.tenant_id).where(Tenant_Member.user_id == user.id).order_by(Tenant.id)))


def update(db: Session, tenant: Tenant, data: TenantUpdate) -> Tenant:
    values = data.model_dump(exclude_unset=True)
    if "slug" in values:
        if values["slug"] is None:
            raise HTTPException(status_code=422, detail="Slug cannot be null")
        validate_slug(values["slug"])
        ensure_slug_available(db, values["slug"], tenant.id)
    for key, value in values.items():
        setattr(tenant, key, value)
    commit(db)
    db.refresh(tenant)
    return tenant


def generate_expire(db: Session, tenant: Tenant, data: TenantExpiryGenerate) -> Tenant:
    if data.forever:
        tenant.never_expires = True
        tenant.plan = "forever"
        commit(db)
        db.refresh(tenant)
        return tenant
    if tenant.never_expires:
        raise HTTPException(status_code=409, detail="This shop already has permanent access")
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    starts_from = max(now, tenant.trial_ends_at, tenant.paid_until)
    if data.expires_at is not None:
        expires_at = data.expires_at
        if expires_at.tzinfo is not None:
            expires_at = expires_at.astimezone(timezone.utc).replace(tzinfo=None)
        if expires_at <= starts_from:
            raise HTTPException(status_code=422, detail="Custom expiry must be later than the current access end date")
        tenant.paid_until = expires_at
    else:
        month_index = starts_from.month - 1 + data.months
        year = starts_from.year + month_index // 12
        month = month_index % 12 + 1
        day = min(starts_from.day, calendar.monthrange(year, month)[1])
        tenant.paid_until = starts_from.replace(year=year, month=month, day=day)
    tenant.never_expires = False
    tenant.plan = "monthly"
    commit(db)
    db.refresh(tenant)
    return tenant
