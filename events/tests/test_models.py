from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from events.models import Event, Registration, Session, Track

from .base import at, make_event, make_session, make_speaker, make_track, make_user


class EventModelTests(TestCase):
    def test_str(self):
        self.assertEqual(str(make_event(title="Konf")), "Konf")

    def test_clean_rejects_end_before_start(self):
        event = Event(title="x", venue="v", start_date=at(5), end_date=at(2), capacity=5)
        with self.assertRaises(ValidationError):
            event.full_clean()

    def test_db_rejects_end_before_start(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_event(start_date=at(5), end_date=at(2))

    def test_db_rejects_zero_capacity(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_event(capacity=0)

    def test_capacity_cannot_go_below_registered(self):
        event = make_event(capacity=2)
        Registration.objects.create(event=event, attendee=make_user("a"))
        Registration.objects.create(event=event, attendee=make_user("b"))
        event.capacity = 1
        with self.assertRaises(ValidationError):
            event.full_clean()

    def test_registered_count(self):
        event = make_event()
        Registration.objects.create(event=event, attendee=make_user("a"))
        self.assertEqual(event.registered_count, 1)


class TrackModelTests(TestCase):
    def test_unique_name_per_event(self):
        event = make_event()
        make_track(event, "Backend")
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_track(event, "Backend")

    def test_same_name_allowed_in_other_event(self):
        make_track(make_event(), "Backend")
        make_track(make_event(title="Lain"), "Backend")
        self.assertEqual(Track.objects.count(), 2)


class SessionModelTests(TestCase):
    def setUp(self):
        self.event = make_event()
        self.track = make_track(self.event)
        self.other_track = make_track(self.event, "Frontend")
        self.speaker = make_speaker("Budi")
        self.other_speaker = make_speaker("Sari")
        make_session(self.event, self.track, self.speaker, 1, 2)

    def build(self, start, end, track=None, speaker=None, event=None):
        return Session(
            event=event or self.event,
            track=track or self.track,
            speaker=speaker or self.other_speaker,
            title="Baru", start_time=at(start), end_time=at(end),
        )

    def test_overlap_same_track_rejected(self):
        with self.assertRaises(ValidationError):
            self.build(1.5, 2.5).full_clean()

    def test_adjacent_same_track_allowed(self):
        self.build(2, 3).full_clean()

    def test_same_time_different_track_allowed(self):
        self.build(1, 2, track=self.other_track).full_clean()

    def test_same_speaker_overlap_rejected(self):
        with self.assertRaises(ValidationError):
            self.build(1, 2, track=self.other_track, speaker=self.speaker).full_clean()

    def test_outside_event_range_rejected(self):
        with self.assertRaises(ValidationError):
            self.build(-2, -1, track=self.other_track).full_clean()

    def test_end_before_start_rejected(self):
        with self.assertRaises(ValidationError):
            self.build(4, 3, track=self.other_track).full_clean()

    def test_track_from_other_event_rejected(self):
        other_event = make_event(title="Lain")
        foreign_track = make_track(other_event, "X")
        with self.assertRaises(ValidationError):
            self.build(3, 4, track=foreign_track).full_clean()

    def test_editing_itself_is_not_a_conflict(self):
        session = Session.objects.first()
        session.title = "Diubah"
        session.full_clean()

    def test_track_with_sessions_cannot_be_deleted(self):
        with self.assertRaises(Exception):
            with transaction.atomic():
                self.track.delete()

    def test_deleting_event_cascades(self):
        self.event.delete()
        self.assertEqual(Session.objects.count(), 0)


class RegistrationModelTests(TestCase):
    def test_duplicate_rejected_by_database(self):
        event, user = make_event(), make_user()
        Registration.objects.create(event=event, attendee=user)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Registration.objects.create(event=event, attendee=user)

    def test_full_event_rejected_by_clean(self):
        event = make_event(capacity=1)
        Registration.objects.create(event=event, attendee=make_user("a"))
        with self.assertRaises(ValidationError):
            Registration(event=event, attendee=make_user("b")).full_clean()