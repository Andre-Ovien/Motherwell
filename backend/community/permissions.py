from rest_framework.permissions import BasePermission

from .policy import require_member, require_moderator


class IsCommunityMember(BasePermission):
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        require_member(
            request.user,
            require_participation=getattr(view, "requires_participation", True),
        )
        return True


class IsCommunityModerator(BasePermission):
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        require_moderator(request.user)
        return True
