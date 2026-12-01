from rest_framework import serializers

from community_sessions.serializers import AwareDateTimeField, CommunitySessionSerializer
from core.crypto import decrypt_json
from core.serializers import StrictSerializer
from video.models import VideoAdmission

from .models import Announcement, AnnouncementEvent, ProgramPublication, PublicationEvent


class ServiceSerializer(StrictSerializer):
    key = serializers.SlugField(max_length=64)
    title = serializers.CharField(max_length=200)
    description = serializers.CharField(max_length=1500)
    url = serializers.URLField(max_length=500, required=False, default="", allow_blank=True)

    def validate_url(self, value):
        if value and not value.startswith("https://"):
            raise serializers.ValidationError("Use an HTTPS service URL.")
        return value


class PublicationFieldsSerializer(StrictSerializer):
    title = serializers.CharField(max_length=200)
    overview = serializers.CharField(max_length=4000)
    services = ServiceSerializer(many=True, allow_empty=True, max_length=20)

    def validate_services(self, value):
        keys = [item["key"] for item in value]
        if len(set(keys)) != len(keys):
            raise serializers.ValidationError("Service keys must be distinct.")
        return value


class CreatePublicationSerializer(PublicationFieldsSerializer):
    submission_id = serializers.UUIDField()
    revision = serializers.IntegerField(min_value=1, max_value=2**31 - 2)


class AnnouncementFieldsSerializer(StrictSerializer):
    title = serializers.CharField(max_length=200)
    body = serializers.CharField(max_length=8000)
    visible_from = AwareDateTimeField()
    expires_at = AwareDateTimeField(required=False, default=None, allow_null=True)

    def validate(self, attrs):
        if attrs["expires_at"] is not None and attrs["expires_at"] <= attrs["visible_from"]:
            raise serializers.ValidationError({"expires_at": "Expiry must follow visible_from."})
        return attrs


class CreateAnnouncementSerializer(AnnouncementFieldsSerializer):
    submission_id = serializers.UUIDField()


class ContentActionSerializer(StrictSerializer):
    expected_version = serializers.IntegerField(min_value=1, max_value=2**31 - 2)
    action = serializers.ChoiceField(choices=["update", "publish", "withdraw"])
    note = serializers.CharField(max_length=2000, required=False, default="", allow_blank=True)

    def validate(self, attrs):
        if attrs["action"] == "update" and "changes" not in attrs:
            raise serializers.ValidationError({"changes": "Full replacement fields are required."})
        if attrs["action"] != "update" and "changes" in attrs:
            raise serializers.ValidationError({"changes": "Only update accepts changes."})
        if attrs["action"] == "withdraw" and not attrs["note"].strip():
            raise serializers.ValidationError({"note": "Document the withdrawal."})
        return attrs


class PublicationActionSerializer(ContentActionSerializer):
    changes = PublicationFieldsSerializer(required=False)


class AnnouncementActionSerializer(ContentActionSerializer):
    changes = AnnouncementFieldsSerializer(required=False)


class ProgramPublicationSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = ProgramPublication
        fields = [
            "id",
            "revision",
            "title",
            "status",
            "version",
            "is_current",
            "published_at",
            "withdrawn_at",
            "created_at",
        ]


class ProgramPublicationSerializer(ProgramPublicationSummarySerializer):
    overview = serializers.SerializerMethodField()
    services = serializers.SerializerMethodField()

    class Meta(ProgramPublicationSummarySerializer.Meta):
        fields = [*ProgramPublicationSummarySerializer.Meta.fields, "overview", "services"]

    def get_overview(self, obj) -> str:
        return decrypt_json(obj.content_ciphertext)["overview"]

    def get_services(self, obj) -> list[dict]:
        return decrypt_json(obj.content_ciphertext)["services"]


class AnnouncementSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Announcement
        fields = [
            "id",
            "title",
            "status",
            "version",
            "visible_from",
            "expires_at",
            "published_at",
            "withdrawn_at",
            "created_at",
        ]


class AnnouncementDetailSerializer(AnnouncementSummarySerializer):
    body = serializers.SerializerMethodField()

    class Meta(AnnouncementSummarySerializer.Meta):
        fields = [*AnnouncementSummarySerializer.Meta.fields, "body"]

    def get_body(self, obj) -> str:
        return decrypt_json(obj.content_ciphertext)["body"]


class ContentEventSerializer(serializers.ModelSerializer):
    actor_id = serializers.UUIDField(read_only=True)
    evidence = serializers.SerializerMethodField()

    class Meta:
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
        return decrypt_json(obj.evidence_ciphertext)


class PublicationEventSerializer(ContentEventSerializer):
    class Meta(ContentEventSerializer.Meta):
        model = PublicationEvent


class AnnouncementEventSerializer(ContentEventSerializer):
    class Meta(ContentEventSerializer.Meta):
        model = AnnouncementEvent


class EnrollmentSummarySerializer(serializers.Serializer):
    id = serializers.UUIDField()
    status = serializers.CharField()
    version = serializers.IntegerField()
    submitted_at = serializers.DateTimeField(allow_null=True)
    approved_at = serializers.DateTimeField(allow_null=True)


class ProgramActivitySerializer(serializers.Serializer):
    id = serializers.UUIDField()
    title = serializers.CharField()
    description = serializers.CharField()
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()


class MyProgramSerializer(serializers.Serializer):
    enrollment = EnrollmentSummarySerializer(allow_null=True)
    program = ProgramPublicationSerializer(allow_null=True)
    community_access = serializers.BooleanField()
    upcoming_sessions = CommunitySessionSerializer(many=True)
    activities = ProgramActivitySerializer(many=True)
    session_history_url = serializers.CharField(allow_null=True)
    announcements_url = serializers.CharField(allow_null=True)
    participation_url = serializers.CharField()


class ParticipationSerializer(serializers.ModelSerializer):
    session_title = serializers.CharField(source="session.title", read_only=True)
    starts_at = serializers.DateTimeField(source="session.starts_at", read_only=True)
    ends_at = serializers.DateTimeField(source="session.ends_at", read_only=True)
    display_timezone = serializers.CharField(source="session.display_timezone", read_only=True)
    provider_access_revoked_at = serializers.DateTimeField(source="revoked_at", read_only=True)

    class Meta:
        model = VideoAdmission
        fields = [
            "id",
            "session_id",
            "session_title",
            "starts_at",
            "ends_at",
            "display_timezone",
            "status",
            "created_at",
            "connected_at",
            "admitted_at",
            "provider_access_revoked_at",
        ]
        read_only_fields = fields
