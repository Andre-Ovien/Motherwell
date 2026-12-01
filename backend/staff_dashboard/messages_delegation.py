"""Short-lived, content-free delegation for the internal Messages authority only."""

import base64
import hashlib
import hmac
import struct
from datetime import UTC, datetime
from uuid import UUID

from django.conf import settings
from django.utils import timezone
from rest_framework.exceptions import AuthenticationFailed

from accounts.models import AuthSession, CareAssignment, User
from accounts.staff_assurance import allows_staff_session, staff_assurance_query

PREFIX = "mwa_brdg_"
PURPOSE = b"motherwell.staff-browser.messaging-delegation.v1"
AUDIENCE = b"motherwell.internal.messages-authority"
TTL_SECONDS = 5
HEADER = struct.Struct(">BQQ")
PAYLOAD_BYTES = HEADER.size + 32
STAFF_ROLES = (User.Role.CARE, User.Role.CLINICAL, User.Role.ADMIN)


def _sign(payload):
    key = hmac.new(
        settings.SECRET_KEY.encode(), PURPOSE + b"\0" + AUDIENCE, hashlib.sha256
    ).digest()
    return hmac.new(key, PURPOSE + b"\0" + AUDIENCE + b"\0" + payload, hashlib.sha256).digest()


def browser_binding(session):
    return hmac.new(
        settings.SECRET_KEY.encode(),
        b"motherwell.dashboard.messages.browser-binding.v1\0" + str(session.pk).encode(),
        hashlib.sha256,
    ).hexdigest()


def issue_browser_delegation(session, member_id):
    assert session.channel == AuthSession.Channel.BROWSER and allows_staff_session(
        session, session.user
    )
    issued = int(timezone.now().timestamp())
    payload = (
        HEADER.pack(1, issued, issued + TTL_SECONDS) + session.pk.bytes + UUID(str(member_id)).bytes
    )
    return PREFIX + base64.urlsafe_b64encode(payload + _sign(payload)).decode().rstrip("=")


def verify_browser_delegation(token):
    def denied():
        raise AuthenticationFailed("Messages authorization expired or is unavailable.")

    if not isinstance(token, str) or not token.startswith(PREFIX) or len(token) > 128:
        denied()
    encoded = token[len(PREFIX) :]
    try:
        raw = base64.b64decode(encoded + "=" * (-len(encoded) % 4), altchars=b"-_", validate=True)
    except (ValueError, TypeError):
        denied()
    if (
        len(raw) != PAYLOAD_BYTES + 32
        or base64.urlsafe_b64encode(raw).decode().rstrip("=") != encoded
    ):
        denied()
    payload, signature = raw[:PAYLOAD_BYTES], raw[PAYLOAD_BYTES:]
    if not hmac.compare_digest(signature, _sign(payload)):
        denied()
    version, issued, expires = HEADER.unpack(payload[: HEADER.size])
    now = timezone.now()
    if (
        version != 1
        or expires != issued + TTL_SECONDS
        or issued > now.timestamp()
        or now.timestamp() >= expires
    ):
        denied()
    session_id = UUID(bytes=payload[HEADER.size : HEADER.size + 16])
    member_id = UUID(bytes=payload[HEADER.size + 16 :])
    session = (
        AuthSession.objects.select_related("user")
        .filter(
            staff_assurance_query(),
            pk=session_id,
            channel=AuthSession.Channel.BROWSER,
            revoked_at__isnull=True,
            refresh_expires_at__gt=now,
            user__is_active=True,
            user__email_verified_at__isnull=False,
            user__role__in=STAFF_ROLES,
        )
        .first()
    )
    if session is None:
        denied()
    if not CareAssignment.objects.filter(
        staff=session.user,
        member_id=member_id,
        is_active=True,
        member__role=User.Role.MEMBER,
        member__is_active=True,
        member__email_verified_at__isnull=False,
    ).exists():
        denied()
    return session.user, session, member_id, datetime.fromtimestamp(expires, UTC)
