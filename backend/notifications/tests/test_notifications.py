from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from uuid import uuid4

import pytest
from django.db import DatabaseError, close_old_connections, connection, transaction
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import AuthSession, User
from core.crypto import decrypt_json
from notifications import delivery, routing, services
from notifications.models import Notification, NotificationPreference, PushDelivery, PushDevice
from notifications.providers import fcm

pytestmark = pytest.mark.django_db(transaction=True)


def identity(label=None, role="member"):
    user = User.objects.create_user(
        email=f"{label or uuid4()}@example.test", role=role, email_verified_at=timezone.now()
    )
    session = AuthSession.objects.create(
        user=user,
        access_digest=str(uuid4()),
        refresh_digest=str(uuid4()),
        access_expires_at=timezone.now() + timedelta(minutes=15),
        refresh_expires_at=timezone.now() + timedelta(days=1),
        mfa_verified_at=timezone.now() if role != "member" else None,
    )
    client = APIClient()
    client.force_authenticate(user, session)
    return user, session, client


def register(user, session, *, installation=None, token=None, version=0):
    return services.register_device(
        actor=user,
        auth_session=session,
        installation_id=installation or uuid4(),
        platform="ios",
        token=token or f"synthetic-token-{uuid4()}",
        expected_version=version,
    )[0]


def notification(user, *, source_key=None, expires_at=None):
    return services.create_notification(
        recipient_id=user.pk,
        source_key=source_key or str(uuid4()),
        kind="program",
        target_type="announcement",
        target_id=uuid4(),
        expires_at=expires_at,
    )[0]


def pending(user=None):
    user, session, client = identity() if user is None else user
    device = register(user, session)
    NotificationPreference.objects.create(user=user, push_enabled=True)
    item = notification(user)
    return user, session, client, device, item, PushDelivery.objects.get(notification=item)


def post(client, path, body=None, key=None):
    return client.post(path, body or {}, format="json", HTTP_IDEMPOTENCY_KEY=key or str(uuid4()))


@pytest.fixture(autouse=True)
def visible_sources(monkeypatch):
    monkeypatch.setattr(routing, "source_visible", lambda user, row: True)
    monkeypatch.setattr(routing, "visible_notifications", lambda user, rows: rows)


def test_devices_are_session_bound_encrypted_and_never_return_tokens():
    user, session, client = identity()
    raw = f"synthetic-private-token-{uuid4()}"
    response = post(
        client,
        "/api/v1/notifications/devices/",
        {
            "installation_id": str(uuid4()),
            "platform": "ios",
            "token": raw,
            "expected_version": 0,
        },
    )
    assert response.status_code == 201, response.data
    device = PushDevice.objects.get(pk=response.data["id"])
    assert device.auth_session_id == session.pk and device.user_id == user.pk
    assert raw not in str(response.data) and raw not in device.token_ciphertext
    assert decrypt_json(device.token_ciphertext) == {"token": raw}
    listed = client.get("/api/v1/notifications/devices/")
    assert listed.status_code == 200 and "token" not in str(listed.data)


def test_registration_requires_real_session_and_rejects_unverified_user():
    user, _, client = identity()
    client.force_authenticate(user)
    body = {
        "installation_id": str(uuid4()),
        "platform": "ios",
        "token": "x" * 30,
        "expected_version": 0,
    }
    assert post(client, "/api/v1/notifications/devices/", body).status_code == 403
    user.email_verified_at = None
    user.save(update_fields=["email_verified_at"])
    assert client.get("/api/v1/notifications/inbox/").status_code == 403
    assert not PushDevice.objects.exists()


def test_registration_permanent_installation_dedup_and_stale_version():
    user, session, client = identity()
    install, raw = uuid4(), "x" * 40
    first = register(user, session, installation=install, token=raw)
    same = register(user, session, installation=install, token=raw, version=1)
    assert first.pk == same.pk and same.version == 1 and PushDevice.objects.count() == 1
    with pytest.raises(services.Conflict):
        register(user, session, installation=install, token="y" * 40)
    body = {
        "installation_id": str(install),
        "platform": "android",
        "token": "y" * 40,
        "expected_version": 1,
    }
    key = str(uuid4())
    updated = post(client, "/api/v1/notifications/devices/", body, key)
    assert updated.status_code == 200 and updated.data["version"] == 2
    replay = post(client, "/api/v1/notifications/devices/", body, key)
    assert replay.status_code == 200 and replay["Idempotency-Replayed"] == "true"
    register(user, session, installation=install, token="z" * 40, version=2)
    assert post(client, "/api/v1/notifications/devices/", body, key).status_code == 409


