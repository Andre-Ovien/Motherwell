"""Same-origin, ciphertext-only browser adapter for the separate E2EE relay."""

import base64
import hmac
import json
import re
from functools import wraps
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from django.conf import settings
from django.core.exceptions import RequestDataTooBig
from django.db import IntegrityError, OperationalError
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.urls import reverse
from django.utils.crypto import salted_hmac
from rest_framework.exceptions import APIException, AuthenticationFailed, PermissionDenied

from accounts.messaging_attestations import DeviceProof, record_device_proof
from accounts.models import MemberMessagingDevice, User
from accounts.profile_photos import member_portrait

from .common import require_staff
from .messages_delegation import (
    browser_binding,
    issue_browser_delegation,
    verify_browser_delegation,
)
from .personal_mood_context import personal_mood_context

MAX_BODY = 64 * 1024
MAX_RESPONSE = 8 * 1024 * 1024
# The relay limits each of the two participants to twenty registered devices.
MAX_ROSTER_DEVICES = 40
DEVICE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
UUID = r"[a-fA-F0-9-]{36}"


def _error(status, code):
    return JsonResponse(
        {"code": code, "message": "Encrypted messaging could not complete this request."},
        status=status,
    )


def _protected(function):
    @wraps(function)
    def guarded(request, member_id, *args, **kwargs):
        try:
            if not getattr(request, "staff_auth", None):
                raise AuthenticationFailed("Sign in again.")
            require_staff(request)
            member = User.objects.filter(
                pk=member_id,
                role="member",
                is_active=True,
                email_verified_at__isnull=False,
                staff_assignments__staff=request.user,
                staff_assignments__is_active=True,
            ).first()
            if member is None:
                raise PermissionDenied("Current care assignment required.")
            return function(request, member_id, *args, **kwargs)
        except APIException as error:
            return _error(
                error.status_code,
                "authentication_required" if error.status_code == 401 else "access_denied",
            )
        except (OperationalError, IntegrityError):
            return _error(503, "messaging_unavailable")

    return guarded


def _origin():
    value = getattr(settings, "DASHBOARD_MESSAGES_RELAY_ORIGIN", "")
    try:
        parsed = urlsplit(value)
        valid = (
            parsed.scheme == "http"
            and parsed.hostname in {"127.0.0.1", "localhost", "::1"}
            and parsed.port is not None
            and parsed.path in {"", "/"}
            and not (parsed.username or parsed.password or parsed.query or parsed.fragment)
        )
    except ValueError:
        valid = False
    return value.rstrip("/") if valid else None


@_protected
def bootstrap(request, member_id):
    if request.method != "GET":
        return _error(405, "method_not_allowed")
    supplied = request.headers.get("X-MotherWell-Browser-Binding", "")
    if not re.fullmatch(r"[a-f0-9]{64}", supplied) or not hmac.compare_digest(
        supplied, browser_binding(request.staff_auth)
    ):
        return _error(401, "authentication_required")
    if not _origin():
        return _error(503, "messaging_unavailable")
    proxy_url = reverse(
        "staff_dashboard:messages_proxy", kwargs={"member_id": member_id, "relay_path": "identity"}
    )
    return JsonResponse(
        {
            "actor_id": str(request.user.pk),
            "member_id": str(member_id),
            "browser_binding": browser_binding(request.staff_auth),
            "relay_base": proxy_url.removesuffix("identity"),
        }
    )


@_protected
def member_photo(request, member_id):
    if request.method != "GET":
        return _error(405, "method_not_allowed")
    photo = member_portrait(member_id)
    response = HttpResponse(
        base64.b64decode(photo["image"]),
        content_type="image/webp" if photo["source"] == "default" else "image/jpeg",
    )
    response["Cache-Control"] = "private, no-store"
    return response


@_protected
def member_mood(request, member_id):
    if request.method != "GET":
        return _error(405, "method_not_allowed")
    supplied = request.headers.get("X-MotherWell-Browser-Binding", "")
    if not re.fullmatch("[a-f0-9]{64}", supplied) or not hmac.compare_digest(
        supplied, browser_binding(request.staff_auth)
    ):
        return _error(401, "authentication_required")
    response = JsonResponse(personal_mood_context(actor=request.user, member_id=member_id))
    response["Cache-Control"] = "private, no-store"
    return response


