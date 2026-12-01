"""Assignment-scoped live pickup queue. Only routing metadata crosses this boundary."""

import hashlib
import hmac
import json
import time
from datetime import UTC, datetime
from itertools import batched
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener
from uuid import UUID

from django.conf import settings
from django.core import signing
from django.http import JsonResponse
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET

from accounts.models import AuthSession, User
from accounts.staff_assurance import staff_assurance_query

from .common import STAFF_ROLES, staff_required
from .messages_delegation import browser_binding
from .messaging import _NoRedirect, _origin

PAGE_SIZE = 20


class QueueUnavailable(Exception):
    pass


def _batch(staff, members, after):
    origin = _origin()
    secret = settings.MESSAGING_SERVICE_SHARED_SECRET
    if not origin or not isinstance(secret, str) or not 32 <= len(secret) <= 256:
        raise QueueUnavailable
    issued = int(time.time())
    cursor = [after["urgent"], after["at"], after["id"]] if after else None
    signed = json.dumps([issued, staff, members, cursor], separators=(",", ":")).encode()
    signature = hmac.new(
        secret.encode(), b"care-requests.v1\0" + signed, hashlib.sha256
    ).hexdigest()
    body = {"issued": issued, "staff": staff, "members": members}
    if after:
        body["after"] = after
    request = Request(
        origin + "/internal/dashboard/care-requests",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "X-MotherWell-Pickup-Signature": signature},
        method="POST",
    )
    try:
        with build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=3) as response:
            raw = response.read(16385)
            if response.status != 200 or len(raw) > 16384:
                raise QueueUnavailable
            data = json.loads(raw)
            rows, count = data["requests"], data["remaining"]
            if (
                type(count) is not int
                or count < 0
                or not isinstance(rows, list)
                or len(rows) != min(count, PAGE_SIZE)
            ):
                raise QueueUnavailable
            checked = []
            for item in rows:
                mid, cid = str(UUID(item["member_id"])), str(UUID(item["id"]))
                at = datetime.fromisoformat(item["requested_at"])
                if mid not in members or type(item["urgent"]) is not bool or at.tzinfo is None:
                    raise QueueUnavailable
                checked.append({"member": mid, "id": cid, "at": at, "urgent": item["urgent"]})
            return count, checked
    except (URLError, OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise QueueUnavailable from error


def read_queue(request, cursor=None):
    actor = str(request.user.pk)
    after = None
    if cursor:
        try:
            value = signing.loads(cursor, salt="staff-care-requests-v1")
            if value[0] != actor:
                raise signing.BadSignature
            after = value[1]
        except signing.BadSignature:
            raise ValueError("Invalid queue cursor.") from None
    eligible = User.objects.filter(
        role=User.Role.MEMBER,
        is_active=True,
        email_verified_at__isnull=False,
        staff_assignments__staff=request.user,
        staff_assignments__is_active=True,
    )
    total, candidates = 0, []
    # Each batch supplies a complete count and its first N rows at the same cursor.
    # Merging the first N per batch preserves the global order for every page.
    id_query = eligible.order_by("pk").values_list("pk", flat=True)
    scoped_ids = list(id_query)
    for batch in batched(scoped_ids, 256, strict=False):
        count, items = _batch(actor, [str(pk) for pk in batch], after)
        total += count
        candidates.extend(items)
    ordered = sorted(candidates, key=lambda r: (not r["urgent"], r["at"], r["id"]))[:PAGE_SIZE]
    names = {
        str(row.pk): row.get_full_name() or "Member"
        for row in eligible.filter(pk__in=[r["member"] for r in ordered])
    }
    valid_session = AuthSession.objects.filter(
        staff_assurance_query(),
        pk=request.staff_auth.pk,
        user_id=request.user.pk,
        channel=AuthSession.Channel.BROWSER,
        revoked_at__isnull=True,
        refresh_expires_at__gt=timezone.now(),
        user__role__in=STAFF_ROLES,
        user__is_active=True,
        user__email_verified_at__isnull=False,
    ).exists()
    if (
        not valid_session
        or list(id_query.all()) != scoped_ids
        or any(row["member"] not in names for row in ordered)
    ):
        raise QueueUnavailable
    items = []
    for row in ordered:
        query = urlencode({"member": row["member"], "conversation": row["id"]})
        items.append(
            {
                "id": row["id"],
                "name": names[row["member"]],
                "urgent": row["urgent"],
                "requested_at": row["at"].astimezone(UTC).isoformat(),
                "url": f"{reverse('staff_dashboard:home')}?{query}#care-messaging",
            }
        )
    following = None
    if total > len(items) and items:
        last = items[-1]
        key = {"id": last["id"], "at": last["requested_at"], "urgent": last["urgent"]}
        following = signing.dumps([actor, key], salt="staff-care-requests-v1")
    return {"count": total, "requests": items, "next": following}


@require_GET
@staff_required
def poll(request):
    expected = browser_binding(request.staff_auth)
    supplied = request.headers.get("X-MotherWell-Browser-Binding", "")
    if not hmac.compare_digest(supplied.encode(), expected.encode()):
        return JsonResponse({"code": "authentication_required"}, status=401)
    try:
        return JsonResponse(read_queue(request))
    except QueueUnavailable:
        return JsonResponse({"code": "care_queue_unavailable"}, status=503)
