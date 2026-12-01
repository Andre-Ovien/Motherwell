import re
from uuid import UUID

from django.conf import settings
from django.contrib.auth import logout
from django.shortcuts import render
from django.utils import timezone
from django.utils.cache import patch_vary_headers

from accounts.models import AuthSession
from accounts.services import revoke_session
from accounts.staff_assurance import allows_staff_session, local_browser_request

from .common import STAFF_AUTH_SESSION_KEY, STAFF_LAST_SEEN_KEY, STAFF_ROLES

MOBILE_BROWSER = re.compile(
    r"Android|iPhone|iPad|iPod|Mobile|Tablet|Silk/|Kindle|BlackBerry|IEMobile|Opera Mini",
    re.IGNORECASE,
)
AUDIO_STATUS_PATH = re.compile(r"/staff/moderation/sessions/[0-9a-f-]{36}/(?:audio|group-video)/")


def staff_response_headers(response, request=None):
    response["Cache-Control"] = "no-store, private"
    response["Pragma"] = "no-cache"
    # Same-origin form posts need a verifiable origin for CSRF checks.
    response.setdefault("Referrer-Policy", "same-origin")
    policy = "default-src 'none'; style-src 'self'; font-src 'self'; img-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'; object-src 'none'"
    if request is not None and getattr(request, "staff_messaging_panel", False):
        policy += "; script-src 'self' 'wasm-unsafe-eval'; connect-src 'self' https://*.livekit.cloud wss://*.livekit.cloud; media-src 'self' blob:"
        response["Permissions-Policy"] = "microphone=(self), camera=(self)"
    elif request is not None and getattr(request, "staff_auth", None):
        policy += "; script-src 'self'"
        if getattr(request, "staff_audio_host_page", False):
            # Cloud can select a regional LiveKit signaling host. Only the
            # authenticated audio host page needs these connections or media.
            policy += "; connect-src 'self' https://*.livekit.cloud wss://*.livekit.cloud"
            policy += "; media-src 'self' blob:"
            response["Permissions-Policy"] = (
                "microphone=(self), camera=(self)"
                if getattr(request, "staff_video_host_page", False)
                else "microphone=(self), camera=()"
            )
        else:
            policy += "; connect-src 'self'"
            if getattr(request, "staff_recording_player", False):
                policy += "; media-src 'self'"
                response["Referrer-Policy"] = "no-referrer"
    response["Content-Security-Policy"] = policy
    patch_vary_headers(response, ["Cookie", "User-Agent", "Sec-CH-UA-Mobile"])
    return response


class StaffSessionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.staff_auth = None
        if not request.path.startswith("/staff/"):
            return self.get_response(request)
        if request.headers.get("Sec-CH-UA-Mobile") == "?1" or MOBILE_BROWSER.search(
            request.headers.get("User-Agent", "")
        ):
            return staff_response_headers(
                render(request, "staff_dashboard/desktop_required.html", status=403)
            )
        user = request.user
        raw_id = request.session.get(STAFF_AUTH_SESSION_KEY)
        if user.is_authenticated:
            try:
                session_id = UUID(str(raw_id))
            except (ValueError, TypeError, AttributeError):
                session_id = None
            now = timezone.now()
            auth = (
                AuthSession.objects.filter(pk=session_id, user=user, channel="browser").first()
                if session_id
                else None
            )
            last_seen = request.session.get(STAFF_LAST_SEEN_KEY)
            idle = getattr(settings, "STAFF_IDLE_TIMEOUT_SECONDS", 1200)
            active = (
                auth
                and user.is_active
                and user.email_verified_at is not None
                and user.role in STAFF_ROLES
                and auth.revoked_at is None
                and allows_staff_session(auth, user)
                and (not auth.local_password_login or local_browser_request(request))
                and auth.refresh_expires_at > now
                and isinstance(last_seen, (float, int))
                and 0 <= now.timestamp() - last_seen < idle
            )
            if not active:
                if auth and auth.revoked_at is None:
                    revoke_session(auth, user=user)
                logout(request)
            else:
                request.staff_auth = auth
                # Periodic room status checks aren't staff activity.
                polling = (
                    request.method == "GET"
                    and (
                        AUDIO_STATUS_PATH.fullmatch(request.path_info)
                        or request.path_info == "/staff/notifications/care-requests/"
                    )
                ) or (
                    request.path_info.startswith(("/staff/messaging/", "/staff/calling/"))
                    and request.headers.get("X-MotherWell-Background-Poll") == "1"
                )
                if not polling:
                    request.session[STAFF_LAST_SEEN_KEY] = now.timestamp()
                    request.session.set_expiry(
                        max(1, min(idle, int((auth.refresh_expires_at - now).total_seconds())))
                    )
        elif raw_id or request.session.get("_auth_user_id"):
            # ModelBackend can return AnonymousUser for a disabled account while
            # leaving its old session data intact. Retire that cookie binding.
            logout(request)
        response = self.get_response(request)
        return staff_response_headers(response, request)
