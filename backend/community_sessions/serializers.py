from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.utils import timezone
from rest_framework import serializers

from core.crypto import decrypt_json
from core.serializers import StrictSerializer

from .models import (
    SESSION_TITLE_LENGTH_MESSAGE,
    CommunitySession,
    RegistrationEvent,
    SessionEvent,
    SessionRegistration,
)


class AwareDateTimeField(serializers.DateTimeField):
    def to_internal_value(self, value):
        try:
            parsed = (
                value
                if isinstance(value, datetime)
                else datetime.fromisoformat(value.replace("Z", "+00:00"))
            )
        except (AttributeError, TypeError, ValueError) as error:
            raise serializers.ValidationError(
                "Use an ISO timestamp with an explicit UTC offset."
            ) from error
        if timezone.is_naive(parsed):
            raise serializers.ValidationError("An explicit UTC offset is required.")
        return super().to_internal_value(value)


class SessionFieldsSerializer(StrictSerializer):
    title = serializers.CharField(max_length=200, help_text=SESSION_TITLE_LENGTH_MESSAGE)
    description = serializers.CharField(
        max_length=4000, required=False, default="", allow_blank=True
    )
    starts_at = AwareDateTimeField()
    ends_at = AwareDateTimeField()
    display_timezone = serializers.CharField(max_length=64)
    max_members = serializers.IntegerField(min_value=1, max_value=100)
    media_mode = serializers.ChoiceField(choices=CommunitySession.MediaMode.choices, required=False)
    host_ids = serializers.ListField(child=serializers.UUIDField(), min_length=1, max_length=5)

    def validate_display_timezone(self, value):
        try:
            ZoneInfo(value)
        except (ValueError, ZoneInfoNotFoundError) as error:
            raise serializers.ValidationError("Use an IANA time zone identifier.") from error
        return value

    def validate_host_ids(self, values):
        if len(values) != len(set(values)):
            raise serializers.ValidationError("Each host can be listed once.")
        return values


class CreateSessionSerializer(SessionFieldsSerializer):
    submission_id = serializers.UUIDField()


class SessionActionSerializer(StrictSerializer):
    expected_version = serializers.IntegerField(min_value=1, max_value=2**31 - 2)
    action = serializers.ChoiceField(choices=["update", "schedule", "start", "complete", "cancel"])
    changes = SessionFieldsSerializer(required=False)
    note = serializers.CharField(max_length=4000, required=False, default="", allow_blank=True)

    def validate(self, attrs):
        if attrs["action"] == "update":
            if "changes" not in attrs:
                raise serializers.ValidationError(
                    {"changes": "Full replacement scheduling fields are required."}
                )
        elif "changes" in attrs:
            raise serializers.ValidationError(
                {"changes": "Only update actions accept scheduling changes."}
            )
        if attrs["action"] == "cancel" and not attrs["note"].strip():
            raise serializers.ValidationError({"note": "Document the cancellation."})
        return attrs


class RegistrationActionSerializer(StrictSerializer):
    expected_version = serializers.IntegerField(min_value=0, max_value=2**31 - 2)
    action = serializers.ChoiceField(choices=["register", "cancel"])


class ModerateRegistrationSerializer(StrictSerializer):
    expected_version = serializers.IntegerField(min_value=1, max_value=2**31 - 2)
    action = serializers.ChoiceField(choices=["remove", "reinstate"])
    note = serializers.CharField(max_length=4000)


class CommunitySessionSerializer(serializers.ModelSerializer):
    audio_replay_enabled = serializers.BooleanField(read_only=True)
    registered_count = serializers.IntegerField(read_only=True)
    registration_id = serializers.UUIDField(read_only=True, allow_null=True)
    registration_status = serializers.CharField(read_only=True, allow_null=True)
    registration_version = serializers.IntegerField(read_only=True, allow_null=True)

    class Meta:
        model = CommunitySession
        fields = [
            "id",
            "title",
            "starts_at",
            "ends_at",
            "display_timezone",
            "max_members",
            "media_mode",
            "audio_replay_enabled",
            "registered_count",
            "status",
            "version",
            "registration_id",
            "registration_status",
            "registration_version",
            "created_at",
        ]


class SessionDetailSerializer(CommunitySessionSerializer):
    description = serializers.SerializerMethodField()

    class Meta(CommunitySessionSerializer.Meta):
        fields = [*CommunitySessionSerializer.Meta.fields, "description"]

    def get_description(self, obj) -> str:
        return decrypt_json(obj.description_ciphertext)["description"]


class StaffSessionDetailSerializer(SessionDetailSerializer):
    host_ids = serializers.SerializerMethodField()

    class Meta(SessionDetailSerializer.Meta):
        fields = [*SessionDetailSerializer.Meta.fields, "host_ids"]

    def get_host_ids(self, obj) -> list[str]:
        hosts = sorted(obj.hosts.all(), key=lambda row: (row.role != "host", str(row.pk)))
        return [str(host.user_id) for host in hosts]


class SessionRegistrationSerializer(serializers.ModelSerializer):
    session_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = SessionRegistration
        fields = ["id", "session_id", "status", "version", "created_at", "updated_at"]


class StaffRegistrationSerializer(SessionRegistrationSerializer):
    member_id = serializers.UUIDField(read_only=True)

    class Meta(SessionRegistrationSerializer.Meta):
        fields = [*SessionRegistrationSerializer.Meta.fields, "member_id"]


class SessionEventSerializer(serializers.ModelSerializer):
    actor_id = serializers.UUIDField(read_only=True, allow_null=True)
    evidence = serializers.SerializerMethodField()

    class Meta:
        model = SessionEvent
        fields = [
            "id",
            "actor_id",
            "action",
            "from_status",
            "to_status",
            "version",
            "evidence",
            "created_at",
        ]

    def get_evidence(self, obj) -> dict:
        return decrypt_json(obj.evidence_ciphertext) if obj.evidence_ciphertext else {}


class RegistrationEventSerializer(serializers.ModelSerializer):
    actor_id = serializers.UUIDField(read_only=True, allow_null=True)
    note = serializers.SerializerMethodField()

    class Meta:
        model = RegistrationEvent
        fields = [
            "id",
            "actor_id",
            "action",
            "from_status",
            "to_status",
            "version",
            "note",
            "created_at",
        ]

    def get_note(self, obj) -> str:
        return decrypt_json(obj.note_ciphertext)["note"] if obj.note_ciphertext else ""
