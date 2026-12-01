from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from django.db import DatabaseError, connection, connections, transaction
from django.urls import reverse
from django.utils import timezone
from rest_framework.exceptions import APIException
from rest_framework.test import APIClient

from accounts.models import CareAssignment, User
from core.crypto import decrypt_json
from core.models import IdempotencyRecord, OutboxEvent
from messaging import services
from messaging.models import Conversation, MemberFollowUpRequest, Message
from notifications.models import Notification
from notifications.routing import materialize, visible_notifications
from staff_dashboard.tests.helpers import staff_client

pytestmark = pytest.mark.django_db(transaction=True)


def setup():
    staff = User.objects.create_user(
        email=f"{uuid4()}@example.test", role="care", email_verified_at=timezone.now()
    )
    member = User.objects.create_user(
        email=f"{uuid4()}@example.test", role="member", email_verified_at=timezone.now()
    )
    CareAssignment.objects.create(staff=staff, member=member)
    client = APIClient()
    client.force_authenticate(staff)
    values = {
        "member_id": str(member.pk),
        "submission_id": str(uuid4()),
        "category": "general",
        "body": "Synthetic member-facing follow-up request",
    }
    return staff, member, client, values


def send(client, values, key=None):
    return client.post(
        reverse("messaging:member-follow-up"),
        values,
        format="json",
        HTTP_IDEMPOTENCY_KEY=key or str(uuid4()),
    )


def test_permanent_retry_and_payload_conflict_and_revoked_replay():
    staff, member, client, values = setup()
    key = str(uuid4())
    first = send(client, values, key)
    assert first.status_code == 201, first.data
    assert send(client, values, key).data == first.data
    IdempotencyRecord.objects.all().delete()
    second = send(client, values)
    assert second.status_code == 200 and second.data == first.data
    assert send(client, {**values, "body": "Changed request"}).status_code == 409
    assert (
        Conversation.objects.count()
        == Message.objects.count()
        == MemberFollowUpRequest.objects.count()
        == 1
    )
    assert OutboxEvent.objects.filter(topic="messaging.message_created").count() == 1
    CareAssignment.objects.filter(staff=staff, member=member).update(is_active=False)
    assert send(client, values, key).status_code == 404


def test_only_assigned_staff_can_send_member_facing_nonemergency_outreach():
    staff, member, client, values = setup()
    assert send(client, {**values, "category": "urgent"}).status_code == 400
    assert send(client, {**values, "internal_note": "Never send this"}).status_code == 400
    client.force_authenticate(member)
    assert send(client, values).status_code == 403
    admin = User.objects.create_user(
        email=f"{uuid4()}@example.test", role="admin", email_verified_at=timezone.now()
    )
    client.force_authenticate(admin)
    assert send(client, values).status_code == 404
    client.force_authenticate(staff)
    User.objects.filter(pk=member.pk).update(is_active=False)
    assert send(client, values).status_code == 400
    assert not Message.objects.exists()


def test_followup_cached_success_rechecks_member_account_eligibility():
    _, member, client, values = setup()
    key = str(uuid4())
    assert send(client, values, key).status_code == 201
    User.objects.filter(pk=member.pk).update(is_active=False)
    assert send(client, values, key).status_code == 400
    assert Message.objects.count() == 1


