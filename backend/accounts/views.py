from django.db import transaction
from django.utils import timezone
from drf_spectacular.utils import PolymorphicProxySerializer, extend_schema
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts import services
from accounts.models import User
from accounts.serializers import (
    AccountActionResponseSerializer,
    EmailVerificationSerializer,
    LoginSerializer,
    MFAChallengeResponseSerializer,
    MFAVerifySerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    ProfileUpdateSerializer,
    RefreshSerializer,
    RegistrationSerializer,
    SessionSerializer,
    UserSerializer,
)
from core.audit import record_event
from core.idempotency import idempotent
from core.throttling import AuthThrottle

GENERIC_INSTRUCTIONS = {"detail": "If eligible, instructions have been sent."}


def session_response(issued):
    session = issued.session
    return Response(
        {
            "access": issued.access,
            "refresh": issued.refresh,
            "token_type": "Bearer",
            "expires_in": max(0, int((session.access_expires_at - timezone.now()).total_seconds())),
            "refresh_expires_at": session.refresh_expires_at.isoformat(),
            "user": UserSerializer(session.user).data,
        }
    )


class PublicAuthView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [AuthThrottle]

    def get_authenticate_header(self, request):
        return "Bearer"


class RegisterView(PublicAuthView):
    @extend_schema(request=RegistrationSerializer, responses={202: AccountActionResponseSerializer})
    def post(self, request):
        serializer = RegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.register_user(**serializer.validated_data)
        return Response(GENERIC_INSTRUCTIONS, status=status.HTTP_202_ACCEPTED)


class LoginView(PublicAuthView):
    @extend_schema(
        request=LoginSerializer,
        responses={
            200: PolymorphicProxySerializer(
                component_name="LoginResult",
                serializers=[SessionSerializer, MFAChallengeResponseSerializer],
                resource_type_field_name=None,
            )
        },
    )
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = services.begin_login(**serializer.validated_data)
        if isinstance(result, dict):
            return Response(result)
        return session_response(result)


class RefreshView(PublicAuthView):
    @extend_schema(request=RefreshSerializer, responses={200: SessionSerializer})
    def post(self, request):
        serializer = RefreshSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return session_response(services.rotate_session(serializer.validated_data["refresh"]))


class MFAVerifyView(PublicAuthView):
    @extend_schema(request=MFAVerifySerializer, responses={200: SessionSerializer})
    def post(self, request):
        serializer = MFAVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = services.verify_mfa(
            serializer.validated_data["challenge"], serializer.validated_data["code"]
        )
        if result is None:
            raise AuthenticationFailed("Invalid credentials.")
        return session_response(result)


class VerifyEmailView(PublicAuthView):
    @extend_schema(
        request=EmailVerificationSerializer, responses={200: AccountActionResponseSerializer}
    )
    def post(self, request):
        serializer = EmailVerificationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not services.verify_email(**serializer.validated_data):
            return Response({"detail": "Invalid or expired verification code."}, status=400)
        return Response({"detail": "Email verified."})


class VerificationResendView(PublicAuthView):
    @extend_schema(
        request=PasswordResetRequestSerializer, responses={202: AccountActionResponseSerializer}
    )
    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.request_email_verification(serializer.validated_data["email"])
        return Response(GENERIC_INSTRUCTIONS, status=status.HTTP_202_ACCEPTED)


class PasswordResetRequestView(PublicAuthView):
    @extend_schema(
        request=PasswordResetRequestSerializer, responses={202: AccountActionResponseSerializer}
    )
    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.request_password_reset(serializer.validated_data["email"])
        return Response(GENERIC_INSTRUCTIONS, status=status.HTTP_202_ACCEPTED)


class PasswordResetConfirmView(PublicAuthView):
    @extend_schema(
        request=PasswordResetConfirmSerializer, responses={200: AccountActionResponseSerializer}
    )
    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.confirm_password_reset(**serializer.validated_data)
        return Response({"detail": "Password updated. Sign in again."})


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        services.revoke_session(request.auth, user=request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=UserSerializer)
    def get(self, request):
        return Response(UserSerializer(request.user).data)

    @extend_schema(request=ProfileUpdateSerializer, responses=UserSerializer)
    @idempotent("accounts.profile.update")
    def patch(self, request):
        serializer = ProfileUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            user = User.objects.select_for_update().get(pk=request.user.pk)
            changes = dict(serializer.validated_data)
            expected_version = changes.pop("expected_version")
            if expected_version != user.profile_version:
                return Response(
                    {
                        "code": "version_conflict",
                        "detail": "The profile has changed. Fetch it again.",
                    },
                    status=409,
                )
            for key, value in changes.items():
                setattr(user, key, value)
            if changes:
                user.profile_version += 1
                user.save(update_fields=[*changes, "profile_version", "updated_at"])
                record_event(actor=user, action="auth.profile_updated", target=user)
        return Response(UserSerializer(user).data)
