"""Member endpoints use the same bearer authentication as the MotherWell iPhone app."""

from asgiref.sync import async_to_sync
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.dateparse import parse_datetime
from django.utils.module_loading import import_string
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from livekit.api import TwirpError
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from community_sessions.models import CommunitySession

from . import outreach, replays, runtime


class PrivateOfferSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    mode = serializers.ChoiceField(choices=CommunitySession.MediaMode.choices)
    state = serializers.CharField()
    expires_at = serializers.DateTimeField()


class IncomingCallSerializer(serializers.Serializer):
    call = PrivateOfferSerializer(allow_null=True)


class CallDeviceRegistrationInput(serializers.Serializer):
    token = serializers.RegexField(r"\A[0-9a-fA-F]{64}\Z")


class CallDeviceRegistrationSerializer(serializers.Serializer):
    device_id = serializers.UUIDField()
    registration = serializers.UUIDField()


class PrivateCallActionInput(serializers.Serializer):
    action = serializers.ChoiceField(
        choices=["notice", "heard", "join", "check", "accept", "decline", "hangup"]
    )


class PrivateCallActionResultSerializer(serializers.Serializer):
    state = serializers.CharField()
    id = serializers.UUIDField(required=False, help_text="Present for an offer action.")
    mode = serializers.ChoiceField(choices=CommunitySession.MediaMode.choices, required=False)
    expires_at = serializers.DateTimeField(required=False)
    url = serializers.CharField(required=False, help_text="WebSocket URL for a ready join.")
    token = serializers.CharField(required=False, help_text="Short-lived grant for a ready join.")
    regional_url = serializers.CharField(required=False)
    media_addresses = serializers.ListField(child=serializers.IPAddressField(), required=False)


class SpaceReplayItemSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    title = serializers.CharField()
    size_bytes = serializers.IntegerField(min_value=0)
    duration_seconds = serializers.IntegerField(min_value=0)
    completed_at = serializers.DateTimeField()


class SpaceReplayCursorSerializer(serializers.Serializer):
    before = serializers.DateTimeField()
    id = serializers.UUIDField()


class SpaceReplayListSerializer(serializers.Serializer):
    results = SpaceReplayItemSerializer(many=True)
    next = SpaceReplayCursorSerializer(allow_null=True)


class SpaceReplayPlaybackSerializer(serializers.Serializer):
    url = serializers.CharField(help_text="A temporary storage URL or an authenticated API path.")
    expires_in = serializers.IntegerField(required=False, min_value=1)
    requires_authentication = serializers.BooleanField(required=False)


def site():
    return import_string(settings.MOTHERWELL_CONTINUITY_SITE)()


class MemberBase(APIView):
    """Authentication classes are bound by urls.py using the existing account service."""

    def finalize_response(self, request, response, *args, **kwargs):
        result = super().finalize_response(request, response, *args, **kwargs)
        result["Cache-Control"] = "private, no-store"
        return result

    def handle_exception(self, exc):
        if isinstance(exc, (outreach.CallConflict, replays.ReplayConflict)):
            return Response({"detail": "Call or recording state has changed."}, status=409)
        if isinstance(exc, DjangoValidationError):
            exc = ValidationError("Check your request.")
        if isinstance(exc, (ImproperlyConfigured, TwirpError, OSError)):
            return Response({"detail": "Calling is temporarily unavailable."}, status=503)
        return super().handle_exception(exc)


class Incoming(MemberBase):
    @extend_schema(responses=IncomingCallSerializer)
    def get(self, request):
        row = outreach.incoming(request.user)
        return Response({"call": runtime.serialize(row) if row else None})


