from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import patch

import pyotp
from django.contrib.auth.tokens import default_token_generator
from django.db import IntegrityError, close_old_connections, connections, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework.test import APIClient

from accounts import services
from accounts.authentication import token_digest
from accounts.models import (
    AuthSession,
    CareAssignment,
    EmailVerificationChallenge,
    MFAChallenge,
    MFADevice,
    User,
)
from core.crypto import decrypt_json, encrypt_json
from core.models import OutboxEvent

PASSWORD = "Correct-horse-battery-47!"
FAST_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


def member(email="member@example.test", **kwargs):
    return User.objects.create_user(email, PASSWORD, email_verified_at=timezone.now(), **kwargs)


@override_settings(PASSWORD_HASHERS=FAST_HASHERS)
class AuthenticationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        patcher = patch("core.throttling.AuthThrottle.allow_request", return_value=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def post(self, endpoint, data):
        return self.client.post(f"/api/v1/auth/{endpoint}/", data, format="json")

    def login(self, user):
        return self.post("login", {"email": user.email, "password": PASSWORD})

    def test_registration_is_generic_and_case_insensitively_unique(self):
        first = self.post("register", {"email": "MOM@example.test", "password": PASSWORD})
        second = self.post("register", {"email": "mom@EXAMPLE.test", "password": PASSWORD})
        self.assertEqual(first.status_code, 202)
        self.assertEqual(second.status_code, 202)
        self.assertEqual(first.json(), second.json())
        self.assertEqual(User.objects.count(), 1)
        user = User.objects.get()
        self.assertEqual(user.email, "mom@example.test")
        self.assertIsNone(user.email_verified_at)
        self.assertTrue(user.check_password(PASSWORD))
        self.assertNotIn("access", first.json())

    def test_registration_rejects_privilege_fields(self):
        for field, value in [("role", "admin"), ("is_staff", True), ("is_superuser", True)]:
            response = self.post(
                "register", {"email": "mom@example.test", "password": PASSWORD, field: value}
            )
            self.assertEqual(response.status_code, 400)
        self.assertEqual(User.objects.count(), 0)

    def test_password_validation_and_length_limit(self):
        for password in ["short", "x" * 129]:
            self.assertEqual(
                self.post(
                    "register", {"email": "mom@example.test", "password": password}
                ).status_code,
                400,
            )

    def test_database_enforces_case_insensitive_email_and_assignment_uniqueness(self):
        user = member()
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.bulk_create([User(email=user.email.upper())])
        staff = member("staff@example.test", role=User.Role.CARE)
        CareAssignment.objects.create(member=user, staff=staff)
        with self.assertRaises(IntegrityError), transaction.atomic():
            CareAssignment.objects.create(member=user, staff=staff)
        with self.assertRaises(IntegrityError), transaction.atomic():
            CareAssignment.objects.create(member=user, staff=user)

    def test_invalid_unverified_inactive_logins_are_identical(self):
        unverified = User.objects.create_user("new@example.test", PASSWORD)
        inactive = member("inactive@example.test", is_active=False)
        results = [
            self.post("login", {"email": "absent@example.test", "password": PASSWORD}),
            self.login(unverified),
            self.login(inactive),
        ]
        self.assertEqual([response.status_code for response in results], [401, 401, 401])
        self.assertEqual(results[0].json()["detail"], results[1].json()["detail"])
        self.assertEqual(results[1].json()["detail"], results[2].json()["detail"])
        self.assertEqual(AuthSession.objects.count(), 0)

    def test_access_tokens_are_hashed_and_inactive_user_is_immediately_denied(self):
        user = member()
        response = self.login(user)
        self.assertEqual(response.status_code, 200)
        tokens = response.json()
        session = AuthSession.objects.get()
        self.assertEqual(session.access_digest, token_digest(tokens["access"]))
        self.assertEqual(session.refresh_digest, token_digest(tokens["refresh"]))
        self.assertNotEqual(session.access_digest, tokens["access"])
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 200)
        User.objects.filter(pk=user.pk).update(is_active=False)
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 401)

    def test_disable_then_reenable_does_not_revive_credentials(self):
        user = member()
        tokens = self.login(user).json()
        User.objects.filter(pk=user.pk).update(is_active=False)
        User.objects.filter(pk=user.pk).update(is_active=True)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 401)
        self.assertEqual(self.post("refresh", {"refresh": tokens["refresh"]}).status_code, 401)
        self.assertEqual(self.login(user).status_code, 200)

    def test_direct_password_update_revokes_existing_credentials(self):
        user = member()
        tokens = self.login(user).json()
        user.set_password("Replacement-password-395!")
        User.objects.filter(pk=user.pk).update(password=user.password)
        self.assertIsNotNone(AuthSession.objects.get().revoked_at)
        self.assertEqual(self.post("refresh", {"refresh": tokens["refresh"]}).status_code, 401)

    def test_direct_mfa_rotation_revokes_sessions_and_pending_challenges(self):
        staff, secret = self.staff_with_device()
        challenge = self.login(staff).json()["challenge"]
        issued = self.post("mfa/verify", {"challenge": challenge, "code": pyotp.TOTP(secret).now()})
        self.assertEqual(issued.status_code, 200)
        pending = self.login(staff).json()["challenge"]
        MFADevice.objects.filter(user=staff).update(
            secret_ciphertext=encrypt_json({"secret": pyotp.random_base32()})
        )
        self.assertIsNotNone(AuthSession.objects.get().revoked_at)
        self.assertIsNotNone(
            MFAChallenge.objects.get(token_digest=token_digest(pending)).consumed_at
        )

    def test_expired_auth_cleanup_is_bounded_and_preserves_live_sessions(self):
        user = member()
        old = timezone.now() - timedelta(days=10)
        for number in range(3):
            AuthSession.objects.create(
                user=user,
                access_digest=token_digest(f"old-access-{number}"),
                refresh_digest=token_digest(f"old-refresh-{number}"),
                access_expires_at=old,
                refresh_expires_at=old,
            )
            MFAChallenge.objects.create(
                user=user, token_digest=token_digest(f"old-challenge-{number}"), expires_at=old
            )
        live = self.login(user).json()
        self.assertEqual(services.cleanup_expired_auth(batch_size=1), 2)
        self.assertEqual(AuthSession.objects.count(), 3)
        self.assertEqual(MFAChallenge.objects.count(), 2)
        self.assertIsNone(
            AuthSession.objects.get(access_digest=token_digest(live["access"])).revoked_at
        )

    def test_refresh_rotates_both_tokens_and_rejects_replay(self):
        user = member()
        old = self.login(user).json()
        original_expiry = AuthSession.objects.get().refresh_expires_at
        response = self.post("refresh", {"refresh": old["refresh"]})
        self.assertEqual(response.status_code, 200)
        new = response.json()
        self.assertNotEqual(old["access"], new["access"])
        self.assertNotEqual(old["refresh"], new["refresh"])
        self.assertEqual(AuthSession.objects.get().refresh_expires_at, original_expiry)
        self.assertEqual(self.post("refresh", {"refresh": old["refresh"]}).status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {old['access']}")
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {new['access']}")
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 200)

    @override_settings(AUTH_MAX_SESSIONS=2)
    def test_active_session_cap_revokes_the_oldest_session(self):
        user = member()
        first = self.login(user).json()
        self.login(user)
        self.login(user)
        self.assertEqual(AuthSession.objects.filter(revoked_at__isnull=True).count(), 2)
        self.assertIsNotNone(
            AuthSession.objects.get(access_digest=token_digest(first["access"])).revoked_at
        )

    def test_logout_revokes_access_and_refresh(self):
        tokens = self.login(member()).json()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        self.assertEqual(self.post("logout", {}).status_code, 204)
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 401)
        self.assertEqual(self.post("refresh", {"refresh": tokens["refresh"]}).status_code, 401)

    def test_profile_does_not_allow_role_email_or_status_changes(self):
        user = member()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.login(user).json()['access']}")
        for field, value in [
            ("role", "admin"),
            ("email", "other@example.test"),
            ("is_active", False),
        ]:
            self.assertEqual(
                self.client.patch(
                    "/api/v1/auth/me/",
                    {field: value, "expected_version": 0},
                    format="json",
                    HTTP_IDEMPOTENCY_KEY=f"profile-attempt-{field}",
                ).status_code,
                400,
            )
        response = self.client.patch(
            "/api/v1/auth/me/",
            {"first_name": "A mother", "expected_version": 0},
            format="json",
            HTTP_IDEMPOTENCY_KEY="profile-update-001",
        )
        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.first_name, "A mother")
        self.assertEqual(user.role, User.Role.MEMBER)

    def test_profile_rejects_stale_versions_and_replays_retries(self):
        user = member()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {self.login(user).json()['access']}")
        body = {"first_name": "First", "expected_version": 0}
        first = self.client.patch(
            "/api/v1/auth/me/", body, format="json", HTTP_IDEMPOTENCY_KEY="profile-update-once"
        )
        replay = self.client.patch(
            "/api/v1/auth/me/", body, format="json", HTTP_IDEMPOTENCY_KEY="profile-update-once"
        )
        conflict = self.client.patch(
            "/api/v1/auth/me/",
            {"first_name": "Stale", "expected_version": 0},
            format="json",
            HTTP_IDEMPOTENCY_KEY="profile-update-stale",
        )
        self.assertEqual(first.status_code, 200)
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(replay["Idempotency-Replayed"], "true")
        self.assertEqual(conflict.status_code, 409)
        user.refresh_from_db()
        self.assertEqual(user.first_name, "First")
        self.assertEqual(user.profile_version, 1)

    def test_verification_code_is_one_time_and_does_not_create_session(self):
        user = User.objects.create_user("verify@example.test", PASSWORD)
        services.request_email_verification(user.email)
        payload = decrypt_json(
            OutboxEvent.objects.get(topic="accounts.verify_email").payload_ciphertext
        )
        body = {"email": user.email, "code": payload["code"]}
        self.assertEqual(self.post("verify-email", body).status_code, 200)
        self.assertEqual(self.post("verify-email", body).status_code, 400)
        user.refresh_from_db()
        self.assertIsNotNone(user.email_verified_at)
        self.assertEqual(AuthSession.objects.count(), 0)

    def test_expired_verification_can_be_resent_without_exposing_account_existence(self):
        user = User.objects.create_user("verify@example.test", PASSWORD)
        services.request_email_verification(user.email)
        expired = decrypt_json(
            OutboxEvent.objects.get(topic="accounts.verify_email").payload_ciphertext
        )["code"]
        EmailVerificationChallenge.objects.filter(user=user).update(
            expires_at=timezone.now() - timedelta(seconds=1),
            last_sent_at=timezone.now() - timedelta(seconds=61),
        )
        self.assertEqual(
            self.post("verify-email", {"email": user.email, "code": expired}).status_code, 400
        )
        known = self.post("verification-resend", {"email": user.email})
        unknown = self.post("verification-resend", {"email": "absent@example.test"})
        self.assertEqual(known.status_code, 202)
        self.assertEqual(known.json(), unknown.json())
        event = OutboxEvent.objects.filter(topic="accounts.verify_email").latest("created_at")
        payload = decrypt_json(event.payload_ciphertext)
        self.assertEqual(
            self.post("verify-email", {"email": user.email, "code": payload["code"]}).status_code,
            200,
        )

    def test_password_reset_is_generic_and_revokes_all_sessions(self):
        user = member()
        tokens = self.login(user).json()
        known = self.post("password-reset-request", {"email": user.email})
        absent = self.post("password-reset-request", {"email": "absent@example.test"})
        self.assertEqual(known.status_code, 202)
        self.assertEqual(known.json(), absent.json())
        token = default_token_generator.make_token(user)
        body = {"user_id": str(user.pk), "token": token, "password": "Replacement-password-395!"}
        self.assertEqual(self.post("password-reset-confirm", body).status_code, 200)
        self.assertEqual(self.post("password-reset-confirm", body).status_code, 400)
        self.assertEqual(self.post("refresh", {"refresh": tokens["refresh"]}).status_code, 401)
        user.refresh_from_db()
        self.assertTrue(user.check_password(body["password"]))

    def staff_with_device(self):
        staff = member("clinician@example.test", role=User.Role.CLINICAL)
        secret = pyotp.random_base32()
        MFADevice.objects.create(user=staff, secret_ciphertext=encrypt_json({"secret": secret}))
        return staff, secret

    def test_staff_password_never_returns_tokens_and_missing_mfa_fails_closed(self):
        staff = member("care@example.test", role=User.Role.CARE)
        response = self.login(staff)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["mfa_required"])
        self.assertNotIn("access", response.json())
        self.assertEqual(AuthSession.objects.count(), 0)
        denied = self.post(
            "mfa/verify", {"challenge": response.json()["challenge"], "code": "123456"}
        )
        self.assertEqual(denied.status_code, 401)

    def test_staff_totp_is_required_and_cannot_be_replayed(self):
        staff, secret = self.staff_with_device()
        code = pyotp.TOTP(secret).now()
        challenge = self.login(staff).json()["challenge"]
        response = self.post("mfa/verify", {"challenge": challenge, "code": code})
        self.assertEqual(response.status_code, 200)
        self.assertIsNotNone(AuthSession.objects.get().mfa_verified_at)
        self.assertEqual(
            self.post("mfa/verify", {"challenge": challenge, "code": code}).status_code, 401
        )
        another = self.login(staff).json()["challenge"]
        self.assertEqual(
            self.post("mfa/verify", {"challenge": another, "code": code}).status_code, 401
        )
        self.assertEqual(AuthSession.objects.count(), 1)

    def test_failed_mfa_attempts_commit_and_exhaust_the_challenge(self):
        staff, secret = self.staff_with_device()
        challenge = self.login(staff).json()["challenge"]
        # All three valid-window values are excluded, eliminating random test collisions.
        totp = pyotp.TOTP(secret)
        now = timezone.now().timestamp()
        valid = {totp.at(now + offset) for offset in [-30, 0, 30]}
        wrong = next(f"{number:06d}" for number in range(10) if f"{number:06d}" not in valid)
        for _ in range(6):
            self.assertEqual(
                self.post("mfa/verify", {"challenge": challenge, "code": wrong}).status_code, 401
            )
        record = MFAChallenge.objects.get(token_digest=token_digest(challenge))
        self.assertEqual(record.attempts, 5)
        self.assertIsNotNone(record.consumed_at)
        self.assertEqual(AuthSession.objects.count(), 0)

    def test_staff_bearer_session_without_mfa_cannot_authenticate(self):
        staff = member("care@example.test", role=User.Role.CARE)
        now = timezone.now()
        AuthSession.objects.create(
            user=staff,
            access_digest=token_digest("mwa_test-only-token"),
            refresh_digest=token_digest("mwr_test-only-token"),
            access_expires_at=now + timedelta(minutes=10),
            refresh_expires_at=now + timedelta(hours=1),
        )
        self.client.credentials(HTTP_AUTHORIZATION="Bearer mwa_test-only-token")
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 401)


