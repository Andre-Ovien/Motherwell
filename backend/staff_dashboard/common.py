"""Shared browser guards, bounded pagination and adapters to domain infrastructure."""

from functools import wraps
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from django.contrib.auth import logout as django_logout
from django.db import IntegrityError, OperationalError
from django.shortcuts import redirect, render
from django.utils import timezone
from rest_framework.exceptions import (
    APIException,
    AuthenticationFailed,
    PermissionDenied,
    ValidationError,
)
from rest_framework.pagination import CursorPagination
from rest_framework.request import Request
from rest_framework.response import Response

from accounts.models import AuthSession, CareAssignment, User
from accounts.staff_assurance import allows_staff_session, staff_assurance_query
from community.policy import is_moderator
from core.access import visible_member_ids
from core.idempotency import idempotent
from core.throttling import APIThrottle

from .presentation import attach_preview_portraits

STAFF_ROLES = {User.Role.CARE, User.Role.CLINICAL, User.Role.ADMIN}
STAFF_AUTH_SESSION_KEY = "staff_auth_session_id"
STAFF_LAST_SEEN_KEY = "staff_last_seen"


def key_for_form():
    return str(uuid4())


def dashboard_member_ids(user):
    return visible_member_ids(user).filter(dashboard_hidden_at__isnull=True)


def capabilities(user):
    staff = bool(user and user.is_authenticated and user.is_active and user.role in STAFF_ROLES)
    return {
        "can_care": staff
        and (
            user.role in {User.Role.CARE, User.Role.CLINICAL}
            or CareAssignment.objects.filter(
                staff=user, is_active=True, member__dashboard_hidden_at__isnull=True
            ).exists()
        ),
        "can_admin": staff and user.role == User.Role.ADMIN,
        "can_moderate": staff and is_moderator(user),
    }


def render_page(request, template, context=None, status=200):
    auth = getattr(request, "staff_auth", None)
    if (
        request.method == "POST"
        and isinstance(auth, AuthSession)
        and not AuthSession.objects.filter(
            staff_assurance_query(),
            pk=auth.pk,
            user_id=request.user.pk,
            channel="browser",
            revoked_at__isnull=True,
            refresh_expires_at__gt=timezone.now(),
            user__is_active=True,
            user__email_verified_at__isnull=False,
            user__role__in=STAFF_ROLES,
        ).exists()
    ):
        django_logout(request)
        request.staff_auth = None
        return redirect("staff_dashboard:login")
    context = {**(context or {})}
    if "capabilities" not in context:
        context["capabilities"] = capabilities(request.user)
    context.update(
        {key: value for key, value in context["capabilities"].items() if key not in context}
    )
    if auth and context["can_care"]:
        from .messages_delegation import browser_binding

        context["care_queue_binding"] = browser_binding(auth)
    context.setdefault("action_key", key_for_form())
    attach_preview_portraits(request, context)
    return render(request, template, context, status=status)


def require_staff(request, role=None):
    actor, auth = request.user, getattr(request, "staff_auth", None)
    if (
        not actor
        or not actor.is_authenticated
        or not actor.is_active
        or actor.email_verified_at is None
        or actor.role not in STAFF_ROLES
    ):
        raise PermissionDenied("Staff access is required.")
    if (
        not isinstance(auth, AuthSession)
        or auth.channel != "browser"
        or auth.user_id != actor.pk
        or auth.revoked_at is not None
        or not allows_staff_session(auth, actor)
        or auth.refresh_expires_at <= timezone.now()
    ):
        raise AuthenticationFailed("Sign in again to continue.")
    if role and actor.role != role:
        raise PermissionDenied("This action requires an authorized staff role.")


def staff_required(view=None, *, role=None):
    def decorate(function):
        @wraps(function)
        def guarded(request, *args, **kwargs):
            if not getattr(request, "staff_auth", None):
                return redirect("staff_dashboard:login")
            try:
                require_staff(request, role)
                throttle = APIThrottle()
                if not throttle.allow_request(request, None):
                    return render_page(
                        request,
                        "staff_dashboard/error.html",
                        {"message": "Too many requests. Try again shortly."},
                        status=429,
                    )
                return function(request, *args, **kwargs)
            except APIException as error:
                # Domain errors are bounded and escaped by the template. Never
                # render database errors, stack traces or arbitrary exception text.
                return render_page(
                    request,
                    "staff_dashboard/error.html",
                    {"message": error.detail},
                    status=error.status_code,
                )
            except (IntegrityError, OperationalError) as error:
                busy = isinstance(error, OperationalError)
                # An unavailable database cannot supply permission/count data.
                # Render a generic page without loading the source record.
                response = render(
                    request,
                    "staff_dashboard/error.html",
                    {
                        "message": "The service is temporarily busy. Retry the original form."
                        if busy
                        else "The action conflicts with the current record. Reload and review it.",
                        "can_care": False,
                        "can_admin": False,
                        "can_moderate": False,
                    },
                    status=503 if busy else 409,
                )
                if busy:
                    response["Retry-After"] = "5"
                return response

        return guarded

    return decorate(view) if view is not None else decorate


def paginate(request, queryset, ordering=("-created_at", "-id"), queryparam="cursor"):
    class StaffCursor(CursorPagination):
        page_size = 25
        cursor_query_param = queryparam

    paginator = StaffCursor()
    paginator.ordering = ordering
    api_request = Request(request)
    items = paginator.paginate_queryset(queryset, api_request)
    next_link = paginator.get_next_link()
    token = parse_qs(urlsplit(next_link).query).get(queryparam, [None])[0] if next_link else None
    return {"items": items, "next_cursor": token, "next_url": next_link}


def mutation(request, operation, payload, action, authorize=None):
    """Reuse the API's transactional, encrypted, revocation-aware idempotency."""
    if request.method != "POST":
        raise PermissionDenied("Use a submitted form for this action.")
    keys = request.POST.getlist("action_key")
    if len(keys) != 1:
        raise ValidationError("Submit one action key.")

    class Adapter:
        def check_permissions(self, api_request):
            request.user = api_request.user
            request.staff_auth = api_request.auth
            require_staff(request)

        def check_idempotency_access(self, api_request, *args, **kwargs):
            if authorize is not None:
                authorize()

        @idempotent(f"staff.{operation}")
        def post(self, api_request):
            return Response(action())

    api_request = SimpleNamespace(
        user=request.user,
        auth=request.staff_auth,
        headers={"Idempotency-Key": keys[0]},
        data=payload,
        method=request.method,
        get_full_path=request.get_full_path,
    )
    result = Adapter().post(api_request)
    if result.status_code >= 400:
        error = APIException(result.data)
        error.status_code = result.status_code
        raise error
    return result.data
