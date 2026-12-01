from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.audit import record_event
from core.idempotency import idempotent
from core.permissions import IsMember

from . import privacy
from .models import AccountClosureEvent, AccountClosureRequest
from .privacy_serializers import (
    ClosureActionSerializer,
    ClosureDetailSerializer,
    ClosureEventSerializer,
    ClosureSummarySerializer,
    CreateClosureRequestSerializer,
    StaffClosureDetailSerializer,
    StaffClosureSummarySerializer,
)

KEY_HEADER = OpenApiParameter("Idempotency-Key", str, OpenApiParameter.HEADER, required=True)


class ClosureRequestListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsMember]
    serializer_class = ClosureSummarySerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return AccountClosureRequest.objects.none()
        return AccountClosureRequest.objects.filter(member=self.request.user).defer(
            "reason_ciphertext", "result_ciphertext", "payload_digest"
        )

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "account.closure.list_read", request.user)
        return response

    @extend_schema(
        request=CreateClosureRequestSerializer,
        responses={200: ClosureDetailSerializer, 201: ClosureDetailSerializer},
        parameters=[KEY_HEADER],
    )
    @idempotent("accounts.closure.create")
    def post(self, request):
        serializer = CreateClosureRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        row, created = privacy.create_request(actor=request.user, **serializer.validated_data)
        return Response(ClosureDetailSerializer(row).data, status=201 if created else 200)


class ClosureRequestDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated, IsMember]
    serializer_class = ClosureDetailSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return AccountClosureRequest.objects.none()
        return AccountClosureRequest.objects.filter(member=self.request.user)

    def retrieve(self, request, *args, **kwargs):
        row = self.get_object()
        record_event(request.user, "account.closure.detail_read", row)
        return Response(self.get_serializer(row).data)


class AdminClosureMixin:
    permission_classes = [IsAuthenticated]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        privacy.require_admin(request.user)

    def check_idempotency_access(self, request, *args, **kwargs):
        privacy.require_admin(request.user)
        get_object_or_404(AccountClosureRequest.objects.only("pk"), pk=kwargs["pk"])


class StaffClosureListView(AdminClosureMixin, generics.ListAPIView):
    serializer_class = StaffClosureSummarySerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return AccountClosureRequest.objects.none()
        rows = AccountClosureRequest.objects.defer(
            "reason_ciphertext", "result_ciphertext", "payload_digest"
        )
        status = self.request.query_params.get("status")
        if status is not None:
            if status not in AccountClosureRequest.Status.values:
                raise ValidationError({"status": "Choose a valid closure request status."})
            rows = rows.filter(status=status)
        return rows

    @extend_schema(
        parameters=[OpenApiParameter("status", str, enum=AccountClosureRequest.Status.values)]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "account.closure.admin_list_read", request.user)
        return response


class StaffClosureDetailView(AdminClosureMixin, generics.RetrieveAPIView):
    serializer_class = StaffClosureDetailSerializer
    queryset = AccountClosureRequest.objects.all()

    def retrieve(self, request, *args, **kwargs):
        row = self.get_object()
        record_event(request.user, "account.closure.admin_detail_read", row)
        return Response(self.get_serializer(row).data)


class StaffClosureHistoryView(AdminClosureMixin, generics.ListAPIView):
    serializer_class = ClosureEventSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return AccountClosureEvent.objects.none()
        self.source = get_object_or_404(AccountClosureRequest, pk=self.kwargs["pk"])
        return AccountClosureEvent.objects.filter(request=self.source)

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "account.closure.admin_history_read", self.source)
        return response


class StaffClosureActionView(AdminClosureMixin, APIView):
    @extend_schema(
        request=ClosureActionSerializer,
        responses=StaffClosureDetailSerializer,
        parameters=[KEY_HEADER],
    )
    @idempotent("accounts.closure.action")
    def post(self, request, pk):
        serializer = ClosureActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        row = privacy.review_request(actor=request.user, request_id=pk, **serializer.validated_data)
        return Response(StaffClosureDetailSerializer(row).data)
