from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q


class Event(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    venue = models.CharField(max_length=255)
    start_date = models.DateTimeField()
    end_date = models.DateTimeField()
    capacity = models.PositiveIntegerField()
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="events_created",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["start_date"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__gt=F("start_date")),
                name="event_end_after_start",
            ),
            models.CheckConstraint(
                condition=Q(capacity__gte=1),
                name="event_capacity_gte_1",
            ),
        ]

    def __str__(self):
        return self.title

    @property
    def registered_count(self):
        return self.registrations.count()

    def clean(self):
        if self.start_date and self.end_date and self.end_date <= self.start_date:
            raise ValidationError(
                {"end_date": "Tanggal selesai harus setelah tanggal mulai."}
            )
        if self.pk and self.capacity is not None:
            if self.capacity < self.registered_count:
                raise ValidationError(
                    {"capacity": "Kapasitas tidak boleh kurang dari jumlah peserta yang sudah terdaftar."}
                )


class Track(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="tracks")
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["event", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["event", "name"], name="unique_track_name_per_event"
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.event.title})"


class Speaker(models.Model):
    name = models.CharField(max_length=150)
    bio = models.TextField(blank=True)
    email = models.EmailField(null=True, blank=True, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Session(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="sessions")
    track = models.ForeignKey(Track, on_delete=models.PROTECT, related_name="sessions")
    speaker = models.ForeignKey(Speaker, on_delete=models.PROTECT, related_name="sessions")
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()

    class Meta:
        ordering = ["start_time"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_time__gt=F("start_time")),
                name="session_end_after_start",
            ),
        ]

    def __str__(self):
        return self.title

    def clean(self):
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValidationError({"end_time": "Waktu selesai harus setelah waktu mulai."})

        if not (self.event_id and self.track_id and self.start_time and self.end_time):
            return

        if self.track.event_id != self.event_id:
            raise ValidationError({"track": "Track harus milik event yang sama dengan session."})

        if self.start_time < self.event.start_date or self.end_time > self.event.end_date:
            raise ValidationError("Waktu session harus berada di dalam rentang waktu event.")

        overlapping = Session.objects.filter(
            start_time__lt=self.end_time, end_time__gt=self.start_time
        ).exclude(pk=self.pk)

        if overlapping.filter(track_id=self.track_id).exists():
            raise ValidationError(
                {"start_time": "Jadwal bentrok dengan session lain di track yang sama."}
            )
        if self.speaker_id and overlapping.filter(speaker_id=self.speaker_id).exists():
            raise ValidationError(
                {"speaker": "Speaker sudah mengisi session lain pada waktu yang sama."}
            )


class Registration(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="registrations")
    attendee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="event_registrations",
    )
    registered_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-registered_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["event", "attendee"], name="unique_registration_per_event"
            ),
        ]

    def __str__(self):
        return f"{self.attendee} -> {self.event}"

    def clean(self):
        if self._state.adding and self.event_id:
            if self.event.registrations.count() >= self.event.capacity:
                raise ValidationError("Kapasitas event sudah penuh.")