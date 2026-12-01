from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from uuid import uuid4

import pytest
from django.db import connection, connections
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from accounts.models import CareAssignment, User
from community.models import CommunityModerator, CommunityRestriction
from community.services import publish_guidelines
from community_sessions.models import CommunitySession, SessionRegistration, SessionReminder
from core.crypto import encrypt_json
from core.models import OutboxEvent, OutboxFanout
from core.outbox import (
    DeliveryDeferred,
    DeliveryLeaseExpired,
    claim_batch,
    deliver,
    enqueue,
    finish,
)
from enrollment.models import Enrollment, EnrollmentQuestionnaire
from messaging.models import Conversation, Message
from notifications import delivery, routing
from notifications.models import Notification, PushDelivery, PushDevice
from programs import services as program_services
from tests.test_care_journey import authenticated_actor, write

pytestmark = pytest.mark.django_db(transaction=True)


def approve(*users):
    form, _ = EnrollmentQuestionnaire.objects.get_or_create(
        version=1,
        defaults={
            "title": "Synthetic",
            "questions": [{"key": "fixture", "label": "Synthetic", "type": "boolean"}],
        },
    )
    Enrollment.objects.bulk_create(
        [
            Enrollment(
                member=user,
                status="approved",
                questionnaire=form,
                submitted_at=timezone.now(),
                approved_at=timezone.now(),
            )
            for user in users
        ]
    )


def publish_announcement(admin, *, visible_from=None):
    row, _ = program_services.create_content(
        actor=admin,
        kind="announcement",
        submission_id=uuid4(),
        title="Synthetic announcement",
        body="Synthetic private program details never included in push.",
        visible_from=visible_from or timezone.now(),
        expires_at=timezone.now() + timedelta(days=2),
    )
    return program_services.act_on_content(
        actor=admin, kind="announcement", content_id=row.pk, expected_version=1, action="publish"
    )


def materialize_all():
    for _ in range(30):
        events = claim_batch()
        if not events:
            return
        for event in events:
            try:
                deliver(event)
            except DeliveryDeferred as error:
                finish(event, error)
            else:
                finish(event)
    raise AssertionError("Synthetic outbox did not finish in its bounded budget.")