@override_settings(PASSWORD_HASHERS=FAST_HASHERS)
class SessionConcurrencyTests(TransactionTestCase):
    def run_concurrently(self, callback, count=2):
        barrier = Barrier(count)

        def worker():
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return callback()
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=count) as pool:
            return list(pool.map(lambda _: worker(), range(count)))

    def test_two_refreshes_allow_exactly_one_rotation(self):
        user = member()
        issued = services.begin_login(user.email, PASSWORD)

        def refresh():
            try:
                services.rotate_session(issued.refresh)
                return "rotated"
            except AuthenticationFailed:
                return "rejected"

        self.assertCountEqual(self.run_concurrently(refresh), ["rotated", "rejected"])
        self.assertEqual(AuthSession.objects.count(), 1)

    def test_concurrent_mfa_verification_issues_only_one_session(self):
        staff = member("staff@example.test", role=User.Role.CARE)
        secret = pyotp.random_base32()
        MFADevice.objects.create(user=staff, secret_ciphertext=encrypt_json({"secret": secret}))
        challenge = services.begin_login(staff.email, PASSWORD)["challenge"]
        code = pyotp.TOTP(secret).now()
        outcomes = self.run_concurrently(lambda: services.verify_mfa(challenge, code) is not None)
        self.assertCountEqual(outcomes, [True, False])
        self.assertEqual(AuthSession.objects.count(), 1)

    @override_settings(AUTH_MAX_SESSIONS=2)
    def test_concurrent_logins_enforce_the_session_cap(self):
        user = member()
        self.run_concurrently(lambda: services.begin_login(user.email, PASSWORD), count=4)
        self.assertEqual(AuthSession.objects.filter(revoked_at__isnull=True).count(), 2)

    def test_concurrent_registration_creates_only_one_case_insensitive_account(self):
        self.run_concurrently(
            lambda: services.register_user(email="same@example.test", password=PASSWORD)
        )
        self.assertEqual(User.objects.filter(email="same@example.test").count(), 1)

    def test_password_reset_token_cannot_be_consumed_twice_concurrently(self):
        user = member()
        token = default_token_generator.make_token(user)

        def reset():
            try:
                services.confirm_password_reset(
                    user_id=user.pk, token=token, password="Replacement-password-395!"
                )
                return "updated"
            except ValidationError:
                return "rejected"

        self.assertCountEqual(self.run_concurrently(reset), ["updated", "rejected"])
