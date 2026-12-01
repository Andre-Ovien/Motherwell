"""Content-free authorization snapshots for the separate Messages service.

This endpoint does not grant access, create assignments or authenticate a second
account. It checks the same revocable API session and current care relationships
used by the member API. A response is a short in-flight snapshot, not a lease
against later revocation and never a reusable authorization cache entry.
"""

import hmac
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import F, Window
from django.db.models.functions import RowNumber
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.authentication import get_authorization_header
from rest_framework.exceptions import APIException, PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.authentication import BearerAuthentication
from accounts.models import CareAssignment, User
from core.audit import record_event
from core.serializers import StrictSerializer
from core.throttling import APIThrottle

STAFF_ROLES = (User.Role.CARE, User.Role.CLINICAL, User.Role.ADMIN)
MAX_SCOPE_SIZE = 100
SNAPSHOT_SECONDS = 5


class BridgeUnavailable(APIException):
    status_code = 503
    default_detail = "Messages authorization is temporarily unavailable."
    default_code = "messages_authorization_unavailable"


class MessagesBridgeAuthentication(BearerAuthentication):
    def authenticate(self, request):
        # Check the independent service credential before examining a mobile
        # credential or exposing whether an account/session exists.
        configured = getattr(settings, "MESSAGING_SERVICE_SHARED_SECRET", "")
        if (
            not isinstance(configured, str)
            or not 32 <= len(configured) <= 256
            or not configured.isascii()
            or any(not 33 <= ord(char) <= 126 for char in configured)
            or configured in {settings.SECRET_KEY, settings.DATA_ENCRYPTION_KEY}
        ):
            raise BridgeUnavailable()
        supplied = request.headers.get("X-Messaging-Service-Key", "")
        if len(supplied) > 256 or not hmac.compare_digest(
            supplied.encode("utf-8"), configured.encode("ascii")
        ):
            raise PermissionDenied("Internal service access is required.")
        # Start the five-second bound BEFORE database reads. Slow responses must
        # expire, rather than receiving a fresh lifetime after an old check.
        request.messages_checked_at = timezone.now()
        header = get_authorization_header(request).split()
        if len(header) == 2 and header[1].startswith(b"mwa_brdg_"):
            from staff_dashboard.messages_delegation import verify_browser_delegation

            try:
                raw = header[1].decode("ascii")
            except UnicodeDecodeError:
                from rest_framework.exceptions import AuthenticationFailed

                raise AuthenticationFailed("Invalid credentials.") from None
            actor, session, member_id, expires_at = verify_browser_delegation(raw)
            request.messages_browser_member_id = member_id
            request.messages_delegation_expires_at = expires_at
            return actor, session
        return super().authenticate(request)


class MessagesBridgeThrottle(APIThrottle):
    # Rechecking each response/event must not consume the public API's budget.
    scope = "internal_messages_authorize"
    limit = 600


class MessagesAuthorizationInput(StrictSerializer):
    operation = serializers.ChoiceField(choices=["member", "scope", "scopes", "staff_list"])
    member_id = serializers.UUIDField(required=False)
    member_ids = serializers.ListField(
        child=serializers.UUIDField(), min_length=1, max_length=MAX_SCOPE_SIZE, required=False
    )
    after = serializers.UUIDField(required=False)
    limit = serializers.IntegerField(min_value=1, max_value=MAX_SCOPE_SIZE, required=False)

    def validate(self, attrs):
        operation = attrs["operation"]
        if operation == "scope" and "member_id" not in attrs:
            raise ValidationError({"member_id": "This field is required."})
        if operation != "scope" and "member_id" in attrs:
            raise ValidationError({"member_id": "Only allowed for scope checks."})
        if (operation == "scopes") != ("member_ids" in attrs):
            raise ValidationError(
                {"member_ids": "Only allowed and required for batch scope checks."}
            )
        if operation != "staff_list" and any(key in attrs for key in ("after", "limit")):
            raise ValidationError("Pagination is only allowed for staff scope lists.")
        return attrs


def _eligible_assignments():
    return CareAssignment.objects.filter(
        is_active=True,
        member__role=User.Role.MEMBER,
        member__is_active=True,
        member__email_verified_at__isnull=False,
        staff__role__in=STAFF_ROLES,
        staff__is_active=True,
        staff__email_verified_at__isnull=False,
    )


def _member_scopes(assignments, actor, is_staff, member_ids):
    requested = set(member_ids)
    if is_staff:
        eligible = assignments.filter(staff=actor, member_id__in=requested).values("member_id")
        requested_assignments = assignments.filter(member_id__in=eligible)
        scopes = {}
    elif actor.pk in requested:
        requested_assignments = assignments.filter(member_id=actor.pk)
        scopes = {str(actor.pk): []}
    else:
        return {}
    roster = (
        requested_assignments.annotate(
            position=Window(
                expression=RowNumber(), partition_by=[F("member_id")], order_by=F("staff_id").asc()
            )
        )
        .filter(position__lte=MAX_SCOPE_SIZE + 1)
        .order_by("member_id", "staff_id")
        .values_list("member_id", "staff_id")
    )
    for member_id, staff_id in roster:
        scopes.setdefault(str(member_id), []).append(str(staff_id))
    if any(len(ids) > MAX_SCOPE_SIZE for ids in scopes.values()):
        raise BridgeUnavailable()
    return scopes


