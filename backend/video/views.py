import sys
from datetime import datetime, timedelta

from django.conf import settings
from django.db import connection, transaction
from django.db.models import Case, CharField, Exists, OuterRef, Q, Subquery, UUIDField, Value, When
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from community import policy
from core.audit import record_event
from core.idempotency import idempotent

from . import provider, services, webhooks
from .exceptions import VideoConflict
from .models import VideoAdmission, VideoRoom
from .serializers import (
    ActiveParticipantSerializer,
    AdmissionSerializer,
    CapabilitiesSerializer,
    CredentialSerializer,
    EmptySerializer,
    HostActionSerializer,
    HostAdmissionSerializer,
    RoomSerializer,
    SpeakerRequestSerializer,
    WebhookResponseSerializer,
)

IDEMPOTENCY_HEADER = OpenApiParameter(
    "Idempotency-Key", str, OpenApiParameter.HEADER, required=True
)


class CapabilitiesView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=CapabilitiesSerializer)
    def get(self, request):
        # No session roster, account data, URLs or credentials are exposed here.
        return Response(provider.capabilities())


class RoomView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=RoomSerializer)
    def get(self, request, session_id):
        session = get_object_or_404(services._session_model(), pk=session_id)
        services._eligibility(
            request.user,
            session,
            host=services._is_host(request.user, session_id),
            require_registration=session.media_mode != "audio",
        )
        room = get_object_or_404(VideoRoom.objects.select_related("session"), session=session)
        return Response(RoomSerializer(room).data)


class ProvisionRoomView(APIView):
    permission_classes = [IsAuthenticated]

    def check_idempotency_access(self, request, session_id):
        services.require_host(request.user, session_id)

    @extend_schema(
        request=EmptySerializer, responses={202: RoomSerializer}, parameters=[IDEMPOTENCY_HEADER]
    )
    @idempotent("video.room.provision")
    def post(self, request, session_id):
        serializer = EmptySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(
            RoomSerializer(services.provision_room(actor=request.user, session_id=session_id)).data,
            status=202,
        )


