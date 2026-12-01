from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import StringIO
from threading import Barrier
from unittest.mock import patch

from django.core import mail
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.db import IntegrityError, connections, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts import services
from accounts.email_verification import CODE_TTL, deliver_code_email
from accounts.models import AuthSession, EmailVerificationChallenge, User
from core.crypto import decrypt_json
from core.models import AuditEvent, OutboxEvent
from core.outbox import DeliveryLeaseExpired, claim_batch, deliver, finish

PASSWORD = "Synthetic-only-code-test-password-39!"


def latest_payload():
    event = OutboxEvent.objects.filter(topic="accounts.verify_email").latest("created_at")
    return decrypt_json(event.payload_ciphertext)


def wrong_code(code):
    return "000001" if code == "000000" else "000000"


class EmailCodeAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        with patch("accounts.email_verification.secrets.randbelow", return_value=123):
            self.user = services.register_user(email="code@example.test", password=PASSWORD)
        self.payload = latest_payload()

    def post(self, suffix, data):
        return self.client.post(f"/api/v1/auth/{suffix}/", data, format="json")

    def verify(self, code=None, email=None):
        return self.post(
            "verify-email",
            {"email": email or self.user.email, "code": code or self.payload["code"]},
        )

    def test_registration_queues_a_six_digit_code_with_leading_zeroes_and_keyed_storage(self):
        challenge = EmailVerificationChallenge.objects.get(user=self.user)
        self.assertEqual(self.payload["code"], "000123")
        self.assertEqual(len(challenge.code_digest), 64)
        self.assertNotEqual(challenge.code_digest, self.payload["code"])
        self.assertNotIn("token", self.payload)
        self.assertEqual(challenge.expires_at - challenge.last_sent_at, CODE_TTL)
        self.assertEqual(challenge.attempts, 0)
        self.assertEqual(challenge.sends_in_window, 1)
        self.assertEqual(AuthSession.objects.count(), 0)

    def test_verification_consumes_once_with_normalized_email_and_never_creates_a_session(self):
        accepted = self.verify(email=self.user.email.upper())
        self.assertEqual(accepted.status_code, 200)
        self.assertEqual(accepted.json(), {"detail": "Email verified."})
        self.assertEqual(self.verify().status_code, 400)
        self.user.refresh_from_db()
        self.assertIsNotNone(self.user.email_verified_at)
        self.assertEqual(AuthSession.objects.count(), 0)
        self.assertEqual(AuditEvent.objects.filter(action="auth.email_verified").count(), 1)

    def test_code_input_requires_exact_ascii_string_without_trim_or_coercion(self):
        for value in [
            123456,
            True,
            None,
            "１２３４５６",
            "١٢٣٤٥٦",
            " 00123",
            "000123 ",
            "000123\n",
            "00123",
            "0001234",
        ]:
            with self.subTest(value_type=type(value).__name__):
                response = self.post("verify-email", {"email": self.user.email, "code": value})
                self.assertEqual(response.status_code, 400)
        self.assertEqual(EmailVerificationChallenge.objects.get(user=self.user).attempts, 0)

    def test_legacy_link_payload_is_rejected_and_reset_link_contract_remains_separate(self):
        response = self.post(
            "verify-email", {"user_id": str(self.user.pk), "token": "retired-link-token"}
        )
        self.assertEqual(response.status_code, 400)
        self.user.refresh_from_db()
        self.assertIsNone(self.user.email_verified_at)
        response = self.post(
            "password-reset-confirm",
            {"email": self.user.email, "code": self.payload["code"], "password": PASSWORD},
        )
        self.assertEqual(response.status_code, 400)

    def test_invalid_unknown_inactive_and_staff_accounts_have_the_same_failure(self):
        known = self.verify(wrong_code(self.payload["code"]))
        absent = self.verify(email="absent@example.test")
        User.objects.filter(pk=self.user.pk).update(is_active=False)
        inactive = self.verify()
        User.objects.filter(pk=self.user.pk).update(is_active=True, role=User.Role.CARE)
        staff = self.verify()
        self.assertEqual([r.status_code for r in [known, absent, inactive, staff]], [400] * 4)
        self.assertTrue(all(r.json() == known.json() for r in [absent, inactive, staff]))

    def test_expiry_is_enforced_without_issuing_a_session(self):
        future = timezone.now() + timedelta(minutes=11)
        with patch("accounts.email_verification.timezone.now", return_value=future):
            self.assertEqual(self.verify().status_code, 400)
        self.user.refresh_from_db()
        self.assertIsNone(self.user.email_verified_at)
        self.assertEqual(AuthSession.objects.count(), 0)

    def test_resend_is_generic_cooldown_limited_and_does_not_reset_failed_guesses(self):
        wrong = wrong_code(self.payload["code"])
        for _ in range(2):
            self.assertEqual(self.verify(wrong).status_code, 400)
        known = self.post("verification-resend", {"email": self.user.email})
        absent = self.post("verification-resend", {"email": "absent@example.test"})
        self.assertEqual(known.status_code, 202)
        self.assertEqual(known.json(), absent.json())
        self.assertEqual(OutboxEvent.objects.count(), 1)
        future = timezone.now() + timedelta(seconds=61)
        with patch("accounts.email_verification.timezone.now", return_value=future):
            self.post("verification-resend", {"email": self.user.email})
        current = latest_payload()
        self.assertNotEqual(current["generation"], self.payload["generation"])
        self.assertNotEqual(current["code"], self.payload["code"])
        self.assertEqual(EmailVerificationChallenge.objects.get(user=self.user).attempts, 2)
        self.assertEqual(self.verify().status_code, 400)
        self.assertEqual(self.verify(current["code"]).status_code, 200)

    def test_five_failed_guesses_survive_resend_until_the_hourly_window_rotates(self):
        for _ in range(7):
            self.assertEqual(self.verify(wrong_code(self.payload["code"])).status_code, 400)
        challenge = EmailVerificationChallenge.objects.get(user=self.user)
        self.assertEqual(challenge.attempts, 5)
        self.assertIsNotNone(challenge.consumed_at)
        future = timezone.now() + timedelta(seconds=61)
        with patch("accounts.email_verification.timezone.now", return_value=future):
            self.post("verification-resend", {"email": self.user.email})
        self.assertEqual(OutboxEvent.objects.count(), 1)
        future = timezone.now() + timedelta(hours=1, seconds=1)
        with patch("accounts.email_verification.timezone.now", return_value=future):
            self.post("verification-resend", {"email": self.user.email})
            current = latest_payload()
            self.assertEqual(self.verify(current["code"]).status_code, 200)

    def test_account_send_budget_is_bounded_across_different_requests(self):
        start = timezone.now()
        for step in range(1, 7):
            with patch(
                "accounts.email_verification.timezone.now",
                return_value=start + timedelta(seconds=61 * step),
            ):
                self.assertEqual(
                    self.post("verification-resend", {"email": self.user.email}).status_code, 202
                )
        self.assertEqual(EmailVerificationChallenge.objects.get(user=self.user).sends_in_window, 5)
        self.assertEqual(OutboxEvent.objects.count(), 5)

    def test_database_security_state_changes_invalidate_pending_codes(self):
        User.objects.filter(pk=self.user.pk).update(email="changed@example.test")
        challenge = EmailVerificationChallenge.objects.get(user=self.user)
        self.assertIsNotNone(challenge.consumed_at)
        self.assertEqual(self.verify(email="changed@example.test").status_code, 400)

    def test_database_constraints_bound_attempts_and_sends(self):
        for changes in [{"attempts": 6}, {"sends_in_window": 0}, {"sends_in_window": 6}]:
            with self.assertRaises(IntegrityError), transaction.atomic():
                EmailVerificationChallenge.objects.filter(user=self.user).update(**changes)

    def test_expired_outbox_secrets_are_redacted_in_bounded_batches_without_fake_delivery(self):
        old = timezone.now() - timedelta(minutes=12)
        with patch("accounts.email_verification.timezone.now", return_value=old):
            for n in range(3):
                services.register_user(email=f"old-{n}@example.test", password=PASSWORD)
        event = OutboxEvent.objects.filter(
            created_at__lt=timezone.now() - timedelta(minutes=11)
        ).earliest("created_at", "pk")
        OutboxEvent.objects.filter(pk=event.pk).update(
            failed_at=old, last_error_code="delivery_failed"
        )
        self.assertEqual(services.cleanup_expired_auth(batch_size=1), 1)
        event.refresh_from_db()
        self.assertEqual(event.payload_ciphertext, "")
        self.assertIsNone(event.delivered_at)
        self.assertEqual(event.failed_at, old)
        self.assertEqual(event.last_error_code, "delivery_failed")
        self.assertEqual(OutboxEvent.objects.filter(payload_ciphertext="").count(), 1)
        self.assertTrue(
            OutboxEvent.objects.exclude(pk=event.pk).exclude(payload_ciphertext="").exists()
        )

    def test_purge_command_drains_redaction_only_backlog_across_bounded_batches(self):
        old = timezone.now() - timedelta(minutes=12)
        with patch("accounts.email_verification.timezone.now", return_value=old):
            for n in range(5):
                services.register_user(email=f"backlog-{n}@example.test", password=PASSWORD)
        expired_jobs = OutboxEvent.objects.filter(created_at__lt=old + timedelta(minutes=1))
        self.assertEqual(expired_jobs.exclude(payload_ciphertext="").count(), 5)
        output = StringIO()
        call_command("purge_auth_records", batch_size=2, max_batches=2, stdout=output)
        self.assertIn("Processed 4 records", output.getvalue())
        self.assertEqual(expired_jobs.exclude(payload_ciphertext="").count(), 1)
        output = StringIO()
        call_command("purge_auth_records", batch_size=2, max_batches=2, stdout=output)
        self.assertIn("Processed 1 records", output.getvalue())
        self.assertFalse(expired_jobs.exclude(payload_ciphertext="").exists())
        self.assertFalse(expired_jobs.filter(delivered_at__isnull=False).exists())
        self.assertEqual(EmailVerificationChallenge.objects.count(), 6)
        self.assertEqual(User.objects.count(), 6)
        self.assertEqual(
            OutboxEvent.objects.filter(created_at__gte=old + timedelta(minutes=1))
            .exclude(payload_ciphertext="")
            .count(),
            1,
        )

    def test_email_delivery_refuses_network_work_inside_database_transactions(self):
        with self.assertRaisesMessage(RuntimeError, "outside database transactions"):
            deliver_code_email(self.payload)


