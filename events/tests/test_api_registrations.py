from django.test import TestCase

from events.models import Registration

from .base import auth_client, make_event, make_user

URL = "/api/v1/registrations/"


class RegistrationApiTests(TestCase):
    def setUp(self):
        self.admin = make_user("admin", is_staff=True)
        self.u1 = make_user("user1")
        self.u2 = make_user("user2")
        self.event = make_event(owner=self.admin, capacity=2)

    def register(self, user, event=None):
        return auth_client(user).post(
            URL, {"event": (event or self.event).id}, format="json"
        )

    def test_create(self):
        response = self.register(self.u1)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["attendee"], self.u1.id)
        self.assertEqual(response.data["attendee_username"], "user1")

    def test_duplicate_rejected(self):
        self.register(self.u1)
        response = self.register(self.u1)
        self.assertEqual(response.status_code, 400)
        self.assertIn("already registered", str(response.data["event"][0]))
        self.assertEqual(Registration.objects.count(), 1)

    def test_full_event_rejected(self):
        small = make_event(owner=self.admin, title="Kecil", capacity=1)
        self.assertEqual(self.register(self.u1, small).status_code, 201)
        response = self.register(self.u2, small)
        self.assertEqual(response.status_code, 400)
        self.assertIn("full", str(response.data["event"][0]))
        self.assertEqual(small.registrations.count(), 1)

    def test_cancel_frees_seat(self):
        small = make_event(owner=self.admin, title="Kecil", capacity=1)
        reg_id = self.register(self.u1, small).data["id"]
        self.assertEqual(self.register(self.u2, small).status_code, 400)
        self.assertEqual(auth_client(self.u1).delete(f"{URL}{reg_id}/").status_code, 204)
        self.assertEqual(self.register(self.u2, small).status_code, 201)

    def test_list_shows_only_own_registrations(self):
        self.register(self.u1)
        self.register(self.u2)
        response = auth_client(self.u1).get(URL)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["attendee"], self.u1.id)

    def test_staff_sees_all_registrations(self):
        self.register(self.u1)
        self.register(self.u2)
        self.assertEqual(auth_client(self.admin).get(URL).data["count"], 2)

    def test_other_users_detail_is_404(self):
        reg = Registration.objects.create(event=self.event, attendee=self.u2)
        self.assertEqual(auth_client(self.u1).get(f"{URL}{reg.id}/").status_code, 404)

    def test_other_users_delete_is_404(self):
        reg = Registration.objects.create(event=self.event, attendee=self.u2)
        self.assertEqual(auth_client(self.u1).delete(f"{URL}{reg.id}/").status_code, 404)
        self.assertTrue(Registration.objects.filter(pk=reg.pk).exists())

    def test_staff_can_delete_any(self):
        reg = Registration.objects.create(event=self.event, attendee=self.u2)
        self.assertEqual(auth_client(self.admin).delete(f"{URL}{reg.id}/").status_code, 204)

    def test_nonexistent_event(self):
        response = auth_client(self.u1).post(URL, {"event": 99999}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_empty_body(self):
        response = auth_client(self.u1).post(URL, {}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("event", response.data)

    def test_patch_not_allowed(self):
        reg_id = self.register(self.u1).data["id"]
        response = auth_client(self.u1).patch(f"{URL}{reg_id}/", {}, format="json")
        self.assertEqual(response.status_code, 405)

    def test_cannot_spoof_attendee(self):
        response = auth_client(self.u1).post(
            URL, {"event": self.event.id, "attendee": self.u2.id}, format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["attendee"], self.u1.id)