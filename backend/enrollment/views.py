from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.access import visible_member_ids
from core.audit import record_event
from core.idempotency import idempotent
from core.permissions import IsCareStaff, IsMember

from . import services
from .models import (
    ConsentDocument,
    ConsentReceipt,
    Enrollment,
    EnrollmentQuestionnaire,
    MemberProfile,
)
from .serializers import (
    ConsentDocumentSerializer,
    ConsentDocumentSummarySerializer,
    ConsentReceiptSerializer,
    EnrollmentDetailSerializer,
    EnrollmentSerializer,
    EnrollmentTransitionSerializer,
    MemberProfileSerializer,
    QuestionnaireSerializer,
    SignConsentSerializer,
    SubmitEnrollmentSerializer,
    TransitionEnrollmentSerializer,
)

IDEMPOTENCY_PARAMETER = OpenApiParameter(
    name="Idempotency-Key",
    type=str,
    location=OpenApiParameter.HEADER,
    required=True,
    description="Unique 8-200 character printable ASCII key for this logical mutation.",
)


def visible_enrollments(user, *, with_details=False):
    fields = [
        "id",
        "created_at",
        "updated_at",
        "member_id",
        "status",
        "version",
        "questionnaire_id",
        "submitted_at",
        "approved_at",
        "member__id",
        "member__email",
        "member__first_name",
        "member__last_name",
    ]
    queryset = Enrollment.objects.filter(member_id__in=visible_member_ids(user)).select_related(
        "member"
    )
    if with_details:
        fields.extend(["answers_ciphertext", "member__member_profile"])
        queryset = queryset.select_related("member__member_profile")
    return queryset.only(*fields)


class ProfileView(APIView):
    permission_classes = [IsMember]

    @extend_schema(responses=MemberProfileSerializer)
    def get(self, request):
        profile = get_object_or_404(MemberProfile, member=request.user)
        record_event(request.user, "enrollment.profile.read", profile)
        return Response(MemberProfileSerializer(profile).data)

    @extend_schema(
        request=MemberProfileSerializer,
        responses=MemberProfileSerializer,
        parameters=[IDEMPOTENCY_PARAMETER],
    )
    @idempotent("enrollment.profile.update")
    def patch(self, request):
        profile, _ = services.update_profile(actor=request.user, data=request.data)
        return Response(MemberProfileSerializer(profile).data)


class ConsentDocumentListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ConsentDocumentSummarySerializer
    queryset = ConsentDocument.objects.filter(is_current=True, published_at__isnull=False).defer(
        "content"
    )


class ConsentDocumentDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ConsentDocumentSerializer
    queryset = ConsentDocument.objects.filter(published_at__isnull=False)


class CurrentQuestionnaireView(APIView):
    permission_classes = [IsMember]

    @extend_schema(responses=QuestionnaireSerializer)
    def get(self, request):
        questionnaire = get_object_or_404(EnrollmentQuestionnaire, is_current=True)
        return Response(QuestionnaireSerializer(questionnaire).data)