@transaction.atomic
def route_unassigned_request(member_id):
    staff_id = getattr(settings, "LOCAL_CARE_REQUEST_STAFF_ID", "")
    if not settings.LOCAL_DEVELOPMENT or not staff_id:
        return
    users = (
        User.objects.select_for_update(no_key=True)
        .filter(pk__in=[member_id, staff_id], is_active=True, email_verified_at__isnull=False)
        .order_by("pk")
    )
    users = {str(user.pk): user for user in users}
    member, staff = users.get(str(member_id)), users.get(str(staff_id))
    if not member or member.role != User.Role.MEMBER or not staff or staff.role not in STAFF_ROLES:
        return
    if _eligible_assignments().filter(member=member).exists():
        return
    # An explicitly revoked assignment must stay revoked, including on request retries.
    row, created = CareAssignment.objects.get_or_create(member=member, staff=staff)
    if created:
        record_event(
            member,
            "accounts.care_assignment.changed",
            row,
            {
                "member_id": str(member.pk),
                "assigned_to": str(staff.pk),
                "status": "active",
                "reason_code": "member_requested_care",
            },
        )


@extend_schema(exclude=True)
class RouteCareRequestView(APIView):
    authentication_classes = [MessagesBridgeAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [MessagesBridgeThrottle]

    def post(self, request):
        if request.user.role != User.Role.MEMBER:
            raise PermissionDenied("Member access is required.")
        if request.data != {}:
            raise ValidationError("This action takes no parameters.")
        route_unassigned_request(request.user.pk)
        return Response(status=204)


@extend_schema(exclude=True)
class MessagesAuthorizationView(APIView):
    authentication_classes = [MessagesBridgeAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [MessagesBridgeThrottle]
    http_method_names = ["post", "options"]

    def post(self, request):
        serializer = MessagesAuthorizationInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        values, actor, session = serializer.validated_data, request.user, request.auth
        is_staff = actor.role in STAFF_ROLES
        if actor.role != User.Role.MEMBER and not is_staff:
            raise PermissionDenied("Messages access is not available for this account.")
        checked_at = request.messages_checked_at
        valid_until = min(
            checked_at + timedelta(seconds=SNAPSHOT_SECONDS),
            getattr(request, "messages_delegation_expires_at", session.access_expires_at),
            session.refresh_expires_at,
        )
        payload = {
            "actor_id": str(actor.pk),
            "actor_role": "staff" if is_staff else "member",
            "session_id": str(session.pk),
            "checked_at": checked_at.isoformat(),
            "valid_until": valid_until.isoformat(),
        }
        assignments = _eligible_assignments()
        browser_member = getattr(request, "messages_browser_member_id", None)
        if browser_member is not None:
            payload["browser_member_id"] = str(browser_member)
            assignments = assignments.filter(member_id=browser_member)
        operation = values["operation"]
        if operation == "staff_list":
            if not is_staff:
                raise PermissionDenied("Care team access is required.")
            query = assignments.filter(staff=actor).order_by("member_id")
            if "after" in values:
                query = query.filter(member_id__gt=values["after"])
            limit = values.get("limit", 25)
            member_ids = list(query.values_list("member_id", flat=True)[: limit + 1])
            payload.update(
                assigned_member_ids=[str(value) for value in member_ids[:limit]],
                next_after=str(member_ids[limit - 1]) if len(member_ids) > limit else None,
            )
        elif operation == "scopes":
            payload["scopes"] = _member_scopes(assignments, actor, is_staff, values["member_ids"])
        else:
            member_id = actor.pk if operation == "member" else values["member_id"]
            if browser_member is not None and member_id != browser_member:
                raise PermissionDenied("This member is outside your Messages access.")
            if operation == "member" and is_staff:
                raise PermissionDenied("Member access is required.")
            if not is_staff and member_id != actor.pk:
                raise PermissionDenied("This member is outside your Messages access.")
            staff_ids = _member_scopes(assignments, actor, is_staff, [member_id]).get(
                str(member_id)
            )
            if staff_ids is None:
                # Admin status alone never grants protected member access.
                raise PermissionDenied("This member is outside your Messages access.")
            payload.update(
                member_id=str(member_id),
                care_team_linked=bool(staff_ids),
                care_team_ids=staff_ids,
            )
        if timezone.now() >= valid_until:
            raise BridgeUnavailable()
        return Response(payload)
