from rest_framework import serializers

from community_sessions.models import CommunitySession
from core.serializers import StrictSerializer

from .models import VideoAdmission, VideoRoom


class EmptySerializer(StrictSerializer):
    pass


class RoomSerializer(serializers.ModelSerializer):
    enforcement_pending = serializers.SerializerMethodField()
    media_mode = serializers.CharField(source="session.media_mode", read_only=True)

    class Meta:
        model = VideoRoom
        fields = [
            "id",
            "session_id",
            "media_mode",
            "status",
            "version",
            "enforcement_pending",
            "last_error_code",
        ]

    def get_enforcement_pending(self, obj) -> bool:
        return obj.status == "closing"


class AdmissionSerializer(serializers.ModelSerializer):
    enforcement_pending = serializers.SerializerMethodField()
    media_mode = serializers.CharField(source="session.media_mode", read_only=True)
    role = serializers.SerializerMethodField()
    permissions_pending = serializers.SerializerMethodField()
    speaker_requested = serializers.SerializerMethodField()

    class Meta:
        model = VideoAdmission
        fields = [
            "id",
            "session_id",
            "status",
            "version",
            "is_host",
            "media_mode",
            "role",
            "speaker_requested",
            "permissions_pending",
            "credential_expires_at",
            "enforcement_pending",
            "created_at",
        ]

    def get_enforcement_pending(self, obj) -> bool:
        return obj.status == "revoke_pending"

    def get_role(self, obj) -> str:
        return participant_role(obj, obj.session.media_mode)

    def get_permissions_pending(self, obj) -> bool:
        return obj.status == "admit_pending"

    def get_speaker_requested(self, obj) -> bool:
        return obj.speaker_requested and obj.status == "admitted"


class HostAdmissionSerializer(AdmissionSerializer):
    user_id = serializers.UUIDField(read_only=True)

    class Meta(AdmissionSerializer.Meta):
        fields = [
            *AdmissionSerializer.Meta.fields,
            "user_id",
            "participant_sid",
            "connected_at",
            "revocation_reason",
        ]


class CredentialSerializer(serializers.Serializer):
    admission_id = serializers.UUIDField()
    admission_version = serializers.IntegerField()
    url = serializers.CharField()
    regional_url = serializers.CharField(required=False)
    token = serializers.CharField()
    expires_at = serializers.DateTimeField()
    media_enabled = serializers.BooleanField()
    media_mode = serializers.ChoiceField(choices=CommunitySession.MediaMode.choices)


class HostActionSerializer(StrictSerializer):
    expected_version = serializers.IntegerField(min_value=1, max_value=2**31 - 2)
    action = serializers.ChoiceField(choices=["admit", "remove", "promote", "demote"])


class SpeakerRequestSerializer(StrictSerializer):
    expected_version = serializers.IntegerField(min_value=1, max_value=2**31 - 2)
    requested = serializers.BooleanField()


class CapabilitiesSerializer(serializers.Serializer):
    enabled = serializers.BooleanField()
    provider_configured = serializers.BooleanField()
    supported_media_modes = serializers.ListField(
        child=serializers.ChoiceField(choices=CommunitySession.MediaMode.choices)
    )


def participant_role(obj, mode):
    if obj.is_host:
        return "host"
    return "speaker" if obj.is_speaker or mode == "video" else "listener"


class ActiveParticipantSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    identity = serializers.CharField()
    member_id = serializers.UUIDField(allow_null=True)
    display_name = serializers.CharField()
    role = serializers.SerializerMethodField()
    permissions_pending = serializers.SerializerMethodField()

    def get_role(self, obj) -> str:
        return participant_role(obj, obj.session_media_mode)

    def get_permissions_pending(self, obj) -> bool:
        return obj.status == "admit_pending"


class WebhookResponseSerializer(serializers.Serializer):
    accepted = serializers.BooleanField()