def test_cross_account_installation_or_active_token_cannot_be_stolen():
    first, first_session, _ = identity()
    second, second_session, second_api = identity()
    install, raw = uuid4(), "x" * 40
    device = register(first, first_session, installation=install, token=raw)
    with pytest.raises(services.Conflict):
        register(second, second_session, installation=install, token=raw, version=1)
    with pytest.raises(services.Conflict):
        register(second, second_session, token=raw)
    response = post(
        second_api, f"/api/v1/notifications/devices/{device.pk}/", {"expected_version": 1}
    )
    assert response.status_code == 404
    assert second_api.get("/api/v1/notifications/devices/").data["results"] == []


def test_logged_out_shared_device_token_can_be_bound_to_new_installation_without_history():
    first, first_session, _ = identity()
    old_device = register(first, first_session, token="x" * 40)
    NotificationPreference.objects.create(user=first, push_enabled=True)
    old_notification = notification(first)
    assert PushDelivery.objects.filter(notification=old_notification).count() == 1
    first_session.revoked_at = timezone.now()
    first_session.save(update_fields=["revoked_at"])
    old_device.refresh_from_db()
    assert not old_device.is_active and old_device.token_ciphertext == ""
    second, second_session, _ = identity()
    new_device = register(second, second_session, token="x" * 40)
    assert new_device.user_id == second.pk
    assert not PushDelivery.objects.filter(
        notification=old_notification, device=new_device
    ).exists()


def test_device_limit_and_unregister_versioning():
    user, session, client = identity()
    devices = [register(user, session) for _ in range(5)]
    with pytest.raises(Exception) as error:
        register(user, session)
    assert "Unregister" in str(error.value)
    target = devices[0]
    assert (
        post(
            client, f"/api/v1/notifications/devices/{target.pk}/", {"expected_version": 2}
        ).status_code
        == 409
    )
    disabled = post(client, f"/api/v1/notifications/devices/{target.pk}/", {"expected_version": 1})
    assert disabled.status_code == 200 and not disabled.data["is_active"]
    target.refresh_from_db()
    assert target.token_ciphertext == "" and target.version == 2
    register(user, session)


