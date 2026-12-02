from django.urls import path

from . import web_views as v

urlpatterns = [
    path("", v.event_list, name="event_list"),
    path("events/create/", v.event_create, name="event_create"),
    path("events/<int:pk>/", v.event_detail, name="event_detail"),
    path("events/<int:pk>/edit/", v.event_edit, name="event_edit"),
    path("events/<int:pk>/delete/", v.event_delete, name="event_delete"),
    path("events/<int:pk>/register/", v.register, name="event_register"),
    path("events/<int:event_pk>/tracks/new/", v.track_create, name="track_create"),
    path("events/<int:event_pk>/sessions/new/", v.session_create, name="session_create"),
    path("sessions/<int:pk>/edit/", v.session_edit, name="session_edit"),
    path("sessions/<int:pk>/delete/", v.session_delete, name="session_delete"),
    path("registrations/<int:pk>/cancel/", v.cancel_registration, name="registration_cancel"),
]