from django.db import IntegrityError, transaction
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

from .models import Event, Registration, Session, Speaker, Track


class EventSerializer(serializers.ModelSerializer):
    registered_count = serializers.SerializerMethodField()
    available_seats = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = [
            "id",
            "title",
            "description",
            "venue",
            "start_date",
            "end_date",
            "capacity",
            "registered_count",
            "available_seats",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_by", "created_at", "updated_at"]

    def _registered(self, obj):
        count = getattr(obj, "num_registrations", None)
        return obj.registered_count if count is None else count

    def get_registered_count(self, obj) -> int:
        return self._registered(obj)

    def get_available_seats(self, obj) -> int:
        return max(obj.capacity - self._registered(obj), 0)

    def validate_capacity(self, value):
        if value < 1:
            raise serializers.ValidationError("Kapasitas minimal 1.")
        if self.instance and value < self.instance.registrations.count():
            raise serializers.ValidationError(
                "The capacity must not be less than the number of participants already registered."
            )
        return value

    def validate(self, attrs):
        start = attrs.get("start_date", getattr(self.instance, "start_date", None))
        end = attrs.get("end_date", getattr(self.instance, "end_date", None))
        if start and end and end <= start:
            raise serializers.ValidationError(
                {"end_date": "The end date must be later than the start date."}
            )
        return attrs
      
class EventOwnershipMixin:
    """POST: only staff and event owner can add data."""

    def _check_event_access(self, event):
        user = self.context["request"].user
        if not (user.is_staff or event.created_by_id == user.id):
            raise PermissionDenied("You are not the owner of this event.")

    def _check_event_unchanged(self, attrs):
        event = attrs.get("event")
        if self.instance and event and event != self.instance.event:
            raise serializers.ValidationError({"event": "This event cannot be modified."})


class TrackSerializer(EventOwnershipMixin, serializers.ModelSerializer):
    class Meta:
        model = Track
        fields = ["id", "event", "name", "description"]

    def validate(self, attrs):
        self._check_event_unchanged(attrs)
        if not self.instance:
            self._check_event_access(attrs["event"])
        return attrs


class SpeakerSerializer(serializers.ModelSerializer):
    sessions = serializers.PrimaryKeyRelatedField(many=True, read_only=True)

    class Meta:
        model = Speaker
        fields = ["id", "name", "bio", "email", "sessions"]

    def validate_email(self, value):
        return value or None


class SessionSerializer(EventOwnershipMixin, serializers.ModelSerializer):
    track_name = serializers.CharField(source="track.name", read_only=True)
    speaker_name = serializers.CharField(source="speaker.name", read_only=True)

    class Meta:
        model = Session
        fields = [
            "id", "event", "track", "track_name", "speaker", "speaker_name",
            "title", "description", "start_time", "end_time",
        ]

    def validate(self, attrs):
        self._check_event_unchanged(attrs)
        if not self.instance:
            self._check_event_access(attrs["event"])

        fields = ["event", "track", "speaker", "title", "description", "start_time", "end_time"]
        data = {f: attrs.get(f, getattr(self.instance, f, None)) for f in fields}
        candidate = Session(**data)
        candidate.pk = self.instance.pk if self.instance else None
        candidate.clean()
        return attrs
      
class RegistrationSerializer(serializers.ModelSerializer):
    event_title = serializers.CharField(source="event.title", read_only=True)
    attendee_username = serializers.CharField(source="attendee.username", read_only=True)

    class Meta:
        model = Registration
        fields = [
            "id", "event", "event_title",
            "attendee", "attendee_username", "registered_at",
        ]
        read_only_fields = ["id", "attendee", "registered_at"]
        validators = []

    def create(self, validated_data):
        user = self.context["request"].user
        event_id = validated_data["event"].pk

        with transaction.atomic():
            event = Event.objects.select_for_update().get(pk=event_id)

            if Registration.objects.filter(event=event, attendee=user).exists():
                raise serializers.ValidationError(
                    {"event": ["You are already registered for this event."]}
                )
            if event.registrations.count() >= event.capacity:
                raise serializers.ValidationError(
                    {"event": ["The event is already at full capacity."]}
                )
            try:
                return Registration.objects.create(event=event, attendee=user)
            except IntegrityError:
                # Pengaman terakhir: unique constraint di database
                raise serializers.ValidationError(
                    {"event": ["You are already registered for this event."]}
                )