@_protected
def device_access(request, member_id):
    if request.method not in ("GET", "POST"):
        return _error(405, "method_not_allowed")
    binding = request.headers.get("X-MotherWell-Browser-Binding", "")
    if not re.fullmatch(r"[a-f0-9]{64}", binding) or not hmac.compare_digest(
        browser_binding(request.staff_auth), binding
    ):
        return _error(401, "authentication_required")
    device = request.headers.get("X-MotherWell-Device-ID", "")
    if not DEVICE.fullmatch(device):
        return _error(400, "device_required")
    if request.method == "POST":
        if request.content_type != "application/json" or len(request.body) > 2048:
            return _error(400, "invalid_request")
        try:
            data = json.loads(request.body)
        except (UnicodeDecodeError, ValueError):
            return _error(400, "invalid_request")
        proof = DeviceProof(data=data)
        if not proof.is_valid() or proof.validated_data["device_id"] != device:
            return _error(400, "invalid_request")
        verify_browser_delegation(issue_browser_delegation(request.staff_auth, member_id))
        if not record_device_proof(request.user, proof.validated_data, "staff"):
            return _error(409, "identity_changed")
        return JsonResponse({"attested": True})
    share = salted_hmac(
        "motherwell.staff.device-access.v1", f"{request.user.pk}|{device}", algorithm="sha256"
    ).hexdigest()
    response = JsonResponse({"access_share": share})
    response["Cache-Control"] = "private, no-store"
    return response


@_protected
def member_devices(request, member_id):
    """Return independently attested public keys for the current claimed roster."""
    if request.method != "GET":
        return _error(405, "method_not_allowed")
    conversation = request.headers.get("X-MotherWell-Conversation", "")
    if not re.fullmatch(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}", conversation):
        return _error(400, "invalid_request")
    # This path already requires this browser's binding, non-revoked staff
    # device, active assignment and claim. Never use a browser-supplied roster.
    roster_response = proxy(request, member_id, f"conversations/{conversation}/roster")
    if roster_response.status_code != 200:
        return roster_response
    roster = json.loads(roster_response.content)
    staff_id = request.user.pk
    member_mxid = f"@{member_id}:motherwell.local"
    staff_mxid = f"@{staff_id}:motherwell.local"
    if (
        not isinstance(roster, dict)
        or roster.get("member_user_id") != member_mxid
        or roster.get("staff_user_id") != staff_mxid
        or roster.get("room_id") != f"!{conversation}:motherwell.local"
        or type(roster.get("generation")) is not int
        or roster["generation"] < 1
        or not isinstance(roster.get("devices"), list)
    ):
        return _error(403, "access_denied")
    if len(roster["devices"]) > MAX_ROSTER_DEVICES:
        return _error(503, "upstream_unavailable")
    device_ids = {member_mxid: set(), staff_mxid: set()}
    for row in roster["devices"]:
        owner = row.get("user_id") if isinstance(row, dict) else None
        if not isinstance(owner, str) or owner not in device_ids:
            continue
        device = row.get("device_id")
        if not isinstance(device, str) or not DEVICE.fullmatch(device):
            return _error(503, "upstream_unavailable")
        device_ids[owner].add(device)

    records = (
        MemberMessagingDevice.objects.filter(
            Q(member_id=member_id, device_id__in=device_ids[member_mxid])
            | Q(member_id=staff_id, device_id__in=device_ids[staff_mxid])
        )
        .order_by("device_id")
        .values("member_id", "device_id", "ed25519", "curve25519")
    )
    proofs = {member_id: [], staff_id: []}
    for record in records:
        proofs[record.pop("member_id")].append(record)
    # The roster request can outlive an assignment or a browser session.
    verify_browser_delegation(issue_browser_delegation(request.staff_auth, member_id))
    response = JsonResponse(
        {
            "member_id": str(member_id),
            "staff_id": str(staff_id),
            "conversation_id": conversation,
            "generation": roster["generation"],
            "devices": proofs[member_id],
            "staff_devices": proofs[staff_id],
        }
    )
    response["Cache-Control"] = "private, no-store"
    return response