class Device(MemberBase):
    @extend_schema(
        request=CallDeviceRegistrationInput, responses={200: CallDeviceRegistrationSerializer}
    )
    def post(self, request):
        if set(request.data) != {"token"}:
            raise ValidationError()
        row = outreach.register_device(request.user, request.data["token"], seal=site().seal_token)
        return Response({"device_id": str(row.pk), "registration": str(row.binding)})

    @extend_schema(
        description="Unregister a device. Supply its UUID as `device_id` in the JSON request body.",
        responses={204: None},
    )
    def delete(self, request):
        outreach.unregister_device(request.user, request.data.get("device_id"))
        return Response(status=204)


class MemberCall(MemberBase):
    @extend_schema(responses=PrivateOfferSerializer)
    def get(self, request, call_id):
        return Response(runtime.serialize(outreach.act(request.user, call_id, "read")))

    @extend_schema(request=PrivateCallActionInput, responses=PrivateCallActionResultSerializer)
    def post(self, request, call_id):
        if set(request.data) != {"action"}:
            raise ValidationError()
        action = request.data["action"]
        if action in {"notice", "heard", "join", "check"}:
            return Response(async_to_sync(runtime.media_action)(request.user, call_id, action))
        if action not in {"accept", "decline", "hangup"}:
            raise ValidationError()
        row = outreach.act(request.user, call_id, action)
        if row.ended:
            if action == "hangup":
                runtime.log_member_call_stage("hangup accepted")
            async_to_sync(runtime.stop_private)(call_id)
        return Response(runtime.serialize(row))


class ReplayList(MemberBase):
    @extend_schema(
        parameters=[
            OpenApiParameter(
                "before", OpenApiTypes.DATETIME, description="Use with the cursor ID."
            ),
            OpenApiParameter("id", OpenApiTypes.UUID, description="Use with the cursor timestamp."),
        ],
        responses=SpaceReplayListSerializer,
    )
    def get(self, request):
        before = None
        if request.query_params.get("before") or request.query_params.get("id"):
            try:
                before = (
                    parse_datetime(request.query_params["before"]),
                    request.query_params["id"],
                )
                if before[0] is None or before[0].utcoffset() is None:
                    raise ValueError
                from uuid import UUID

                UUID(before[1])
            except (KeyError, TypeError, ValueError, OverflowError):
                raise ValidationError("Invalid page cursor.") from None
        rows, more = replays.list_for(
            request.user, site().eligible_completed_sessions, before=before
        )
        return Response(
            {
                "results": rows,
                "next": {"before": more[0].isoformat(), "id": str(more[1])} if more else None,
            }
        )


class Play(MemberBase):
    @extend_schema(
        parameters=[OpenApiParameter("Range", str, OpenApiParameter.HEADER)],
        responses={
            (200, "audio/mp4"): OpenApiTypes.BINARY,
            (206, "audio/mp4"): OpenApiTypes.BINARY,
            416: None,
        },
    )
    def get(self, request, session_id):
        from django.http import HttpResponse, StreamingHttpResponse

        from .recordings import byte_range

        hooks = site()
        row = replays.playable_replay(request.user, session_id, hooks.eligible_completed_sessions)
        size = row.bytes_stored
        requested = request.headers.get("Range")
        try:
            start, end = byte_range(requested, size)
        except ValueError:
            return HttpResponse(status=416, headers={"Content-Range": f"bytes */{size}"})
        headers = {"Accept-Ranges": "bytes", "Content-Length": str(end - start + 1)}
        if requested:
            headers["Content-Range"] = f"bytes {start}-{end}/{size}"
        storage = hooks.replay_storage()
        stream = (
            () if request.method == "HEAD" else storage.read_range(row.object_key, size, start, end)
        )
        return StreamingHttpResponse(
            stream, content_type="audio/mp4", status=206 if requested else 200, headers=headers
        )

    @extend_schema(request=None, responses=SpaceReplayPlaybackSerializer)
    def post(self, request, session_id):
        if request.data:
            raise ValidationError()
        hooks = site()
        return Response(
            replays.playback(
                request.user,
                session_id,
                eligible_completed_sessions=hooks.eligible_completed_sessions,
                storage=hooks.replay_storage(),
            )
        )
