from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from core.audit import record_event
from core.idempotency import idempotent
from core.permissions import IsCareStaff, IsMember

from . import services
from .models import CheckIn, CheckInTemplate, ReviewEvent
from .serializers import (
    CheckInDetailSerializer,
    CheckInSummarySerializer,
    ReviewCheckInSerializer,
    ReviewEventSerializer,
    StaffCheckInDetailSerializer,
    StaffCheckInSummarySerializer,
    SubmitCheckInSerializer,
    TemplateSerializer,
)

IDEMPOTENCY_PARAMETER = OpenApiParameter(
    "Idempotency-Key", str, OpenApiParameter.HEADER, required=True
)
SUMMARY_FIELDS = [
    "id",
    "created_at",
    "updated_at",
    "member_id",
    "template_id",
    "submission_id",
    "support_requested",
    "flagged_for_review",
    "is_urgent",
    "review_status",
    "assigned_to_id",
    "reviewed_by_id",
    "reviewed_at",
    "version",
]


class CurrentTemplateView(APIView):
    permission_classes = [IsMember]

    @extend_schema(responses=TemplateSerializer)
    def get(self, request):
        template = get_object_or_404(CheckInTemplate, is_current=True, published_at__isnull=False)
        return Response(TemplateSerializer(template).data)


class CheckInListCreateView(generics.ListAPIView):
    permission_classes = [IsMember]
    serializer_class = CheckInSummarySerializer

    def get_queryset(self):
        return services.visible_check_ins(self.request.user).only(*SUMMARY_FIELDS)

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "wellness.member.history.read", request.user)
        return response

    @extend_schema(
        request=SubmitCheckInSerializer,
        responses={200: CheckInDetailSerializer, 201: CheckInDetailSerializer},
        parameters=[IDEMPOTENCY_PARAMETER],
    )
    @idempotent("wellness.checkin.submit")
    def post(self, request):
        serializer = SubmitCheckInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        check_in, created = services.submit_check_in(
            actor=request.user, **serializer.validated_data
        )
        return Response(
            CheckInDetailSerializer(check_in).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class CheckInDetailView(generics.RetrieveAPIView):
    permission_classes = [IsMember]
    serializer_class = CheckInDetailSerializer

    def get_queryset(self):
        return services.visible_check_ins(self.request.user)

    def retrieve(self, request, *args, **kwargs):
        check_in = self.get_object()
        record_event(request.user, "wellness.member.checkin.read", check_in)
        return Response(self.get_serializer(check_in).data)


class StaffCheckInListView(generics.ListAPIView):
    permission_classes = [IsCareStaff]
    serializer_class = StaffCheckInSummarySerializer

    def get_queryset(self):
        queryset = services.visible_check_ins(self.request.user).only(*SUMMARY_FIELDS)
        review_status = self.request.query_params.get("review_status")
        if review_status is not None:
            if review_status not in CheckIn.ReviewStatus.values:
                raise ValidationError({"review_status": "Unknown review state."})
            queryset = queryset.filter(review_status=review_status)
        for key in ("flagged_for_review", "is_urgent"):
            value = self.request.query_params.get(key)
            if value is not None:
                if value not in {"true", "false"}:
                    raise ValidationError({key: "Use true or false."})
                queryset = queryset.filter(**{key: value == "true"})
        return queryset

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "wellness.staff.queue.read", request.user)
        return response


class StaffCheckInDetailView(generics.RetrieveAPIView):
    permission_classes = [IsCareStaff]
    serializer_class = StaffCheckInDetailSerializer

    def get_queryset(self):
        return services.visible_check_ins(self.request.user)

    def retrieve(self, request, *args, **kwargs):
        check_in = self.get_object()
        record_event(request.user, "wellness.staff.checkin.read", check_in)
        return Response(self.get_serializer(check_in).data)


class StaffReviewView(APIView):
    permission_classes = [IsCareStaff]

    def check_idempotency_access(self, request, *args, **kwargs):
        get_object_or_404(services.visible_check_ins(request.user), pk=kwargs["pk"])

    @extend_schema(
        request=ReviewCheckInSerializer,
        responses=StaffCheckInDetailSerializer,
        parameters=[IDEMPOTENCY_PARAMETER],
    )
    @idempotent("wellness.checkin.review")
    def post(self, request, pk):
        serializer = ReviewCheckInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        check_in = services.review_check_in(
            actor=request.user, check_in_id=pk, **serializer.validated_data
        )
        return Response(StaffCheckInDetailSerializer(check_in).data)


class StaffReviewHistoryView(generics.ListAPIView):
    permission_classes = [IsCareStaff]
    serializer_class = ReviewEventSerializer

    def get_queryset(self):
        self.check_in = get_object_or_404(
            services.visible_check_ins(self.request.user).only("pk"), pk=self.kwargs["pk"]
        )
        return ReviewEvent.objects.filter(check_in=self.check_in)

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "wellness.staff.review.history.read", self.check_in)
        return response
