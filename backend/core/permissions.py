from rest_framework.permissions import BasePermission


class IsMember(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_active and request.user.role == "member")


class IsCareStaff(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_active
            and request.user.role in {"care", "clinical", "admin"}
        )


class IsAdministrator(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_active
            and request.user.email_verified_at is not None
            and request.user.role == "admin"
        )
