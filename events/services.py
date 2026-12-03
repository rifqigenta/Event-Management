from django.db import IntegrityError, transaction

from .models import Event, Registration
import logging

logger = logging.getLogger(__name__)

class RegistrationError(Exception):
    """Raised when registration is rejected due to a duplicate entry or full capacity."""

def register_attendee(event_id, user):
    """The single source of truth for registration logic, shared by the API and web views.

    Raises Event.DoesNotExist if the event does not exist,
    or RegistrationError if registration is rejected.
    """
    with transaction.atomic():
        event = Event.objects.select_for_update().get(pk=event_id)

        if Registration.objects.filter(event=event, attendee=user).exists():
            raise RegistrationError("You are already registered for this event.")

        if event.registrations.count() >= event.capacity:
            raise RegistrationError("This event is already full.")

        try:
            registration = Registration.objects.create(event=event, attendee=user)
            logger.info("User %s registered for event %s", user.pk, event.pk)
            return registration
        except IntegrityError:
            raise RegistrationError("You are already registered for this event.")
