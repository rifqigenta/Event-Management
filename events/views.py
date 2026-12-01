from django.db.models import Count, ProtectedError, RestrictedError
from rest_framework import mixins, status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Event, Registration, Session, Speaker, Track
from .permissions import (
    IsEventOwnerOrStaffOrReadOnly,
    IsRegistrationOwnerOrStaff,
    IsStaffOrReadOnly,
)
from .serializers import (
    EventSerializer,
    RegistrationSerializer,
    SessionSerializer,
    SpeakerSerializer,
    TrackSerializer,
)

class MeView(APIView):
    """Shown current user. Used to test JWT."""

    def get(self, request):
        user = request.user
        return Response(
            {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "is_staff": user.is_staff,
            }
        )


class EventViewSet(viewsets.ModelViewSet):
    serializer_class = EventSerializer
    permission_classes = [IsEventOwnerOrStaffOrReadOnly]
    queryset = Event.objects.annotate(num_registrations=Count("registrations"))
    search_fields = ["title", "venue", "description"]
    ordering_fields = ["start_date", "title", "capacity", "created_at"]
    filterset_fields = {
        "venue": ["icontains"],
        "start_date": ["gte", "lte"],
    }

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

class ProtectedDeleteMixin:
    """Return a `409 Conflict` status instead of `500 Internal Server Error` when attempting to delete data that is still in use."""

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except (ProtectedError, RestrictedError):
            return Response(
                {"detail": "This data cannot be deleted because it is still being used by a session."},
                status=status.HTTP_409_CONFLICT,
            )


class TrackViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    serializer_class = TrackSerializer
    permission_classes = [IsEventOwnerOrStaffOrReadOnly]
    queryset = Track.objects.select_related("event")
    filterset_fields = ["event"]
    search_fields = ["name", "description"]
    ordering_fields = ["name"]


class SpeakerViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    serializer_class = SpeakerSerializer
    permission_classes = [IsStaffOrReadOnly]
    queryset = Speaker.objects.prefetch_related("sessions")
    search_fields = ["name", "email", "bio"]
    ordering_fields = ["name"]


class SessionViewSet(viewsets.ModelViewSet):
    serializer_class = SessionSerializer
    permission_classes = [IsEventOwnerOrStaffOrReadOnly]
    queryset = Session.objects.select_related("event", "track", "speaker")
    filterset_fields = ["event", "track", "speaker"]
    search_fields = ["title", "description"]
    ordering_fields = ["start_time", "title"]
    
class RegistrationViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = RegistrationSerializer
    permission_classes = [IsRegistrationOwnerOrStaff]
    filterset_fields = ["event", "attendee"]
    ordering_fields = ["registered_at"]

    def get_queryset(self):
        qs = Registration.objects.select_related("event", "attendee")
        user = self.request.user
        return qs if user.is_staff else qs.filter(attendee=user)