def _allowed(method, path):
    if (
        not path
        or len(path) > 800
        or any(value in path.lower() for value in ("..", "%2f", "%5c", "%00", "\\"))
    ):
        return False
    path = path.rstrip("/")
    if method == "GET":
        return path in {"identity", "sync", "conversations"} or bool(
            re.fullmatch(rf"conversations/{UUID}(?:/(?:roster|events|typing))?", path)
        )
    if method == "POST":
        return path in {"keys/upload", "keys/query", "keys/claim"} or bool(
            re.fullmatch(rf"conversations/{UUID}/(?:claim|events|actions|typing)", path)
        )
    if method == "PUT":
        return bool(re.fullmatch(r"to-device/m\.[A-Za-z0-9_.-]{1,95}/[A-Za-z0-9_%.-]{1,600}", path))
    return False


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


@_protected
def proxy(request, member_id, relay_path):
    origin = _origin()
    if not origin:
        return _error(503, "messaging_unavailable")
    if not _allowed(request.method, relay_path):
        return _error(404, "route_unavailable")
    supplied = request.headers.get("X-MotherWell-Browser-Binding", "")
    if not re.fullmatch(r"[a-f0-9]{64}", supplied) or not hmac.compare_digest(
        supplied, browser_binding(request.staff_auth)
    ):
        return _error(401, "authentication_required")
    device = request.headers.get("X-MotherWell-Device-ID", "")
    if not DEVICE.fullmatch(device):
        return _error(400, "device_required")
    query = parse_qs(request.META.get("QUERY_STRING", ""), keep_blank_values=True)
    allowed_query = {"limit", "cursor", "since"}
    if request.method == "GET" and re.fullmatch(
        rf"conversations/{UUID}/events", relay_path.rstrip("/")
    ):
        allowed_query.update(("order", "care_providers"))
    if (
        len(query) > (4 if "care_providers" in query else 3)
        or any(
            key not in allowed_query or len(values) != 1 or len(values[0]) > 2048
            for key, values in query.items()
        )
        or ("order" in query and query["order"] != ["newest"])
        or ("care_providers" in query and query["care_providers"] != ["1"])
    ):
        return _error(400, "invalid_request")
    body = None
    if request.method != "GET":
        if request.content_type != "application/json":
            return _error(415, "json_required")
        try:
            body = request.body
            if len(body) > MAX_BODY or not isinstance(json.loads(body), dict):
                return _error(400, "invalid_request")
        except (RequestDataTooBig, ValueError, UnicodeDecodeError):
            return _error(413, "request_too_large")
    target = origin + "/api/v1/messaging/e2ee/" + relay_path
    if query:
        target += "?" + urlencode({key: values[0] for key, values in query.items()})
    headers = {
        "Accept": "application/json",
        "X-MotherWell-Device-ID": device,
        "Authorization": "Bearer " + issue_browser_delegation(request.staff_auth, member_id),
    }
    if body is not None:
        headers["Content-Type"] = "application/json"
    upstream = Request(target, data=body, headers=headers, method=request.method)
    try:
        try:
            response = build_opener(ProxyHandler({}), _NoRedirect()).open(upstream, timeout=8)
        except HTTPError as error:
            response = error
        with response:
            if 300 <= response.status < 400:
                return _error(503, "upstream_unavailable")
            raw = response.read(MAX_RESPONSE + 1)
            if len(raw) > MAX_RESPONSE or response.headers.get_content_type() != "application/json":
                return _error(503, "upstream_unavailable")
            value = json.loads(raw)
            if not isinstance(value, (dict, list)):
                return _error(503, "upstream_unavailable")
            return JsonResponse(value, safe=isinstance(value, dict), status=response.status)
    except (URLError, TimeoutError, OSError, ValueError):
        return _error(503, "messaging_unavailable")
