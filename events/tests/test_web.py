from django.test import TestCase

from events.models import Registration

from .base import make_event, make_session, make_speaker, make_track, make_user


class WebTests(TestCase):
    def setUp(self):
        self.user = make_user("user1")
        self.other = make_user("user2")
        self.event = make_event(capacity=1, title="PyCon Web")
        self.register_url = f"/events/{self.event.id}/register/"

    def test_login_required(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response["Location"])

    def test_list_and_detail(self):
        self.client.force_login(self.user)
        self.assertContains(self.client.get("/"), "PyCon Web")
        self.assertContains(self.client.get(f"/events/{self.event.id}/"), "PyCon Web")

    def test_detail_shows_track_session_and_speaker(self):
        track = make_track(self.event, "Backend")
        make_session(self.event, track, make_speaker("Budi"), title="Sesi Web")
        self.client.force_login(self.user)
        response = self.client.get(f"/events/{self.event.id}/")
        for text in ["Backend", "Sesi Web", "Budi"]:
            self.assertContains(response, text)

    def test_register_success(self):
        self.client.force_login(self.user)
        response = self.client.post(self.register_url, follow=True)
        self.assertContains(response, "Registration successful")
        self.assertTrue(Registration.objects.filter(event=self.event, attendee=self.user).exists())

    def test_duplicate_registration_shows_error(self):
        self.client.force_login(self.user)
        self.client.post(self.register_url)
        response = self.client.post(self.register_url, follow=True)
        self.assertContains(response, "already registered")
        self.assertEqual(Registration.objects.count(), 1)

    def test_full_event_shows_error(self):
        self.client.force_login(self.user)
        self.client.post(self.register_url)
        self.client.force_login(self.other)
        response = self.client.post(self.register_url, follow=True)
        self.assertContains(response, "full")
        self.assertEqual(Registration.objects.count(), 1)

    def test_cancel_registration(self):
        self.client.force_login(self.user)
        self.client.post(self.register_url)
        reg = Registration.objects.get()
        response = self.client.post(f"/registrations/{reg.id}/cancel/", follow=True)
        self.assertContains(response, "canceled")
        self.assertEqual(Registration.objects.count(), 0)

    def test_cannot_cancel_other_users_registration(self):
        reg = Registration.objects.create(event=self.event, attendee=self.other)
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(f"/registrations/{reg.id}/cancel/").status_code, 404)

    def test_register_requires_post(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.register_url).status_code, 405)