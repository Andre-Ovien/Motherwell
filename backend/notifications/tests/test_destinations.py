from datetime import timedelta
from uuid import uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from accounts.models import CareAssignment
from community.models import CommunityModerator, CommunityRestriction
from community.services import publish_guidelines
from community_sessions.models import CommunitySession, SessionRegistration, SessionReminder
from core.crypto import encrypt_json
from core.outbox import enqueue
from messaging.models import Conversation, Message
from notifications.models import Notification
from tests.test_care_journey import authenticated_actor, write
from tests.test_notification_routing import materialize_all

pytestmark = pytest.mark.django_db(transaction=True)


def test_authenticated_message_destination_resolves_parent_and_disappears_after_assignment_revocation():
    member, _ = authenticated_actor("destination-message-member@example.test", "member")
    care, api = authenticated_actor("destination-message-care@example.test", "care")
    assignment = CareAssignment.objects.create(member=member, staff=care)
    conversation = Conversation.objects.create(
        member=member, category="general", last_message_at=timezone.now()
    )
    message = Message.objects.create(
        conversation=conversation, sender=member, body="Synthetic protected destination fixture"
    )
    enqueue(
        "messaging.message_created",
        {"message_id": str(message.pk), "conversation_id": str(conversation.pk)},
    )
    materialize_all()
    notification = Notification.objects.get(recipient=care)
    path = f"/api/v1/notifications/inbox/{notification.pk}/"
    response = api.get(path)
    assert response.status_code == 200, response.data
    destination = response.data["destination_url"]
    assert destination == f"/api/v1/messaging/conversations/{conversation.pk}/"
    assert response.data["target_id"] == str(message.pk)
    assert api.get(destination).status_code == 200
    read = write(api, f"{path}read/", {})
    assert read.status_code == 200 and read.data["destination_url"] == destination
    CareAssignment.objects.filter(pk=assignment.pk).update(is_active=False)
    assert api.get(path).status_code == 404
    assert api.get(destination).status_code == 404
    assert api.get("/api/v1/notifications/inbox/").data["results"] == []


@pytest.mark.parametrize("media_mode", ["audio", "video"])
def test_authenticated_reminder_and_registration_destinations_resolve_session_and_remain_authorized(
    media_mode,
):
    admin, _ = authenticated_actor("destination-reminder-admin@example.test", "admin")
    member, api = authenticated_actor("destination-reminder-member@example.test", "member")
    if media_mode == "video":
        CommunityModerator.objects.create(user=admin)
        rules = publish_guidelines(
            actor=admin, version=1, title="Synthetic", content="Synthetic guidelines"
        )
        accepted = write(
            api,
            "/api/v1/community/guidelines/accept/",
            {"guidelines_id": str(rules.pk), "accepted": True},
        )
        assert accepted.status_code in {200, 201}
    session = CommunitySession.objects.create(
        creator=admin,
        submission_id=uuid4(),
        payload_digest="synthetic",
        title="Synthetic destination",
        media_mode=media_mode,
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
    enqueue(
        "community.registration_changed", {"registration_id": str(registration.pk), "version": 1}
    )
    enqueue("community.session_reminder_due", {"reminder_id": str(reminder.pk)})
    materialize_all()
    response = api.get("/api/v1/notifications/inbox/")
    assert response.status_code == 200
    records = response.data["results"]
    assert {row["target_type"] for row in records} == {"session_reminder", "registration"}
    assert {row["target_id"] for row in records} == {str(reminder.pk), str(registration.pk)}
    destination = f"/api/v1/community/sessions/{session.pk}/"
    assert all(row["destination_url"] == destination for row in records)
    assert api.get(destination).status_code == 200
    for row in records:
        detail = api.get(f"/api/v1/notifications/inbox/{row['id']}/")
        assert detail.status_code == 200 and detail.data["destination_url"] == destination
    CommunityRestriction.objects.create(user=member, is_suspended=True)
    assert api.get("/api/v1/notifications/inbox/").data["results"] == []
    assert api.get(destination).status_code == 403
    for row in records:
        assert api.get(f"/api/v1/notifications/inbox/{row['id']}/").status_code == 404


def test_related_destination_projection_has_constant_authenticated_inbox_query_count():
    member, _ = authenticated_actor("destination-count-member@example.test", "member")
    care, api = authenticated_actor("destination-count-care@example.test", "care")
    CareAssignment.objects.create(member=member, staff=care)
    conversation = Conversation.objects.create(
        member=member, category="general", last_message_at=timezone.now()
    )

    def add_source():
        message = Message.objects.create(conversation=conversation, sender=member, body="Synthetic")
        enqueue(
            "messaging.message_created",
            {"message_id": str(message.pk), "conversation_id": str(conversation.pk)},
        )

    add_source()
    materialize_all()
    with CaptureQueriesContext(connection) as small:
        response = api.get("/api/v1/notifications/inbox/")
    assert response.status_code == 200 and len(response.data["results"]) == 1
    for _ in range(18):
        add_source()
    materialize_all()
    with CaptureQueriesContext(connection) as large:
        response = api.get("/api/v1/notifications/inbox/")
    assert response.status_code == 200 and len(response.data["results"]) == 19
    assert len(small) == len(large)
    # One bearer-session query, one actor eligibility query and one inbox page.
    assert len(large) == 3
    assert all(
        row["destination_url"] == f"/api/v1/messaging/conversations/{conversation.pk}/"
        for row in response.data["results"]
    )
