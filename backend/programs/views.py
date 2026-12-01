from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.audit import record_event
from core.idempotency import idempotent

from . import services
from .models import Announcement, AnnouncementEvent, ProgramPublication, PublicationEvent
from .policy import require_editor, require_member, visible_announcements
from .serializers import (
    AnnouncementActionSerializer,
    AnnouncementDetailSerializer,
    AnnouncementEventSerializer,
    AnnouncementSummarySerializer,
    CreateAnnouncementSerializer,
    CreatePublicationSerializer,
    MyProgramSerializer,
    ProgramPublicationSerializer,
    ProgramPublicationSummarySerializer,
    PublicationActionSerializer,
    PublicationEventSerializer,
)

IDEMPOTENCY_HEADER = OpenApiParameter(
    "Idempotency-Key", str, OpenApiParameter.HEADER, required=True
)


class MemberAccessMixin:
    permission_classes = [IsAuthenticated]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        request.user = require_member(request.user)


class EditorAccessMixin:
    permission_classes = [IsAuthenticated]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        request.user = require_editor(request.user)

    def check_idempotency_access(self, request, *args, **kwargs):
        require_editor(request.user)


class MyProgramView(MemberAccessMixin, APIView):
    @extend_schema(responses=MyProgramSerializer)
    def get(self, request):
        data = services.my_program(request.user)
        record_event(request.user, "program.summary_read", request.user)
        return Response(MyProgramSerializer(data).data)


class CurrentPublicationView(MemberAccessMixin, APIView):
    @extend_schema(responses=ProgramPublicationSerializer)
    def get(self, request):
        row = get_object_or_404(ProgramPublication, is_current=True, status="published")
        record_event(request.user, "program.publication_read", row)
        return Response(ProgramPublicationSerializer(row).data)


class AnnouncementListView(MemberAccessMixin, generics.ListAPIView):
    serializer_class = AnnouncementSummarySerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Announcement.objects.none()
        return visible_announcements(self.request.user).defer(
            "content_ciphertext", "payload_digest"
        )

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "program.announcements_read", request.user)
        return response


class AnnouncementDetailView(MemberAccessMixin, generics.RetrieveAPIView):
    serializer_class = AnnouncementDetailSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Announcement.objects.none()
        return visible_announcements(self.request.user)

    def retrieve(self, request, *args, **kwargs):
        row = self.get_object()
        record_event(request.user, "program.announcement_read", row)
        return Response(self.get_serializer(row).data)


class StaffListMixin(EditorAccessMixin):
    def get_queryset(self):
        query = self.model.objects.defer("content_ciphertext", "payload_digest")
        status_filter = self.request.query_params.get("status")
        if status_filter is not None:
            if status_filter not in ["draft", "published", "withdrawn"]:
                raise ValidationError({"status": "Invalid program content status."})
            query = query.filter(status=status_filter)
        return query

    @extend_schema(
        parameters=[OpenApiParameter("status", str, enum=["draft", "published", "withdrawn"])]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, f"program.{self.kind}.staff_list_read", request.user)
        return response


class StaffPublicationListView(StaffListMixin, generics.ListAPIView):
    model = ProgramPublication
    kind = "publication"
    serializer_class = ProgramPublicationSummarySerializer

    @extend_schema(
        request=CreatePublicationSerializer,
        responses={200: ProgramPublicationSerializer, 201: ProgramPublicationSerializer},
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("program.publication.create")
    def post(self, request):
        serializer = CreatePublicationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        row, created = services.create_content(
            actor=request.user, kind="publication", **serializer.validated_data
        )
        return Response(
            ProgramPublicationSerializer(row).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class StaffAnnouncementListView(StaffListMixin, generics.ListAPIView):
    model = Announcement
    kind = "announcement"
    serializer_class = AnnouncementSummarySerializer

    @extend_schema(
        request=CreateAnnouncementSerializer,
        responses={200: AnnouncementDetailSerializer, 201: AnnouncementDetailSerializer},
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("program.announcement.create")
    def post(self, request):
        serializer = CreateAnnouncementSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        row, created = services.create_content(
            actor=request.user, kind="announcement", **serializer.validated_data
        )
        return Response(
            AnnouncementDetailSerializer(row).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class StaffPublicationDetailView(EditorAccessMixin, generics.RetrieveAPIView):
    serializer_class = ProgramPublicationSerializer
    queryset = ProgramPublication.objects.all()

    def retrieve(self, request, *args, **kwargs):
        row = self.get_object()
        record_event(request.user, "program.publication.staff_read", row)
        return Response(self.get_serializer(row).data)


class StaffAnnouncementDetailView(EditorAccessMixin, generics.RetrieveAPIView):
    serializer_class = AnnouncementDetailSerializer
    queryset = Announcement.objects.all()

    def retrieve(self, request, *args, **kwargs):
        row = self.get_object()
        record_event(request.user, "program.announcement.staff_read", row)
        return Response(self.get_serializer(row).data)


class StaffPublicationActionView(EditorAccessMixin, APIView):
    @extend_schema(
        request=PublicationActionSerializer,
        responses=ProgramPublicationSerializer,
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("program.publication.action")
    def post(self, request, pk):
        serializer = PublicationActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        row = services.act_on_content(
            actor=request.user, kind="publication", content_id=pk, **serializer.validated_data
        )
        return Response(ProgramPublicationSerializer(row).data)


class StaffAnnouncementActionView(EditorAccessMixin, APIView):
    @extend_schema(
        request=AnnouncementActionSerializer,
        responses=AnnouncementDetailSerializer,
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("program.announcement.action")
    def post(self, request, pk):
        serializer = AnnouncementActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        row = services.act_on_content(
            actor=request.user, kind="announcement", content_id=pk, **serializer.validated_data
        )
        return Response(AnnouncementDetailSerializer(row).data)


class StaffHistoryMixin(EditorAccessMixin):
    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return self.model.objects.none()
        self.target = get_object_or_404(self.parent_model.objects.only("id"), pk=self.kwargs["pk"])
        return self.model.objects.filter(**{self.relation: self.target})

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, f"program.{self.relation}.history_read", self.target)
        return response


class StaffPublicationHistoryView(StaffHistoryMixin, generics.ListAPIView):
    parent_model, model, relation = ProgramPublication, PublicationEvent, "publication"
    serializer_class = PublicationEventSerializer


class StaffAnnouncementHistoryView(StaffHistoryMixin, generics.ListAPIView):
    parent_model, model, relation = Announcement, AnnouncementEvent, "announcement"
    serializer_class = AnnouncementEventSerializer