def enable_device(client, *, token="synthetic-fcm-device-token-0123456789"):
    response = client.patch(
        "/api/v1/notifications/preferences/",
        {"expected_version": 0, "push_enabled": True},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    assert response.status_code == 200, response.data
    response = write(
        client,
        "/api/v1/notifications/devices/",
        {
            "installation_id": str(uuid4()),
            "platform": "ios",
            "token": token,
            "expected_version": 0,
        },
    )
    assert response.status_code == 201, response.data
    assert "token" not in str(response.data)
    return PushDevice.objects.get(pk=response.data["id"])


def test_authenticated_announcement_inbox_push_and_withdrawal_journey(monkeypatch):
    admin, admin_api = authenticated_actor("routing-admin@example.test", "admin")
    member, api = authenticated_actor("routing-member@example.test", "member")
    other, other_api = authenticated_actor("routing-other@example.test", "member")
    approve(member, other)
    device = enable_device(api)
    announcement = publish_announcement(admin)
    materialize_all()
    note = Notification.objects.get(recipient=member, target_id=announcement.pk)
    response = api.get("/api/v1/notifications/inbox/")
    assert response.status_code == 200 and response.data["results"][0]["id"] == str(note.pk)
    assert "private program details" not in str(response.data)
    assert other_api.get(f"/api/v1/notifications/inbox/{note.pk}/").status_code == 404
    accepted = []

    def fake_send(token, notification_id):
        assert not connection.in_atomic_block
        assert token.startswith("synthetic-fcm") and notification_id == str(note.pk)
        accepted.append(notification_id)
        return "projects/synthetic/messages/accepted"

    monkeypatch.setattr("notifications.providers.fcm.send", fake_send)
    assert delivery.process_batch() == 1
    operation = PushDelivery.objects.get(device=device)
    assert operation.status == "accepted" and operation.accepted_at and note.read_at is None
    key = str(uuid4())
    response = write(api, f"/api/v1/notifications/inbox/{note.pk}/read/", {}, key)
    assert response.status_code == 200 and response.data["read_at"]
    response = write(api, f"/api/v1/notifications/inbox/{note.pk}/read/", {}, key)
    assert response.status_code == 200 and response["Idempotency-Replayed"] == "true"
    program_services.act_on_content(
        actor=admin,
        kind="announcement",
        content_id=announcement.pk,
        expected_version=2,
        action="withdraw",
        note="Synthetic withdrawal",
    )
    assert api.get(f"/api/v1/notifications/inbox/{note.pk}/").status_code == 404
    assert write(api, f"/api/v1/notifications/inbox/{note.pk}/read/", {}, key).status_code == 404
    assert accepted == [str(note.pk)]


def test_announcement_fanout_is_bounded_resumable_and_permanently_deduplicated():
    admin, _ = authenticated_actor("fanout-admin@example.test", "admin")
    users = User.objects.bulk_create(
        [
            User(
                email=f"synthetic-broadcast-{number}@example.test", email_verified_at=timezone.now()
            )
            for number in range(205)
        ]
    )
    approve(*users)
    announcement = publish_announcement(admin)
    first = claim_batch()[0]
    with CaptureQueriesContext(connection) as captured, pytest.raises(DeliveryDeferred) as deferred:
        deliver(first)
    assert Notification.objects.count() == 100
    assert len(captured) < 22  # Constant-size joins/bulk writes, not one query per member.
    finish(first, deferred.value)
    first.refresh_from_db()
    assert first.attempts == 0 and not first.failed_at and not first.delivered_at
    materialize_all()
    assert Notification.objects.count() == 205
    assert OutboxFanout.objects.get(event=first).completed_at
    duplicate = enqueue(
        "programs.announcement_published", {"announcement_id": str(announcement.pk), "version": 2}
    )
    materialize_all()
    assert Notification.objects.count() == 205
    duplicate.refresh_from_db()
    assert duplicate.delivered_at


def test_duplicate_source_does_not_push_historical_inbox_onto_new_device():
    admin, _ = authenticated_actor("rebind-admin@example.test", "admin")
    member, api = authenticated_actor("rebind-member@example.test", "member")
    approve(member)
    announcement = publish_announcement(admin)
    materialize_all()
    assert Notification.objects.count() == 1 and not PushDelivery.objects.exists()
    enable_device(api)
    enqueue(
        "programs.announcement_published", {"announcement_id": str(announcement.pk), "version": 2}
    )
    materialize_all()
    assert Notification.objects.count() == 1 and not PushDelivery.objects.exists()


def test_business_checkpoint_survives_outbox_cleanup_and_excludes_later_accounts():
    admin, _ = authenticated_actor("retention-admin@example.test", "admin")
    member, _ = authenticated_actor("retention-member@example.test", "member")
    approve(member)
    announcement = publish_announcement(admin)
    materialize_all()
    OutboxEvent.objects.all().delete()
    assert OutboxFanout.objects.get().event_id is None
    late, api = authenticated_actor("retention-later-member@example.test", "member")
    approve(late)
    enable_device(api)
    enqueue(
        "programs.announcement_published", {"announcement_id": str(announcement.pk), "version": 2}
    )
    materialize_all()
    assert Notification.objects.count() == 1 and not PushDelivery.objects.exists()
    assert api.get("/api/v1/program/announcements/").data[
        "results"
    ]  # Current program feed remains available.


@pytest.mark.concurrency
def test_concurrent_duplicate_source_events_share_one_checkpoint_and_device_operation():
    admin, _ = authenticated_actor("parallel-admin@example.test", "admin")
    member, api = authenticated_actor("parallel-member@example.test", "member")
    approve(member)
    enable_device(api)
    announcement = publish_announcement(admin)
    enqueue(
        "programs.announcement_published", {"announcement_id": str(announcement.pk), "version": 2}
    )
    barrier = Barrier(2)

    def worker():
        try:
            event = claim_batch(limit=1)[0]
            barrier.wait(timeout=5)
            deliver(event)
            finish(event)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda _: worker(), range(2)))
    assert (
        Notification.objects.count()
        == PushDelivery.objects.count()
        == OutboxFanout.objects.count()
        == 1
    )
    assert OutboxEvent.objects.filter(delivered_at__isnull=False).count() == 2


def test_fanout_transaction_rolls_back_checkpoint_and_inbox_when_queueing_fails(monkeypatch):
    admin, _ = authenticated_actor("rollback-admin@example.test", "admin")
    member, _ = authenticated_actor("rollback-member@example.test", "member")
    approve(member)
    publish_announcement(admin)
    event = claim_batch()[0]

    def fail(_):
        raise RuntimeError("Synthetic queue error")

    with monkeypatch.context() as scoped:
        scoped.setattr("notifications.services.queue_deliveries", fail)
        with pytest.raises(RuntimeError, match="Synthetic queue"):
            deliver(event)
    assert not Notification.objects.exists() and not OutboxFanout.objects.exists()
    deliver(event)
    finish(event)
    assert Notification.objects.count() == 1


def test_expired_fanout_claim_remains_available_for_recovery():
    admin, _ = authenticated_actor("expiry-admin@example.test", "admin")
    member, _ = authenticated_actor("expiry-member@example.test", "member")
    approve(member)
    publish_announcement(admin)
    old = claim_batch()[0]
    OutboxEvent.objects.filter(pk=old.pk).update(locked_until=timezone.now() - timedelta(seconds=1))

    with pytest.raises(DeliveryLeaseExpired) as stale:
        deliver(old)
    assert finish(old, stale.value) == 0
    assert not Notification.objects.exists()
    recovered = claim_batch()[0]
    assert recovered.pk == old.pk and recovered.lease_id != old.lease_id
    deliver(recovered)
    assert finish(recovered) == 1
    assert Notification.objects.count() == 1


