"""Same-origin audio controls for the assigned Space host in the staff browser."""

import json
from datetime import datetime, timedelta
from hmac import compare_digest
from types import SimpleNamespace
from uuid import UUID

from django.core.exceptions import RequestDataTooBig
from django.db import IntegrityError, OperationalError, transaction
from django.db.models import OuterRef, Subquery, Value
from django.db.models.functions import Coalesce
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from rest_framework.exceptions import (
    APIException,
    AuthenticationFailed,
    PermissionDenied,
    Throttled,
    UnsupportedMediaType,
    ValidationError,
)
from rest_framework.response import Response

from accounts.models import AuthSession, User
from care_continuity.models import SpaceReplay
from community.models import CommunityProfile
from community.policy import policy_lock
from community_sessions.models import CommunitySession
from core.idempotency import idempotent
from core.throttling import APIThrottle
from video import services
from video.exceptions import VideoConflict
from video.models import VideoAdmission, VideoRoom
from video.serializers import AdmissionSerializer, participant_role

from .common import require_staff

MAX_BODY = 2048
HOST_ACTIONS = {"admit", "promote", "demote", "remove"}
ACTIONS = {
    "join": {"action"},
    "credentials": {"action", "admission_id"},
    "leave": {"action", "admission_id"},
    **{action: {"action", "admission_id", "expected_version"} for action in HOST_ACTIONS},
}


class AudioHostThrottle(APIThrottle):
    scope = "staff_audio_host"


def _binding(auth):
    return salted_hmac(
        "motherwell.dashboard.audio-host.browser-session.v1", str(auth.pk), algorithm="sha256"
    ).hexdigest()


def audio_host_context(request, session, *, is_host, mode="audio"):
    now = timezone.now()
    if not (
        is_host
        and session.media_mode == mode
        and session.status == CommunitySession.Status.LIVE
        and session.starts_at <= now < session.ends_at
    ):
        return None
    request.staff_audio_host_page = True
    request.staff_video_host_page = mode == "video"
    return {
        "url": reverse(
            "staff_dashboard:group_video_host" if mode == "video" else "staff_dashboard:audio_host",
            kwargs={"pk": session.pk},
        ),
        "binding": _binding(request.staff_auth),
    }


def _require_browser_binding(request):
    if not getattr(request, "staff_auth", None):
        raise AuthenticationFailed("Sign in to the staff dashboard.")
    require_staff(request)
    supplied = request.headers.get("X-MotherWell-Browser-Binding", "")
    if (
        len(supplied) != 64
        or not supplied.isascii()
        or not compare_digest(supplied, _binding(request.staff_auth))
    ):
        raise AuthenticationFailed("Reload the Space page to continue.")


def _host_session(actor, pk, *, mode="audio", allow_ended=False):
    session = get_object_or_404(
        CommunitySession.objects.select_for_update(),
        pk=pk,
        media_mode=mode,
    )
    services.require_host(actor, session.pk)
    if not allow_ended and not (
        session.status == CommunitySession.Status.LIVE
        and session.starts_at <= timezone.now() < session.ends_at
    ):
        raise VideoConflict("This Space is no longer open for live audio.")
    return session


def _payload(request):
    if request.content_type != "application/json":
        raise UnsupportedMediaType(request.content_type)
    try:
        body = request.body
        if len(body) > MAX_BODY:
            raise RequestDataTooBig
        payload = json.loads(body)
    except (ValueError, UnicodeDecodeError):
        raise ValidationError("Submit a valid audio action.") from None
    if not isinstance(payload, dict):
        raise ValidationError("Submit a valid audio action.")
    action = payload.get("action")
    if not isinstance(action, str) or action not in ACTIONS or set(payload) != ACTIONS[action]:
        raise ValidationError("Submit a supported audio action and its required fields.")
    if "admission_id" in payload:
        try:
            payload["admission_id"] = str(UUID(payload["admission_id"]))
        except (ValueError, AttributeError, TypeError):
            raise ValidationError("Select a Space admission.") from None
    if "expected_version" in payload and (
        type(payload["expected_version"]) is not int
        or not 1 <= payload["expected_version"] <= 2**31 - 2
    ):
        raise ValidationError("Reload the current Space admission before changing it.")
    return payload


