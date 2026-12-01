from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import generics, serializers, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from community.policy import require_audio_member, require_member, require_moderator
from core.audit import record_event
from core.idempotency import idempotent

from . import services
from .models import CommunitySession, RegistrationEvent, SessionEvent, SessionRegistration
from .pagination import SchedulePagination
from .serializers import (
    CommunitySessionSerializer,
    CreateSessionSerializer,
    ModerateRegistrationSerializer,
    RegistrationActionSerializer,
    RegistrationEventSerializer,
    SessionActionSerializer,
    SessionDetailSerializer,
    SessionEventSerializer,
    SessionRegistrationSerializer,
    StaffRegistrationSerializer,
    StaffSessionDetailSerializer,
)

IDEMPOTENCY_HEADER = OpenApiParameter(
    "Idempotency-Key", str, OpenApiParameter.HEADER, required=True
)


class MemberAccessMixin:
    permission_classes = [IsAuthenticated]

    def member_access(self, request, **kwargs):
        if "pk" in kwargs:
            session = get_object_or_404(
                CommunitySession.objects.only("media_mode"), pk=kwargs["pk"]
            )
            audio = session.media_mode == CommunitySession.MediaMode.AUDIO
        else:
            audio = request.query_params.get("media_mode") == "audio"
        return require_audio_member(request.user) if audio else require_member(request.user)

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        request.user = self.member_access(request, **kwargs)

    def check_idempotency_access(self, request, *args, **kwargs):
        self.member_access(request, **kwargs)


class ModeratorAccessMixin:
    permission_classes = [IsAuthenticated]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        request.user = require_moderator(request.user)

    def check_idempotency_access(self, request, *args, **kwargs):
        require_moderator(request.user)


class MemberSessionListView(MemberAccessMixin, generics.ListAPIView):
    serializer_class = CommunitySessionSerializer
    pagination_class = SchedulePagination

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return CommunitySession.objects.none()
        scope = self.request.query_params.get("scope", "upcoming")
        if scope not in {"upcoming", "mine"}:
            raise ValidationError({"scope": "Use upcoming or mine."})
        mode = self.request.query_params.get("media_mode")
        if mode is not None and mode not in CommunitySession.MediaMode.values:
            raise ValidationError({"media_mode": "Choose audio or video."})
        query = services.member_sessions(self.request.user, mine=scope == "mine")
        if mode is not None:
            query = query.filter(media_mode=mode)
        return query.defer("description_ciphertext", "payload_digest")

    @extend_schema(
        parameters=[
            OpenApiParameter("scope", str, enum=["upcoming", "mine"]),
            OpenApiParameter("media_mode", str, enum=["audio", "video"]),
        ]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "community.sessions.list_read", request.user)
        return response


class MemberSessionRevisionView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        responses=inline_serializer(
            name="MemberSessionRevisions",
            fields={
                "audio": serializers.CharField(allow_null=True, max_length=64),
                "video": serializers.CharField(allow_null=True, max_length=64),
            },
        ),
    )
    def get(self, request):
        modes = {
            CommunitySession.MediaMode.AUDIO: require_audio_member,
            CommunitySession.MediaMode.VIDEO: require_member,
        }
        allowed = []
        for mode, require_access in modes.items():
            try:
                require_access(request.user)
            except PermissionDenied:
                continue
            allowed.append(mode)
        revisions = services.member_session_revisions(allowed)
        return Response(
            {mode: revisions.get(mode) for mode in modes},
            headers={"Cache-Control": "private, no-store"},
        )


class MemberSessionDetailView(MemberAccessMixin, generics.RetrieveAPIView):
    serializer_class = SessionDetailSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return CommunitySession.objects.none()
        return services.annotate_sessions(
            CommunitySession.objects.exclude(status=CommunitySession.Status.DRAFT),
            self.request.user.pk,
        )

    def retrieve(self, request, *args, **kwargs):
        session = self.get_object()
        record_event(request.user, "community.session.detail_read", session)
        return Response(self.get_serializer(session).data)


