import base64

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.messaging_attestations import attested_member_device
from accounts.models import AuthSession, MemberMessagingDevice, User
from accounts.services import _issue_session_locked
from accounts.tests.test_authentication import member

ENDPOINT = "/api/v1/auth/messaging-device/"
DEVICE = "2eb34c14-263b-4ff3-8853-d6acf38bf826"


def b64(value):
    return base64.b64encode(value).decode().rstrip("=")


def proof(user, *, key=None, device=DEVICE, purpose="member"):
    key = key or Ed25519PrivateKey.generate()
    ed = b64(key.public_key().public_bytes_raw())
    curve = b64(X25519PrivateKey.generate().public_key().public_bytes_raw())
    statement = f"motherwell/{purpose}-messaging-device/v1\n{user.pk}\n{device}\n{ed}\n{curve}"
    return {
        "device_id": device,
        "ed25519": ed,
        "curve25519": curve,
        "signature": b64(key.sign(statement.encode("ascii"))),
    }


class MemberMessagingDeviceTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.member = member()

    def sign_in(self, user, **kwargs):
        issued = _issue_session_locked(user, **kwargs)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {issued.access}")
        return issued

    def submit(self, values):
        return self.client.post(ENDPOINT, values, format="json")

    def test_register_and_repeat_then_reject_changed_signed_key_pairs(self):
        self.sign_in(self.member)
        key = Ed25519PrivateKey.generate()
        body = proof(self.member, key=key)
        self.assertEqual(self.submit(body).status_code, 204)
        self.assertEqual(self.submit(body).status_code, 204)
        # Both a changed curve under the old signing key and a completely
        # new but valid signing key must leave the original pairing intact.
        for changed in [proof(self.member, key=key), proof(self.member)]:
            self.assertEqual(self.submit(changed).status_code, 409)
        expected = {k: v for k, v in body.items() if k != "signature"}
        self.assertEqual(attested_member_device(self.member.id, DEVICE), expected)
        self.assertIsNone(attested_member_device(self.member.id, "ANOTHER_DEVICE"))
        self.assertIsNone(attested_member_device(member("other@example.test").id, DEVICE))
        with self.assertRaises(IntegrityError), transaction.atomic():
            MemberMessagingDevice.objects.filter(member=self.member).update(ed25519="a" * 43)
        User.objects.filter(pk=self.member.pk).update(is_active=False)
        self.assertIsNone(attested_member_device(self.member.id, DEVICE))

    def test_reject_tampered_unknown_or_misbound_fields(self):
        self.sign_in(self.member)
        body = proof(self.member)
        for changed in [
            {"device_id": "OTHER_VALID_DEVICE"},
            {"device_id": "bad/device"},
            {"signature": "x" * 86},
            {"curve25519": body["ed25519"]},
            {"member_id": str(self.member.pk)},
            {"curve25519": "é" * 43},
        ]:
            self.assertEqual(self.submit({**body, **changed}).status_code, 400)
        other = member("other@example.test")
        self.assertEqual(self.submit(proof(other)).status_code, 400)
        self.assertFalse(MemberMessagingDevice.objects.exists())

    def test_only_current_native_member_bearer_may_register(self):
        body = proof(self.member)
        self.assertEqual(self.submit(body).status_code, 401)
        staff = member("staff@example.test", role=User.Role.CARE)
        self.sign_in(staff, mfa_verified_at=timezone.now())
        self.assertEqual(self.submit(body).status_code, 403)
        self.sign_in(staff, mfa_verified_at=timezone.now(), channel=AuthSession.Channel.BROWSER)
        self.assertEqual(self.submit(body).status_code, 401)
        issued = self.sign_in(self.member)
        AuthSession.objects.filter(pk=issued.session.pk).update(revoked_at=timezone.now())
        self.assertEqual(self.submit(body).status_code, 401)
        self.assertFalse(MemberMessagingDevice.objects.exists())
