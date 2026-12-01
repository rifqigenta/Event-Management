from rest_framework.permissions import SAFE_METHODS, BasePermission

from .models import Event


class IsStaffOrReadOnly(BasePermission):
    """READ: all login user. WRITE: staff only. Used for Speaker."""

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        return request.method in SAFE_METHODS or user.is_staff


class IsEventOwnerOrStaffOrReadOnly(BasePermission):
    """
    READ: all login user.
    UPDATE/DELETE: staff or event owner (created_by).
    For Event, Track, and Session.
    """

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS or request.user.is_staff:
            return True
        event = obj if isinstance(obj, Event) else obj.event
        return event.created_by_id == request.user.id


class IsRegistrationOwnerOrStaff(BasePermission):
    """Registration only for owner and staff"""

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        return request.user.is_staff or obj.attendee_id == request.user.id