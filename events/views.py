from django.db.models import Count, ProtectedError, RestrictedError
from rest_framework import mixins, status, viewsets, serializers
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
from drf_spectacular.utils import (
    OpenApiExample,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
    inline_serializer,
)

class MeView(APIView):
    """Display the currently logged-in user. Used for JWT authentication testing."""

    @extend_schema(
        tags=["Auth"],
        summary="Retrieve the currently logged-in user's information",
        responses=inline_serializer(
            name="MeResponse",
            fields={
                "id": serializers.IntegerField(),
                "username": serializers.CharField(),
                "email": serializers.EmailField(),
                "is_staff": serializers.BooleanField(),
            },
        ),
    )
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


@extend_schema(tags=["Events"])
@extend_schema_view(
    list=extend_schema(summary="List events (with search, filtering, and sorting)"),
    create=extend_schema(
        summary="Create an event (the creator becomes the owner)",
        examples=[
            OpenApiExample(
                "Event example",
                request_only=True,
                value={
                    "title": "PyCon Indonesia",
                    "description": "Python conference",
                    "venue": "JCC Jakarta",
                    "start_date": "2026-12-10T09:00:00+07:00",
                    "end_date": "2026-12-10T17:00:00+07:00",
                    "capacity": 100,
                },
            )
        ],
    ),
    partial_update=extend_schema(summary="Update event details (owner or staff only)"),
    destroy=extend_schema(summary="Delete event (owner or staff only)."),
)
class EventViewSet(viewsets.ModelViewSet):
    serializer_class = EventSerializer
    permission_classes = [IsEventOwnerOrStaffOrReadOnly]
    queryset = Event.objects.annotate(num_registrations=Count("registrations")).order_by("start_date", "id")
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


@extend_schema(tags=["Tracks"])
@extend_schema_view(
    destroy=extend_schema(
        summary="Delete track",
        responses={
            204: None,
            409: OpenApiResponse(description="The track is still being used by a session."),
        },
    ),
)
class TrackViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    serializer_class = TrackSerializer
    permission_classes = [IsEventOwnerOrStaffOrReadOnly]
    queryset = Track.objects.select_related("event")
    filterset_fields = ["event"]
    search_fields = ["name", "description"]
    ordering_fields = ["name"]


@extend_schema(tags=["Speakers"])
@extend_schema_view(
    destroy=extend_schema(
        summary="Delete speaker (staff only).",
        responses={
            204: None,
            409: OpenApiResponse(description="The speaker is still assigned to a session."),
        },
    ),
)
class SpeakerViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    serializer_class = SpeakerSerializer
    permission_classes = [IsStaffOrReadOnly]
    queryset = Speaker.objects.prefetch_related("sessions")
    search_fields = ["name", "email", "bio"]
    ordering_fields = ["name"]


@extend_schema(tags=["Sessions"])
@extend_schema_view(
    create=extend_schema(
        summary="Create a session (reject scheduling conflicts).",
        examples=[
            OpenApiExample(
                "Session example",
                request_only=True,
                value={
                    "event": 1,
                    "track": 1,
                    "speaker": 1,
                    "title": "Intro Django",
                    "description": "",
                    "start_time": "2026-12-10T10:00:00+07:00",
                    "end_time": "2026-12-10T11:00:00+07:00",
                },
            )
        ],
    ),
)
class SessionViewSet(viewsets.ModelViewSet):
    serializer_class = SessionSerializer
    permission_classes = [IsEventOwnerOrStaffOrReadOnly]
    queryset = Session.objects.select_related("event", "track", "speaker")
    filterset_fields = ["event", "track", "speaker"]
    search_fields = ["title", "description"]
    ordering_fields = ["start_time", "title"]
    
@extend_schema(tags=["Registrations"])
@extend_schema_view(
    create=extend_schema(
        summary="Register for the event (on behalf of the currently logged-in user).",
        examples=[OpenApiExample("Example", request_only=True, value={"event": 1})],
    ),
    list=extend_schema(summary="List registrations (regular users can only view their own registrations)."),
    destroy=extend_schema(summary="Cancel registration (release the reserved slot)."),
)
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
        if getattr(self, "swagger_fake_view", False):
            return Registration.objects.none()
        qs = Registration.objects.select_related("event", "attendee")
        user = self.request.user
        return qs if user.is_staff else qs.filter(attendee=user)