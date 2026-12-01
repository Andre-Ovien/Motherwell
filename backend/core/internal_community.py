"""Identity and shared access policy for the Node Community content service.

No post, comment, report statement or moderator note belongs in this bridge.
Every signed response is a nonce-bound in-flight snapshot, never an access lease.
"""

import hashlib
import hmac
import json
from datetime import timedelta
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.authentication import get_authorization_header
from rest_framework.exceptions import (
    APIException,
    AuthenticationFailed,
    PermissionDenied,
    ValidationError,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.authentication import BearerAuthentication
from accounts.models import AuthSession, User
from accounts.staff_assurance import allows_staff_session
from community import services
from community.models import CommunityBlock, CommunityProfile, CommunityRestriction, Guidelines
from community.policy import (
    blocked_member_ids,
    is_moderator,
    policy_lock,
    require_member,
    require_moderator,
)
from community.serializers import (
    AcceptanceSerializer,
    AcceptGuidelinesSerializer,
    BlockInputSerializer,
    BlockMutationSerializer,
    BlockReadSerializer,
    CommunityParticipationInputSerializer,
    CommunityParticipationSerializer,
    GuidelinesSerializer,
    ProfileInputSerializer,
    ProfileSerializer,
    RestrictionSerializer,
)
from core.crypto import decrypt_json, encrypt_json, fingerprint_json
from core.models import IdempotencyRecord
from core.pagination import BoundedCursorPagination
from core.serializers import StrictSerializer
from core.throttling import APIThrottle
from staff_dashboard.common import STAFF_AUTH_SESSION_KEY, STAFF_LAST_SEEN_KEY, STAFF_ROLES
from staff_dashboard.middleware import MOBILE_BROWSER

DOMAIN = b"motherwell.community.bridge.v1\0"
MUTATIONS = {
    "profile.update",
    "profile.ensure",
    "guidelines.accept",
    "participation.set",
    "blocks.set",
    "members.restrict",
}
OPERATIONS = {
    "authorize",
    "profile.get",
    "profile.ensure",
    "profile.update",
    "profiles.resolve",
    "guidelines.get",
    "guidelines.accept",
    "participation.get",
    "participation.set",
    "members.list",
    "blocks.list",
    "blocks.get",
    "blocks.set",
    "members.restrict",
    "members.restriction",
    "members.report_target",
    "session.report_target",
}


class CommunityBridgeUnavailable(APIException):
    status_code = 503
    default_detail = "Community access checks are temporarily unavailable."
    default_code = "community_authorization_unavailable"


def bridge_key():
    key = getattr(settings, "COMMUNITY_SERVICE_SHARED_SECRET", "")
    if (
        not isinstance(key, str)
        or not 32 <= len(key) <= 256
        or not key.isascii()
        or any(not 33 <= ord(char) <= 126 for char in key)
        or key
        in {
            settings.SECRET_KEY,
            settings.DATA_ENCRYPTION_KEY,
            getattr(settings, "MESSAGING_SERVICE_SHARED_SECRET", ""),
        }
    ):
        raise CommunityBridgeUnavailable()
    return key


def browser_binding(session):
    return hmac.new(
        settings.SECRET_KEY.encode(),
        b"motherwell.community.browser-binding.v1\0" + str(session.pk).encode(),
        hashlib.sha256,
    ).hexdigest()


class CommunityBridgeAuthentication(BearerAuthentication):
    def authenticate(self, request):
        key = bridge_key()
        supplied = request.headers.get("X-Community-Service-Key", "")
        if len(supplied) > 256 or not hmac.compare_digest(supplied.encode(), key.encode()):
            raise PermissionDenied("Internal service access is required.")
        request.community_checked_at = timezone.now()
        if get_authorization_header(request):
            return super().authenticate(request)
        original = request._request
        actor = original.user
        if not actor.is_authenticated:
            raise AuthenticationFailed("Sign in again to continue.")
        if (
            MOBILE_BROWSER.search(request.headers.get("User-Agent", ""))
            or request.headers.get("Sec-CH-UA-Mobile") == "?1"
        ):
            raise PermissionDenied("Use the desktop staff workspace.")
        try:
            sid = UUID(str(original.session.get(STAFF_AUTH_SESSION_KEY)))
        except (ValueError, TypeError, AttributeError):
            raise AuthenticationFailed("Sign in again to continue.") from None
        session = AuthSession.objects.filter(pk=sid, user=actor, channel="browser").first()
        last_seen = original.session.get(STAFF_LAST_SEEN_KEY)
        now = request.community_checked_at
        if (
            not session
            or not actor.is_active
            or actor.email_verified_at is None
            or actor.role not in STAFF_ROLES
            or session.revoked_at is not None
            or not allows_staff_session(session, actor)
            or session.refresh_expires_at <= now
            or type(last_seen) not in (int, float)
            or not 0
            <= now.timestamp() - last_seen
            < getattr(settings, "STAFF_IDLE_TIMEOUT_SECONDS", 1200)
        ):
            raise AuthenticationFailed("Sign in again to continue.")
        binding = browser_binding(session)
        supplied_binding = request.headers.get("X-Community-Browser-Binding", "")
        if supplied_binding and (
            len(supplied_binding) != 64 or not hmac.compare_digest(supplied_binding, binding)
        ):
            raise AuthenticationFailed("Reload this staff workspace after signing in.")
        request.community_browser_binding = binding
        request.community_binding_supplied = bool(supplied_binding)
        return actor, session


class CommunityBridgeThrottle(APIThrottle):
    scope = "internal_community"
    limit = 600


class BridgeInput(StrictSerializer):
    operation = serializers.ChoiceField(choices=sorted(OPERATIONS))
    nonce = serializers.UUIDField()
    payload = serializers.DictField(required=False, default=dict)


def _fields(payload, *, required=(), optional=()):
    if set(payload) - set(required) - set(optional) or set(required) - set(payload):
        raise ValidationError("Use the supported policy fields.")


def _uuid(raw):
    try:
        return UUID(str(raw))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError("Use a valid identifier.") from None


def _validated(serializer_class, payload):
    serializer = serializer_class(data=payload)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


def _member(actor, *, setup=False):
    return require_member(actor, require_participation=not setup)


def _capabilities(actor):
    member = actor.role == User.Role.MEMBER
    configure = participate = False
    if member:
        try:
            _member(actor, setup=True)
            configure = True
        except PermissionDenied:
            pass
        try:
            _member(actor)
            participate = True
        except PermissionDenied:
            pass
    blocks = list(blocked_member_ids(actor)[:1001]) if member else []
    if len(blocks) > 1000:
        raise CommunityBridgeUnavailable()
    ids = sorted({str(row["other_id"]) for row in blocks})
    current = Guidelines.objects.filter(is_current=True).first()
    accepted = bool(
        current and member and actor.community_acceptances.filter(guidelines=current).exists()
    )
    return {
        "can_participate": participate,
        "can_configure_profile": configure,
        "can_read_guidelines": configure or is_moderator(actor),
        "is_joined": services.participation_state(actor)["is_joined"] if member else False,
        "accepted_guidelines": accepted,
        "is_moderator": is_moderator(actor),
        "blocked_member_ids": ids,
    }


def _page(request, payload, query, serializer):
    _fields(payload, optional=("cursor", "limit"))
    limit = payload.get("limit", 20)
    cursor = payload.get("cursor")
    if (
        type(limit) is not int
        or not 1 <= limit <= 100
        or (cursor is not None and (not isinstance(cursor, str) or len(cursor) > 1024))
    ):
        raise ValidationError("Use a bounded policy page.")
    pager = BoundedCursorPagination()
    query_params = {"page_size": str(limit)}
    if cursor is not None:
        query_params["cursor"] = cursor
    proxy = SimpleNamespace(
        query_params=query_params, build_absolute_uri=lambda: "https://internal.invalid/policy/"
    )
    rows = pager.paginate_queryset(query, proxy)

    def token(link):
        return parse_qs(urlsplit(link).query).get("cursor", [None])[0] if link else None

    return {
        "results": serializer(rows, many=True).data,
        "next_cursor": token(pager.get_next_link()),
        "previous_cursor": token(pager.get_previous_link()),
    }


def execute_policy(request, operation, payload):
    actor = request.user
    if operation == "authorize":
        _fields(payload)
        return _capabilities(actor)
    if operation.startswith("profile."):
        _member(actor, setup=True)
        if operation == "profile.update":
            return ProfileSerializer(
                services.update_profile(actor=actor, **_validated(ProfileInputSerializer, payload))
            ).data
        _fields(payload)
        row = (
            services._ensure_profile(actor)
            if operation == "profile.ensure"
            else get_object_or_404(CommunityProfile, user=actor)
        )
        return ProfileSerializer(row).data
    if operation == "profiles.resolve":
        _fields(payload, required=("user_ids",))
        ids = payload["user_ids"]
        if not isinstance(ids, list) or len(ids) > 100:
            raise ValidationError("Resolve at most 100 aliases.")
        ids = [_uuid(raw) for raw in ids]
        if len(set(ids)) != len(ids):
            raise ValidationError("Use distinct identifiers.")
        if is_moderator(actor):
            rows = CommunityProfile.objects.filter(user_id__in=ids)
        else:
            _member(actor)
            rows = CommunityProfile.objects.filter(user_id__in=ids).exclude(
                user_id__in=blocked_member_ids(actor)
            )
        return {"results": list(rows.order_by("user_id").values("user_id", "display_name"))}
    if operation == "guidelines.get":
        _fields(payload)
        if not is_moderator(actor):
            _member(actor, setup=True)
        return GuidelinesSerializer(get_object_or_404(Guidelines, is_current=True)).data
    if operation == "guidelines.accept":
        _member(actor, setup=True)
        data = _validated(AcceptGuidelinesSerializer, payload)
        row, _ = services.accept_guidelines(actor=actor, guidelines_id=data["guidelines_id"])
        return AcceptanceSerializer(row).data
    if operation.startswith("participation."):
        _member(actor, setup=True)
        if operation == "participation.get":
            _fields(payload)
            state = services.participation_state(actor)
        else:
            state = services.change_participation(
                actor=actor, **_validated(CommunityParticipationInputSerializer, payload)
            )
        return CommunityParticipationSerializer(state).data
    if operation == "members.list":
        _member(actor)
        from community.views import MemberDirectoryView

        view = MemberDirectoryView()
        view.request = request
        return _page(request, payload, view.get_queryset(), ProfileSerializer)
    if operation.startswith("blocks."):
        _member(actor)
        if operation == "blocks.list":
            return _page(
                request,
                payload,
                services.owned_blocks(actor).filter(is_active=True),
                BlockReadSerializer,
            )
        if operation == "blocks.get":
            _fields(payload, required=("blocked_user_id",))
            return BlockReadSerializer(
                get_object_or_404(
                    services.owned_blocks(actor), blocked_id=_uuid(payload["blocked_user_id"])
                )
            ).data
        return BlockMutationSerializer(
            services.change_block(actor=actor, **_validated(BlockInputSerializer, payload))
        ).data
    if operation == "members.restriction":
        require_moderator(actor)
        _fields(payload, required=("member_id",))
        row = CommunityRestriction.objects.filter(user_id=_uuid(payload["member_id"])).first()
        return {
            "version": row.version if row else 0,
            "is_suspended": row.is_suspended if row else False,
            "suspended_until": row.suspended_until if row else None,
        }
    if operation == "members.restrict":
        require_moderator(actor)
        _fields(
            payload,
            required=("member_id", "expected_version", "is_suspended", "event_id"),
            optional=("suspended_until",),
        )
        data = {
            key: value for key, value in payload.items() if key not in {"member_id", "event_id"}
        }
        from community.serializers import RestrictionInputSerializer

        data["note"] = f"Community service moderation event {_uuid(payload['event_id'])}."
        row = services.restrict_member(
            actor=actor,
            member_id=_uuid(payload["member_id"]),
            **_validated(RestrictionInputSerializer, data),
        )
        return RestrictionSerializer(row).data
    if operation == "members.report_target":
        _member(actor)
        _fields(payload, required=("member_id",))
        uid = _uuid(payload["member_id"])
        if uid == actor.pk or not services._known_community_member(uid):
            from rest_framework.exceptions import NotFound

            raise NotFound()
        return {"member_id": str(uid), "allowed": True}
    if operation == "session.report_target":
        _member(actor)
        _fields(payload, required=("session_id",))
        from community_sessions.services import can_report_session

        sid = _uuid(payload["session_id"])
        if not can_report_session(actor, sid):
            from rest_framework.exceptions import NotFound

            raise NotFound()
        return {"session_id": str(sid), "allowed": True}
    raise ValidationError("Unsupported policy operation.")


def _replay_check(actor, operation, data):
    if (
        operation == "participation.set"
        and data["version"] != services.participation_state(actor)["version"]
    ):
        from community.exceptions import CommunityConflict

        raise CommunityConflict("Participation changed. Refresh before retrying.")
    if operation == "blocks.set":
        if not CommunityBlock.objects.filter(
            blocker=actor, blocked_id=data["blocked_id"], version=data["version"]
        ).exists():
            from community.exceptions import CommunityConflict

            raise CommunityConflict("The block changed. Refresh before retrying.")
    if operation == "members.restrict":
        if not CommunityRestriction.objects.filter(
            user_id=data["user_id"], version=data["version"]
        ).exists():
            from community.exceptions import CommunityConflict

            raise CommunityConflict("Community access changed. Refresh before retrying.")


def _effect(request, operation, payload):
    key = request.headers.get("Idempotency-Key", "")
    if not 8 <= len(key) <= 200 or not key.isascii() or any(not 33 <= ord(c) <= 126 for c in key):
        raise ValidationError("A valid Idempotency-Key is required.")
    digest = fingerprint_json({"operation": operation, "payload": payload})
    lookup = {
        "actor": request.user,
        "operation": f"community.bridge.{operation}",
        "key_digest": hashlib.sha256(key.encode()).hexdigest(),
    }
    cached = IdempotencyRecord.objects.select_for_update().filter(**lookup).first()
    if cached is not None:
        if not hmac.compare_digest(cached.request_digest, digest):
            from community.exceptions import CommunityConflict

            raise CommunityConflict("This key belongs to another policy action.")
        if not cached.response_status:
            raise CommunityBridgeUnavailable()
        data = decrypt_json(cached.response_ciphertext)
        _replay_check(request.user, operation, data)
        return data
    data = execute_policy(request, operation, payload)
    from rest_framework.renderers import JSONRenderer

    normalized = json.loads(JSONRenderer().render(data))
    IdempotencyRecord.objects.create(
        **lookup,
        request_digest=digest,
        response_status=200,
        response_ciphertext=encrypt_json(normalized),
        expires_at=timezone.now() + timedelta(seconds=settings.IDEMPOTENCY_RETENTION_SECONDS),
    )
    return normalized


@extend_schema(exclude=True)
class CommunityBridgeView(APIView):
    authentication_classes = [CommunityBridgeAuthentication]
    permission_classes = [IsAuthenticated]
    throttle_classes = [CommunityBridgeThrottle]
    http_method_names = ["post", "options"]

    @transaction.atomic
    def post(self, request):
        data = _validated(BridgeInput, request.data)
        operation, nonce, payload = data["operation"], data["nonce"], data["payload"]
        if (
            getattr(request, "community_browser_binding", None)
            and operation != "authorize"
            and not request.community_binding_supplied
        ):
            raise AuthenticationFailed("Reload this staff workspace before continuing.")
        actor = User.objects.select_for_update(no_key=True).get(pk=request.user.pk)
        session = AuthSession.objects.select_for_update().get(pk=request.auth.pk)
        now = timezone.now()
        if (
            not actor.is_active
            or actor.email_verified_at is None
            or session.user_id != actor.pk
            or session.revoked_at is not None
            or session.refresh_expires_at <= now
            or (session.channel == "api" and session.access_expires_at <= now)
            or (actor.role != "member" and not allows_staff_session(session, actor))
            or actor.role not in {User.Role.MEMBER, *STAFF_ROLES}
            or (session.channel == "browser" and actor.role not in STAFF_ROLES)
        ):
            raise AuthenticationFailed("Sign in again to continue.")
        request.user = actor
        with policy_lock():
            # Permission checks run on every RPC, including a cached effect.
            if operation in MUTATIONS:
                if operation == "members.restrict":
                    require_moderator(actor)
                else:
                    _member(
                        actor,
                        setup=operation
                        in {
                            "profile.update",
                            "profile.ensure",
                            "guidelines.accept",
                            "participation.set",
                        },
                    )
                result = _effect(request, operation, payload)
            else:
                result = execute_policy(request, operation, payload)
        valid_until = min(
            request.community_checked_at + timedelta(seconds=5),
            session.refresh_expires_at,
            session.access_expires_at if session.channel == "api" else session.refresh_expires_at,
        )
        if timezone.now() >= valid_until:
            raise CommunityBridgeUnavailable()
        from rest_framework.renderers import JSONRenderer

        result = json.loads(JSONRenderer().render(result))
        envelope = {
            "operation": operation,
            "nonce": str(nonce),
            "actor_id": str(actor.pk),
            "actor_role": "member" if actor.role == "member" else "staff",
            "session_id": str(session.pk),
            "checked_at": request.community_checked_at.isoformat(),
            "valid_until": valid_until.isoformat(),
            "data": result,
        }
        if getattr(request, "community_browser_binding", None):
            envelope["browser_binding"] = request.community_browser_binding
        encoded = json.dumps(
            envelope, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode()
        signature = hmac.new(bridge_key().encode(), DOMAIN + encoded, hashlib.sha256).hexdigest()
        return Response({"payload": envelope, "signature": signature})
