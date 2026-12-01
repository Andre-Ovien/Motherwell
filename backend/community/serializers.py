from django.utils import timezone
from rest_framework import serializers

from core.crypto import decrypt_json
from core.serializers import StrictSerializer

from .models import (
    CommunityBlock,
    CommunityComment,
    CommunityEvent,
    CommunityParticipation,
    CommunityPost,
    CommunityProfile,
    CommunityReport,
    CommunityRestriction,
    GuidelineAcceptance,
    Guidelines,
)


class ProfileInputSerializer(StrictSerializer):
    expected_version = serializers.IntegerField(min_value=0, max_value=2**31 - 2)
    display_name = serializers.CharField(min_length=2, max_length=60)


class ProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = CommunityProfile
        fields = ["id", "user_id", "display_name", "version", "created_at"]


class GuidelinesSerializer(serializers.ModelSerializer):
    class Meta:
        model = Guidelines
        fields = ["id", "version", "title", "content", "content_sha256", "published_at"]


class AcceptGuidelinesSerializer(StrictSerializer):
    guidelines_id = serializers.UUIDField()
    accepted = serializers.BooleanField()

    def validate_accepted(self, value):
        if value is not True:
            raise serializers.ValidationError("Explicit agreement is required.")
        return value


class AcceptanceSerializer(serializers.ModelSerializer):
    class Meta:
        model = GuidelineAcceptance
        fields = ["id", "guidelines_id", "content_sha256", "accepted_at"]


class CreatePostSerializer(StrictSerializer):
    submission_id = serializers.UUIDField()
    body = serializers.CharField(max_length=8000)


class CreateCommentSerializer(StrictSerializer):
    submission_id = serializers.UUIDField()
    body = serializers.CharField(max_length=4000)


class PostSerializer(serializers.ModelSerializer):
    author_display_name = serializers.CharField(read_only=True)
    body = serializers.SerializerMethodField()

    class Meta:
        model = CommunityPost
        fields = [
            "id",
            "author_id",
            "author_display_name",
            "body",
            "status",
            "version",
            "created_at",
        ]

    def get_body(self, obj) -> str:
        return decrypt_json(obj.body_ciphertext)["body"]


class CommentSerializer(PostSerializer):
    class Meta(PostSerializer.Meta):
        model = CommunityComment
        fields = [*PostSerializer.Meta.fields, "post_id"]


class CommunityParticipationInputSerializer(StrictSerializer):
    expected_version = serializers.IntegerField(min_value=0, max_value=2**31 - 2)
    is_joined = serializers.BooleanField()
    reason_code = serializers.ChoiceField(
        choices=CommunityParticipation.LeaveReason.choices, required=False
    )
    reason_details = serializers.CharField(max_length=500, required=False)

    def to_internal_value(self, data):
        result = super().to_internal_value(data)
        if "reason_details" in result and not isinstance(data["reason_details"], str):
            raise serializers.ValidationError({"reason_details": "Provide text."})
        return result


class CommunityParticipationSerializer(serializers.Serializer):
    is_joined = serializers.BooleanField()
    version = serializers.IntegerField(min_value=0)
    updated_at = serializers.DateTimeField(allow_null=True)
    video_enforcement_pending = serializers.BooleanField()


class BlockInputSerializer(StrictSerializer):
    blocked_id = serializers.UUIDField()
    expected_version = serializers.IntegerField(min_value=0, max_value=2**31 - 2)
    is_active = serializers.BooleanField(default=True)


class BlockSerializer(serializers.ModelSerializer):
    class Meta:
        model = CommunityBlock
        fields = ["id", "blocked_id", "is_active", "version", "created_at"]


class BlockReadSerializer(BlockSerializer):
    blocked_display_name = serializers.SerializerMethodField()

    class Meta(BlockSerializer.Meta):
        fields = [*BlockSerializer.Meta.fields, "blocked_display_name"]

    def get_blocked_display_name(self, obj) -> str | None:
        name = (obj.blocked_display_name or "").strip()
        if name == CommunityProfile.default_display_name(obj.blocked_id):
            return None
        return name or None


