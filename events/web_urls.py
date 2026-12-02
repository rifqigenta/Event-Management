from django.urls import path

from . import web_views

urlpatterns = [
    path("", web_views.event_list, name="event_list"),
    path("events/<int:pk>/", web_views.event_detail, name="event_detail"),
    path("events/<int:pk>/register/", web_views.register, name="event_register"),
    path(
        "registrations/<int:pk>/cancel/",
        web_views.cancel_registration,
        name="registration_cancel",
    ),
]