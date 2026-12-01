from django.db.models import Exists, OuterRef, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from core.audit import record_event
from core.idempotency import idempotent

from . import services
from .models import (
    CommunityComment,
    CommunityEvent,
    CommunityParticipation,
    CommunityPost,
    CommunityProfile,
    CommunityReport,
    CommunityRestriction,
    Guidelines,
)
from .permissions import IsCommunityMember, IsCommunityModerator
from .policy import blocked_member_ids, policy_lock, require_member, require_moderator
from .serializers import (
    AcceptanceSerializer,
    AcceptGuidelinesSerializer,
    BlockInputSerializer,
    BlockMutationSerializer,
    BlockReadSerializer,
    CommentSerializer,
    CommunityParticipationInputSerializer,
    CommunityParticipationSerializer,
    ContentModerationResultSerializer,
    CreateCommentSerializer,
    CreatePostSerializer,
    CreateReportSerializer,
    EventSerializer,
    GuidelinesSerializer,
    MemberReportSerializer,
    ModerateContentSerializer,
    ModerateReportSerializer,
    ModeratorReportSerializer,
    PostSerializer,
    ProfileInputSerializer,
    ProfileSerializer,
    ReportSummarySerializer,
    RestrictionInputSerializer,
    RestrictionSerializer,
)

IDEMPOTENCY_HEADER = OpenApiParameter(
    "Idempotency-Key", str, OpenApiParameter.HEADER, required=True
)


class MemberMutationMixin:
    permission_classes = [IsCommunityMember]

    def check_idempotency_access(self, request, *args, **kwargs):
        with policy_lock():
            require_member(
                request.user,
                require_participation=getattr(self, "requires_participation", True),
            )


class ModeratorMutationMixin:
    permission_classes = [IsCommunityModerator]

    def check_idempotency_access(self, request, *args, **kwargs):
        with policy_lock():
            require_moderator(request.user)


class ProfileView(MemberMutationMixin, APIView):
    requires_participation = False

    @extend_schema(responses=ProfileSerializer)
    def get(self, request):
        profile = get_object_or_404(CommunityProfile, user=request.user)
        return Response(ProfileSerializer(profile).data)

    @extend_schema(
        request=ProfileInputSerializer, responses=ProfileSerializer, parameters=[IDEMPOTENCY_HEADER]
    )
    @idempotent("community.profile.update")
    def patch(self, request):
        data = ProfileInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return Response(
            ProfileSerializer(
                services.update_profile(actor=request.user, **data.validated_data)
            ).data
        )


class GuidelinesView(generics.RetrieveAPIView):
    permission_classes = [IsCommunityMember]
    requires_participation = False
    serializer_class = GuidelinesSerializer

    def get_object(self):
        return get_object_or_404(Guidelines, is_current=True)