@pytest.mark.parametrize("operation", ["message", "transition"])
def test_replay_rechecks_assignment_after_view_initial_before_transaction(monkeypatch, operation):
    from messaging import views

    staff, member, client, _ = setup()
    conversation = services.create_conversation(
        actor=member, category="general", body="Synthetic original"
    )
    key = str(uuid4())
    if operation == "message":
        view = views.MessageListCreateView
        url = reverse("messaging:message-list", kwargs={"conversation_id": conversation.pk})
        body = {"body": "Synthetic private staff message"}
    else:
        view = views.ConversationTransitionView
        url = reverse("messaging:conversation-transition", kwargs={"pk": conversation.pk})
        body = {"version": 1, "action": "flag", "flagged": True}

    first = client.post(url, body, format="json", HTTP_IDEMPOTENCY_KEY=key)
    assert first.status_code in {200, 201}
    initial = view.initial

    def revoke_after_initial(self, request, *args, **kwargs):
        initial(self, request, *args, **kwargs)
        CareAssignment.objects.filter(staff=staff, member=member).update(is_active=False)

    monkeypatch.setattr(view, "initial", revoke_after_initial)
    result = client.post(url, body, format="json", HTTP_IDEMPOTENCY_KEY=key)
    assert result.status_code == 404
    assert b"Synthetic private" not in result.content


def test_member_message_notifications_are_generic_and_link_to_owned_conversation():
    staff, member, client, values = setup()
    result = send(client, values)
    event = OutboxEvent.objects.get(topic="messaging.message_created")
    event.lease_id = uuid4()
    event.locked_until = timezone.now() + timezone.timedelta(minutes=2)
    event.save(update_fields=["lease_id", "locked_until"])
    assert materialize(event)
    notification = visible_notifications(member, Notification.objects.all()).get()
    assert notification.target_type == "message"
    assert str(notification.resolved_target_id) == result.data["id"]
    assert Notification.objects.filter(recipient=staff).count() == 0
    assert "body" not in decrypt_json(event.payload_ciphertext)


def test_message_storage_encrypts_normal_bulk_and_ciphertext_looking_input():
    staff, member, _, values = setup()
    conversation, _ = services.request_member_follow_up(
        actor=staff, **{**values, "member_id": member.pk}
    )
    # Even text resembling a stored envelope must be encrypted again as text.
    secret = "mwenc1:gAAAAThis is still a member's message"
    row = Message(conversation=conversation, sender=member, body=secret)
    Message.objects.bulk_create([row])
    with connection.cursor() as cursor:
        cursor.execute("SELECT body FROM messaging_message WHERE id = %s", [row.pk])
        stored = cursor.fetchone()[0]
    assert secret not in stored and stored.startswith("mwenc1:gAAAA")
    assert decrypt_json(stored[len("mwenc1:") :])["text"] == secret
    assert Message.objects.get(pk=row.pk).body == secret
    with pytest.raises(DatabaseError), transaction.atomic():
        Message.objects.filter(pk=row.pk).update(body="Rewritten evidence")
    with pytest.raises(DatabaseError), transaction.atomic():
        MemberFollowUpRequest.objects.all().update(payload_digest="rewritten")


def test_simultaneous_submission_ids_commit_one_message_and_request():
    staff, member, _, values = setup()
    barrier = Barrier(2)

    def run(_):
        connections.close_all()
        try:
            barrier.wait(timeout=10)
            _, created = services.request_member_follow_up(
                actor=User.objects.get(pk=staff.pk), **{**values, "member_id": member.pk}
            )
            return created
        except APIException as error:
            return error.status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        assert sorted(executor.map(run, range(2))) == [False, True]
    assert Message.objects.count() == MemberFollowUpRequest.objects.count() == 1


def test_browser_followup_uses_current_assignment_csrf_and_permanent_submission():
    staff, member, _, values = setup()
    client = staff_client(staff, enforce_csrf_checks=True)
    url = reverse("staff_dashboard:care_member_follow_up", args=[member.pk])
    page = client.get(url)
    assert page.status_code == 200
    data = {key: value for key, value in values.items() if key != "member_id"}
    data["action_key"] = str(uuid4())
    assert client.post(url, data).status_code == 403
    data["csrfmiddlewaretoken"] = page.context["csrf_token"]
    assert client.post(url, data).status_code == 302
    assert client.post(url, data).status_code == 302
    assert Message.objects.count() == 1
    CareAssignment.objects.filter(staff=staff).update(is_active=False)
    assert client.post(url, data).status_code == 404
