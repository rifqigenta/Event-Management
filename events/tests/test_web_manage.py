from django.test import TestCase
from django.utils import timezone

from events.models import Event, Session, Track

from .base import at, make_event, make_session, make_speaker, make_track, make_user


def fmt(dt):
    return timezone.localtime(dt).strftime("%Y-%m-%dT%H:%M")


class WebEventManageTests(TestCase):
    def setUp(self):
        self.admin = make_user("admin", is_staff=True)
        self.owner = make_user("owner")
        self.other = make_user("other")
        self.event = make_event(owner=self.owner, title="Old")

    def data(self, **extra):
        d = {
            "title": "New", "description": "", "venue": "JCC",
            "start_date": fmt(at(0)), "end_date": fmt(at(8)), "capacity": 20,
        }
        d.update(extra)
        return d

    def test_create_sets_owner(self):
        self.client.force_login(self.other)
        response = self.client.post("/events/create/", self.data())
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Event.objects.get(title="New").created_by, self.other)

    def test_create_invalid_dates_shows_error(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            "/events/create/", self.data(start_date=fmt(at(5)), end_date=fmt(at(2)))
        )
        self.assertContains(response, "later than the start date")
        self.assertFalse(Event.objects.filter(title="New").exists())

    def test_create_zero_capacity_rejected(self):
        self.client.force_login(self.owner)
        response = self.client.post("/events/create/", self.data(capacity=0))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Event.objects.filter(title="New").exists())

    def test_owner_and_staff_can_edit(self):
        for user in (self.owner, self.admin):
            self.client.force_login(user)
            response = self.client.post(
                f"/events/{self.event.id}/edit/", self.data(title=f"Edited {user.username}")
            )
            self.assertEqual(response.status_code, 302)
            self.event.refresh_from_db()
            self.assertEqual(self.event.title, f"Edited {user.username}")

    def test_non_owner_cannot_edit(self):
        self.client.force_login(self.other)
        url = f"/events/{self.event.id}/edit/"
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(url, self.data()).status_code, 403)

    def test_delete_flow(self):
        self.client.force_login(self.owner)
        url = f"/events/{self.event.id}/delete/"
        self.assertContains(self.client.get(url), "Yes, Delete")
        self.assertTrue(Event.objects.filter(pk=self.event.pk).exists())
        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertFalse(Event.objects.filter(pk=self.event.pk).exists())

    def test_non_owner_cannot_delete(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(f"/events/{self.event.id}/delete/").status_code, 403)
        self.assertTrue(Event.objects.filter(pk=self.event.pk).exists())

    def test_manage_buttons_only_for_owner(self):
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(f"/events/{self.event.id}/"), "Edit event")
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(f"/events/{self.event.id}/"), "Edit event")


class WebSessionManageTests(TestCase):
    def setUp(self):
        self.owner = make_user("owner")
        self.other = make_user("other")
        self.event = make_event(owner=self.owner)
        self.track = make_track(self.event, "Backend")
        self.speaker = make_speaker("Budi")
        self.speaker2 = make_speaker("Sari")
        self.new_url = f"/events/{self.event.id}/sessions/new/"

    def data(self, **extra):
        d = {
            "track": self.track.id, "speaker": self.speaker2.id, "title": "Web Session",
            "description": "", "start_time": fmt(at(1)), "end_time": fmt(at(2)),
        }
        d.update(extra)
        return d

    def test_create_session(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(self.new_url, self.data()).status_code, 302)
        self.assertEqual(Session.objects.filter(event=self.event).count(), 1)

    def test_overlap_shows_error(self):
        make_session(self.event, self.track, self.speaker, 1, 2)
        self.client.force_login(self.owner)
        response = self.client.post(
            self.new_url, self.data(start_time=fmt(at(1.5)), end_time=fmt(at(2.5)))
        )
        self.assertContains(response, "conflicts")
        self.assertEqual(Session.objects.count(), 1)

    def test_outside_event_range_shows_error(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            self.new_url, self.data(start_time=fmt(at(-3)), end_time=fmt(at(-2)))
        )
        self.assertContains(response, "within the event")
        self.assertEqual(Session.objects.count(), 0)

    def test_track_from_other_event_not_accepted(self):
        foreign = make_track(make_event(owner=self.owner, title="Other"), "Foreign")
        self.client.force_login(self.owner)
        response = self.client.post(self.new_url, self.data(track=foreign.id))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Session.objects.count(), 0)

    def test_non_owner_forbidden(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.new_url).status_code, 403)
        self.assertEqual(self.client.post(self.new_url, self.data()).status_code, 403)
        self.assertEqual(Session.objects.count(), 0)

    def test_edit_session_without_false_conflict(self):
        session = make_session(self.event, self.track, self.speaker, 1, 2)
        self.client.force_login(self.owner)
        response = self.client.post(
            f"/sessions/{session.id}/edit/",
            self.data(speaker=self.speaker.id, title="Edited"),
        )
        self.assertEqual(response.status_code, 302)
        session.refresh_from_db()
        self.assertEqual(session.title, "Edited")

    def test_delete_session(self):
        session = make_session(self.event, self.track, self.speaker)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(f"/sessions/{session.id}/delete/").status_code, 302)
        self.assertEqual(Session.objects.count(), 0)

    def test_non_owner_cannot_delete_session(self):
        session = make_session(self.event, self.track, self.speaker)
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(f"/sessions/{session.id}/delete/").status_code, 403)
        self.assertEqual(Session.objects.count(), 1)

    def test_create_track_and_duplicate_name(self):
        self.client.force_login(self.owner)
        url = f"/events/{self.event.id}/tracks/new/"
        self.assertEqual(self.client.post(url, {"name": "DevOps", "description": ""}).status_code, 302)
        response = self.client.post(url, {"name": "devops", "description": ""})
        self.assertContains(response, "already exists")
        self.assertEqual(Track.objects.filter(event=self.event, name__iexact="devops").count(), 1)