from uuid import uuid4

import pytest
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import CareAssignment, User
from core.models import IdempotencyRecord, OutboxEvent
from messaging import services
from messaging.models import Conversation, Message
from staff_dashboard.tests.helpers import staff_client

pytestmark = pytest.mark.django_db


@pytest.fixture
def history(settings):
    member, staff = [
        User.objects.create_user(
            email=f"{uuid4()}@example.test", role=role, email_verified_at=timezone.now()
        )
        for role in ["member", "care"]
    ]
    CareAssignment.objects.create(member=member, staff=staff)
    with override_settings(MESSAGING_ALLOW_SERVER_READABLE_LEGACY=True):
        conversation = services.create_conversation(
            actor=member, category="general", body="Synthetic historical record"
        )
    settings.MESSAGING_ALLOW_SERVER_READABLE_LEGACY = False
    return member, staff, conversation


def api(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def post(user, route, payload, key=None, **kwargs):
    return api(user).post(
        reverse(f"messaging:{route}", kwargs=kwargs or None),
        payload,
        format="json",
        HTTP_IDEMPOTENCY_KEY=key or str(uuid4()),
    )


def test_member_and_staff_cannot_append_server_readable_message_text(history):
    member, staff, conversation = history
    baseline = (Conversation.objects.count(), Message.objects.count(), OutboxEvent.objects.count())
    attempts = [
        post(
            member,
            "conversation-list",
            {"category": "general", "body": "Must not save", "submission_id": str(uuid4())},
        ),
        post(
            member,
            "message-list",
            {"body": "Must not save", "submission_id": str(uuid4())},
            conversation_id=conversation.pk,
        ),
        post(
            staff,
            "message-list",
            {"body": "Must not save", "submission_id": str(uuid4())},
            conversation_id=conversation.pk,
        ),
        post(
            staff,
            "member-follow-up",
            {
                "member_id": str(member.pk),
                "category": "general",
                "body": "Must not save",
                "submission_id": str(uuid4()),
            },
        ),
    ]
    assert all(response.status_code == 409 for response in attempts)
    assert all("encrypted" in str(response.data).lower() for response in attempts)
    assert (
        Conversation.objects.count(),
        Message.objects.count(),
        OutboxEvent.objects.count(),
    ) == baseline
    assert not IdempotencyRecord.objects.exists()


@pytest.mark.parametrize("actor_role", ["member", "staff"])
def test_upgrade_blocks_cached_and_permanent_message_write_replay(history, actor_role):
    member, staff, conversation = history
    actor = member if actor_role == "member" else staff
    body, key = {"body": "Synthetic pre-upgrade reply", "submission_id": str(uuid4())}, str(uuid4())
    with override_settings(MESSAGING_ALLOW_SERVER_READABLE_LEGACY=True):
        first = post(actor, "message-list", body, key, conversation_id=conversation.pk)
    assert first.status_code == 201
    count = Message.objects.count()
    cached = post(actor, "message-list", body, key, conversation_id=conversation.pk)
    assert cached.status_code == 409 and "Synthetic pre-upgrade reply" not in str(cached.data)
    IdempotencyRecord.objects.all().delete()
    permanent = post(actor, "message-list", body, conversation_id=conversation.pk)
    assert permanent.status_code == 409 and Message.objects.count() == count
    with pytest.raises(services.EncryptedMessagingRequired):
        services.create_message(
            actor=actor,
            conversation_id=conversation.pk,
            body=body["body"],
            submission_id=body["submission_id"],
        )


def test_upgrade_blocks_cached_conversation_and_followup_creation(history):
    member, staff, _ = history
    rows = [
        (
            member,
            "conversation-list",
            {"category": "general", "body": "Synthetic old create", "submission_id": str(uuid4())},
        ),
        (
            staff,
            "member-follow-up",
            {
                "member_id": str(member.pk),
                "category": "general",
                "body": "Synthetic old outreach",
                "submission_id": str(uuid4()),
            },
        ),
    ]
    for actor, route, body in rows:
        key = str(uuid4())
        with override_settings(MESSAGING_ALLOW_SERVER_READABLE_LEGACY=True):
            assert post(actor, route, body, key).status_code == 201
        count = (Conversation.objects.count(), Message.objects.count())
        assert post(actor, route, body, key).status_code == 409
        IdempotencyRecord.objects.all().delete()
        assert post(actor, route, body).status_code == 409
        assert (Conversation.objects.count(), Message.objects.count()) == count


def test_direct_domain_calls_cannot_bypass_disabled_legacy_transport(history):
    member, staff, conversation = history
    for call in [
        lambda: services.create_conversation(actor=member, category="general", body="Not saved"),
        lambda: services.create_message(
            actor=staff, conversation_id=conversation.pk, body="Not saved"
        ),
        lambda: services.request_member_follow_up(
            actor=staff,
            member_id=member.pk,
            category="general",
            body="Not saved",
            submission_id=uuid4(),
        ),
    ]:
        with pytest.raises(services.EncryptedMessagingRequired):
            call()
    assert Message.objects.count() == 1


def test_authorized_legacy_reads_remain_available_without_silent_data_changes(history):
    member, staff, conversation = history
    for actor in [member, staff]:
        response = api(actor).get(
            reverse("messaging:message-list", kwargs={"conversation_id": conversation.pk})
        )
        assert response.status_code == 200
        assert response.data["results"][0]["body"] == "Synthetic historical record"
    assert Message.objects.count() == 1


def test_staff_browser_cannot_bypass_guard_with_reply_or_followup_forms(history):
    member, staff, conversation = history
    client = staff_client(staff)
    reply_url = reverse("staff_dashboard:care_conversation", args=[conversation.pk])
    follow_url = reverse("staff_dashboard:care_member_follow_up", args=[member.pk])
    page = client.get(reply_url)
    assert page.status_code == 200 and b"Legacy care history" in page.content
    assert b"Synthetic historical record" in page.content and b"Send reply" not in page.content
    assert b"Send follow-up request" not in client.get(follow_url).content
    assert (
        client.post(
            reply_url,
            {
                "mode": "reply",
                "body": "Not saved",
                "action_key": str(uuid4()),
                "submission_id": str(uuid4()),
            },
        ).status_code
        == 409
    )
    assert (
        client.post(
            follow_url,
            {
                "category": "general",
                "body": "Not saved",
                "action_key": str(uuid4()),
                "submission_id": str(uuid4()),
            },
        ).status_code
        == 409
    )
    assert Message.objects.count() == 1


def test_staff_browser_cached_reply_is_denied_after_upgrade(history):
    _, staff, conversation = history
    client = staff_client(staff)
    url = reverse("staff_dashboard:care_conversation", args=[conversation.pk])
    payload = {
        "mode": "reply",
        "body": "Synthetic pre-upgrade browser reply",
        "action_key": str(uuid4()),
        "submission_id": str(uuid4()),
    }
    with override_settings(MESSAGING_ALLOW_SERVER_READABLE_LEGACY=True):
        assert client.post(url, payload).status_code == 302
    count = Message.objects.count()
    assert client.post(url, payload).status_code == 409
    assert Message.objects.count() == count
