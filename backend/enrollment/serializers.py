from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import serializers

from core.crypto import decrypt_json
from core.serializers import StrictInputMixin

from .models import (
    ConsentDocument,
    ConsentReceipt,
    Enrollment,
    EnrollmentQuestionnaire,
    EnrollmentTransition,
    MemberProfile,
)


class MemberProfileSerializer(StrictInputMixin, serializers.ModelSerializer):
    expected_version = serializers.IntegerField(write_only=True, min_value=0, max_value=2**31 - 2)
    phone_number = serializers.RegexField(
        regex=r"^\+?[0-9 ()-]{7,32}$", max_length=32, required=False, allow_blank=True
    )

    class Meta:
        model = MemberProfile
        fields = [
            "id",
            "pregnancy_status",
            "estimated_delivery_date",
            "baby_birth_date",
            "phone_number",
            "version",
            "expected_version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "version", "created_at", "updated_at"]

    def validate(self, attrs):
        if "expected_version" not in attrs:
            raise serializers.ValidationError({"expected_version": "This field is required."})

        def value(key):
            return attrs.get(key, getattr(self.instance, key, None))

        state = value("pregnancy_status")
        due = value("estimated_delivery_date")
        born = value("baby_birth_date")
        if state == MemberProfile.PregnancyStatus.PREGNANT and (due is None or born is not None):
            raise serializers.ValidationError(
                "Pregnant profiles require an estimated delivery date and no birth date."
            )
        if state == MemberProfile.PregnancyStatus.POSTPARTUM and (born is None or due is not None):
            raise serializers.ValidationError(
                "Postpartum profiles require a birth date and no estimated delivery date."
            )
        if born is not None and born > timezone.localdate():
            raise serializers.ValidationError(
                {"baby_birth_date": "Birth date cannot be in the future."}
            )
        return attrs

    def validate_phone_number(self, value):
        if value and not 7 <= sum(character in "0123456789" for character in value) <= 15:
            raise serializers.ValidationError("Phone numbers must contain 7 to 15 digits.")
        return value


class ConsentDocumentSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = ConsentDocument
        fields = [
            "id",
            "document_key",
            "version",
            "title",
            "content_sha256",
            "is_required",
            "published_at",
            "is_current",
            "created_at",
        ]


class ConsentDocumentSerializer(ConsentDocumentSummarySerializer):
    class Meta(ConsentDocumentSummarySerializer.Meta):
        fields = [*ConsentDocumentSummarySerializer.Meta.fields, "content"]


class QuestionnaireSerializer(serializers.ModelSerializer):
    class Meta:
        model = EnrollmentQuestionnaire
        fields = ["id", "version", "title", "questions", "published_at"]


class SignConsentSerializer(StrictInputMixin, serializers.Serializer):
    document_id = serializers.UUIDField()
    signed_name = serializers.CharField(min_length=2, max_length=200, trim_whitespace=True)
    accepted = serializers.BooleanField()

    def validate_accepted(self, value):
        if value is not True:
            raise serializers.ValidationError("Consent must be explicitly accepted.")
        return value


class ConsentReceiptSerializer(serializers.ModelSerializer):
    document = ConsentDocumentSummarySerializer(read_only=True)
    signature_method = serializers.SerializerMethodField()

    class Meta:
        model = ConsentReceipt
        fields = [
            "id",
            "document",
            "document_sha256",
            "signature_method",
            "accepted_at",
            "created_at",
        ]

    def get_signature_method(self, obj) -> str:
        # Do not decrypt and repeatedly expose signing evidence in list responses.
        return "typed_name"


class MemberSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = get_user_model()
        fields = ["id", "email", "first_name", "last_name"]


class EnrollmentSerializer(serializers.ModelSerializer):
    member = MemberSummarySerializer(read_only=True)
    questionnaire_id = serializers.UUIDField(read_only=True, allow_null=True)

    class Meta:
        model = Enrollment
        fields = [
            "id",
            "member",
            "status",
            "version",
            "questionnaire_id",
            "submitted_at",
            "approved_at",
            "created_at",
            "updated_at",
        ]


class EnrollmentDetailSerializer(EnrollmentSerializer):
    profile = MemberProfileSerializer(source="member.member_profile", read_only=True)
    answers = serializers.SerializerMethodField()

    class Meta(EnrollmentSerializer.Meta):
        fields = [*EnrollmentSerializer.Meta.fields, "profile", "answers"]

    def get_answers(self, obj) -> dict:
        return decrypt_json(obj.answers_ciphertext) if obj.answers_ciphertext else {}


class SubmitEnrollmentSerializer(StrictInputMixin, serializers.Serializer):
    questionnaire_id = serializers.UUIDField()
    answers = serializers.JSONField()
    expected_version = serializers.IntegerField(min_value=1, max_value=2**31 - 1)


class TransitionEnrollmentSerializer(StrictInputMixin, serializers.Serializer):
    status = serializers.ChoiceField(
        choices=[
            Enrollment.Status.APPROVED,
            Enrollment.Status.SUSPENDED,
            Enrollment.Status.COMPLETED,
        ]
    )
    expected_version = serializers.IntegerField(min_value=1, max_value=2**31 - 1)
    reason = serializers.CharField(max_length=2000, required=False, allow_blank=True)


class EnrollmentTransitionSerializer(serializers.ModelSerializer):
    reason = serializers.SerializerMethodField()
    actor_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = EnrollmentTransition
        fields = ["id", "actor_id", "from_status", "to_status", "version", "reason", "created_at"]

    def get_reason(self, obj) -> str:
        return decrypt_json(obj.reason_ciphertext)["reason"] if obj.reason_ciphertext else ""
