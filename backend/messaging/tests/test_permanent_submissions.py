from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from django.db import DatabaseError, connections, transaction
from django.urls import reverse
from django.utils import timezone
from rest_framework.exceptions import APIException
from rest_framework.test import APIClient

from accounts.models import CareAssignment, User
from core.models import IdempotencyRecord, OutboxEvent
from messaging import services
from messaging.models import Conversation, MemberFollowUpRequest, Message, MessagingSubmission

pytestmark = pytest.mark.django_db


def user(role="member"):
    return User.objects.create_user(
        email=f"{uuid4()}@example.test", role=role, email_verified_at=timezone.now()
    )


def api(actor):
    client = APIClient()
    client.force_authenticate(actor)
    return client


def send(actor, name, data, conversation=None):
    return api(actor).post(
        reverse(
            f"messaging:{name}",
            kwargs={"conversation_id": conversation.pk} if conversation else None,
        ),
        data,
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )


def test_conversation_retry_remains_unique_after_response_snapshot_cleanup():
    member = user()
    values = {
        "submission_id": str(uuid4()),
        "body": "Durable initial message",
        "category": "general",
        "callback_requested": True,
    }
    first = send(member, "conversation-list", values)
    assert first.status_code == 201, first.data
    IdempotencyRecord.objects.all().delete()
    second = send(member, "conversation-list", values)
    assert second.status_code == 201 and second.data == first.data
    assert (
        Conversation.objects.count()
        == Message.objects.count()
        == MessagingSubmission.objects.count()
        == 1
    )
    assert OutboxEvent.objects.filter(topic="messaging.message_created").count() == 1
    for changes in [{"body": "Changed"}, {"category": "program"}, {"callback_requested": False}]:
        assert send(member, "conversation-list", {**values, **changes}).status_code == 409
    assert Message.objects.count() == 1


def test_message_retry_preserves_identity_version_events_and_resolved_conversation():
    member, staff = user(), user("care")
    CareAssignment.objects.create(member=member, staff=staff)
    conversation = services.create_conversation(actor=member, category="general", body="Initial")
    values = {"submission_id": str(uuid4()), "body": "Durable reply"}
    first = send(member, "message-list", values, conversation)
    assert first.status_code == 201
    conversation.refresh_from_db()
    version = conversation.version
    IdempotencyRecord.objects.all().delete()
    services.transition_conversation(
        actor=staff, conversation_id=conversation.pk, version=version, action="resolve"
    )
    second = send(member, "message-list", values, conversation)
    assert second.status_code == 201 and second.data == first.data
    assert Message.objects.count() == 2 and MessagingSubmission.objects.count() == 1
    conversation.refresh_from_db()
    assert conversation.status == "resolved" and conversation.version == version + 1
    assert OutboxEvent.objects.filter(topic="messaging.message_created").count() == 2
    assert (
        send(member, "message-list", {**values, "body": "Changed"}, conversation).status_code == 409
    )


def test_member_submission_ids_cannot_cross_conversations_or_actors():
    member, other = user(), user()
    first = services.create_conversation(actor=member, category="general", body="First")
    second = services.create_conversation(actor=member, category="program", body="Second")
    values = {"submission_id": str(uuid4()), "body": "Intended for first"}
    assert send(member, "message-list", values, first).status_code == 201
    assert send(member, "message-list", values, second).status_code == 409
    assert send(other, "message-list", values, first).status_code == 404


def test_staff_reply_permanent_retry_rechecks_assignment_and_receipt_is_immutable():
    member, staff = user(), user("care")
    assignment = CareAssignment.objects.create(member=member, staff=staff)
    conversation = services.create_conversation(actor=member, category="general", body="Initial")
    values = {"submission_id": str(uuid4()), "body": "Staff reply"}
    first = send(staff, "message-list", values, conversation)
    assert first.status_code == 201
    IdempotencyRecord.objects.all().delete()
    assert send(staff, "message-list", values, conversation).data == first.data
    assignment.is_active = False
    assignment.save(update_fields=["is_active"])
    assert send(staff, "message-list", values, conversation).status_code == 404
    receipt = MessagingSubmission.objects.get()
    for change in [
        lambda: MessagingSubmission.objects.filter(pk=receipt.pk).update(payload_digest="changed"),
        lambda: MessagingSubmission.objects.filter(pk=receipt.pk).delete(),
        lambda: Conversation.objects.filter(pk=conversation.pk).update(member=user()),
        lambda: Conversation.objects.filter(pk=conversation.pk).update(category="urgent"),
    ]:
        with pytest.raises(DatabaseError), transaction.atomic():
            change()


def test_database_source_guards_reject_mismatched_receipts_and_followup_identity():
    member, other, staff = user(), user(), user("care")
    CareAssignment.objects.create(member=member, staff=staff)
    conversation = services.create_conversation(actor=member, category="general", body="Initial")
    message = Message.objects.get(conversation=conversation)
    with pytest.raises(DatabaseError), transaction.atomic():
        MessagingSubmission.objects.create(
            actor=other,
            operation="message",
            submission_id=uuid4(),
            payload_digest="a" * 64,
            conversation=conversation,
            message=message,
        )
    with pytest.raises(DatabaseError), transaction.atomic():
        MemberFollowUpRequest.objects.create(
            actor=staff,
            member=other,
            conversation=conversation,
            submission_id=uuid4(),
            payload_digest="a" * 64,
        )


def test_legacy_callers_without_submission_ids_retain_short_cache_compatibility():
    member = user()
    response = send(member, "conversation-list", {"category": "general", "body": "Legacy"})
    assert response.status_code == 201
    assert not MessagingSubmission.objects.exists()


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
@pytest.mark.parametrize("operation", ["conversation", "message"])
def test_simultaneous_durable_retries_create_one_record(operation):
    member, gate, submission = user(), Barrier(2), uuid4()
    conversation = (
        services.create_conversation(actor=member, category="general", body="Initial")
        if operation == "message"
        else None
    )

    def run(_):
        connections.close_all()
        try:
            gate.wait(timeout=10)
            if operation == "conversation":
                return services.create_conversation(
                    actor=member, category="general", body="Concurrent", submission_id=submission
                ).pk
            return services.create_message(
                actor=member,
                conversation_id=conversation.pk,
                body="Concurrent",
                submission_id=submission,
            ).pk
        except APIException as error:
            return error.status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(run, range(2)))
    assert results[0] == results[1] and not isinstance(results[0], int)
    assert MessagingSubmission.objects.count() == 1
    assert Message.objects.count() == (2 if conversation else 1)
