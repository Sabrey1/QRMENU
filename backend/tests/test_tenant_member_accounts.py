import unittest

from tests import test_api
from sqlalchemy import select

from app.database import get_db
from app.models.users import User


class TenantMemberAccountTests(unittest.TestCase):
    setUp = test_api.ApiTests.setUp
    tearDown = test_api.ApiTests.tearDown

    def tenant_base(self):
        tenant = self.client.get("/v1/api/tenants", headers=self.bootstrap).json()[0]
        return tenant, f"/v1/api/tenants/{tenant['id']}/members"

    def create_account(self, base, tenant, **overrides):
        body = {
            "tenant_id": tenant["id"],
            "name": "Cashier",
            "email": "cashier@example.com",
            "password": "password123",
            "role": "member",
        }
        body.update(overrides)
        return self.client.post(base + "/accounts", headers=self.bootstrap, json=body)

    def test_owner_creates_approved_member_account_under_current_shop(self):
        tenant, base = self.tenant_base()

        response = self.create_account(base, tenant)

        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["tenant_id"], tenant["id"])
        self.assertEqual(response.json()["role"], "member")
        listed = self.client.get(base, headers=self.bootstrap).json()
        self.assertEqual([member["name"] for member in listed], ["Bootstrap", "Cashier"])
        self.assertEqual(listed[1]["email"], "cashier@example.com")
        self.assertEqual(len(self.client.get("/v1/api/tenants", headers=self.bootstrap).json()), 1)
        login = self.client.post("/v1/api/auth/login", json={
            "email": "cashier@example.com",
            "password": "password123",
            "shop_slug": tenant["slug"],
        })
        self.assertEqual(login.status_code, 200, login.text)
        headers = {"Authorization": "Bearer " + login.json()["access_token"]}
        shops = self.client.get("/v1/api/tenants", headers=headers).json()
        self.assertEqual([shop["id"] for shop in shops], [tenant["id"]])

    def test_created_member_cannot_create_more_accounts(self):
        tenant, base = self.tenant_base()
        self.assertEqual(self.create_account(base, tenant).status_code, 201)
        token = self.client.post("/v1/api/auth/login", json={
            "email": "cashier@example.com", "password": "password123", "shop_slug": tenant["slug"],
        }).json()["access_token"]

        response = self.client.post(base + "/accounts", headers={"Authorization": "Bearer " + token}, json={
            "tenant_id": tenant["id"], "name": "Other", "email": "other@example.com",
            "password": "password123", "role": "member",
        })

        self.assertEqual(response.status_code, 403, response.text)

    def test_owner_can_edit_created_member_role(self):
        tenant, base = self.tenant_base()
        created = self.create_account(base, tenant).json()

        response = self.client.patch(base + f"/{created['id']}", headers=self.bootstrap, json={"role": "admin"})

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["role"], "admin")
        listed = self.client.get(base, headers=self.bootstrap).json()
        self.assertEqual([member["role"] for member in listed if member["id"] == created["id"]], ["admin"])

    def test_owner_can_edit_member_name_email_password_and_role(self):
        tenant, base = self.tenant_base()
        created = self.create_account(base, tenant).json()

        response = self.client.patch(base + f"/{created['id']}", headers=self.bootstrap, json={
            "name": "Updated Staff", "email": "updated@example.com", "password": "newpassword123", "role": "admin",
        })

        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["role"], "admin")
        listed = self.client.get(base, headers=self.bootstrap).json()
        updated = next(member for member in listed if member["id"] == created["id"])
        self.assertEqual(updated["name"], "Updated Staff")
        self.assertEqual(updated["email"], "updated@example.com")
        self.assertEqual(updated["role"], "admin")
        old_login = self.client.post("/v1/api/auth/login", json={
            "email": "cashier@example.com", "password": "password123", "shop_slug": tenant["slug"],
        })
        self.assertEqual(old_login.status_code, 401)
        new_login = self.client.post("/v1/api/auth/login", json={
            "email": "updated@example.com", "password": "newpassword123", "shop_slug": tenant["slug"],
        })
        self.assertEqual(new_login.status_code, 200, new_login.text)

    def test_editing_member_rejects_email_used_by_another_user(self):
        tenant, base = self.tenant_base()
        first = self.create_account(base, tenant, email="first@example.com").json()
        self.assertEqual(self.create_account(base, tenant, name="Second", email="second@example.com").status_code, 201)

        response = self.client.patch(base + f"/{first['id']}", headers=self.bootstrap, json={"email": "second@example.com"})

        self.assertEqual(response.status_code, 409, response.text)

    def test_tenant_admin_can_view_add_and_edit_members_but_cannot_delete(self):
        tenant, base = self.tenant_base()
        self.assertEqual(self.create_account(base, tenant, name="Admin", email="admin@example.com", role="admin").status_code, 201)
        token = self.client.post("/v1/api/auth/login", json={
            "email": "admin@example.com", "password": "password123", "shop_slug": tenant["slug"],
        }).json()["access_token"]
        admin_headers = {"Authorization": "Bearer " + token}

        listed = self.client.get(base, headers=admin_headers)
        self.assertEqual(listed.status_code, 200, listed.text)
        self.assertEqual([member["name"] for member in listed.json()], ["Bootstrap", "Admin"])
        created = self.client.post(base + "/accounts", headers=admin_headers, json={
            "tenant_id": tenant["id"], "name": "Staff", "email": "staff@example.com",
            "password": "password123", "role": "member",
        })
        self.assertEqual(created.status_code, 201, created.text)
        edited = self.client.patch(base + f"/{created.json()['id']}", headers=admin_headers, json={"role": "admin"})
        self.assertEqual(edited.status_code, 200, edited.text)
        self.assertEqual(edited.json()["role"], "admin")
        deleted = self.client.delete(base + f"/{created.json()['id']}", headers=admin_headers)
        self.assertEqual(deleted.status_code, 403, deleted.text)

    def test_regular_tenant_member_cannot_view_or_add_members(self):
        tenant, base = self.tenant_base()
        self.assertEqual(self.create_account(base, tenant).status_code, 201)
        token = self.client.post("/v1/api/auth/login", json={
            "email": "cashier@example.com", "password": "password123", "shop_slug": tenant["slug"],
        }).json()["access_token"]
        member_headers = {"Authorization": "Bearer " + token}

        self.assertEqual(self.client.get(base, headers=member_headers).status_code, 403)
        self.assertEqual(self.client.post(base + "/accounts", headers=member_headers, json={
            "tenant_id": tenant["id"], "name": "Other", "email": "other2@example.com",
            "password": "password123", "role": "member",
        }).status_code, 403)

    def test_deleting_member_removes_orphaned_user_account(self):
        tenant, base = self.tenant_base()
        created = self.create_account(base, tenant).json()

        deleted = self.client.delete(base + f"/{created['id']}", headers=self.bootstrap)

        self.assertEqual(deleted.status_code, 204, deleted.text)
        with next(self.client.app.dependency_overrides[get_db]()) as db:
            self.assertIsNone(db.scalar(select(User).where(User.email == "cashier@example.com")))
        recreated = self.create_account(base, tenant)
        self.assertEqual(recreated.status_code, 201, recreated.text)

    def test_deleting_member_keeps_user_with_another_shop_membership(self):
        tenant, base = self.tenant_base()
        created = self.create_account(base, tenant).json()
        second = self.client.post("/v1/api/tenants", headers=self.bootstrap, json={"name": "Second Shop", "currency_code": "USD"}).json()
        added = self.client.post(f"/v1/api/tenants/{second['id']}/members", headers=self.bootstrap, json={
            "tenant_id": second["id"], "user_id": created["user_id"], "role": "member",
        })
        self.assertEqual(added.status_code, 201, added.text)

        deleted = self.client.delete(base + f"/{created['id']}", headers=self.bootstrap)

        self.assertEqual(deleted.status_code, 204, deleted.text)
        with next(self.client.app.dependency_overrides[get_db]()) as db:
            self.assertIsNotNone(db.scalar(select(User).where(User.email == "cashier@example.com")))
        login = self.client.post("/v1/api/auth/login", json={
            "email": "cashier@example.com", "password": "password123", "shop_slug": second["slug"],
        })
        self.assertEqual(login.status_code, 200, login.text)

    def test_rejects_duplicate_email_invalid_input_and_member_limit(self):
        tenant, base = self.tenant_base()
        self.assertEqual(self.create_account(base, tenant).status_code, 201)
        duplicate = self.create_account(base, tenant, name="Second", email="cashier@example.com")
        self.assertEqual(duplicate.status_code, 409, duplicate.text)
        self.assertEqual(self.create_account(base, tenant, email="bad-role@example.com", role="owner").status_code, 422)
        self.assertEqual(self.create_account(base, tenant, email="short@example.com", password="short").status_code, 422)
        self.assertEqual(self.create_account(base, tenant, email="mismatch@example.com", tenant_id=tenant["id"] + 1).status_code, 422)
        self.assertEqual(self.create_account(base, tenant, name="Second", email="second@example.com").status_code, 201)
        full = self.create_account(base, tenant, name="Third", email="third@example.com")
        self.assertEqual(full.status_code, 409, full.text)
        self.assertIn("Shop member limit reached", full.json()["detail"])


if __name__ == "__main__":
    unittest.main()
