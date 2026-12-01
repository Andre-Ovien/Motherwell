from rest_framework import serializers

from core.crypto import decrypt_json
from core.serializers import StrictSerializer

from .models import AccountClosureEvent, AccountClosureRequest


class CreateClosureRequestSerializer(StrictSerializer):
    submission_id = serializers.UUIDField()
    current_password = serializers.CharField(max_length=128, trim_whitespace=False, write_only=True)
    acknowledge_retention = serializers.BooleanField()
    reason = serializers.CharField(max_length=2000, allow_blank=True, required=False, default="")

    def validate_acknowledge_retention(self, value):
        if not value:
            raise serializers.ValidationError(
                "Confirm that requesting closure does not immediately erase retained records."
            )
        return value


class ClosureActionSerializer(StrictSerializer):
    expected_version = serializers.IntegerField(min_value=0)
    action = serializers.ChoiceField(choices=["start_review", "close_retained", "decline"])
    note = serializers.CharField(max_length=4000, trim_whitespace=True)


class ClosureSummarySerializer(serializers.ModelSerializer):
    account_closed = serializers.SerializerMethodField()
    records_deleted = serializers.SerializerMethodField()

    class Meta:
        model = AccountClosureRequest
        fields = [
            "id",
            "submission_id",
            "status",
            "version",
            "created_at",
            "updated_at",
            "decided_at",
            "account_closed",
            "records_deleted",
        ]
        read_only_fields = fields

    def get_account_closed(self, row) -> bool:
        return row.status == AccountClosureRequest.Status.CLOSED_RETAINED

    def get_records_deleted(self, row) -> bool:
        return False


class ClosureDetailSerializer(ClosureSummarySerializer):
    reason = serializers.SerializerMethodField()
    result = serializers.SerializerMethodField()

    class Meta(ClosureSummarySerializer.Meta):
        fields = [*ClosureSummarySerializer.Meta.fields, "reason", "result"]

    def get_reason(self, row) -> str:
        return decrypt_json(row.reason_ciphertext)["reason"]

    def get_result(self, row) -> str:
        return decrypt_json(row.result_ciphertext)["note"] if row.result_ciphertext else ""


class StaffClosureSummarySerializer(ClosureSummarySerializer):
    member_id = serializers.UUIDField(read_only=True)

    class Meta(ClosureSummarySerializer.Meta):
        fields = [*ClosureSummarySerializer.Meta.fields, "member_id"]


class StaffClosureDetailSerializer(ClosureDetailSerializer):
    member_id = serializers.UUIDField(read_only=True)
    decided_by_id = serializers.UUIDField(read_only=True, allow_null=True)

    class Meta(ClosureDetailSerializer.Meta):
        fields = [*ClosureDetailSerializer.Meta.fields, "member_id", "decided_by_id"]


class ClosureEventSerializer(serializers.ModelSerializer):
    actor_id = serializers.UUIDField(read_only=True)
    note = serializers.SerializerMethodField()

    class Meta:
        model = AccountClosureEvent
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
        read_only_fields = fields

    def get_note(self, row) -> str:
        return decrypt_json(row.evidence_ciphertext)["note"]
