from rest_framework import serializers

from .models import Event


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

    def get_registered_count(self, obj):
        return self._registered(obj)

    def get_available_seats(self, obj):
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