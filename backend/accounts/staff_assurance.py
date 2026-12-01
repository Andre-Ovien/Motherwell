"""Staff browser assurance for explicitly configured local presentation accounts."""

from urllib.parse import urlsplit

from django.conf import settings
from django.db.models import Q


def local_browser_request(request):
    return (
        settings.LOCAL_DEVELOPMENT
        and request.META.get("REMOTE_ADDR") in {"127.0.0.1", "::1"}
        and urlsplit("//" + request.get_host()).hostname in {"localhost", "127.0.0.1", "::1"}
        and not any(
            header in request.headers
            for header in ("Forwarded", "X-Forwarded-For", "X-Forwarded-Host", "X-Real-IP")
        )
    )


def _demo_staff_accounts():
    if not settings.LOCAL_DEVELOPMENT:
        return {}
    return {
        "care": getattr(settings, "LOCAL_PASSWORD_DEMO_STAFF_ID", ""),
        "admin": getattr(settings, "LOCAL_PASSWORD_DEMO_ADMIN_ID", ""),
    }


def is_demo_staff(user):
    return (
        str(user.pk) == _demo_staff_accounts().get(user.role)
        and user.is_active
        and user.email_verified_at is not None
    )


def allows_staff_session(session, user):
    if session.mfa_verified_at is not None:
        return True
    return session.local_password_login and session.channel == "browser" and is_demo_staff(user)


def staff_assurance_query():
    query = Q(mfa_verified_at__isnull=False)
    for role, user_id in _demo_staff_accounts().items():
        if user_id:
            query |= Q(
                channel="browser", local_password_login=True, user_id=user_id, user__role=role
            )
    return query
