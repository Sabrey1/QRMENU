"""Create or update a developer-role account from the server terminal."""

import argparse

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.banners import Banner
from app.models.categories import Category
from app.models.menu_items import Menu_Items
from app.models.system_config import SystemConfig
from app.models.tenant_members import Tenant_Member
from app.models.tenants import Tenant
from app.models.users import User
from app.schemas.auth import RegisterRequest
from app.services.auth import password_hash

DEFAULT_NAME = "dev"
DEFAULT_EMAIL = "dev@gmail.com"
DEFAULT_PASSWORD = "developer@123"
DEFAULT_SHOP_NAME = "Dev Shop"
DEFAULT_SHOP_SLUG = "dev-shop"


def seed_dev_user(
    db: Session,
    *,
    name: str = DEFAULT_NAME,
    email: str = DEFAULT_EMAIL,
    password: str = DEFAULT_PASSWORD,
) -> tuple[User, bool]:
    data = RegisterRequest(name=name, email=email, password=password)
    normalized_email = data.email.strip()
    user = db.scalar(select(User).where(User.email == normalized_email))
    created = user is None
    if created:
        user = User(email=normalized_email)
        db.add(user)
    user.name = data.name
    user.password_hash = password_hash.hash(data.password.get_secret_value())
    user.is_active = True
    user.is_approved = True
    user.role = "developer"
    db.flush()
    old_dev_shop = db.scalar(select(Tenant).where(Tenant.slug == DEFAULT_SHOP_SLUG, Tenant.name == DEFAULT_SHOP_NAME))
    if old_dev_shop and db.scalar(select(Tenant_Member.id).where(
        Tenant_Member.tenant_id == old_dev_shop.id,
        Tenant_Member.user_id == user.id,
        Tenant_Member.role == "owner",
    )) is not None:
        for model in (Menu_Items, Category, Banner, Tenant_Member, SystemConfig):
            db.execute(delete(model).where(model.tenant_id == old_dev_shop.id))
        db.delete(old_dev_shop)
    db.commit()
    db.refresh(user)
    return user, created


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default=DEFAULT_NAME)
    parser.add_argument("--email", default=DEFAULT_EMAIL)
    parser.add_argument("--password", default=DEFAULT_PASSWORD)
    args = parser.parse_args()
    try:
        with SessionLocal() as db:
            user, created = seed_dev_user(db, name=args.name, email=args.email, password=args.password)
    except ValueError as exc:
        parser.error(str(exc))
    action = "Created" if created else "Updated"
    print(f"{action} developer account: {user.email}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