class EmailCodeDeliveryTests(TransactionTestCase):
    def setUp(self):
        self.user = services.register_user(email="delivery@example.test", password=PASSWORD)
        self.payload = latest_payload()

    def test_outbox_delivers_the_code_without_a_verification_link_and_erases_success_payload(self):
        event = claim_batch()[0]
        deliver(event)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(self.payload["code"], mail.outbox[0].body)
        self.assertNotIn("token=", mail.outbox[0].body)
        self.assertNotIn("https://", mail.outbox[0].body)
        self.assertEqual(finish(event), 1)
        event.refresh_from_db()
        self.assertEqual(event.payload_ciphertext, "")

    def test_expired_mail_worker_cannot_send_or_acknowledge_an_event(self):
        old = claim_batch()[0]
        OutboxEvent.objects.filter(pk=old.pk).update(
            locked_until=timezone.now() - timedelta(seconds=1)
        )
        with self.assertRaises(DeliveryLeaseExpired) as stale:
            deliver(old)
        self.assertEqual(finish(old, stale.exception), 0)
        self.assertEqual(len(mail.outbox), 0)

        current = claim_batch()[0]
        with self.assertRaises(DeliveryLeaseExpired):
            deliver(old)
        deliver(current)
        self.assertEqual(finish(current), 1)
        self.assertEqual(len(mail.outbox), 1)

    def test_superseded_expired_consumed_and_retired_link_jobs_do_not_send_email(self):
        future = timezone.now() + timedelta(seconds=61)
        with patch("accounts.email_verification.timezone.now", return_value=future):
            services.request_email_verification(self.user.email)
        deliver_code_email(self.payload)
        self.assertEqual(len(mail.outbox), 0)
        current = latest_payload()
        with patch(
            "accounts.email_verification.timezone.now", return_value=future + timedelta(minutes=11)
        ):
            deliver_code_email(current)
        self.assertEqual(len(mail.outbox), 0)
        self.assertTrue(services.verify_email(email=self.user.email, code=current["code"]))
        deliver_code_email(current)
        deliver_code_email({"user_id": str(self.user.pk), "token": "retired-link"})
        self.assertEqual(len(mail.outbox), 0)

    def test_disabled_account_job_is_suppressed(self):
        User.objects.filter(pk=self.user.pk).update(is_active=False)
        deliver_code_email(self.payload)
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(LOCAL_DEVELOPMENT=True, DEVELOPMENT_TERMINAL_VERIFICATION_CODES=True)
    def test_explicit_local_output_prints_only_valid_code_and_acknowledges_delivery(self):
        output = StringIO()
        event = claim_batch()[0]
        with patch("sys.stdout", output):
            deliver(event)
        self.assertEqual(
            output.getvalue(),
            f"MotherWell development verification code: {self.payload['code']}\n",
        )
        self.assertNotIn(self.user.email, output.getvalue())
        self.assertNotIn(PASSWORD, output.getvalue())
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(finish(event), 1)
        event.refresh_from_db()
        self.assertEqual(event.payload_ciphertext, "")

    @override_settings(LOCAL_DEVELOPMENT=False, DEVELOPMENT_TERMINAL_VERIFICATION_CODES=True)
    def test_terminal_output_refuses_nonlocal_settings_without_exposing_code(self):
        output = StringIO()
        with patch("sys.stdout", output), self.assertRaises(ImproperlyConfigured):
            deliver_code_email(self.payload)
        self.assertEqual(output.getvalue(), "")
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(LOCAL_DEVELOPMENT=True, DEVELOPMENT_TERMINAL_VERIFICATION_CODES=True)
    def test_local_output_still_suppresses_consumed_and_retired_challenges(self):
        self.assertTrue(services.verify_email(email=self.user.email, code=self.payload["code"]))
        output = StringIO()
        with patch("sys.stdout", output):
            deliver_code_email(self.payload)
            deliver_code_email({"user_id": str(self.user.pk), "token": "retired-link"})
        self.assertEqual(output.getvalue(), "")


