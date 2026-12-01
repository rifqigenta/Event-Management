from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.test import APIClient

from events.models import Event, Session, Speaker, Track

User = get_user_model()
PASSWORD = "$2a$12$/1W65F0dc1C4.3FyHbmAhOKy7ywIuIlwzOm4IR5gYcXUlvOKQ5Sq6"

BASE = (timezone.now() + timedelta(days=7)).replace(minute=0, second=0, microsecond=0)


def at(hours):
    return BASE + timedelta(hours=hours)


def make_user(username="test1", is_staff=False):
    return User.objects.create_user(username=username, password=PASSWORD, is_staff=is_staff)


def auth_client(user):
    client = APIClient()
    client.force_authenticate(user=user)
    return client


def make_event(owner=None, capacity=10, **extra):
    data = {
        "title": "PyCon",
        "description": "Konferensi",
        "venue": "JCC",
        "start_date": at(0),
        "end_date": at(8),
        "capacity": capacity,
        "created_by": owner,
    }
    data.update(extra)
    return Event.objects.create(**data)


def make_track(event, name="Backend"):
    return Track.objects.create(event=event, name=name)


def make_speaker(name="Budi", email=None):
    return Speaker.objects.create(name=name, email=email)


def make_session(event, track, speaker, start=1, end=2, title="Sesi"):
    return Session.objects.create(
        event=event, track=track, speaker=speaker,
        title=title, start_time=at(start), end_time=at(end),
    )