def test_explicit_opt_in_and_category_preference_gate_delivery():
    user, session, client = identity()
    register(user, session)
    defaults = client.get("/api/v1/notifications/preferences/")
    assert (
        defaults.status_code == 200
        and defaults.data["push_enabled"] is False
        and defaults.data["version"] == 0
    )
    notification(user)
    assert not PushDelivery.objects.exists()
    changed = client.patch(
        "/api/v1/notifications/preferences/",
        {"expected_version": 0, "push_enabled": True, "program": False},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    assert changed.status_code == 200 and changed.data["version"] == 1
    notification(user)
    assert not PushDelivery.objects.exists()
    services.update_preferences(actor=user, expected_version=1, program=True)
    notification(user)
    assert PushDelivery.objects.count() == 1
    # Opting in never replays notifications originally materialized as inbox-only.
    assert Notification.objects.count() == 3


def test_notification_and_device_dispatch_are_permanently_deduplicated():
    user, session, _ = identity()
    register(user, session)
    NotificationPreference.objects.create(user=user, push_enabled=True)
    metadata = dict(
        recipient_id=user.pk,
        source_key="program:permanent-source",
        kind="program",
        target_type="announcement",
        target_id=uuid4(),
    )
    first, created = services.create_notification(**metadata)
    again, recreated = services.create_notification(**metadata)
    services.queue_deliveries([first])
    assert first.pk == again.pk and created and not recreated
    assert Notification.objects.count() == PushDelivery.objects.count() == 1
    with pytest.raises(ValueError):
        services.create_notification(**{**metadata, "target_id": uuid4()})


def test_inbox_ownership_read_receipt_and_replay_source_recheck(monkeypatch):
    user, _, client = identity()
    other, _, other_api = identity()
    item = notification(user)
    assert other_api.get(f"/api/v1/notifications/inbox/{item.pk}/").status_code == 404
    assert client.get("/api/v1/notifications/unread-count/").data == {"unread_count": 1}
    path, key = f"/api/v1/notifications/inbox/{item.pk}/read/", str(uuid4())
    read = post(client, path, key=key)
    assert read.status_code == 200 and read.data["read_at"] is not None
    assert client.get("/api/v1/notifications/unread-count/").data == {"unread_count": 0}
    monkeypatch.setattr(routing, "visible_notifications", lambda user, rows: rows.none())
    assert post(client, path, key=key).status_code == 404
    assert client.get("/api/v1/notifications/inbox/").data["results"] == []


def test_inbox_query_count_stays_constant_and_dispatch_fanout_uses_bulk_queries():
    user, session, client = identity()
    for _ in range(5):
        register(user, session)
    NotificationPreference.objects.create(user=user, push_enabled=True)
    notification(user)
    with CaptureQueriesContext(connection) as small:
        response = client.get("/api/v1/notifications/inbox/")
    assert response.status_code == 200
    rows = [
        Notification(
            recipient=user,
            source_key=str(uuid4()),
            kind="program",
            target_type="announcement",
            target_id=uuid4(),
        )
        for _ in range(30)
    ]
    Notification.objects.bulk_create(rows)
    with CaptureQueriesContext(connection) as fanout:
        services.queue_deliveries(rows)
    assert len(fanout) <= 4
    with CaptureQueriesContext(connection) as large:
        response = client.get("/api/v1/notifications/inbox/")
    assert response.status_code == 200 and len(response.data["results"]) == 25
    assert len(large) == len(small)
    assert PushDelivery.objects.count() == 155


def test_worker_sends_generic_notification_outside_transaction_and_records_provider_acceptance(
    monkeypatch,
):
    _, _, _, device, item, _ = pending()
    seen = []

    def send(token, notification_id):
        assert not connection.in_atomic_block
        assert decrypt_json(device.token_ciphertext)["token"] == token
        assert notification_id == str(item.pk)
        seen.append(notification_id)
        return "projects/synthetic/messages/synthetic-accepted"

    monkeypatch.setattr(fcm, "send", send)
    assert delivery.process_batch() == 1 and seen == [str(item.pk)]
    operation = PushDelivery.objects.get(notification=item)
    assert operation.status == "accepted" and operation.accepted_at is not None
    assert item.read_at is None
    assert delivery.process_batch() == 0


@pytest.mark.parametrize(
    "change,expected",
    [
        ("logout", "device_unavailable"),
        ("expired_session", "device_unavailable"),
        ("inactive", "device_unavailable"),
        ("rotated", "device_unavailable"),
        ("optout", "push_opted_out"),
        ("hidden_source", "source_unavailable"),
    ],
)
def test_worker_rechecks_all_current_bindings_before_send(monkeypatch, change, expected):
    user, session, _, device, item, _ = pending()
    claim = delivery.claim_batch()[0]
    if change == "logout":
        session.revoked_at = timezone.now()
        session.save(update_fields=["revoked_at"])
    elif change == "expired_session":
        AuthSession.objects.filter(pk=session.pk).update(
            access_expires_at=timezone.now() - timedelta(seconds=2),
            refresh_expires_at=timezone.now() - timedelta(seconds=1),
        )
    elif change == "inactive":
        User.objects.filter(pk=user.pk).update(is_active=False)
    elif change == "rotated":
        register(
            user, session, installation=device.installation_id, token="rotated" * 10, version=1
        )
    elif change == "optout":
        services.update_preferences(actor=user, expected_version=1, push_enabled=False)
    elif change == "hidden_source":
        monkeypatch.setattr(routing, "source_visible", lambda user, notification: False)
    monkeypatch.setattr(
        fcm, "send", lambda *_: pytest.fail("Ineligible push must not reach provider")
    )
    with pytest.raises(delivery.DeliveryCancelled) as error:
        delivery.execute(claim)
    assert error.value.code == expected
    delivery.finish(claim, error=error.value)
    assert PushDelivery.objects.get(pk=claim.pk).status == "cancelled"


def test_expired_notification_cannot_be_dispatched(monkeypatch):
    user, session, _ = identity()
    register(user, session)
    NotificationPreference.objects.create(user=user, push_enabled=True)
    now = timezone.now()
    notification(user, expires_at=now + timedelta(seconds=5))
    claim = delivery.claim_batch()[0]
    monkeypatch.setattr(delivery.timezone, "now", lambda: now + timedelta(seconds=6))
    with pytest.raises(delivery.DeliveryCancelled) as error:
        delivery.execute(claim)
    assert error.value.code == "notification_expired"


def test_transient_retry_backoff_and_invalid_token_deactivation(monkeypatch):
    _, _, _, device, item, _ = pending()
    failure = fcm.PushProviderError("provider_unavailable", retryable=True, retry_after=7200)
    monkeypatch.setattr(fcm, "send", lambda *_: (_ for _ in ()).throw(failure))
    delivery.process_batch()
    operation = PushDelivery.objects.get(notification=item)
    assert operation.status == "pending" and operation.attempts == 1
    assert operation.available_at >= timezone.now() + timedelta(seconds=7195)
    PushDelivery.objects.filter(pk=operation.pk).update(available_at=timezone.now())
    failure = fcm.PushProviderError("token_unregistered", retryable=False, invalid_token=True)
    delivery.process_batch()
    operation.refresh_from_db()
    device.refresh_from_db()
    assert operation.status == "failed" and not device.is_active and device.token_ciphertext == ""


def test_stale_invalid_token_failure_cannot_disable_rotated_device():
    user, session, _, device, _, _ = pending()
    claim = delivery.claim_batch()[0]
    register(user, session, installation=device.installation_id, token="new-token" * 10, version=1)
    delivery.finish(
        claim,
        error=fcm.PushProviderError("token_unregistered", retryable=False, invalid_token=True),
    )
    device.refresh_from_db()
    assert device.is_active and device.version == 2


def test_crash_reclaims_fenced_lease_and_keeps_notification_id_dedup_key(monkeypatch):
    _, _, _, _, item, _ = pending()
    original = delivery.claim_batch()[0]
    PushDelivery.objects.filter(pk=original.pk).update(
        locked_until=timezone.now() - timedelta(seconds=1)
    )
    replacement = delivery.claim_batch()[0]
    assert replacement.lease_id != original.lease_id and replacement.attempts == 2
    assert not delivery.finish(original, result="old-provider-acceptance")
    seen = []
    monkeypatch.setattr(fcm, "send", lambda token, key: seen.append(key) or "provider-accepted")
    delivery.finish(replacement, result=delivery.execute(replacement))
    assert (
        seen == [str(item.pk)] and PushDelivery.objects.get(pk=replacement.pk).status == "accepted"
    )


def test_attempts_exhaust_after_hard_crashes_and_operator_retry_is_explicit():
    _, _, _, _, _, operation = pending()
    PushDelivery.objects.filter(pk=operation.pk).update(attempts=10)
    assert delivery.claim_batch() == []
    operation.refresh_from_db()
    assert operation.status == "failed" and operation.last_error_code == "attempts_exhausted"
    delivery.retry_failed(operation.pk)
    assert delivery.claim_batch()[0].attempts == 1


def test_session_deletion_deactivates_binding_without_breaking_auth_retention():
    user, session, _ = identity()
    device = register(user, session)
    session.delete()
    device.refresh_from_db()
    assert device.auth_session_id is None and not device.is_active and device.token_ciphertext == ""


def test_routing_evidence_destinations_and_device_ownership_are_sql_protected():
    user, session, _ = identity()
    other, other_session, _ = identity()
    device = register(user, session)
    item = notification(user)
    for function in [
        lambda: PushDevice.objects.filter(pk=device.pk).update(user=other, version=2),
        lambda: PushDevice.objects.filter(pk=device.pk).update(
            auth_session=other_session, version=2
        ),
        lambda: PushDevice.objects.filter(pk=device.pk).update(token_ciphertext="changed"),
        lambda: Notification.objects.filter(pk=item.pk).update(recipient=other),
        lambda: Notification.objects.filter(pk=item.pk).update(target_id=uuid4()),
    ]:
        with pytest.raises(DatabaseError), transaction.atomic():
            function()


@pytest.mark.concurrency
def test_concurrent_registration_cannot_exceed_current_device_limit():
    user, session, _ = identity()
    for _ in range(4):
        register(user, session)
    barrier = Barrier(2)

    def attempt():
        close_old_connections()
        try:
            barrier.wait(timeout=10)
            register(User.objects.get(pk=user.pk), AuthSession.objects.get(pk=session.pk))
            return "created"
        except Exception as error:
            return type(error).__name__
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: attempt(), range(2)))
    assert results.count("created") == 1
    assert services.usable_devices().filter(user=user).count() == 5


@pytest.mark.concurrency
def test_concurrent_workers_do_not_claim_same_operation():
    pending()
    barrier = Barrier(2)

    def attempt():
        close_old_connections()
        try:
            barrier.wait(timeout=10)
            return [row.pk for row in delivery.claim_batch()]
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: attempt(), range(2)))
    assert sorted(len(result) for result in results) == [0, 1]
