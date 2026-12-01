from django.test import TestCase

from events.models import Registration

from .base import at, auth_client, make_event, make_user

URL = "/api/v1/events/"


def payload(**extra):
    data = {
        "title": "PyCon",
        "description": "Konferensi",
        "venue": "JCC",
        "start_date": at(0).isoformat(),
        "end_date": at(8).isoformat(),
        "capacity": 50,
    }
    data.update(extra)
    return data


class EventApiTests(TestCase):
    def setUp(self):
        self.admin = make_user("admin", is_staff=True)
        self.owner = make_user("owner")
        self.other = make_user("other")
        self.event = make_event(owner=self.owner, capacity=10)

    def test_create_sets_owner(self):
        response = auth_client(self.owner).post(URL, payload(), format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["created_by"], self.owner.id)
        self.assertEqual(response.data["registered_count"], 0)

    def test_created_by_cannot_be_spoofed(self):
        response = auth_client(self.owner).post(
            URL, payload(created_by=self.other.id), format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["created_by"], self.owner.id)

    def test_create_invalid_dates(self):
        data = payload(start_date=at(5).isoformat(), end_date=at(2).isoformat())
        response = auth_client(self.owner).post(URL, data, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("end_date", response.data)

    def test_create_zero_capacity(self):
        response = auth_client(self.owner).post(URL, payload(capacity=0), format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("capacity", response.data)

    def test_list_is_paginated(self):
        response = auth_client(self.other).get(URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(len(response.data["results"]), 1)

    def test_retrieve(self):
        response = auth_client(self.other).get(f"{URL}{self.event.id}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["title"], "PyCon")

    def test_retrieve_not_found(self):
        self.assertEqual(auth_client(self.other).get(f"{URL}99999/").status_code, 404)

    def test_owner_can_patch(self):
        response = auth_client(self.owner).patch(
            f"{URL}{self.event.id}/", {"capacity": 20}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["capacity"], 20)

    def test_staff_can_patch(self):
        response = auth_client(self.admin).patch(
            f"{URL}{self.event.id}/", {"title": "Baru"}, format="json"
        )
        self.assertEqual(response.status_code, 200)

    def test_non_owner_patch_forbidden(self):
        response = auth_client(self.other).patch(
            f"{URL}{self.event.id}/", {"title": "Hack"}, format="json"
        )
        self.assertEqual(response.status_code, 403)

    def test_non_owner_delete_forbidden(self):
        response = auth_client(self.other).delete(f"{URL}{self.event.id}/")
        self.assertEqual(response.status_code, 403)

    def test_owner_can_delete(self):
        response = auth_client(self.owner).delete(f"{URL}{self.event.id}/")
        self.assertEqual(response.status_code, 204)

    def test_capacity_below_registered_rejected(self):
        Registration.objects.create(event=self.event, attendee=make_user("a"))
        Registration.objects.create(event=self.event, attendee=make_user("b"))
        response = auth_client(self.owner).patch(
            f"{URL}{self.event.id}/", {"capacity": 1}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("capacity", response.data)

    def test_registered_count_and_available_seats(self):
        Registration.objects.create(event=self.event, attendee=make_user("a"))
        Registration.objects.create(event=self.event, attendee=make_user("b"))
        response = auth_client(self.other).get(f"{URL}{self.event.id}/")
        self.assertEqual(response.data["registered_count"], 2)
        self.assertEqual(response.data["available_seats"], 8)

    def test_search(self):
        make_event(owner=self.owner, title="DjangoCon")
        response = auth_client(self.other).get(URL, {"search": "django"})
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["title"], "DjangoCon")

    def test_ordering(self):
        make_event(owner=self.owner, title="Terakhir", start_date=at(24), end_date=at(30))
        response = auth_client(self.other).get(URL, {"ordering": "-start_date"})
        self.assertEqual(response.data["results"][0]["title"], "Terakhir")