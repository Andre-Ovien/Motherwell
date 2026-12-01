import json
from hmac import compare_digest

from asgiref.sync import async_to_sync
from django.core.exceptions import ImproperlyConfigured, PermissionDenied, ValidationError
from django.http import JsonResponse
from django.urls import path
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from livekit.api import TwirpError

from staff_dashboard.messages_delegation import browser_binding
from staff_dashboard.messaging import _protected

from . import outreach, recordings, runtime


@never_cache
@csrf_protect
@require_http_methods(["GET", "POST"])
@_protected
def calls(request, member_id, call_id=None):
    supplied = request.headers.get("X-MotherWell-Browser-Binding", "")
    if not supplied.isascii() or not compare_digest(supplied, browser_binding(request.staff_auth)):
        return JsonResponse({"detail": "Sign in again."}, status=401)
    try:
        assignment = outreach._assignment(request.user, member_id)
        if request.method == "GET" and call_id is None:
            row = (
                outreach.Offer.objects.filter(assignment=assignment, ended__isnull=True)
                .order_by("-created")
                .first()
            )
            if row:
                row = outreach.act(request.user, row.pk, "read")
            return JsonResponse({"call": runtime.serialize(row) if row and not row.ended else None})
        if call_id:
            row = outreach.act(request.user, call_id, "read")
            if row.assignment_id != assignment.pk:
                raise PermissionDenied
            if request.method == "GET":
                return JsonResponse(runtime.serialize(row))
        if request.content_type != "application/json" or len(request.body) > 2048:
            raise ValidationError("Invalid request")
        body = json.loads(request.body)
        if not isinstance(body, dict):
            raise ValueError
        if call_id is None and set(body) == {"mode"}:
            row = outreach.invite(
                request.user, member_id, body["mode"], request.headers.get("Idempotency-Key")
            )
        elif call_id and set(body) == {"action"} and body["action"] in {"cancel", "hangup"}:
            row = outreach.act(request.user, call_id, body["action"])
            if row.ended:
                async_to_sync(runtime.stop_private)(call_id)
        elif call_id and set(body) == {"action"} and body["action"] in {"join", "check"}:
            return JsonResponse(
                async_to_sync(runtime.media_action)(request.user, call_id, body["action"])
            )
        else:
            raise ValueError
        return JsonResponse(runtime.serialize(row))
    except PermissionDenied:
        return JsonResponse({"detail": "Unavailable."}, status=403)
    except (ValueError, TypeError, ValidationError):
        return JsonResponse({"detail": "Check the call request."}, status=400)
    except outreach.CallConflict:
        return JsonResponse({"detail": "Call state changed."}, status=409)
    except (ImproperlyConfigured, TwirpError, OSError):
        return JsonResponse({"detail": "Calling is temporarily unavailable."}, status=503)


urlpatterns = [
    path("<uuid:member_id>/recordings/", recordings.library, name="private_call_recordings"),
    path(
        "<uuid:member_id>/recordings/<uuid:call_id>/audio/",
        recordings.audio,
        name="private_call_audio",
    ),
    path("<uuid:member_id>/", calls, name="provider_outreach"),
    path("<uuid:member_id>/<uuid:call_id>/", calls, name="provider_outreach_detail"),
]