def test_scheduled_announcement_is_not_claimed_early_and_expired_source_is_suppressed():
    admin, _ = authenticated_actor("schedule-admin@example.test", "admin")
    member, _ = authenticated_actor("schedule-member@example.test", "member")
    approve(member)
    future = timezone.now() + timedelta(hours=1)
    publish_announcement(admin, visible_from=future)
    assert claim_batch() == []
    from unittest.mock import patch

    with patch("django.utils.timezone.now", return_value=future + timedelta(days=3)):
        materialize_all()
    assert not Notification.objects.exists()
    assert OutboxEvent.objects.get(topic="programs.announcement_published").delivered_at


def test_care_message_routes_only_to_assigned_staff_and_revocation_hides_pending_push(monkeypatch):
    member, _ = authenticated_actor("message-member@example.test", "member")
    care, care_api = authenticated_actor("message-care@example.test", "care")
    outsider, _ = authenticated_actor("message-outsider@example.test", "admin")
    assignment = CareAssignment.objects.create(member=member, staff=care)
    enable_device(care_api)
    conversation = Conversation.objects.create(
        member=member, category="general", last_message_at=timezone.now()
    )
    message = Message.objects.create(
        conversation=conversation, sender=member, body="Synthetic protected message"
    )
    enqueue(
        "messaging.message_created",
        {"message_id": str(message.pk), "conversation_id": str(conversation.pk)},
    )
    materialize_all()
    note = Notification.objects.get()
    assert note.recipient_id == care.pk and note.recipient_id != outsider.pk
    assert routing.source_visible(care, note)
    CareAssignment.objects.filter(pk=assignment.pk).update(is_active=False)
    assert not routing.source_visible(care, note)
    monkeypatch.setattr(
        "notifications.providers.fcm.send",
        lambda *_: pytest.fail("Revoked care access must not send"),
    )
    assert delivery.process_batch() == 1
    assert PushDelivery.objects.get().status == "cancelled"


def test_session_reminder_rechecks_registration_and_community_but_program_remains_available(
    monkeypatch,
):
    admin, _ = authenticated_actor("reminder-admin@example.test", "admin")
    member, api = authenticated_actor("reminder-member@example.test", "member")
    approve(member)
    CommunityModerator.objects.create(user=admin)
    rules = publish_guidelines(
        actor=admin, version=1, title="Synthetic", content="Synthetic guidelines"
    )
    response = write(
        api,
        "/api/v1/community/guidelines/accept/",
        {"guidelines_id": str(rules.pk), "accepted": True},
    )
    assert response.status_code in {200, 201}, response.data
    enable_device(api)
    session = CommunitySession.objects.create(
        creator=admin,
        submission_id=uuid4(),
        payload_digest="synthetic",
        title="Synthetic session",
        description_ciphertext=encrypt_json({"description": "Synthetic"}),
        starts_at=timezone.now() + timedelta(minutes=20),
        ends_at=timezone.now() + timedelta(hours=1),
        display_timezone="America/New_York",
        status="scheduled",
        max_members=5,
    )
    registration = SessionRegistration.objects.create(session=session, member=member)
    reminder = SessionReminder.objects.create(
        session=session,
        member=member,
        schedule_version=1,
        registration_version=1,
        due_at=timezone.now(),
        queued_at=timezone.now(),
    )
    enqueue("community.session_reminder_due", {"reminder_id": str(reminder.pk)})
    materialize_all()
    note = Notification.objects.get()
    assert routing.source_visible(member, note)
    SessionRegistration.objects.filter(pk=registration.pk).update(status="cancelled", version=2)
    assert not routing.source_visible(member, note)
    monkeypatch.setattr(
        "notifications.providers.fcm.send",
        lambda *_: pytest.fail("Cancelled reminder must not send"),
    )
    assert delivery.process_batch() == 1
    assert PushDelivery.objects.get().status == "cancelled"
    CommunityRestriction.objects.create(user=member, is_suspended=True)
    announcement = publish_announcement(admin)
    materialize_all()
    assert routing.source_visible(member, Notification.objects.get(target_id=announcement.pk))
    assert api.get("/api/v1/program/").status_code == 200


def test_inbox_sql_visibility_has_constant_query_count_as_sources_grow():
    admin, _ = authenticated_actor("queries-admin@example.test", "admin")
    member, _ = authenticated_actor("queries-member@example.test", "member")
    approve(member)
    publish_announcement(admin)
    materialize_all()
    with CaptureQueriesContext(connection) as small:
        rows = list(routing.visible_notifications(member, Notification.objects.all())[:25])
    assert len(rows) == 1
    for _ in range(5):
        publish_announcement(admin)
    materialize_all()
    with CaptureQueriesContext(connection) as large:
        rows = list(routing.visible_notifications(member, Notification.objects.all())[:25])
    assert len(rows) == 6 and len(large) == len(small)
