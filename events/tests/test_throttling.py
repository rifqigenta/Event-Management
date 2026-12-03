from unittest import mock

from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework.throttling import SimpleRateThrottle

TOKEN_URL = "/api/v1/auth/token/"


class ThrottlingTests(TestCase):
    def setUp(self):
        cache.clear()

    def tearDown(self):
        cache.clear()

    def test_login_endpoint_is_rate_limited(self):
        client = APIClient()
        body = {"username": "nobody", "password": "wrong"}
        with mock.patch.dict(SimpleRateThrottle.THROTTLE_RATES, {"anon": "2/min"}):
            codes = [client.post(TOKEN_URL, body, format="json").status_code for _ in range(3)]
        self.assertEqual(codes, [401, 401, 429])