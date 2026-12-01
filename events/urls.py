from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .views import (
    EventViewSet,
    MeView,
    RegistrationViewSet,
    SessionViewSet,
    SpeakerViewSet,
    TrackViewSet,
)

router = DefaultRouter()
router.register("events", EventViewSet, basename="event")
router.register("tracks", TrackViewSet, basename="track")
router.register("speakers", SpeakerViewSet, basename="speaker")
router.register("sessions", SessionViewSet, basename="session")
router.register("registrations", RegistrationViewSet, basename="registration")

urlpatterns = [
    path("auth/token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("auth/me/", MeView.as_view(), name="auth_me"),
    path("", include(router.urls)),
]