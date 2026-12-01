from rest_framework import serializers

from core.crypto import decrypt_json
from core.serializers import StrictSerializer

from .models import Concern, ConcernEvent

CONCERN_TYPES = [
    "suicidal_thoughts",
    "self_harm",
    "harm_to_baby_or_others",
    "severe_depression",
    "severe_anxiety_or_panic",
    "hopelessness",
    "severe_distress",  # Preserve requests created by older clients.
    "other",
]
RESOLUTIONS = [
    "contact_completed",
    "referred",
    "support_provided",
    "duplicate",
    "unable_to_reach",
    "other",
]


class CreateConcernSerializer(StrictSerializer):
    submission_id = serializers.UUIDField()
    concern_types = serializers.ListField(
        child=serializers.ChoiceField(choices=CONCERN_TYPES),
        min_length=1,
        max_length=len(CONCERN_TYPES),
    )
    details = serializers.CharField(max_length=4000, required=False, default="", allow_blank=True)

    def validate_concern_types(self, values):
        if len(set(values)) != len(values):
            raise serializers.ValidationError("Choose each concern type at most once.")
        return values


class MemberConcernSerializer(serializers.ModelSerializer):
    continuously_monitored = serializers.BooleanField(read_only=True, default=False)

    class Meta:
        model = Concern
        fields = [
            "id",
            "origin",
            "submission_id",
            "source_checkin_id",
            "source_message_id",
            "source_conversation_id",
            "status",
            "priority",
            "version",
            "created_at",
            "updated_at",
            "continuously_monitored",
        ]
        read_only_fields = fields


class MemberConcernDetailSerializer(MemberConcernSerializer):
    report = serializers.SerializerMethodField()

    class Meta(MemberConcernSerializer.Meta):
        fields = [*MemberConcernSerializer.Meta.fields, "report"]

    def get_report(self, obj) -> dict:
        return decrypt_json(obj.report_ciphertext)


class StaffConcernSerializer(serializers.ModelSerializer):
    class Meta:
        model = Concern
        fields = [
            "id",
            "member_id",
            "origin",
            "source_checkin_id",
            "source_message_id",
            "source_conversation_id",
            "priority",
            "status",
            "assigned_to_id",
            "version",
            "escalated_at",
            "closed_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class StaffConcernDetailSerializer(StaffConcernSerializer):
    report = serializers.SerializerMethodField()

    class Meta(StaffConcernSerializer.Meta):
        fields = [*StaffConcernSerializer.Meta.fields, "report"]

    def get_report(self, obj) -> dict:
        return decrypt_json(obj.report_ciphertext)


class ConcernActionSerializer(StrictSerializer):
    expected_version = serializers.IntegerField(min_value=1, max_value=2**31 - 2)
    action = serializers.ChoiceField(choices=["assign", "escalate", "follow_up", "close", "reopen"])
    assigned_to = serializers.UUIDField(required=False)
    note = serializers.CharField(max_length=4000, required=False, allow_blank=True)
    follow_up_kind = serializers.ChoiceField(
        choices=ConcernEvent.FollowUpKind.choices, required=False
    )
    resolution_code = serializers.ChoiceField(choices=RESOLUTIONS, required=False)

    def validate(self, attrs):
        action = attrs["action"]
        allowed = {
            "assign": {"assigned_to", "note"},
            "escalate": {"assigned_to", "note"},
            "follow_up": {"follow_up_kind", "note"},
            "close": {"resolution_code", "note"},
            "reopen": {"assigned_to", "note"},
        }[action]
        extra = set(attrs) - {"expected_version", "action"} - allowed
        if extra:
            raise serializers.ValidationError(
                {field: "Not allowed for this action." for field in sorted(extra)}
            )
        required = {
            "assign": {"assigned_to"},
            "escalate": {"assigned_to", "note"},
            "follow_up": {"follow_up_kind", "note"},
            "close": {"resolution_code", "note"},
            "reopen": {"note"},
        }[action]
        missing = {field for field in required if not attrs.get(field)}
        if missing:
            raise serializers.ValidationError(
                {field: "This field is required." for field in sorted(missing)}
            )
        return attrs


class ConcernEventSerializer(serializers.ModelSerializer):
    evidence = serializers.SerializerMethodField()

    class Meta:
        model = ConcernEvent
        fields = [
            "id",
            "actor_id",
            "action",
            "from_status",
            "to_status",
            "version",
            "assigned_to_id",
            "follow_up_kind",
            "related_message_id",
            "evidence",
            "created_at",
        ]
        read_only_fields = fields

    def get_evidence(self, obj) -> dict:
        return decrypt_json(obj.note_ciphertext) if obj.note_ciphertext else {}