class AcceptGuidelinesView(MemberMutationMixin, APIView):
    requires_participation = False

    @extend_schema(
        request=AcceptGuidelinesSerializer,
        responses={200: AcceptanceSerializer, 201: AcceptanceSerializer},
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("community.guidelines.accept")
    def post(self, request):
        data = AcceptGuidelinesSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        receipt, created = services.accept_guidelines(
            actor=request.user, guidelines_id=data.validated_data["guidelines_id"]
        )
        return Response(AcceptanceSerializer(receipt).data, status=201 if created else 200)


class ParticipationView(MemberMutationMixin, APIView):
    requires_participation = False

    @extend_schema(responses=CommunityParticipationSerializer)
    def get(self, request):
        return Response(
            CommunityParticipationSerializer(services.participation_state(request.user)).data
        )

    def validate_idempotency_replay(self, request, data):
        if data.get("version") != services.participation_state(request.user)["version"]:
            from .exceptions import CommunityConflict

            raise CommunityConflict("Community participation changed. Refresh before retrying.")

    @extend_schema(
        request=CommunityParticipationInputSerializer,
        responses=CommunityParticipationSerializer,
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("community.participation.change")
    def post(self, request):
        data = CommunityParticipationInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        result = services.change_participation(actor=request.user, **data.validated_data)
        return Response(CommunityParticipationSerializer(result).data)


class MemberDirectoryView(generics.ListAPIView):
    permission_classes = [IsCommunityMember]
    serializer_class = ProfileSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return CommunityProfile.objects.none()
        restricted = CommunityRestriction.objects.filter(
            user_id=OuterRef("user_id"), is_suspended=True
        ).filter(Q(suspended_until__isnull=True) | Q(suspended_until__gt=timezone.now()))
        opted_out = CommunityParticipation.objects.filter(
            user_id=OuterRef("user_id"), is_active=False
        )
        return (
            CommunityProfile.objects.filter(
                user__is_active=True,
                user__email_verified_at__isnull=False,
                user__role=User.Role.MEMBER,
            )
            .annotate(
                restricted=Exists(restricted),
                opted_out=Exists(opted_out),
            )
            .filter(restricted=False, opted_out=False)
            .exclude(user_id__in=blocked_member_ids(self.request.user))
        )


class PostListView(MemberMutationMixin, generics.ListAPIView):
    serializer_class = PostSerializer

    def get_queryset(self):
        return services.visible_posts(self.request.user)

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "community.feed_read", request.user)
        return response

    def check_idempotency_access(self, request, *args, **kwargs):
        super().check_idempotency_access(request, *args, **kwargs)
        submission_id = request.data.get("submission_id")
        if submission_id:
            from rest_framework.fields import UUIDField

            submission_id = UUIDField().run_validation(submission_id)
            existing = (
                CommunityPost.objects.filter(author=request.user, submission_id=submission_id)
                .only("id")
                .first()
            )
            if existing:
                get_object_or_404(services.visible_posts(request.user).only("id"), pk=existing.pk)

    @extend_schema(
        request=CreatePostSerializer,
        responses={200: PostSerializer, 201: PostSerializer},
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("community.post.create")
    def post(self, request):
        data = CreatePostSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        post, created = services.create_post(actor=request.user, **data.validated_data)
        return Response(PostSerializer(post).data, status=201 if created else 200)


class PostDetailView(generics.RetrieveAPIView):
    permission_classes = [IsCommunityMember]
    serializer_class = PostSerializer

    def get_queryset(self):
        return services.visible_posts(self.request.user)

    def retrieve(self, request, *args, **kwargs):
        row = self.get_object()
        record_event(request.user, "community.post_read", row)
        return Response(self.get_serializer(row).data)


class CommentListView(MemberMutationMixin, generics.ListAPIView):
    serializer_class = CommentSerializer

    def get_queryset(self):
        return services.visible_comments(self.request.user, self.kwargs["post_id"])

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "community.comments_read", request.user)
        return response

    def check_idempotency_access(self, request, *args, **kwargs):
        super().check_idempotency_access(request, *args, **kwargs)
        get_object_or_404(services.visible_posts(request.user).only("id"), pk=kwargs["post_id"])
        submission_id = request.data.get("submission_id")
        if submission_id:
            from rest_framework.fields import UUIDField

            existing = (
                CommunityComment.objects.filter(
                    author=request.user, submission_id=UUIDField().run_validation(submission_id)
                )
                .only("id", "status")
                .first()
            )
            if existing and existing.status != "visible":
                from rest_framework.exceptions import NotFound

                raise NotFound()

    @extend_schema(
        request=CreateCommentSerializer,
        responses={200: CommentSerializer, 201: CommentSerializer},
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("community.comment.create")
    def post(self, request, post_id):
        data = CreateCommentSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        row, created = services.create_comment(
            actor=request.user, post_id=post_id, **data.validated_data
        )
        return Response(CommentSerializer(row).data, status=201 if created else 200)


class BlockListView(MemberMutationMixin, generics.ListAPIView):
    serializer_class = BlockReadSerializer

    def get_queryset(self):
        return services.owned_blocks(self.request.user).filter(is_active=True)

    @extend_schema(
        request=BlockInputSerializer,
        responses=BlockMutationSerializer,
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("community.block.change")
    def post(self, request):
        data = BlockInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        row = services.change_block(actor=request.user, **data.validated_data)
        return Response(BlockMutationSerializer(row).data)


class OwnBlockDetailView(MemberMutationMixin, generics.RetrieveAPIView):
    """Read only the caller's relation version, including inactive blocks."""

    serializer_class = BlockReadSerializer
    lookup_field = "blocked_id"
    lookup_url_kwarg = "blocked_user_id"
    http_method_names = ["get", "head", "options"]

    def get_queryset(self):
        return services.owned_blocks(self.request.user)


class ReportListView(MemberMutationMixin, generics.ListAPIView):
    serializer_class = MemberReportSerializer

    def get_queryset(self):
        return CommunityReport.objects.filter(reporter=self.request.user).defer(
            "snapshot_ciphertext", "payload_digest"
        )

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "community.own_reports_read", request.user)
        return response

    @extend_schema(
        request=CreateReportSerializer,
        responses={200: MemberReportSerializer, 201: MemberReportSerializer},
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("community.report.create")
    def post(self, request):
        data = CreateReportSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        row, created = services.create_report(actor=request.user, **data.validated_data)
        return Response(MemberReportSerializer(row).data, status=201 if created else 200)


class ReportDetailView(generics.RetrieveAPIView):
    permission_classes = [IsCommunityMember]
    serializer_class = MemberReportSerializer

    def get_queryset(self):
        return CommunityReport.objects.filter(reporter=self.request.user).defer(
            "snapshot_ciphertext", "payload_digest"
        )

    def retrieve(self, request, *args, **kwargs):
        row = self.get_object()
        record_event(request.user, "community.own_report_read", row)
        return Response(self.get_serializer(row).data)


class ModeratorReportListView(generics.ListAPIView):
    permission_classes = [IsCommunityModerator]
    serializer_class = ReportSummarySerializer

    def get_queryset(self):
        queryset = CommunityReport.objects.defer(
            "statement_ciphertext", "snapshot_ciphertext", "payload_digest"
        )
        status = self.request.query_params.get("status")
        if status:
            if status not in CommunityReport.Status.values:
                raise ValidationError({"status": "Unknown report state."})
            queryset = queryset.filter(status=status)
        return queryset

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "community.report_queue_read", request.user)
        return response


class ModeratorReportDetailView(generics.RetrieveAPIView):
    permission_classes = [IsCommunityModerator]
    serializer_class = ModeratorReportSerializer
    queryset = CommunityReport.objects.all()

    def retrieve(self, request, *args, **kwargs):
        row = self.get_object()
        record_event(request.user, "community.report_detail_read", row)
        return Response(self.get_serializer(row).data)


class ModerateReportView(ModeratorMutationMixin, APIView):
    @extend_schema(
        request=ModerateReportSerializer,
        responses=ReportSummarySerializer,
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("community.report.moderate")
    def post(self, request, pk):
        data = ModerateReportSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        return Response(
            ReportSummarySerializer(
                services.moderate_report(actor=request.user, report_id=pk, **data.validated_data)
            ).data
        )


class ModerateContentView(ModeratorMutationMixin, APIView):
    @extend_schema(
        request=ModerateContentSerializer,
        responses=ContentModerationResultSerializer,
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("community.content.moderate")
    def post(self, request, target_type, pk):
        if target_type not in {"post", "comment"}:
            from rest_framework.exceptions import NotFound

            raise NotFound()
        data = ModerateContentSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        row = services.moderate_content(
            actor=request.user, target_type=target_type, target_id=pk, **data.validated_data
        )
        return Response({"id": str(row.pk), "status": row.status, "version": row.version})


class RestrictMemberView(ModeratorMutationMixin, APIView):
    @extend_schema(
        request=RestrictionInputSerializer,
        responses=RestrictionSerializer,
        parameters=[IDEMPOTENCY_HEADER],
    )
    @idempotent("community.member.restrict")
    def post(self, request, member_id):
        data = RestrictionInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        row = services.restrict_member(
            actor=request.user, member_id=member_id, **data.validated_data
        )
        return Response(RestrictionSerializer(row).data)


class ModeratorHistoryView(generics.ListAPIView):
    permission_classes = [IsCommunityModerator]
    serializer_class = EventSerializer

    def get_queryset(self):
        return CommunityEvent.objects.filter(
            target_type=self.kwargs["target_type"], target_id=self.kwargs["pk"]
        )

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "community.moderation_history_read", request.user)
        return response


class ModeratorPostListView(generics.ListAPIView):
    permission_classes = [IsCommunityModerator]
    serializer_class = PostSerializer

    def get_queryset(self):
        query = services.moderator_posts()
        status = self.request.query_params.get("status")
        if status is not None:
            if status not in CommunityPost.Status.values:
                raise ValidationError({"status": "Unknown content state."})
            query = query.filter(status=status)
        return query

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "community.moderator_feed_read", request.user)
        return response


class ModeratorPostDetailView(generics.RetrieveAPIView):
    permission_classes = [IsCommunityModerator]
    serializer_class = PostSerializer

    def get_queryset(self):
        return services.moderator_posts()

    def retrieve(self, request, *args, **kwargs):
        row = self.get_object()
        record_event(request.user, "community.moderator_post_read", row)
        return Response(self.get_serializer(row).data)


class ModeratorCommentListView(generics.ListAPIView):
    permission_classes = [IsCommunityModerator]
    serializer_class = CommentSerializer

    def get_queryset(self):
        get_object_or_404(CommunityPost.objects.only("id"), pk=self.kwargs["post_id"])
        return services.moderator_comments().filter(post_id=self.kwargs["post_id"])

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        record_event(request.user, "community.moderator_comments_read", request.user)
        return response
