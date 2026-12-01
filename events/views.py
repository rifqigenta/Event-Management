from rest_framework.response import Response
from rest_framework.views import APIView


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