class EmailCodeConcurrencyTests(TransactionTestCase):
    def setUp(self):
        self.user = services.register_user(email="race@example.test", password=PASSWORD)
        self.payload = latest_payload()

    def race(self, callbacks):
        barrier = Barrier(len(callbacks))

        def invoke(callback):
            try:
                barrier.wait(timeout=10)
                return callback()
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=len(callbacks)) as executor:
            return list(executor.map(invoke, callbacks))

    def test_same_code_can_only_be_consumed_once_under_concurrency(self):
        def verify():
            return services.verify_email(email=self.user.email, code=self.payload["code"])

        self.assertEqual(sorted(self.race([verify, verify])), [False, True])
        self.assertEqual(AuthSession.objects.count(), 0)
        self.assertEqual(AuditEvent.objects.filter(action="auth.email_verified").count(), 1)

    def test_simultaneous_resends_only_issue_one_new_generation(self):
        EmailVerificationChallenge.objects.filter(user=self.user).update(
            last_sent_at=timezone.now() - timedelta(seconds=61)
        )

        def resend():
            return services.request_email_verification(self.user.email)

        self.race([resend, resend])
        self.assertEqual(OutboxEvent.objects.count(), 2)
        self.assertEqual(EmailVerificationChallenge.objects.get(user=self.user).sends_in_window, 2)

    def test_concurrent_wrong_guesses_cannot_lose_attempt_updates(self):
        wrong = wrong_code(self.payload["code"])

        def verify():
            return services.verify_email(email=self.user.email, code=wrong)

        self.assertEqual(self.race([verify] * 7), [False] * 7)
        challenge = EmailVerificationChallenge.objects.get(user=self.user)
        self.assertEqual(challenge.attempts, 5)
        self.assertIsNotNone(challenge.consumed_at)

    def test_verification_and_resend_have_consistent_serialized_outcomes(self):
        EmailVerificationChallenge.objects.filter(user=self.user).update(
            last_sent_at=timezone.now() - timedelta(seconds=61)
        )
        results = self.race(
            [
                lambda: services.verify_email(email=self.user.email, code=self.payload["code"]),
                lambda: services.request_email_verification(self.user.email),
            ]
        )
        self.user.refresh_from_db()
        self.assertEqual(self.user.email_verified_at is not None, results[0])
        self.assertEqual(OutboxEvent.objects.count(), 1 if results[0] else 2)
