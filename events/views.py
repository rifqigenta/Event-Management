from django.db.models import Count
from rest_framework import viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Event
from .permissions import IsEventOwnerOrStaffOrReadOnly
from .serializers import EventSerializer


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