from django.contrib import admin

from .models import Event, Registration, Session, Speaker, Track


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("title", "venue", "start_date", "end_date", "capacity", "registered_count")
    list_filter = ("start_date",)
    search_fields = ("title", "venue")
    readonly_fields = ("created_by", "created_at", "updated_at")

    def save_model(self, request, obj, form, change):
        if not change and not obj.created_by:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(Track)
class TrackAdmin(admin.ModelAdmin):
    list_display = ("name", "event")
    list_filter = ("event",)
    search_fields = ("name",)
    list_select_related = ("event",)


@admin.register(Speaker)
class SpeakerAdmin(admin.ModelAdmin):
    list_display = ("name", "email")
    search_fields = ("name", "email")


@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    list_display = ("title", "event", "track", "speaker", "start_time", "end_time")
    list_filter = ("event", "track")
    search_fields = ("title",)
    list_select_related = ("event", "track", "speaker")


@admin.register(Registration)
class RegistrationAdmin(admin.ModelAdmin):
    list_display = ("event", "attendee", "registered_at")
    list_filter = ("event",)
    list_select_related = ("event", "attendee")