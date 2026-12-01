from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import patch

import pytest
from django.db import IntegrityError, connections
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.test import APIRequestFactory, force_authenticate
from rest_framework.views import APIView

from accounts.models import User
from core.crypto import decrypt_json
from core.idempotency import idempotent
from core.models import IdempotencyRecord, OutboxEvent
from core.outbox import enqueue


class MutationView(APIView):
    throttle_classes = []

    @idempotent("test.create")
    def post(self, request):
        event = enqueue("test.created", {"private": request.data.get("private", "")})
        return Response(
            {"id": str(event.pk), "private": request.data.get("private", "")}, status=201
        )


def call(user, data=None, key="mutation-key-123", view=MutationView, auth=None):
    request = APIRequestFactory().post(
        "/api/test/", data or {}, format="json", HTTP_IDEMPOTENCY_KEY=key
    )
    force_authenticate(request, user=user, token=auth)
    return view.as_view()(request)


@pytest.mark.django_db
def test_replay_conflict_actor_isolation_and_encrypted_response():
    first = User.objects.create_user(email="first@example.test", password="Password-random-12345")
    other = User.objects.create_user(email="other@example.test", password="Password-random-12345")
    original = call(first, {"private": "sensitive-test-content"})
    replay = call(first, {"private": "sensitive-test-content"})
    assert original.status_code == replay.status_code == 201
    assert original.data == replay.data
    assert replay["Idempotency-Replayed"] == "true"
    assert call(first, {"private": "different"}).status_code == 409
    assert OutboxEvent.objects.count() == 1
    stored = IdempotencyRecord.objects.get()
    assert "sensitive-test-content" not in stored.response_ciphertext
    assert decrypt_json(stored.response_ciphertext) == original.data
    assert call(other, {"private": "sensitive-test-content"}).status_code == 201
    assert OutboxEvent.objects.count() == 2


@pytest.mark.django_db
def test_rejected_mutation_rolls_back_effect_and_key():
    class RejectedView(MutationView):
        @idempotent("test.reject")
        def post(self, request):
            enqueue("test.created", {})
            return Response({"detail": "rejected"}, status=400)

    user = User.objects.create_user(email="first@example.test", password="Password-random-12345")
    assert call(user, view=RejectedView).status_code == 400
    assert not OutboxEvent.objects.exists()
    assert not IdempotencyRecord.objects.exists()


@pytest.mark.django_db
def test_replay_runs_current_object_authorization():
    class RestrictedView(MutationView):
        permitted = True

        def check_idempotency_access(self, request):
            if not self.permitted:
                raise PermissionDenied()

    user = User.objects.create_user(email="first@example.test", password="Password-random-12345")
    assert call(user, view=RestrictedView).status_code == 201
    RestrictedView.permitted = False
    assert call(user, view=RestrictedView).status_code == 403


@pytest.mark.django_db
def test_short_lived_credentials_cannot_replay_after_their_lease_or_custom_guard():
    class CredentialView(MutationView):
        expired = False

        @idempotent("test.credential", max_replay_age_seconds=60)
        def post(self, request):
            return Response({"credential": "synthetic-secret"}, status=201)

        def validate_idempotency_replay(self, request, response_data):
            if self.expired:
                raise PermissionDenied("The credential is no longer valid.")

    user = User.objects.create_user(email="lease@example.test", password="Password-random-12345")
    assert call(user, view=CredentialView).status_code == 201
    CredentialView.expired = True
    assert call(user, view=CredentialView).status_code == 403
    CredentialView.expired = False
    IdempotencyRecord.objects.update(created_at=timezone.now() - timedelta(seconds=61))
    response = call(user, view=CredentialView)
    assert response.status_code == 409
    assert "synthetic-secret" not in str(response.data)


@pytest.mark.django_db
def test_expired_key_cleanup_race_is_a_controlled_conflict():
    user = User.objects.create_user(email="cleanup@example.test", password="Password-random-12345")
    with patch.object(IdempotencyRecord.objects, "create", side_effect=IntegrityError()):
        response = call(user)
    assert response.status_code == 409
    assert response.data["code"] == "idempotency_expired"
    assert not OutboxEvent.objects.exists()


@pytest.mark.django_db
def test_default_retention_policy_still_rejects_successful_expired_snapshot():
    user = User.objects.create_user(email="retention-default@example.test")
    assert call(user).status_code == 201
    IdempotencyRecord.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    denied = call(user)
    assert denied.status_code == 409 and denied.data["code"] == "idempotency_expired"
    assert OutboxEvent.objects.count() == 1


@pytest.mark.django_db
def test_durable_replay_opt_in_never_bypasses_explicit_credential_age_limit():
    class DurableCredentialView(MutationView):
        @idempotent("test.explicit-age", max_replay_age_seconds=60, allow_expired_replay=True)
        def post(self, request):
            return Response({"credential": "synthetic-age-limited-secret"}, status=201)

    user = User.objects.create_user(email="retention-hard-age@example.test")
    assert call(user, view=DurableCredentialView).status_code == 201
    IdempotencyRecord.objects.update(
        created_at=timezone.now() - timedelta(seconds=61),
        expires_at=timezone.now() - timedelta(seconds=1),
    )
    denied = call(user, view=DurableCredentialView)
    assert denied.status_code == 409 and denied.data["code"] == "idempotency_expired"
    assert "synthetic-age-limited-secret" not in str(denied.data)


@pytest.mark.django_db
def test_disabled_account_cannot_write_with_stale_authenticated_user():
    user = User.objects.create_user(email="disabled@example.test", password="Password-random-12345")
    User.objects.filter(pk=user.pk).update(is_active=False)
    assert user.is_active  # Simulates authentication immediately before disable.
    assert call(user).status_code == 403
    assert not OutboxEvent.objects.exists()


@pytest.mark.django_db
def test_revoked_session_cannot_replay_after_authentication():
    from django.utils import timezone

    from accounts.models import AuthSession
    from accounts.services import begin_login

    user = User.objects.create_user(
        email="revoked@example.test",
        password="Password-random-12345",
        email_verified_at=timezone.now(),
    )
    issued = begin_login(user.email, "Password-random-12345")
    assert call(user, auth=issued.session).status_code == 201
    AuthSession.objects.filter(pk=issued.session.pk).update(revoked_at=timezone.now())
    assert call(user, auth=issued.session).status_code == 401
    assert OutboxEvent.objects.count() == 1


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_simultaneous_duplicate_requests_commit_one_effect():
    user = User.objects.create_user(email="race@example.test", password="Password-random-12345")
    barrier = Barrier(2)

    def worker():
        try:
            actor = User.objects.get(pk=user.pk)
            barrier.wait(timeout=5)
            response = call(actor, {"private": "synthetic"})
            return response.status_code, response.data
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: worker(), range(2)))
    assert results[0] == results[1]
    assert results[0][0] == 201
    assert OutboxEvent.objects.count() == IdempotencyRecord.objects.count() == 1
