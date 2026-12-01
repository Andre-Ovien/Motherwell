from rest_framework import serializers

from core.crypto import decrypt_json
from core.serializers import StrictSerializer

from .models import CheckIn, CheckInTemplate, ReviewEvent


class TemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = CheckInTemplate
        fields = ["id", "version", "title", "questions", "published_at"]


class SubmitCheckInSerializer(StrictSerializer):
    template_id = serializers.UUIDField()
    submission_id = serializers.UUIDField()
    answers = serializers.JSONField()
    comment = serializers.CharField(
        max_length=4000, allow_blank=True, required=False, default="", trim_whitespace=False
    )
    support_requested = serializers.BooleanField(required=False, default=False)


class CheckInSummarySerializer(serializers.ModelSerializer):
    template_id = serializers.UUIDField(read_only=True)
    concern_id = serializers.UUIDField(read_only=True, allow_null=True)

    class Meta:
        model = CheckIn
        fields = [
            "id",
            "template_id",
            "concern_id",
            "submission_id",
            "support_requested",
            "flagged_for_review",
            "is_urgent",
            "review_status",
            "version",
            "created_at",
        ]


class CheckInDetailSerializer(CheckInSummarySerializer):
    answers = serializers.SerializerMethodField()
    comment = serializers.SerializerMethodField()

    class Meta(CheckInSummarySerializer.Meta):
        fields = [*CheckInSummarySerializer.Meta.fields, "answers", "comment"]

    def get_answers(self, obj) -> dict:
        return decrypt_json(obj.answers_ciphertext)

    def get_comment(self, obj) -> str:
        return decrypt_json(obj.comment_ciphertext)["comment"] if obj.comment_ciphertext else ""


class StaffCheckInSummarySerializer(CheckInSummarySerializer):
    member_id = serializers.UUIDField(read_only=True)
    assigned_to_id = serializers.UUIDField(read_only=True, allow_null=True)
    reviewed_by_id = serializers.UUIDField(read_only=True, allow_null=True)

    class Meta(CheckInSummarySerializer.Meta):
        fields = [
            *CheckInSummarySerializer.Meta.fields,
            "member_id",
            "assigned_to_id",
            "reviewed_by_id",
            "reviewed_at",
        ]


class StaffCheckInDetailSerializer(CheckInDetailSerializer):
    member_id = serializers.UUIDField(read_only=True)
    assigned_to_id = serializers.UUIDField(read_only=True, allow_null=True)
    reviewed_by_id = serializers.UUIDField(read_only=True, allow_null=True)

    class Meta(CheckInDetailSerializer.Meta):
        fields = [
            *CheckInDetailSerializer.Meta.fields,
            "member_id",
            "assigned_to_id",
            "reviewed_by_id",
            "reviewed_at",
        ]


class ReviewCheckInSerializer(StrictSerializer):
    expected_version = serializers.IntegerField(min_value=1, max_value=2**31 - 2)
    action = serializers.ChoiceField(choices=["assign", "start", "complete", "reopen"])
    assigned_to = serializers.UUIDField(required=False, allow_null=True)
    note = serializers.CharField(max_length=4000, required=False, allow_blank=True, default="")

    def validate(self, attrs):
        if attrs["action"] == "assign" and "assigned_to" not in attrs:
            raise serializers.ValidationError({"assigned_to": "Specify an assignee or null."})
        if attrs["action"] != "assign" and "assigned_to" in attrs:
            raise serializers.ValidationError(
                {"assigned_to": "Only assignment actions accept this field."}
            )
        return attrs


class ReviewEventSerializer(serializers.ModelSerializer):
    actor_id = serializers.UUIDField(read_only=True)
    assigned_to_id = serializers.UUIDField(read_only=True, allow_null=True)
    note = serializers.SerializerMethodField()

    class Meta:
        model = ReviewEvent
        fields = [
            "id",
            "actor_id",
            "action",
            "from_status",
            "to_status",
            "assigned_to_id",
            "version",
            "note",
            "created_at",
        ]

    def get_note(self, obj) -> str:
        return decrypt_json(obj.note_ciphertext)["note"] if obj.note_ciphertext else ""
