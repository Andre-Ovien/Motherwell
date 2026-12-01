import base64
import binascii

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from django.db import transaction
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.authentication import BearerAuthentication
from accounts.models import AuthSession, MemberMessagingDevice, User
from core.permissions import IsMember
from core.serializers import StrictSerializer


class MessagingDevicePublicKeysSerializer(StrictSerializer):
    device_id = serializers.RegexField(r"\A[A-Za-z0-9_-]{8,128}\Z", trim_whitespace=False)
    ed25519 = serializers.CharField(min_length=43, max_length=43, trim_whitespace=False)
    curve25519 = serializers.CharField(min_length=43, max_length=43, trim_whitespace=False)


class DeviceProof(MessagingDevicePublicKeysSerializer):
    signature = serializers.CharField(min_length=86, max_length=86, trim_whitespace=False)


class CareDeviceRosterSerializer(serializers.Serializer):
    member_id = serializers.UUIDField()
    staff_id = serializers.UUIDField()
    devices = MessagingDevicePublicKeysSerializer(many=True)


def _base64(value, length):
    try:
        raw = base64.b64decode(value + "=" * (-len(value) % 4), validate=True)
    except (ValueError, binascii.Error):
        raw = b""
    if len(raw) != length or base64.b64encode(raw).decode("ascii").rstrip("=") != value:
        raise ValidationError("Invalid messaging device proof.")
    return raw


def attested_member_device(member_id, device_id):
    """Independent key source. The caller authorizes staff access to this member."""
    return (
        MemberMessagingDevice.objects.filter(
            member_id=member_id,
            member__is_active=True,
            member__role=User.Role.MEMBER,
            member__email_verified_at__isnull=False,
            device_id=device_id,
        )
        .values("device_id", "ed25519", "curve25519")
        .first()
    )


def record_device_proof(owner, values, purpose):
    device = values["device_id"]
    ed, curve = values["ed25519"], values["curve25519"]
    # Fixed ASCII fields and a distinct purpose bind this proof to one
    # account, device and complete key pair. Replays can only confirm it.
    statement = f"motherwell/{purpose}-messaging-device/v1\n{owner.pk}\n{device}\n{ed}\n{curve}"
    public = Ed25519PublicKey.from_public_bytes(_base64(ed, 32))
    _base64(curve, 32)
    try:
        public.verify(_base64(values["signature"], 64), statement.encode("ascii"))
    except InvalidSignature as exc:
        raise ValidationError("Invalid messaging device proof.") from exc
    record, _ = MemberMessagingDevice.objects.get_or_create(
        member=owner, device_id=device, defaults={"ed25519": ed, "curve25519": curve}
    )
    return record.ed25519 == ed and record.curve25519 == curve


class MemberMessagingDeviceView(APIView):
    authentication_classes = [BearerAuthentication]
    permission_classes = [IsAuthenticated, IsMember]

    @extend_schema(request=DeviceProof, responses={204: None})
    @transaction.atomic
    def post(self, request):
        proof = DeviceProof(data=request.data)
        proof.is_valid(raise_exception=True)
        values = proof.validated_data
        member = User.objects.select_for_update().get(pk=request.user.pk)
        now = timezone.now()
        if (
            member.role != User.Role.MEMBER
            or not member.is_active
            or member.email_verified_at is None
            or not isinstance(request.auth, AuthSession)
            or not AuthSession.objects.filter(
                pk=request.auth.pk,
                user=member,
                channel=AuthSession.Channel.API,
                access_digest=request.auth.access_digest,
                revoked_at__isnull=True,
                access_expires_at__gt=now,
                refresh_expires_at__gt=now,
            ).exists()
        ):
            raise AuthenticationFailed("A current member sign-in is required.")
        if not record_device_proof(member, values, "member"):
            return Response({"detail": "The messaging device identity has changed."}, status=409)
        return Response(status=204)


class CareDeviceView(APIView):
    authentication_classes = [BearerAuthentication]
    permission_classes = [IsAuthenticated, IsMember]

    @extend_schema(responses=CareDeviceRosterSerializer)
    def get(self, request, staff_id):
        # Only independently registered public keys for the member's current team.
        devices = (
            MemberMessagingDevice.objects.filter(
                member_id=staff_id,
                member__role__in=(User.Role.CARE, User.Role.CLINICAL, User.Role.ADMIN),
                member__is_active=True,
                member__email_verified_at__isnull=False,
                member__care_assignments__member__email_verified_at__isnull=False,
                member__care_assignments__member=request.user,
                member__care_assignments__is_active=True,
            )
            .order_by("device_id")
            .values("device_id", "ed25519", "curve25519")
        )
        result = Response(
            {"member_id": str(request.user.pk), "staff_id": str(staff_id), "devices": list(devices)}
        )
        result["Cache-Control"] = "private, no-store"
        return result