class MemberRegistrationView(MemberAccessMixin, APIView):
    @extend_schema(
        request=RegistrationActionSerializer,
        responses=SessionRegistrationSerializer,
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("community.session.registration")
    def post(self, request, pk):
        serializer = RegistrationActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        row = services.registration_action(
            actor=request.user, session_id=pk, **serializer.validated_data
        )
        return Response(SessionRegistrationSerializer(row).data)


class StaffSessionListCreateView(ModeratorAccessMixin, generics.ListAPIView):
    serializer_class = StaffSessionDetailSerializer
    pagination_class = SchedulePagination

    def get_queryset(self):
        query = services.staff_sessions()
        value = self.request.query_params.get("status")
        if value is not None:
            if value not in CommunitySession.Status.values:
                raise ValidationError({"status": "Invalid session status."})
            query = query.filter(status=value)
        return query

    @extend_schema(
        parameters=[OpenApiParameter("status", str, enum=CommunitySession.Status.values)]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "community.sessions.staff_list_read", request.user)
        return response

    @extend_schema(
        request=CreateSessionSerializer,
        responses={200: StaffSessionDetailSerializer, 201: StaffSessionDetailSerializer},
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("community.session.create")
    def post(self, request):
        serializer = CreateSessionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        session, created = services.create_session(actor=request.user, **serializer.validated_data)
        instance = services.staff_sessions().get(pk=session.pk)
        return Response(
            StaffSessionDetailSerializer(instance).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class StaffSessionDetailView(ModeratorAccessMixin, generics.RetrieveAPIView):
    serializer_class = StaffSessionDetailSerializer
    queryset = CommunitySession.objects.none()

    def get_queryset(self):
        return services.staff_sessions()

    def retrieve(self, request, *args, **kwargs):
        session = self.get_object()
        record_event(request.user, "community.session.staff_detail_read", session)
        return Response(self.get_serializer(session).data)


class StaffSessionActionView(ModeratorAccessMixin, APIView):
    @extend_schema(
        request=SessionActionSerializer,
        responses=StaffSessionDetailSerializer,
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("community.session.action")
    def post(self, request, pk):
        serializer = SessionActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        session = services.act_on_session(
            actor=request.user, session_id=pk, **serializer.validated_data
        )
        return Response(
            StaffSessionDetailSerializer(services.staff_sessions().get(pk=session.pk)).data
        )


class StaffRegistrationListView(ModeratorAccessMixin, generics.ListAPIView):
    serializer_class = StaffRegistrationSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return SessionRegistration.objects.none()
        self.session = get_object_or_404(CommunitySession.objects.only("id"), pk=self.kwargs["pk"])
        query = SessionRegistration.objects.filter(session=self.session)
        value = self.request.query_params.get("status")
        if value is not None:
            if value not in SessionRegistration.Status.values:
                raise ValidationError({"status": "Invalid registration state."})
            query = query.filter(status=value)
        return query

    @extend_schema(
        parameters=[OpenApiParameter("status", str, enum=SessionRegistration.Status.values)]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "community.session.roster_read", self.session)
        return response


class StaffRegistrationActionView(ModeratorAccessMixin, APIView):
    @extend_schema(
        request=ModerateRegistrationSerializer,
        responses=StaffRegistrationSerializer,
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("community.session.registration_moderate")
    def post(self, request, pk, registration_id):
        serializer = ModerateRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        row = services.moderate_registration(
            actor=request.user,
            session_id=pk,
            registration_id=registration_id,
            **serializer.validated_data,
        )
        return Response(StaffRegistrationSerializer(row).data)


class StaffSessionHistoryView(ModeratorAccessMixin, generics.ListAPIView):
    serializer_class = SessionEventSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return SessionEvent.objects.none()
        self.session = get_object_or_404(CommunitySession.objects.only("id"), pk=self.kwargs["pk"])
        return SessionEvent.objects.filter(session=self.session)

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "community.session.history_read", self.session)
        return response


class StaffRegistrationHistoryView(ModeratorAccessMixin, generics.ListAPIView):
    serializer_class = RegistrationEventSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return RegistrationEvent.objects.none()
        row = get_object_or_404(
            SessionRegistration.objects.only("id"),
            pk=self.kwargs["registration_id"],
            session_id=self.kwargs["pk"],
        )
        self.registration = row
        return RegistrationEvent.objects.filter(registration=row)

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "community.registration.history_read", self.registration)
        return response