@transaction.atomic
def _state(request, pk):
    request.user = get_object_or_404(
        User.objects.select_for_update(no_key=True), pk=request.user.pk
    )
    request.staff_auth = (
        AuthSession.objects.select_for_update()
        .filter(pk=request.staff_auth.pk, user=request.user)
        .first()
    )
    _require_browser_binding(request)
    with policy_lock():
        session = _host_session(request.user, pk, mode=getattr(request, "host_media_mode", "audio"))
        room = VideoRoom.objects.filter(session=session).first()
        own = VideoAdmission.objects.filter(
            session=session, user=request.user, is_host=True, status__in=services.ACTIVE_STATUSES
        ).first()
        if own is not None:
            own = services.read_own_admission(actor=request.user, admission_id=own.pk)
            if own.status not in {
                VideoAdmission.Status.REVOKE_PENDING,
                VideoAdmission.Status.REVOKED,
            } and (
                room is None
                or room.status != VideoRoom.Status.READY
                or own.room_name != room.room_name
            ):
                raise VideoConflict("The live Space room is no longer available.")
        alias = CommunityProfile.objects.filter(user_id=OuterRef("user_id")).values("display_name")
        participants = (
            VideoAdmission.objects.filter(
                session=session,
                status__in=services.ACTIVE_STATUSES,
            )
            .exclude(user=request.user)
            .exclude(participant_sid="")
            .annotate(display_alias=Coalesce(Subquery(alias[:1]), Value("Member")))
            .only(
                "id",
                "status",
                "version",
                "is_host",
                "is_speaker",
                "speaker_requested",
                "participant_sid",
            )
            .order_by("created_at", "pk")[:104]
        )
        state = {
            "admission": AdmissionSerializer(own).data if own else None,
            "admission_connected": bool(own and own.participant_sid),
            "room_status": room.status if room else None,
            "participants": [
                {
                    "id": str(row.pk),
                    "display_name": "Host" if row.is_host else row.display_alias,
                    "version": row.version,
                    "status": row.status,
                    "role": participant_role(row, session.media_mode),
                    "speaker_requested": row.status == "admitted" and row.speaker_requested,
                    "permissions_pending": row.status == "admit_pending",
                    "connected": True,
                    **(
                        {"participant_sid": row.participant_sid}
                        if session.media_mode == "video"
                        else {}
                    ),
                }
                for row in participants
            ],
        }
        if session.media_mode == CommunitySession.MediaMode.VIDEO:
            state["recording"] = bool(
                room
                and room.status == VideoRoom.Status.READY
                and SpaceReplay.objects.filter(
                    session_id=session.pk, room=room.room_name, phase="recording"
                ).exists()
            )
        return state


class _AudioMutation:
    def __init__(self, browser_request):
        self.browser_request = browser_request

    def check_permissions(self, request):
        self.browser_request.user = request.user
        self.browser_request.staff_auth = request.auth
        _require_browser_binding(self.browser_request)

    def check_idempotency_access(self, request, pk):
        action = request.data["action"]
        with policy_lock():
            self.session = _host_session(
                request.user,
                pk,
                mode=getattr(self.browser_request, "host_media_mode", "audio"),
                allow_ended=action == "leave",
            )
            if action == "join":
                return
            admissions = VideoAdmission.objects.select_for_update().filter(session=self.session)
            if action in {"credentials", "leave"}:
                admissions = admissions.filter(user=request.user, is_host=True)
            self.admission = get_object_or_404(admissions, pk=request.data["admission_id"])
            if action == "credentials":
                self.admission = services.check_admission_access(
                    request.user, self.admission.pk, credentials=True
                )
            if (
                action == "admit"
                and self.admission.is_host
                and self.admission.user_id != request.user.pk
            ):
                raise PermissionDenied("A host must connect through their own browser session.")

    def validate_idempotency_replay(self, request, data):
        if request.data["action"] != "credentials":
            return
        credential = data["credentials"]
        expires = datetime.fromisoformat(credential["expires_at"])
        if (
            credential["admission_version"] != self.admission.version
            or self.admission.credential_issued_at is None
            or self.admission.credential_issued_at <= timezone.now() - timedelta(seconds=60)
            or expires <= timezone.now() + timedelta(seconds=5)
        ):
            raise VideoConflict("Space credentials changed or expired. Request fresh credentials.")

    @idempotent("staff.audio_host")
    def post(self, request, pk):
        action = request.data["action"]
        if action == "join":
            room = services.provision_room(actor=request.user, session_id=self.session.pk)
            if room.status != VideoRoom.Status.READY:
                return Response({"admission": None, "room_status": room.status})
            admission, _ = services.request_admission(
                actor=request.user, session_id=self.session.pk
            )
        elif action == "credentials":
            credentials = services.issue_credentials(
                actor=request.user, admission_id=self.admission.pk
            )
            return Response({"credentials": credentials})
        elif action == "leave":
            admission = services.leave_admission(actor=request.user, admission_id=self.admission.pk)
        else:
            admission = services.host_action(
                actor=request.user,
                admission_id=self.admission.pk,
                action=action,
                expected_version=request.data["expected_version"],
            )
        return Response({"admission": AdmissionSerializer(admission).data})


def _error(code, message, status):
    return JsonResponse({"code": code, "message": message}, status=status)


@never_cache
@csrf_protect
@require_http_methods(["GET", "POST"])
def audio_host_api(request, pk):
    try:
        _require_browser_binding(request)
        if not AudioHostThrottle().allow_request(request, None):
            raise Throttled(wait=60)
        if request.GET:
            raise ValidationError("Unexpected Space audio query parameters.")
        if request.method == "GET":
            return JsonResponse(_state(request, pk))
        mutation_request = SimpleNamespace(
            user=request.user,
            auth=request.staff_auth,
            data=_payload(request),
            headers=request.headers,
            method=request.method,
            get_full_path=request.get_full_path,
        )
        response = _AudioMutation(request).post(mutation_request, pk)
        if response.status_code >= 400:
            return _error(
                response.data.get("code", "action_conflict"),
                "The Space action could not be confirmed. Reload before retrying.",
                response.status_code,
            )
        return JsonResponse(response.data, status=response.status_code)
    except Http404:
        return _error("not_found", "This Space or admission is unavailable.", 404)
    except RequestDataTooBig:
        return _error("request_too_large", "The Space request is too large.", 413)
    except APIException as error:
        code = error.get_codes()
        message = error.detail
        return _error(
            code if isinstance(code, str) else "invalid_request",
            message if isinstance(message, str) else "Check the Space action and try again.",
            error.status_code,
        )
    except (IntegrityError, OperationalError):
        return _error("audio_unavailable", "Space audio is temporarily unavailable.", 503)


def group_video_host_api(request, pk):
    request.host_media_mode = "video"
    return audio_host_api(request, pk)
