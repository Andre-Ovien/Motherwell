from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from accounts.models import User
from core.serializers import StrictSerializer


class RegistrationSerializer(StrictSerializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)
    first_name = serializers.CharField(max_length=150, required=False, default="", allow_blank=True)
    last_name = serializers.CharField(max_length=150, required=False, default="", allow_blank=True)

    def validate(self, attrs):
        user = User(
            email=attrs["email"], first_name=attrs["first_name"], last_name=attrs["last_name"]
        )
        try:
            validate_password(attrs["password"], user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages}) from exc
        return attrs


class LoginSerializer(StrictSerializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)


class RefreshSerializer(StrictSerializer):
    refresh = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)


class MFAVerifySerializer(StrictSerializer):
    challenge = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)
    code = serializers.RegexField(r"\A[0-9]{6}\Z", write_only=True)


class EmailVerificationCodeField(serializers.RegexField):
    def __init__(self, **kwargs):
        super().__init__(
            r"\A[0-9]{6}\Z", min_length=6, max_length=6, trim_whitespace=False, **kwargs
        )

    def to_internal_value(self, data):
        if not isinstance(data, str):
            self.fail("invalid")
        return super().to_internal_value(data)


class EmailVerificationSerializer(StrictSerializer):
    email = serializers.EmailField(max_length=254)
    code = EmailVerificationCodeField()


class PasswordResetRequestSerializer(StrictSerializer):
    email = serializers.EmailField(max_length=254)


class PasswordResetConfirmSerializer(StrictSerializer):
    user_id = serializers.UUIDField()
    token = serializers.CharField(max_length=256, trim_whitespace=False)
    password = serializers.CharField(write_only=True, max_length=128, trim_whitespace=False)


class ProfileUpdateSerializer(StrictSerializer):
    expected_version = serializers.IntegerField(min_value=0)
    first_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=150, required=False, allow_blank=True)


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "role",
            "email_verified_at",
            "profile_version",
            "created_at",
        ]
        read_only_fields = fields


class AccountActionResponseSerializer(serializers.Serializer):
    detail = serializers.CharField(read_only=True)


class SessionSerializer(serializers.Serializer):
    access = serializers.CharField(read_only=True)
    refresh = serializers.CharField(read_only=True)
    token_type = serializers.CharField(read_only=True)
    expires_in = serializers.IntegerField(read_only=True)
    refresh_expires_at = serializers.DateTimeField(read_only=True)
    user = UserSerializer(read_only=True)


class MFAChallengeResponseSerializer(serializers.Serializer):
    mfa_required = serializers.BooleanField(read_only=True)
    challenge = serializers.CharField(read_only=True)
    expires_in = serializers.IntegerField(read_only=True)
