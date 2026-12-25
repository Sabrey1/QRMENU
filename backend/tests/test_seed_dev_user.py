import os
import unittest

os.environ.setdefault("DB_USER", "test_user")
os.environ.setdefault("DB_PASSWORD", "test_password")

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.database import Base
from app.models.tenants import Tenant
from app.models.users import User
from app.services import auth
from app.services import tenants as tenant_service
from seeder.seed_dev_user import seed_dev_user


class SeedDevUserTests(unittest.TestCase):
    def setUp(self):
        self.original_secret = settings.secret_key
        settings.secret_key = "test-signing-key-with-at-least-32-characters"
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.sessions = sessionmaker(bind=self.engine)

    def tearDown(self):
        self.engine.dispose()
        settings.secret_key = self.original_secret

    def test_creates_approved_developer_account_that_can_log_in(self):
        with self.sessions() as db:
            user, created = seed_dev_user(db, name="Dev", email="dev@example.com", password="devpassword123")

            self.assertTrue(created)
            self.assertEqual(user.role, "developer")
            self.assertTrue(user.is_active)
            self.assertTrue(user.is_approved)
            self.assertEqual(db.scalar(select(func.count(User.id))), 1)
            token = auth.login(db, "dev@example.com", "devpassword123")
            self.assertTrue(token)

    def test_rerun_promotes_existing_user_and_updates_password(self):
        with self.sessions() as db:
            db.add(User(name="Old", email="dev@example.com", password_hash=auth.password_hash.hash("oldpassword123"), role="user", is_approved=False))
            db.commit()

            user, created = seed_dev_user(db, name="Dev", email="dev@example.com", password="newpassword123")

            self.assertFalse(created)
            self.assertEqual(db.scalar(select(func.count(User.id))), 1)
            self.assertEqual(user.role, "developer")
            self.assertTrue(user.is_approved)
            self.assertFalse(auth.password_hash.verify("oldpassword123", user.password_hash))
            self.assertTrue(auth.password_hash.verify("newpassword123", user.password_hash))

    def test_rejects_short_password_without_creating_user(self):
        with self.sessions() as db:
            with self.assertRaises(ValueError):
                seed_dev_user(db, name="Dev", email="dev@example.com", password="short")
            self.assertEqual(db.scalar(select(func.count(User.id))), 0)

    def test_developer_does_not_need_or_create_a_shop(self):
        with self.sessions() as db:
            user, _ = seed_dev_user(db, name="Dev", email="dev@example.com", password="devpassword123")

            self.assertEqual(tenant_service.list_for_user(db, user), [])
            self.assertEqual(db.scalar(select(func.count(Tenant.id))), 0)

    def test_rerun_does_not_create_a_shop_for_developer(self):
        with self.sessions() as db:
            seed_dev_user(db, name="Dev", email="dev@example.com", password="devpassword123")
            seed_dev_user(db, name="Dev", email="dev@example.com", password="devpassword123")

            self.assertEqual(db.scalar(select(func.count(Tenant.id))), 0)


if __name__ == "__main__":
    unittest.main()
