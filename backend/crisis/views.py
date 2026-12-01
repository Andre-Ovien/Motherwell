from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.audit import record_event
from core.idempotency import idempotent
from core.permissions import IsCareStaff, IsMember

from . import services
from .models import Concern, ConcernEvent
from .serializers import (
    ConcernActionSerializer,
    ConcernEventSerializer,
    CreateConcernSerializer,
    MemberConcernDetailSerializer,
    MemberConcernSerializer,
    StaffConcernDetailSerializer,
    StaffConcernSerializer,
)

IDEMPOTENCY_HEADER = OpenApiParameter(
    "Idempotency-Key",
    str,
    OpenApiParameter.HEADER,
    required=True,
    description="Unique 8-200 printable ASCII key per intended write.",
)


def _queue(actor, params):
    queryset = services.visible_concerns(actor)
    for field, choices in (
        ("status", Concern.Status.values),
        ("priority", Concern.Priority.values),
        ("origin", Concern.Origin.values),
    ):
        value = params.get(field)
        if value is not None:
            if value not in choices:
                raise ValidationError({field: "Invalid filter value."})
            queryset = queryset.filter(**{field: value})
    from rest_framework.fields import UUIDField

    for parameter, column in (
        ("assigned_to", "assigned_to_id"),
        ("member", "member_id"),
        ("source_checkin", "source_checkin_id"),
        ("source_conversation", "source_conversation_id"),
    ):
        value = params.get(parameter)
        if value is not None:
            queryset = queryset.filter(**{column: UUIDField().run_validation(value)})
    # Summary serializers access scalar identifiers only, not encrypted reports.
    return queryset.defer("report_ciphertext", "payload_digest")


class MemberConcernListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated, IsMember]
    serializer_class = MemberConcernSerializer
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        return services.visible_concerns(self.request.user).defer(
            "report_ciphertext", "payload_digest"
        )

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "crisis.member.list_read", request.user)
        return response

    @extend_schema(
        request=CreateConcernSerializer,
        responses={200: MemberConcernSerializer, 201: MemberConcernSerializer},
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("crisis.concern.create")
    def post(self, request, *args, **kwargs):
        serializer = CreateConcernSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        concern, created = services.create_member_concern(
            actor=request.user, **serializer.validated_data
        )
        return Response(
            MemberConcernSerializer(concern).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class MemberConcernDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated, IsMember]
    serializer_class = MemberConcernDetailSerializer
    http_method_names = ["get", "head", "options"]

    def get_queryset(self):
        return services.visible_concerns(self.request.user)

    def retrieve(self, request, *args, **kwargs):
        concern = self.get_object()
        record_event(request.user, "crisis.member.detail_read", concern)
        return Response(self.get_serializer(concern).data)


class StaffConcernListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsCareStaff]
    serializer_class = StaffConcernSerializer
    http_method_names = ["get", "head", "options"]

    def get_queryset(self):
        return _queue(self.request.user, self.request.query_params)

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "crisis.staff.queue_read", request.user)
        return response


class StaffConcernDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated, IsCareStaff]
    serializer_class = StaffConcernDetailSerializer
    http_method_names = ["get", "head", "options"]

    def get_queryset(self):
        return services.visible_concerns(self.request.user)

    def retrieve(self, request, *args, **kwargs):
        concern = self.get_object()
        record_event(request.user, "crisis.staff.detail_read", concern)
        return Response(self.get_serializer(concern).data)


class StaffConcernActionView(generics.GenericAPIView):
    permission_classes = [IsAuthenticated, IsCareStaff]
    serializer_class = ConcernActionSerializer
    http_method_names = ["post", "options"]

    def check_idempotency_access(self, request, *args, **kwargs):
        services.lock_staff_access(request.user, kwargs["pk"])

    @extend_schema(
        request=ConcernActionSerializer,
        responses=StaffConcernSerializer,
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("crisis.concern.action")
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        concern = services.act_on_concern(
            actor=request.user, concern_id=kwargs["pk"], **serializer.validated_data
        )
        return Response(StaffConcernSerializer(concern).data)


class StaffConcernEventsView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsCareStaff]
    serializer_class = ConcernEventSerializer
    http_method_names = ["get", "head", "options"]

    def get_queryset(self):
        self.concern = get_object_or_404(
            services.visible_concerns(self.request.user).only("id"), pk=self.kwargs["pk"]
        )
        return ConcernEvent.objects.filter(concern=self.concern)

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "crisis.staff.history_read", self.concern)
        return response
