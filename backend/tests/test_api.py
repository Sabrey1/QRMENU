import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch

import jwt
os.environ.setdefault("DB_USER", "test_user")
os.environ.setdefault("DB_PASSWORD", "test_password")

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.database import Base, get_db
from app.models.users import User
from app.models.tenants import Tenant
from app.schemas.auth import RegisterRequest
from app.services import auth
from bootstrap_user import bootstrap_first_user
from main import app, create_app

_next_client_ip = 100


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.original_secret = settings.secret_key
        settings.secret_key = "test-signing-key-with-at-least-32-characters"
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

        @event.listens_for(self.engine, "connect")
        def enable_foreign_keys(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")

        Base.metadata.create_all(self.engine)
        sessions = sessionmaker(bind=self.engine)
        with sessions() as session:
            _, tenant = bootstrap_first_user(session, RegisterRequest(name="Bootstrap", email="bootstrap@example.com", password="password123"))
            token = auth.login(session, "bootstrap@example.com", "password123", tenant.slug)
        self.bootstrap = {"Authorization": "Bearer " + token}

        def override_db():
            with sessions() as session:
                yield session

        app.dependency_overrides[get_db] = override_db
        global _next_client_ip
        _next_client_ip += 1
        self.client = TestClient(app, client=(f"198.51.100.{_next_client_ip}", 5000))

    def tearDown(self):
        self.client.close()
        app.dependency_overrides.clear()
        self.engine.dispose()
        settings.secret_key = self.original_secret

    def register_and_login(self, email, plan="free"):
        response = self.client.post("/api/auth/register", headers=self.bootstrap, json={"name": "Test", "email": email, "password": "password123", "plan": plan})
        self.assertEqual(response.status_code, 201, response.text)
        self.assertNotIn("password_hash", response.json())
        user_id = response.json()["id"]
        with next(self.client.app.dependency_overrides[get_db]()) as db:
            db.get(User, user_id).is_approved = True
            db.commit()
        shop_slug = response.json()["tenant"]["slug"]
        response = self.client.post("/api/auth/login", json={"email": email, "password": "password123", "shop_slug": shop_slug})
        self.assertEqual(response.status_code, 200, response.text)
        return user_id, {"Authorization": "Bearer " + response.json()["access_token"]}

    def test_all_write_methods_require_a_valid_login(self):
        guarded_app = create_app()
        guarded_app.dependency_overrides[get_db] = app.dependency_overrides[get_db]

        @guarded_app.api_route("/test-write", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
        def test_write():
            return {"ok": True}

        with TestClient(guarded_app, client=("198.51.100.52", 5000)) as client:
            self.assertEqual(client.get("/test-write").status_code, 200)
            now = datetime.now(timezone.utc)
            expired = jwt.encode({"sub": "1", "iat": now - timedelta(hours=2), "exp": now - timedelta(hours=1)}, settings.secret_key, algorithm="HS256")
            for method in ("POST", "PUT", "PATCH", "DELETE"):
                with self.subTest(method=method):
                    response = client.request(method, "/test-write")
                    self.assertEqual(response.status_code, 401)
                    self.assertEqual(response.headers["www-authenticate"], "Bearer")
                    self.assertEqual(client.request(method, "/test-write", headers={"Authorization": "Bearer invalid"}).status_code, 401)
                    self.assertEqual(client.request(method, "/test-write", headers={"Authorization": f"Bearer {expired}"}).status_code, 401)
                    self.assertEqual(client.request(method, "/test-write", headers=self.bootstrap).status_code, 200)
            for prefix in ("/api", "/v1/api"):
                self.assertEqual(client.post(prefix + "/auth/register", json={}).status_code, 422)
                self.assertEqual(client.post(prefix + "/auth/register", headers=self.bootstrap, json={}).status_code, 422)
                self.assertEqual(client.post(prefix + "/auth/login", json={}).status_code, 422)

    def test_bootstrap_rejects_databases_that_already_have_a_user(self):
        with sessionmaker(bind=self.engine)() as session:
            with self.assertRaisesRegex(ValueError, "already contains a user"):
                bootstrap_first_user(session, RegisterRequest(name="Other", email="other@example.com", password="password123"))

    def test_trial_expiry_and_paid_access(self):
        credentials = {"email": "trial@example.com", "password": "password123"}
        _, headers = self.register_and_login(credentials["email"])
        tenant = self.client.get("/api/tenants", headers=headers).json()[0]
        credentials["shop_slug"] = tenant["slug"]
        past = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=1)
        with self.engine.begin() as connection:
            connection.execute(Tenant.__table__.update().where(Tenant.id == tenant["id"]).values(trial_ends_at=past, paid_until=past))
        menu_url = "/api/public/menus/" + tenant["slug"]
        self.assertEqual(self.client.post("/api/auth/login", json=credentials).status_code, 402)
        self.assertEqual(self.client.get("/api/auth/me", headers=headers).status_code, 402)
        self.assertEqual(self.client.get(menu_url).status_code, 402)
        with self.engine.begin() as connection:
            connection.execute(Tenant.__table__.update().where(Tenant.id == tenant["id"]).values(paid_until=past + timedelta(days=2)))
        self.assertEqual(self.client.post("/api/auth/login", json=credentials).status_code, 200)
        self.assertEqual(self.client.get(menu_url).status_code, 200)

    def test_tenant_menu_and_public_visibility(self):
        _, owner = self.register_and_login("owner@example.com")
        self.assertEqual(self.client.get("/api/tenants").status_code, 401)
        self.assertEqual(self.client.post("/api/auth/login", json={"email": "owner@example.com", "password": "wrong", "shop_slug": "test"}).status_code, 401)
        tenant = self.client.post("/api/tenants", headers=owner, json={"name": "Shop", "slug": "shop", "currency_code": "THB"})
        self.assertEqual(tenant.status_code, 201, tenant.text)
        tenant_id = tenant.json()["id"]
        start = datetime.fromisoformat(tenant.json()["trial_started_at"])
        end = datetime.fromisoformat(tenant.json()["trial_ends_at"])
        self.assertEqual(end - start, timedelta(days=30))
        self.assertEqual(tenant.json()["display_template"], "default_template")
        base = f"/api/tenants/{tenant_id}"
        category = self.client.post(base + "/categories", headers=owner, json={"tenant_id": tenant_id, "name": "Drinks"})
        self.assertEqual(category.status_code, 201, category.text)
        category_id = category.json()["id"]
        item = self.client.post(base + "/menu-items", headers=owner, json={"tenant_id": tenant_id, "category_id": category_id, "name": "Tea", "price": "35.00"})
        self.assertEqual(item.status_code, 201, item.text)
        item_id = item.json()["id"]
        public = self.client.get("/api/public/menus/shop")
        self.assertEqual(public.status_code, 200, public.text)
        self.assertEqual(public.json()["display_template"], "default_template")
        self.assertEqual(public.json()["categories"][0]["items"][0]["name"], "Tea")
        versioned = self.client.get("/v1/api/public/menus/shop")
        self.assertEqual(versioned.status_code, 200, versioned.text)
        self.assertEqual(versioned.json(), public.json())
        changed = self.client.patch(base, headers=owner, json={"display_template": "modern_template"})
        self.assertEqual(changed.status_code, 200, changed.text)
        self.assertEqual(changed.json()["display_template"], "modern_template")
        self.assertEqual(self.client.get("/v1/api/public/menus/shop").json()["display_template"], "modern_template")
        self.assertEqual(self.client.patch(base, headers=owner, json={"display_template": None}).status_code, 422)
        self.assertEqual(self.client.patch(base, headers=owner, json={"display_template": "../invalid"}).status_code, 422)
        self.assertEqual(self.client.get(f"/v1/api/tenants/{tenant_id}/menu-items", headers=owner).status_code, 200)
        self.assertEqual(self.client.get(f"/v1/api/tenants/{tenant_id}/menu-items").status_code, 401)
        self.assertEqual(self.client.delete(base + f"/categories/{category_id}", headers=owner).status_code, 409)
        self.assertEqual(self.client.patch(base + f"/menu-items/{item_id}", headers=owner, json={"is_available": False}).status_code, 200)
        self.assertEqual(self.client.get("/api/public/menus/shop").json()["categories"][0]["items"], [])
        self.assertEqual(self.client.patch(base, headers=owner, json={"is_published": False}).status_code, 200)
        self.assertEqual(self.client.get("/api/public/menus/shop").status_code, 404)
        self.assertEqual(self.client.get("/v1/api/public/menus/shop").status_code, 404)
        self.assertEqual(self.client.delete(base + f"/menu-items/{item_id}", headers=owner).status_code, 204)
        self.assertEqual(self.client.delete(base + f"/categories/{category_id}", headers=owner).status_code, 204)

    def test_tenant_isolation_and_roles(self):
        _, owner = self.register_and_login("owner@example.com")
        member_id, member = self.register_and_login("member@example.com")
        _, other = self.register_and_login("other@example.com")
        tenant = self.client.post("/api/tenants", headers=owner, json={"name": "A", "slug": "a", "currency_code": "THB"}).json()
        other_tenant = self.client.post("/api/tenants", headers=other, json={"name": "B", "slug": "b", "currency_code": "THB"}).json()
        base = f"/api/tenants/{tenant['id']}"
        self.assertEqual(self.client.get(base, headers=member).status_code, 404)
        membership = self.client.post(base + "/members", headers=owner, json={"tenant_id": tenant["id"], "user_id": member_id, "role": "member"})
        self.assertEqual(membership.status_code, 201, membership.text)
        self.assertEqual(self.client.patch(base, headers=member, json={"display_template": "other"}).status_code, 403)
        banner_body = {"image_url": "https://example.com/banner.jpg", "alt_text": "Shop banner"}
        self.assertEqual(self.client.post(base + "/banners", headers=member, json=banner_body).status_code, 403)
        banner = self.client.post(base + "/banners", headers=owner, json=banner_body)
        self.assertEqual(banner.status_code, 201, banner.text)
        banner_id = banner.json()["id"]
        self.assertEqual(self.client.get("/v1/api/public/menus/a").json()["banners"][0]["id"], banner_id)
        self.assertEqual(self.client.patch(f"/api/tenants/{other_tenant['id']}/banners/{banner_id}", headers=other, json={"is_active": False}).status_code, 404)
        self.assertEqual(self.client.patch(base + f"/banners/{banner_id}", headers=owner, json={"is_active": False}).status_code, 200)
        self.assertEqual(self.client.get("/v1/api/public/menus/a").json()["banners"], [])
        self.assertEqual(self.client.post(base + "/banners", headers=owner, json={"image_url": "javascript:alert(1)"}).status_code, 422)
        self.assertEqual(self.client.delete(base + f"/banners/{banner_id}", headers=owner).status_code, 204)
        self.assertEqual(self.client.get(base + "/categories", headers=member).status_code, 200)
        self.assertEqual(self.client.post(base + "/categories", headers=member, json={"tenant_id": tenant["id"], "name": "No"}).status_code, 403)
        self.assertEqual(self.client.get(base + "/members", headers=member).status_code, 403)
        foreign_category = self.client.post(f"/api/tenants/{other_tenant['id']}/categories", headers=other, json={"tenant_id": other_tenant["id"], "name": "Other"}).json()
        response = self.client.post(base + "/menu-items", headers=owner, json={"tenant_id": tenant["id"], "category_id": foreign_category["id"], "name": "No", "price": "10.00"})
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.client.patch(base + f"/members/{membership.json()['id']}", headers=owner, json={"role": "owner"}).status_code, 422)
        self.assertEqual(self.client.delete(base + f"/members/{membership.json()['id']}", headers=owner).status_code, 204)
        self.assertEqual(self.client.get(base, headers=member).status_code, 404)

    def test_banner_image_upload(self):
        owner = self.bootstrap
        tenant = self.client.get("/api/tenants", headers=owner).json()[0]
        base = f"/api/tenants/{tenant['id']}"
        png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
        self.assertEqual(self.client.post(base + "/uploads/banners/image", headers={"Content-Type": "image/png"}, content=png).status_code, 401)
        with patch("app.api.v1.routers.uploads.httpx.post") as post, \
                patch.object(settings, "supabase_url", "https://demo.supabase.co"), \
                patch.object(settings, "supabase_service_role_key", "service-role-secret"), \
                patch.object(settings, "supabase_secret_key", ""), \
                patch.object(settings, "supabase_banner_bucket", "BannerImage"), \
                patch.object(settings, "supabase_menu_items_bucket", "MenuItems"):
            post.return_value = Mock(status_code=200)
            uploaded = self.client.post(base + "/uploads/banners/image", headers={**owner, "Content-Type": "image/png"}, content=png)
            self.assertEqual(uploaded.status_code, 201, uploaded.text)
            url = uploaded.json()["url"]
            self.assertTrue(url.startswith(f"https://demo.supabase.co/storage/v1/object/public/BannerImage/tenants/{tenant['id']}/"), url)
            self.assertTrue(url.endswith(".png"), url)
            self.assertEqual(post.call_args.args[0], url.replace("/object/public/", "/object/"))
            self.assertEqual(post.call_args.kwargs["headers"]["Authorization"], "Bearer service-role-secret")
            self.assertEqual(post.call_args.kwargs["headers"]["apikey"], "service-role-secret")
            self.assertEqual(post.call_args.kwargs["headers"]["Content-Type"], "image/png")
            self.assertEqual(post.call_args.kwargs["content"], png)
            banner = self.client.post(base + "/banners", headers=owner, json={"image_url": url, "alt_text": "Promo"})
            self.assertEqual(banner.status_code, 201, banner.text)
            self.assertEqual(self.client.get(f"/v1/api/public/menus/{tenant['slug']}").json()["banners"][0]["image_url"], url)
            post.reset_mock()
            item_upload = self.client.post(base + "/uploads/items/image", headers={**owner, "Content-Type": "image/png"}, content=png)
            self.assertEqual(item_upload.status_code, 201, item_upload.text)
            self.assertTrue(item_upload.json()["url"].startswith(f"https://demo.supabase.co/storage/v1/object/public/MenuItems/tenants/{tenant['id']}/"))
            self.assertEqual(post.call_count, 1)
            post.reset_mock()
            self.assertEqual(self.client.post(base + "/uploads/banners/image", headers={**owner, "Content-Type": "image/png"}, content=b"<script>alert(1)</script>").status_code, 422)
            self.assertEqual(self.client.post(base + "/uploads/banners/image", headers={**owner, "Content-Type": "image/svg+xml"}, content=b"<svg></svg>").status_code, 422)
            self.assertEqual(self.client.post(base + "/uploads/banners/image", headers={**owner, "Content-Type": "image/png"}, content=png + b"\x00" * 5_000_000).status_code, 413)
            post.assert_not_called()
            post.return_value = Mock(status_code=500)
            self.assertEqual(self.client.post(base + "/uploads/banners/image", headers={**owner, "Content-Type": "image/png"}, content=png).status_code, 502)
            post.return_value = Mock(status_code=200)
            with patch.object(settings, "supabase_secret_key", "sb_secret_demo"), patch.object(settings, "supabase_service_role_key", ""):
                self.assertEqual(self.client.post(base + "/uploads/banners/image", headers={**owner, "Content-Type": "image/png"}, content=png).status_code, 201)
                self.assertEqual(post.call_args.kwargs["headers"]["apikey"], "sb_secret_demo")
                self.assertNotIn("Authorization", post.call_args.kwargs["headers"])
        with patch.object(settings, "supabase_url", ""):
            self.assertEqual(self.client.post(base + "/uploads/banners/image", headers={**owner, "Content-Type": "image/png"}, content=png).status_code, 503)

    def test_shop_and_member_limits(self):
        owner = self.bootstrap
        tenant = self.client.get("/api/tenants", headers=owner).json()[0]
        body = {"name": "Second Shop", "currency_code": "USD"}
        second = self.client.post("/api/tenants", headers=owner, json=body)
        self.assertEqual(second.status_code, 201, second.text)
        third = self.client.post("/api/tenants", headers=owner, json={"name": "Third Shop", "currency_code": "USD"})
        self.assertEqual(third.status_code, 409)
        self.assertIn("Shop limit reached", third.json()["detail"])
        with next(self.client.app.dependency_overrides[get_db]()) as db:
            users = [User(name=f"Member {i}", email=f"limit-member-{i}@example.com", password_hash="unused", is_active=True, is_approved=True) for i in range(3)]
            db.add_all(users)
            db.commit()
            user_ids = [user.id for user in users]
        base = f"/api/tenants/{tenant['id']}/members"
        for index, user_id in enumerate(user_ids[:2]):
            response = self.client.post(base, headers=owner, json={"tenant_id": tenant["id"], "user_id": user_id, "role": "member"})
            self.assertEqual(response.status_code, 201, response.text)
        full = self.client.post(base, headers=owner, json={"tenant_id": tenant["id"], "user_id": user_ids[2], "role": "member"})
        self.assertEqual(full.status_code, 409)
        self.assertIn("Shop member limit reached", full.json()["detail"])

    def test_premium_plans_have_no_shop_or_member_limits(self):
        for plan, expected_plan, email in (
            ("monthly", "monthly", "monthly-unlimited@example.com"),
            ("lifetime", "forever", "forever-unlimited@example.com"),
        ):
            with self.subTest(plan=plan):
                _, owner = self.register_and_login(email, plan=plan)
                first = self.client.get("/v1/api/tenants", headers=owner).json()[0]
                self.assertEqual(first["plan"], expected_plan)
                second = self.client.post("/v1/api/tenants", headers=owner, json={"name": f"{plan} second", "currency_code": "USD"})
                self.assertEqual(second.status_code, 201, second.text)
                self.assertEqual(second.json()["plan"], expected_plan)
                third = self.client.post("/v1/api/tenants", headers=owner, json={"name": f"{plan} third", "currency_code": "USD"})
                self.assertEqual(third.status_code, 201, third.text)
                self.assertEqual(third.json()["plan"], expected_plan)
                if plan == "lifetime":
                    self.assertTrue(third.json()["never_expires"])
                base = f"/v1/api/tenants/{first['id']}/members/accounts"
                for index in range(4):
                    response = self.client.post(base, headers=owner, json={
                        "tenant_id": first["id"], "name": f"Staff {index}",
                        "email": f"{plan}-staff-{index}@example.com", "password": "password123", "role": "member",
                    })
                    self.assertEqual(response.status_code, 201, response.text)

    def test_generated_shop_domains(self):
        _, owner = self.register_and_login("domains@example.com")
        _, other_owner = self.register_and_login("domains2@example.com")
        body = {"name": "My Cafe", "currency_code": "THB"}
        first = self.client.post("/v1/api/tenants", headers=owner, json=body)
        second = self.client.post("/v1/api/tenants", headers=other_owner, json=body)
        self.assertEqual(first.status_code, 201, first.text)
        self.assertEqual(first.json()["slug"], "my-cafe")
        self.assertEqual(first.json()["menu_url"], "https://my-cafe.sabrey.xyz")
        self.assertEqual(second.json()["slug"], "my-cafe-2")
        menu = self.client.get("/v1/api/public/menu", headers={"Host": "my-cafe.sabrey.xyz"})
        self.assertEqual(menu.status_code, 200, menu.text)
        self.assertEqual(menu.json()["name"], "My Cafe")
        self.assertEqual(self.client.get("/", headers={"Host": "my-cafe.sabrey.xyz"}).json()["name"], "My Cafe")
        self.assertEqual(self.client.get("/v1/api/public/menu", headers={"Host": "my-cafe.sabrey.xyz.evil.com"}).status_code, 404)
        self.assertEqual(self.client.get("/v1/api/public/menu", headers={"Host": "missing.sabrey.xyz"}).status_code, 404)
        self.assertEqual(self.client.post("/v1/api/tenants", headers=owner, json={**body, "slug": "api"}).status_code, 422)
        self.assertEqual(self.client.post("/v1/api/tenants", headers=owner, json={**body, "slug": "my-cafe"}).status_code, 409)
        tenant_id = first.json()["id"]
        self.assertEqual(self.client.patch(f"/v1/api/tenants/{tenant_id}", headers=owner, json={"is_published": False}).status_code, 200)
        self.assertEqual(self.client.get("/", headers={"Host": "my-cafe.sabrey.xyz"}).status_code, 404)

    def test_registration_creates_shop_and_qr_uses_public_domain(self):
        with TestClient(app, client=("198.51.100.50", 5000)) as client:
            body = {"name": "Sabrey", "email": "sabrey@example.com", "password": "password123"}
            first = client.post("/v1/api/auth/register", headers=self.bootstrap, json=body)
            self.assertEqual(first.status_code, 201, first.text)
            tenant = first.json()["tenant"]
            self.assertEqual(tenant["slug"], "sabrey")
            self.assertEqual(tenant["menu_url"], "https://sabrey.sabrey.xyz")
            self.assertEqual(tenant["currency_code"], "KHR")
            self.assertNotIn("password_hash", first.json())
            second = client.post("/v1/api/auth/register", headers=self.bootstrap, json={**body, "email": "other@example.com", "currency_code": "USD"})
            self.assertEqual(second.status_code, 201, second.text)
            self.assertEqual(second.json()["tenant"]["slug"], "sabrey-2")
            self.assertEqual(second.json()["tenant"]["currency_code"], "USD")
            self.assertFalse(first.json()["is_approved"])
            with next(self.client.app.dependency_overrides[get_db]()) as db:
                db.get(User, first.json()["id"]).is_approved = True
                db.commit()
            login = client.post("/v1/api/auth/login", json={"email": body["email"], "password": body["password"], "shop_slug": tenant["slug"]})
            self.assertEqual(login.status_code, 200, login.text)
            headers = {"Authorization": "Bearer " + login.json()["access_token"]}
            self.assertEqual(client.get("/v1/api/tenants", headers=headers).json()[0]["id"], tenant["id"])
            self.assertEqual(client.get("/v1/api/public/menu", headers={"Host": "sabrey.sabrey.xyz"}).status_code, 200)
            self.assertEqual(client.get(f"/v1/api/tenants/{tenant['id']}/qr-code").status_code, 401)
            with patch("app.api.v1.routers.tenants.qrcode.make", wraps=__import__("qrcode").make) as make_qr:
                qr = client.get(f"/v1/api/tenants/{tenant['id']}/qr-code", headers=headers)
            self.assertEqual(qr.status_code, 200)
            self.assertEqual(qr.headers["content-type"], "image/svg+xml")
            self.assertIn(b"<svg", qr.content)
            self.assertEqual(make_qr.call_args.args[0], "https://sabrey.sabrey.xyz")
            self.assertEqual(client.get(f"/v1/api/tenants/{second.json()['tenant']['id']}/qr-code", headers=headers).status_code, 404)
            self.assertEqual(client.post("/v1/api/auth/register", headers=self.bootstrap, json=body).status_code, 409)

    def test_lifetime_registration_grants_permanent_access(self):
        with TestClient(app, client=("198.51.100.53", 5000)) as client:
            lifetime = client.post("/v1/api/auth/register", headers=self.bootstrap, json={
                "name": "Lifetime Shop", "email": "lifetime@example.com", "password": "password123", "plan": "lifetime",
            })
            self.assertEqual(lifetime.status_code, 201, lifetime.text)
            tenant = lifetime.json()["tenant"]
            self.assertTrue(tenant["never_expires"])
            self.assertEqual(tenant["access_status"], "active")
            self.assertEqual(tenant["plan"], "forever")
            default = client.post("/v1/api/auth/register", headers=self.bootstrap, json={
                "name": "Free Shop", "email": "free@example.com", "password": "password123",
            })
            self.assertEqual(default.status_code, 201, default.text)
            self.assertFalse(default.json()["tenant"]["never_expires"])
            self.assertEqual(default.json()["tenant"]["plan"], "trial")
            monthly = client.post("/v1/api/auth/register", headers=self.bootstrap, json={
                "name": "Monthly Shop", "email": "monthly@example.com", "password": "password123", "plan": "monthly",
            })
            self.assertEqual(monthly.status_code, 201, monthly.text)
            self.assertEqual(monthly.json()["tenant"]["plan"], "monthly")
            self.assertFalse(monthly.json()["tenant"]["never_expires"])
            invalid = client.post("/v1/api/auth/register", headers=self.bootstrap, json={
                "name": "Bad Plan", "email": "badplan@example.com", "password": "password123", "plan": "unknown",
            })
            self.assertEqual(invalid.status_code, 422)

    def test_registration_rolls_back_user_when_shop_creation_fails(self):
        with TestClient(app, client=("198.51.100.51", 5000)) as client:
            with patch("app.services.auth.add_for_owner", side_effect=IntegrityError("insert", {}, Exception("conflict"))):
                response = client.post("/v1/api/auth/register", headers=self.bootstrap, json={"name": "Failed Shop", "email": "failed@example.com", "password": "password123"})
            self.assertEqual(response.status_code, 409)
        with sessionmaker(bind=self.engine)() as session:
            self.assertIsNone(session.scalar(select(User).where(User.email == "failed@example.com")))


if __name__ == "__main__":
    unittest.main()