class BlockMutationSerializer(BlockSerializer):
    video_enforcement_pending = serializers.BooleanField(read_only=True, default=False)

    class Meta(BlockSerializer.Meta):
        fields = [*BlockSerializer.Meta.fields, "video_enforcement_pending"]


class CreateReportSerializer(StrictSerializer):
    submission_id = serializers.UUIDField()
    target_type = serializers.ChoiceField(choices=CommunityReport.Target.choices)
    target_id = serializers.UUIDField()
    reason_code = serializers.ChoiceField(
        choices=["harassment", "inappropriate_content", "privacy", "safety", "other"]
    )
    statement = serializers.CharField(max_length=4000)


class MemberReportSerializer(serializers.ModelSerializer):
    statement = serializers.SerializerMethodField()

    class Meta:
        model = CommunityReport
        fields = [
            "id",
            "submission_id",
            "target_type",
            "target_id",
            "statement",
            "status",
            "version",
            "created_at",
            "resolved_at",
        ]

    def get_statement(self, obj) -> dict:
        return decrypt_json(obj.statement_ciphertext)


class ReportSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = CommunityReport
        fields = [
            "id",
            "reporter_id",
            "target_type",
            "target_id",
            "status",
            "version",
            "created_at",
            "resolved_at",
        ]


class ModeratorReportSerializer(MemberReportSerializer):
    snapshot = serializers.SerializerMethodField()

    class Meta(MemberReportSerializer.Meta):
        fields = [*MemberReportSerializer.Meta.fields, "reporter_id", "snapshot"]

    def get_snapshot(self, obj) -> dict:
        return decrypt_json(obj.snapshot_ciphertext)


class ModerateContentSerializer(StrictSerializer):
    expected_version = serializers.IntegerField(min_value=1, max_value=2**31 - 2)
    action = serializers.ChoiceField(choices=["remove", "restore"])
    note = serializers.CharField(max_length=4000)


class ContentModerationResultSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    status = serializers.ChoiceField(choices=CommunityPost.Status.choices)
    version = serializers.IntegerField()


class ModerateReportSerializer(StrictSerializer):
    expected_version = serializers.IntegerField(min_value=1, max_value=2**31 - 2)
    action = serializers.ChoiceField(choices=["start", "resolve", "reopen"])
    note = serializers.CharField(max_length=4000)
    resolution_code = serializers.ChoiceField(
        choices=["action_taken", "dismissed", "escalated"], required=False
    )

    def validate(self, attrs):
        if attrs["action"] == "resolve" and not attrs.get("resolution_code"):
            raise serializers.ValidationError({"resolution_code": "A resolution is required."})
        if attrs["action"] != "resolve" and "resolution_code" in attrs:
            raise serializers.ValidationError(
                {"resolution_code": "Only resolution accepts this field."}
            )
        return attrs


class RestrictionInputSerializer(StrictSerializer):
    expected_version = serializers.IntegerField(min_value=0, max_value=2**31 - 2)
    is_suspended = serializers.BooleanField()
    suspended_until = serializers.DateTimeField(required=False, allow_null=True)
    note = serializers.CharField(max_length=4000)

    def validate(self, attrs):
        until = attrs.get("suspended_until")
        if until and (not attrs["is_suspended"] or until <= timezone.now()):
            raise serializers.ValidationError(
                {"suspended_until": "Use a future deadline only for suspension."}
            )
        return attrs


class RestrictionSerializer(serializers.ModelSerializer):
    video_enforcement_pending = serializers.BooleanField(read_only=True, default=False)

    class Meta:
        model = CommunityRestriction
        fields = [
            "id",
            "user_id",
            "is_suspended",
            "suspended_until",
            "version",
            "video_enforcement_pending",
        ]


class EventSerializer(serializers.ModelSerializer):
    note = serializers.SerializerMethodField()

    class Meta:
        model = CommunityEvent
        fields = [
            "id",
            "actor_id",
            "action",
            "target_type",
            "target_id",
            "version",
            "note",
            "created_at",
        ]

    def get_note(self, obj) -> str:
        return decrypt_json(obj.note_ciphertext)["note"] if obj.note_ciphertext else ""
