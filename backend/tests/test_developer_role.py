import unittest
from sqlalchemy import select

from tests import test_api
from app.models.users import User
from app.database import get_db


class DeveloperRoleTests(unittest.TestCase):
    setUp = test_api.ApiTests.setUp
    tearDown = test_api.ApiTests.tearDown
    register_and_login = test_api.ApiTests.register_and_login
    def test_global_developer_access_and_revocation(self):
        user_id, developer = self.register_and_login("developer@example.com")
        _, owner = self.register_and_login("owner@example.com")
        tenant = self.client.get("/v1/api/tenants", headers=owner).json()[0]
        base = f"/v1/api/tenants/{tenant['id']}"
        self.assertEqual(self.client.get(base, headers=developer).status_code, 404)
        with next(self.client.app.dependency_overrides[get_db]()) as db:
            user = db.scalar(select(User).where(User.id == user_id))
            user.role = "developer"
            db.commit()
        self.assertEqual(self.client.get("/v1/api/auth/me", headers=developer).json()["role"], "developer")
        shops = self.client.get("/v1/api/tenants", headers=developer).json()
        self.assertIn(tenant["id"], [shop["id"] for shop in shops])
        self.assertEqual(self.client.get(base + "/members", headers=developer).status_code, 200)
        response = self.client.post(base + "/categories", headers=developer, json={"tenant_id": tenant["id"], "name": "Drinks"})
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(self.client.patch(base, headers=developer, json={"name": "Updated"}).status_code, 200)
        self.assertEqual(self.client.get("/v1/api/tenants/999999", headers=developer).status_code, 404)
        with next(self.client.app.dependency_overrides[get_db]()) as db:
            db.get(User, user_id).role = "user"
            db.commit()
        self.assertEqual(self.client.get(base, headers=developer).status_code, 404)

    def test_registration_cannot_assign_developer(self):
        response = self.client.post("/v1/api/auth/register", json={
            "name": "Attempt", "email": "attempt@example.com", "password": "password123", "role": "developer",
        })
        self.assertEqual(response.status_code, 422)
