from rest_framework import serializers

from core.serializers import StrictSerializer as StrictInputSerializer
from messaging.models import Conversation, Message


class CreateConversationSerializer(StrictInputSerializer):
    submission_id = serializers.UUIDField(required=False)
    category = serializers.ChoiceField(choices=Conversation.Category.choices)
    body = serializers.CharField(max_length=Message.MAX_BODY_LENGTH, trim_whitespace=True)
    callback_requested = serializers.BooleanField(default=False)


class CreateMessageSerializer(StrictInputSerializer):
    submission_id = serializers.UUIDField(required=False)
    body = serializers.CharField(max_length=Message.MAX_BODY_LENGTH, trim_whitespace=True)


class MemberFollowUpInputSerializer(CreateMessageSerializer):
    member_id = serializers.UUIDField()
    submission_id = serializers.UUIDField()
    category = serializers.ChoiceField(
        choices=[pair for pair in Conversation.Category.choices if pair[0] != "urgent"]
    )


class TransitionSerializer(StrictInputSerializer):
    version = serializers.IntegerField(min_value=1)
    action = serializers.ChoiceField(choices=["assign", "resolve", "reopen", "flag"])
    assigned_to = serializers.UUIDField(allow_null=True, required=False)
    flagged = serializers.BooleanField(required=False)

    def validate(self, attrs):
        action = attrs["action"]
        if action == "assign" and "assigned_to" not in attrs:
            raise serializers.ValidationError(
                {"assigned_to": "This field is required for assignment."}
            )
        if action != "assign" and "assigned_to" in attrs:
            raise serializers.ValidationError({"assigned_to": "Only allowed for assignment."})
        if action == "flag" and "flagged" not in attrs:
            raise serializers.ValidationError(
                {"flagged": "This field is required for flag changes."}
            )
        if action != "flag" and "flagged" in attrs:
            raise serializers.ValidationError({"flagged": "Only allowed for flag changes."})
        return attrs


class ConversationSerializer(serializers.ModelSerializer):
    member_id = serializers.UUIDField(read_only=True)
    assigned_to_id = serializers.UUIDField(read_only=True, allow_null=True)

    class Meta:
        model = Conversation
        fields = [
            "id",
            "member_id",
            "assigned_to_id",
            "category",
            "status",
            "callback_requested",
            "flagged",
            "version",
            "last_message_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class MessageSerializer(serializers.ModelSerializer):
    conversation_id = serializers.UUIDField(read_only=True)
    sender_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = Message
        fields = ["id", "conversation_id", "sender_id", "body", "created_at"]
        read_only_fields = fields