class ConsentReceiptListView(generics.ListAPIView):
    permission_classes = [IsMember]
    serializer_class = ConsentReceiptSerializer

    def get_queryset(self):
        return (
            ConsentReceipt.objects.filter(member=self.request.user)
            .select_related("document")
            .defer("document__content")
        )

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "enrollment.consent.receipts.read", request.user)
        return response

    @extend_schema(
        request=SignConsentSerializer,
        responses={200: ConsentReceiptSerializer, 201: ConsentReceiptSerializer},
        parameters=[IDEMPOTENCY_PARAMETER],
    )
    @idempotent("enrollment.consent.sign")
    def post(self, request):
        serializer = SignConsentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        receipt, created = services.sign_consent(
            actor=request.user,
            document_id=serializer.validated_data["document_id"],
            signed_name=serializer.validated_data["signed_name"],
        )
        return Response(
            ConsentReceiptSerializer(receipt).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class MyEnrollmentView(APIView):
    permission_classes = [IsMember]

    @extend_schema(responses=EnrollmentDetailSerializer)
    def get(self, request):
        enrollment = get_object_or_404(
            visible_enrollments(request.user, with_details=True), member=request.user
        )
        record_event(request.user, "enrollment.detail.read", enrollment)
        return Response(EnrollmentDetailSerializer(enrollment).data)


class SubmitEnrollmentView(APIView):
    permission_classes = [IsMember]

    @extend_schema(
        request=SubmitEnrollmentSerializer,
        responses=EnrollmentSerializer,
        parameters=[IDEMPOTENCY_PARAMETER],
    )
    @idempotent("enrollment.submit")
    def post(self, request):
        serializer = SubmitEnrollmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        enrollment = services.submit_enrollment(actor=request.user, **serializer.validated_data)
        return Response(EnrollmentSerializer(enrollment).data)


class StaffEnrollmentListView(generics.ListAPIView):
    permission_classes = [IsCareStaff]
    serializer_class = EnrollmentSerializer

    def get_queryset(self):
        queryset = visible_enrollments(self.request.user)
        requested_status = self.request.query_params.get("status")
        if requested_status:
            from rest_framework.exceptions import ValidationError

            if requested_status not in Enrollment.Status.values:
                raise ValidationError({"status": "Unknown enrollment status."})
            queryset = queryset.filter(status=requested_status)
        return queryset

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "enrollment.staff.listed", request.user)
        return response


class StaffEnrollmentDetailView(generics.RetrieveAPIView):
    permission_classes = [IsCareStaff]
    serializer_class = EnrollmentDetailSerializer

    def get_queryset(self):
        return visible_enrollments(self.request.user, with_details=True)

    def retrieve(self, request, *args, **kwargs):
        enrollment = self.get_object()
        record_event(request.user, "enrollment.staff.detail.read", enrollment)
        return Response(self.get_serializer(enrollment).data)


class StaffEnrollmentTransitionView(APIView):
    permission_classes = [IsCareStaff]

    def check_idempotency_access(self, request, *args, **kwargs):
        # This check also runs on cached replays, after an assignment is revoked.
        enrollment = get_object_or_404(visible_enrollments(request.user), pk=kwargs["pk"])
        record_event(request.user, "enrollment.staff.transition.accessed", enrollment)

    @extend_schema(
        request=TransitionEnrollmentSerializer,
        responses=EnrollmentSerializer,
        parameters=[IDEMPOTENCY_PARAMETER],
    )
    @idempotent("enrollment.staff.transition")
    def post(self, request, pk):
        serializer = TransitionEnrollmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        enrollment = services.transition_enrollment(
            actor=request.user, enrollment_id=pk, **serializer.validated_data
        )
        return Response(EnrollmentSerializer(enrollment).data)


class StaffConsentReceiptListView(generics.ListAPIView):
    permission_classes = [IsCareStaff]
    serializer_class = ConsentReceiptSerializer

    def get_queryset(self):
        enrollment = get_object_or_404(visible_enrollments(self.request.user), pk=self.kwargs["pk"])
        self.audited_enrollment = enrollment
        return (
            ConsentReceipt.objects.filter(member_id=enrollment.member_id)
            .select_related("document")
            .defer("document__content")
        )

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(
            request.user, "enrollment.staff.consent.receipts.read", self.audited_enrollment
        )
        return response


class EnrollmentHistoryListView(generics.ListAPIView):
    permission_classes = [IsMember]
    serializer_class = EnrollmentTransitionSerializer

    def get_queryset(self):
        enrollment = get_object_or_404(
            visible_enrollments(self.request.user), member=self.request.user
        )
        self.audited_enrollment = enrollment
        return enrollment.transitions.all()

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "enrollment.history.read", self.audited_enrollment)
        return response


class StaffEnrollmentHistoryListView(generics.ListAPIView):
    permission_classes = [IsCareStaff]
    serializer_class = EnrollmentTransitionSerializer

    def get_queryset(self):
        enrollment = get_object_or_404(visible_enrollments(self.request.user), pk=self.kwargs["pk"])
        self.audited_enrollment = enrollment
        return enrollment.transitions.all()

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "enrollment.staff.history.read", self.audited_enrollment)
        return response
