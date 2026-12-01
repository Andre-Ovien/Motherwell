from contextlib import contextmanager

from django.db import connection
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from accounts.models import User

from .models import Announcement


@contextmanager
def publication_lock():
    if not connection.in_atomic_block:
        raise RuntimeError("Program publication locks require an atomic transaction.")
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s,%s)", [1297569106, 1])
    yield


def require_member(actor):
    current = (
        User.objects.only("id", "role", "is_active", "email_verified_at")
        .filter(
            pk=getattr(actor, "pk", None),
            role=User.Role.MEMBER,
            is_active=True,
            email_verified_at__isnull=False,
        )
        .first()
    )
    if current is None:
        raise PermissionDenied("Program access is unavailable for this account.")
    return current


def require_editor(actor):
    current = (
        User.objects.only("id", "role", "is_active", "email_verified_at")
        .filter(
            pk=getattr(actor, "pk", None),
            role=User.Role.ADMIN,
            is_active=True,
            email_verified_at__isnull=False,
        )
        .first()
    )
    if current is None:
        raise PermissionDenied("A verified active program administrator is required.")
    return current


def published_announcements(*, now=None):
    now = now or timezone.now()
    return Announcement.objects.filter(status="published", visible_from__lte=now).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=now)
    )


def visible_announcements(user, *, now=None):
    require_member(user)
    return published_announcements(now=now)


def announcement_visible_to(user, announcement):
    try:
        require_member(user)
    except PermissionDenied:
        return False
    return published_announcements().filter(pk=announcement.pk).exists()
