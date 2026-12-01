from rest_framework import serializers

from core.serializers import StrictSerializer

from .models import Notification, NotificationPreference, PushDevice


class RegisterDeviceSerializer(StrictSerializer):
    installation_id = serializers.UUIDField()
    platform = serializers.ChoiceField(choices=PushDevice.Platform.choices)
    token = serializers.CharField(
        min_length=20, max_length=4096, trim_whitespace=False, write_only=True
    )
    expected_version = serializers.IntegerField(min_value=0)


class DeviceSerializer(serializers.ModelSerializer):
    class Meta:
        model = PushDevice
        fields = [
            "id",
            "installation_id",
            "platform",
            "is_active",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class VersionSerializer(StrictSerializer):
    expected_version = serializers.IntegerField(min_value=1)


class PreferenceInputSerializer(StrictSerializer):
    expected_version = serializers.IntegerField(min_value=0)
    push_enabled = serializers.BooleanField(required=False)
    messages = serializers.BooleanField(required=False)
    program = serializers.BooleanField(required=False)
    sessions = serializers.BooleanField(required=False)
    community = serializers.BooleanField(required=False)
    care = serializers.BooleanField(required=False)


class PreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationPreference
        fields = ["push_enabled", "messages", "program", "sessions", "community", "care", "version"]
        read_only_fields = fields


class NotificationSerializer(serializers.ModelSerializer):
    destination_url = serializers.SerializerMethodField()

    def get_destination_url(self, obj) -> str | None:
        target = getattr(obj, "resolved_target_id", None)
        if target is None:
            # Relation destinations are projected by the authorized queryset.
            # Never issue serializer queries or guess a URL from a source UUID.
            if obj.target_type in {"message", "session_reminder", "registration"}:
                return None
            target = obj.target_id
        staff = getattr(obj, "is_staff_destination", False)
        if obj.target_type == "enrollment":
            return f"/api/v1/enrollment/staff/{target}/" if staff else "/api/v1/enrollment/me/"
        if obj.target_type == "message":
            return f"/api/v1/messaging/conversations/{target}/"
        if obj.target_type == "checkin":
            return f"/api/v1/wellness/staff/{target}/"
        if obj.target_type == "concern":
            return f"/api/v1/crisis/concerns/staff/{target}/"
        if obj.target_type in {"session_reminder", "registration", "session"}:
            prefix = "staff/" if staff else ""
            return f"/api/v1/community/sessions/{prefix}{target}/"
        if obj.target_type == "community_post":
            return f"/api/v1/community/moderation/posts/{target}/"
        if obj.target_type == "community_report":
            return f"/api/v1/community/moderation/reports/{target}/"
        if obj.target_type == "announcement":
            return f"/api/v1/program/announcements/{target}/"
        return None

    class Meta:
        model = Notification
        fields = [
            "id",
            "kind",
            "target_type",
            "target_id",
            "destination_url",
            "created_at",
            "read_at",
            "expires_at",
        ]
        read_only_fields = fields


class EmptySerializer(StrictSerializer):
    pass


class UnreadCountSerializer(serializers.Serializer):
    unread_count = serializers.IntegerField()
