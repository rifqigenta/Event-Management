from django.test import TestCase
from rest_framework.test import APIClient

from .base import PASSWORD, make_user

TOKEN_URL = "/api/v1/auth/token/"
REFRESH_URL = "/api/v1/auth/token/refresh/"
ME_URL = "/api/v1/auth/me/"


class AuthTests(TestCase):
    def setUp(self):
        self.user = make_user("test1")
        self.client = APIClient()

    def login(self):
        return self.client.post(
            TOKEN_URL, {"username": "test1", "password": PASSWORD}, format="json"
        )

    def test_login_success(self):
        response = self.login()
        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

    def test_login_wrong_password(self):
        response = self.client.post(
            TOKEN_URL, {"username": "test1", "password": "salah"}, format="json"
        )
        self.assertEqual(response.status_code, 401)

    def test_refresh_token(self):
        refresh = self.login().data["refresh"]
        response = self.client.post(REFRESH_URL, {"refresh": refresh}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)

    def test_refresh_with_invalid_token(self):
        response = self.client.post(REFRESH_URL, {"refresh": "ngawur"}, format="json")
        self.assertEqual(response.status_code, 401)

    def test_me_without_token(self):
        self.assertEqual(self.client.get(ME_URL).status_code, 401)

    def test_me_with_token(self):
        access = self.login().data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        response = self.client.get(ME_URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["username"], "test1")
        self.assertFalse(response.data["is_staff"])

    def test_invalid_token_rejected(self):
        self.client.credentials(HTTP_AUTHORIZATION="Bearer tokenpalsu")
        self.assertEqual(self.client.get(ME_URL).status_code, 401)

    def test_all_resources_require_login(self):
        for path in ["events", "tracks", "speakers", "sessions", "registrations"]:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(f"/api/v1/{path}/").status_code, 401)