class RequestAdmissionView(APIView):
    permission_classes = [IsAuthenticated]

    def check_idempotency_access(self, request, session_id):
        session = get_object_or_404(services._session_model(), pk=session_id)
        services._eligibility(
            request.user,
            session,
            host=services._is_host(request.user, session_id),
            require_registration=session.media_mode != "audio",
        )
        services._live(session)

    @extend_schema(
        request=EmptySerializer,
        responses={200: AdmissionSerializer, 201: AdmissionSerializer},
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("video.admission.request")
    def post(self, request, session_id):
        serializer = EmptySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        admission, created = services.request_admission(actor=request.user, session_id=session_id)
        return Response(AdmissionSerializer(admission).data, status=201 if created else 200)


class OwnAdmissionView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = AdmissionSerializer
    http_method_names = ["get", "head", "options"]

    def get_queryset(self):
        return VideoAdmission.objects.filter(user=self.request.user).select_related("session")

    def retrieve(self, request, *args, **kwargs):
        admission = services.read_own_admission(actor=request.user, admission_id=kwargs["pk"])
        return Response(self.get_serializer(admission).data)


class CredentialsView(APIView):
    permission_classes = [IsAuthenticated]

    def check_idempotency_access(self, request, pk):
        self.admission = services.check_admission_access(request.user, pk, credentials=True)

    def validate_idempotency_replay(self, request, data):
        try:
            expires = datetime.fromisoformat(data["expires_at"])
            valid = (
                data["admission_id"] == str(self.admission.pk)
                and data["admission_version"] == self.admission.version
                and data["media_mode"] == self.admission.session.media_mode
                and expires > timezone.now() + timedelta(seconds=5)
            )
        except (ValueError, KeyError, TypeError):
            valid = False
        if not valid:
            raise VideoConflict("Cached credentials changed or expired. Request fresh credentials.")

    @extend_schema(
        request=EmptySerializer, responses=CredentialSerializer, parameters=[IDEMPOTENCY_HEADER]
    )
    def post(self, request, pk):
        serializer = EmptySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.regional_url = None
        # Discover outside the admission transaction. The locked checks below
        # remain authoritative, and retries return the original grant and hint.
        if settings.SPACES_REGIONAL_DISCOVERY_ENABLED and not connection.in_atomic_block:
            with transaction.atomic():
                admission = services.check_admission_access(request.user, pk, credentials=True)
                audio = admission.session.media_mode == "audio"
            if audio:
                self.regional_url = provider.audio_regional_url(
                    mac_web_worker=(
                        sys.platform == "darwin"
                        and request.META.get("SERVER_SOFTWARE", "").lower().startswith("gunicorn")
                    )
                )
        return self._issue(request, pk=pk)

    @idempotent("video.credentials.issue", max_replay_age_seconds=60)
    def _issue(self, request, pk):
        credentials = services.issue_credentials(actor=request.user, admission_id=pk)
        if self.regional_url:
            credentials["regional_url"] = self.regional_url
        return Response(credentials)


class LeaveAdmissionView(APIView):
    permission_classes = [IsAuthenticated]

    def check_idempotency_access(self, request, pk):
        get_object_or_404(VideoAdmission.objects.only("id"), pk=pk, user=request.user)

    @extend_schema(
        request=EmptySerializer,
        responses={202: AdmissionSerializer},
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("video.admission.leave")
    def post(self, request, pk):
        serializer = EmptySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(
            AdmissionSerializer(services.leave_admission(actor=request.user, admission_id=pk)).data,
            status=202,
        )


class HostActionView(APIView):
    permission_classes = [IsAuthenticated]

    def check_idempotency_access(self, request, pk):
        reference = get_object_or_404(VideoAdmission.objects.only("session_id"), pk=pk)
        services.require_host(request.user, reference.session_id)

    @extend_schema(
        request=HostActionSerializer,
        responses={202: HostAdmissionSerializer},
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("video.admission.host_action")
    def post(self, request, pk):
        serializer = HostActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        admission = services.host_action(
            actor=request.user, admission_id=pk, **serializer.validated_data
        )
        return Response(HostAdmissionSerializer(admission).data, status=202)


class SpeakerRequestView(APIView):
    permission_classes = [IsAuthenticated]

    def check_idempotency_access(self, request, pk):
        self.admission = services.check_admission_access(request.user, pk)

    def validate_idempotency_replay(self, request, data):
        if data.get("version") != self.admission.version:
            raise VideoConflict("The speaker request changed. Refresh the admission state.")

    @extend_schema(
        request=SpeakerRequestSerializer,
        responses=AdmissionSerializer,
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("video.speaker.request")
    def post(self, request, pk):
        serializer = SpeakerRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        admission = services.request_speaker(
            actor=request.user, admission_id=pk, **serializer.validated_data
        )
        return Response(AdmissionSerializer(admission).data)


class HostRosterView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = HostAdmissionSerializer
    http_method_names = ["get", "head", "options"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return VideoAdmission.objects.none()
        services.require_host(self.request.user, self.kwargs["session_id"])
        return VideoAdmission.objects.filter(session_id=self.kwargs["session_id"]).select_related(
            "session"
        )

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(
            request.user,
            "video.host.roster_read",
            request.user,
            {"session_id": str(kwargs["session_id"])},
        )
        return response


class ActiveParticipantsView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ActiveParticipantSerializer
    http_method_names = ["get", "head", "options"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return VideoAdmission.objects.none()
        from community.models import (
            CommunityModerator,
            CommunityParticipation,
            CommunityProfile,
            CommunityRestriction,
        )
        from enrollment.models import Enrollment

        session = get_object_or_404(services._session_model(), pk=self.kwargs["session_id"])
        services._eligibility(
            self.request.user,
            session,
            host=services._is_host(self.request.user, session.pk),
            require_registration=session.media_mode != "audio",
        )
        services._live(session)
        provider.configuration()
        confirmed = Q(status="admitted") | Q(status="admit_pending", admitted_at__isnull=False)
        if (
            session.media_mode != "audio"
            and not VideoAdmission.objects.filter(
                confirmed, session=session, user=self.request.user
            ).exists()
        ):
            raise VideoConflict("Join and receive host admission before viewing live participants.")
        approved = Enrollment.objects.filter(member_id=OuterRef("user_id"), status="approved")
        suspended = CommunityRestriction.objects.filter(
            user_id=OuterRef("user_id"), is_suspended=True
        ).filter(Q(suspended_until__isnull=True) | Q(suspended_until__gt=timezone.now()))
        moderator = CommunityModerator.objects.filter(
            user_id=OuterRef("user_id"),
            is_active=True,
            user__role__in=["care", "clinical", "admin"],
        )
        profiles = CommunityProfile.objects.filter(user_id=OuterRef("user_id")).values(
            "display_name"
        )[:1]
        opted_out = CommunityParticipation.objects.filter(
            user_id=OuterRef("user_id"), is_active=False
        )
        from community_sessions.models import SessionRegistration

        removed = SessionRegistration.objects.filter(
            session=session, member_id=OuterRef("user_id"), status="removed"
        )
        members = Q(
            is_host=False, user__role="member", suspended=False, opted_out=False, removed=False
        )
        if session.media_mode != "audio":
            members &= Q(approved=True)
        return (
            VideoAdmission.objects.filter(
                confirmed,
                session=session,
                user__is_active=True,
                user__email_verified_at__isnull=False,
            )
            .exclude(user_id__in=policy.blocked_member_ids(self.request.user))
            .annotate(
                session_media_mode=Value(session.media_mode, output_field=CharField()),
                approved=Exists(approved),
                suspended=Exists(suspended),
                moderator=Exists(moderator),
                opted_out=Exists(opted_out),
                removed=Exists(removed),
            )
            .filter(members | Q(is_host=True, moderator=True))
            .annotate(
                member_id=Case(
                    When(is_host=False, then="user_id"),
                    default=Value(None),
                    output_field=UUIDField(),
                ),
                display_name=Case(
                    When(is_host=True, then=Value("Host")),
                    default=Coalesce(Subquery(profiles), Value("Member")),
                    output_field=CharField(),
                ),
            )
            .only("id", "identity", "user_id", "is_host", "is_speaker", "status", "created_at")
        )

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(
            request.user,
            "video.live_participants.read",
            request.user,
            {"session_id": str(kwargs["session_id"])},
        )
        return response


class LiveKitWebhookView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = []  # Signature authentication and edge limits protect this route.

    def get_authenticate_header(self, request):
        return "Bearer"

    @extend_schema(request=None, responses=WebhookResponseSerializer, auth=[])
    def post(self, request):
        data, event_at = webhooks.verify_webhook(
            request.body, request.headers.get("Authorization", "")
        )
        webhooks.apply_webhook(data, event_at)
        return Response({"accepted": True}, status=status.HTTP_200_OK)
