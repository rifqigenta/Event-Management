from django.test import TestCase

from .base import (
    at, auth_client, make_event, make_session, make_speaker, make_track, make_user,
)

TRACKS = "/api/v1/tracks/"
SPEAKERS = "/api/v1/speakers/"
SESSIONS = "/api/v1/sessions/"


class BaseSetup(TestCase):
    def setUp(self):
        self.admin = make_user("admin", is_staff=True)
        self.owner = make_user("owner")
        self.other = make_user("other")
        self.event = make_event(owner=self.owner)
        self.track = make_track(self.event, "Backend")
        self.track2 = make_track(self.event, "Frontend")
        self.speaker = make_speaker("Budi", "budi@mail.com")
        self.speaker2 = make_speaker("Sari", "sari@mail.com")

    def session_payload(self, **extra):
        data = {
            "event": self.event.id,
            "track": self.track.id,
            "speaker": self.speaker2.id,
            "title": "Sesi Baru",
            "description": "",
            "start_time": at(1).isoformat(),
            "end_time": at(2).isoformat(),
        }
        data.update(extra)
        return data


class TrackApiTests(BaseSetup):
    def data(self, **extra):
        d = {"event": self.event.id, "name": "DevOps", "description": ""}
        d.update(extra)
        return d

    def test_owner_creates(self):
        response = auth_client(self.owner).post(TRACKS, self.data(), format="json")
        self.assertEqual(response.status_code, 201)

    def test_non_owner_forbidden(self):
        response = auth_client(self.other).post(TRACKS, self.data(), format="json")
        self.assertEqual(response.status_code, 403)

    def test_staff_creates(self):
        response = auth_client(self.admin).post(TRACKS, self.data(), format="json")
        self.assertEqual(response.status_code, 201)

    def test_duplicate_name_in_same_event(self):
        response = auth_client(self.owner).post(
            TRACKS, self.data(name="Backend"), format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_event_cannot_change(self):
        other_event = make_event(owner=self.owner, title="Lain")
        response = auth_client(self.owner).patch(
            f"{TRACKS}{self.track.id}/", {"event": other_event.id}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("event", response.data)

    def test_delete_with_sessions_returns_409(self):
        make_session(self.event, self.track, self.speaker)
        response = auth_client(self.owner).delete(f"{TRACKS}{self.track.id}/")
        self.assertEqual(response.status_code, 409)

    def test_delete_without_sessions(self):
        response = auth_client(self.owner).delete(f"{TRACKS}{self.track2.id}/")
        self.assertEqual(response.status_code, 204)

    def test_filter_by_event(self):
        other_event = make_event(owner=self.owner, title="Lain")
        make_track(other_event, "X")
        response = auth_client(self.other).get(TRACKS, {"event": self.event.id})
        self.assertEqual(response.data["count"], 2)


class SpeakerApiTests(BaseSetup):
    def test_regular_user_cannot_create(self):
        response = auth_client(self.owner).post(SPEAKERS, {"name": "X"}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_staff_creates(self):
        response = auth_client(self.admin).post(
            SPEAKERS, {"name": "Rina", "bio": "Dev", "email": "rina@mail.com"}, format="json"
        )
        self.assertEqual(response.status_code, 201)

    def test_regular_user_can_list(self):
        response = auth_client(self.other).get(SPEAKERS)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)

    def test_blank_email_allowed_for_multiple_speakers(self):
        client = auth_client(self.admin)
        for name in ["A", "B"]:
            response = client.post(SPEAKERS, {"name": name, "email": ""}, format="json")
            self.assertEqual(response.status_code, 201)

    def test_duplicate_email_rejected(self):
        response = auth_client(self.admin).post(
            SPEAKERS, {"name": "Lain", "email": "budi@mail.com"}, format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_delete_with_sessions_returns_409(self):
        make_session(self.event, self.track, self.speaker)
        response = auth_client(self.admin).delete(f"{SPEAKERS}{self.speaker.id}/")
        self.assertEqual(response.status_code, 409)

    def test_detail_lists_session_ids(self):
        session = make_session(self.event, self.track, self.speaker)
        response = auth_client(self.other).get(f"{SPEAKERS}{self.speaker.id}/")
        self.assertEqual(response.data["sessions"], [session.id])


class SessionApiTests(BaseSetup):
    def setUp(self):
        super().setUp()
        # Session awal: track Backend, speaker Budi, jam 1-2
        self.session = make_session(self.event, self.track, self.speaker, 1, 2)

    def post(self, user=None, **extra):
        return auth_client(user or self.owner).post(
            SESSIONS, self.session_payload(**extra), format="json"
        )

    def test_create(self):
        response = self.post(start_time=at(3).isoformat(), end_time=at(4).isoformat())
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["track_name"], "Backend")
        self.assertEqual(response.data["speaker_name"], "Sari")

    def test_overlap_same_track_rejected(self):
        response = self.post(start_time=at(1.5).isoformat(), end_time=at(2.5).isoformat())
        self.assertEqual(response.status_code, 400)
        self.assertIn("start_time", response.data)

    def test_adjacent_same_track_allowed(self):
        response = self.post(start_time=at(2).isoformat(), end_time=at(3).isoformat())
        self.assertEqual(response.status_code, 201)

    def test_same_time_different_track_allowed(self):
        response = self.post(track=self.track2.id)
        self.assertEqual(response.status_code, 201)

    def test_speaker_overlap_rejected(self):
        response = self.post(track=self.track2.id, speaker=self.speaker.id)
        self.assertEqual(response.status_code, 400)
        self.assertIn("speaker", response.data)

    def test_outside_event_range_rejected(self):
        response = self.post(
            track=self.track2.id,
            start_time=at(-3).isoformat(),
            end_time=at(-2).isoformat(),
        )
        self.assertEqual(response.status_code, 400)

    def test_end_before_start_rejected(self):
        response = self.post(
            track=self.track2.id,
            start_time=at(4).isoformat(),
            end_time=at(3).isoformat(),
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("end_time", response.data)

    def test_track_from_other_event_rejected(self):
        foreign = make_track(make_event(owner=self.owner, title="Lain"), "Asing")
        response = self.post(track=foreign.id, start_time=at(5).isoformat(),
                             end_time=at(6).isoformat())
        self.assertEqual(response.status_code, 400)
        self.assertIn("track", response.data)

    def test_non_owner_forbidden(self):
        response = self.post(user=self.other, start_time=at(5).isoformat(),
                             end_time=at(6).isoformat())
        self.assertEqual(response.status_code, 403)

    def test_patch_title_is_not_a_conflict(self):
        response = auth_client(self.owner).patch(
            f"{SESSIONS}{self.session.id}/", {"title": "Diubah"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["title"], "Diubah")

    def test_patch_into_conflict_rejected(self):
        later = make_session(self.event, self.track, self.speaker2, 3, 4, title="Nanti")
        response = auth_client(self.owner).patch(
            f"{SESSIONS}{later.id}/",
            {"start_time": at(1.5).isoformat(), "end_time": at(2.5).isoformat()},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_filter_by_track(self):
        make_session(self.event, self.track2, self.speaker2, 1, 2, title="Lain")
        response = auth_client(self.other).get(SESSIONS, {"track": self.track2.id})
        self.assertEqual(response.data["count"], 1)

    def test_owner_can_delete(self):
        response = auth_client(self.owner).delete(f"{SESSIONS}{self.session.id}/")
        self.assertEqual(response.status_code, 204)