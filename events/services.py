from django.db import IntegrityError, transaction

from .models import Event, Registration


class RegistrationError(Exception):
    """Registrasi ditolak (duplikat atau kapasitas penuh)."""


def register_attendee(event_id, user):
    """Satu-satunya tempat logika registrasi. Dipakai oleh API dan halaman web.

    Raise Event.DoesNotExist jika event tidak ada, RegistrationError jika ditolak.
    """
    with transaction.atomic():
        event = Event.objects.select_for_update().get(pk=event_id)

        if Registration.objects.filter(event=event, attendee=user).exists():
            raise RegistrationError("Anda sudah terdaftar di event ini.")
        if event.registrations.count() >= event.capacity:
            raise RegistrationError("Kapasitas event sudah penuh.")
        try:
            return Registration.objects.create(event=event, attendee=user)
        except IntegrityError:
            raise RegistrationError("Anda sudah terdaftar di event ini.")