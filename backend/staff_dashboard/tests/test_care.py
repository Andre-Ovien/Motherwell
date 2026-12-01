from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from django.db import connection, connections
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from rest_framework.exceptions import APIException

from accounts.models import CareAssignment, User
from core.crypto import encrypt_json
from core.models import IdempotencyRecord
from crisis import services as concern_services
from crisis.models import ConcernEvent
from messaging import services as message_services
from messaging.models import Message
from staff_dashboard.tests.helpers import staff_client
from wellness import services as wellness_services
from wellness.models import CheckIn, CheckInTemplate, ReviewEvent

pytestmark = pytest.mark.django_db(transaction=True)


def user(role="care", **kwargs):
    return User.objects.create_user(
        email=f"{uuid4()}@example.test",
        role=role,
        email_verified_at=timezone.now(),
        first_name=role.capitalize(),
        **kwargs,
    )


def assigned(role="care"):
    actor, member = user(role), user("member")
    CareAssignment.objects.create(staff=actor, member=member)
    return actor, member, staff_client(actor)


def check_in(member, *, urgent=False, text="Synthetic comment"):
    clinical = user("clinical")
    template = CheckInTemplate.objects.create(
        version=CheckInTemplate.objects.count() + 1,
        title="Synthetic wellness form",
        questions=[{"key": "status", "label": "Synthetic wellness response", "type": "text"}],
        flag_rules=[],
        approved_by=clinical,
        published_at=timezone.now(),
    )
    return CheckIn.objects.create(
        member=member,
        template=template,
        submission_id=uuid4(),
        payload_digest="synthetic",
        answers_ciphertext=encrypt_json({"status": "Synthetic answer"}),
        comment_ciphertext=encrypt_json({"comment": text}),
        is_urgent=urgent,
        flagged_for_review=urgent,
    )


def post(client, name, pk, values):
    return client.post(reverse(f"staff_dashboard:{name}", args=[pk]), values)


def test_assigned_checkin_review_history_and_retry_are_service_backed():
    actor, member, client = assigned()
    item = check_in(member)
    response = client.get(reverse("staff_dashboard:care_checkin", args=[item.pk]))
    assert response.status_code == 200
    assert b"Synthetic answer" in response.content and b"Synthetic comment" in response.content
    body = {
        "action_key": str(uuid4()),
        "expected_version": 1,
        "action": "complete",
        "note": "Synthetic review outcome",
    }
    assert post(client, "care_checkin", item.pk, body).status_code == 302
    assert post(client, "care_checkin", item.pk, body).status_code == 302
    item.refresh_from_db()
    assert item.review_status == "reviewed" and item.version == 2
    assert ReviewEvent.objects.filter(check_in=item).count() == 1
    assert (
        IdempotencyRecord.objects.filter(
            actor=actor, operation="staff.dashboard.care.checkin"
        ).count()
        == 1
    )
    history = client.get(reverse("staff_dashboard:care_checkin", args=[item.pk]))
    assert b"Synthetic review outcome" in history.content


def test_urgent_review_cannot_be_completed_by_care_role_even_with_forged_form():
    _, member, client = assigned()
    item = check_in(member, urgent=True)
    response = client.get(reverse("staff_dashboard:care_checkin", args=[item.pk]))
    assert b'value="complete"' not in response.content
    result = post(
        client,
        "care_checkin",
        item.pk,
        {
            "action_key": str(uuid4()),
            "expected_version": 1,
            "action": "complete",
            "note": "Synthetic unauthorized outcome",
        },
    )
    assert result.status_code == 403
    item.refresh_from_db()
    assert (
        item.review_status == "pending" and not ReviewEvent.objects.filter(check_in=item).exists()
    )


def test_admin_without_member_assignment_cannot_read_care_queues_or_forge_actions():
    member, administrator = user("member"), user("admin")
    item = check_in(member)
    concern, _ = concern_services.create_member_concern(
        actor=member,
        submission_id=uuid4(),
        concern_types=["other"],
        details="Private synthetic report",
    )
    conversation = message_services.create_conversation(
        actor=member, category="general", body="Private synthetic message"
    )
    client = staff_client(administrator)
    for name in ["care_checkins", "care_concerns", "care_conversations"]:
        response = client.get(reverse(f"staff_dashboard:{name}"))
        assert response.status_code == 200
        assert (
            b"Private synthetic" not in response.content
            and b"Synthetic comment" not in response.content
        )
    for name, item_id in [
        ("care_checkin", item.pk),
        ("care_concern", concern.pk),
        ("care_conversation", conversation.pk),
    ]:
        assert client.get(reverse(f"staff_dashboard:{name}", args=[item_id])).status_code == 404
        assert (
            post(
                client,
                name,
                item_id,
                {"action_key": str(uuid4()), "expected_version": 1, "action": "start"},
            ).status_code
            == 404
        )


def test_assignment_revocation_prevents_cached_review_replay():
    actor, member, client = assigned()
    item = check_in(member)
    body = {"action_key": str(uuid4()), "expected_version": 1, "action": "start"}
    assert post(client, "care_checkin", item.pk, body).status_code == 302
    CareAssignment.objects.filter(staff=actor, member=member).update(is_active=False)
    assert post(client, "care_checkin", item.pk, body).status_code == 404


def test_changed_payload_under_existing_action_key_returns_conflict_without_form_error_crash():
    _, member, client = assigned()
    item = check_in(member)
    body = {"action_key": str(uuid4()), "expected_version": 1, "action": "start"}
    assert post(client, "care_checkin", item.pk, body).status_code == 302
    response = post(
        client, "care_checkin", item.pk, {**body, "note": "Different request under same key"}
    )
    assert response.status_code == 409 and b"different request" in response.content
    assert ReviewEvent.objects.filter(check_in=item).count() == 1


@pytest.mark.parametrize("failure_code", [403, 409])
@pytest.mark.parametrize("kind", ["checkin", "concern", "conversation"])
def test_revoked_assignment_during_mutation_does_not_render_previously_loaded_evidence(
    monkeypatch, failure_code, kind
):
    actor, member, client = assigned()
    private = "Synthetic previously authorized private evidence"
    if kind == "checkin":
        item = check_in(member, text=private)
        body = {"action": "start", "expected_version": 1}
    elif kind == "concern":
        item, _ = concern_services.create_member_concern(
            actor=member, submission_id=uuid4(), concern_types=["other"], details=private
        )
        body = {
            "action": "follow_up",
            "follow_up_kind": "note",
            "note": "Synthetic note",
            "expected_version": 1,
        }
    else:
        item = message_services.create_conversation(actor=member, category="general", body=private)
        body = {"mode": "reply", "body": "Synthetic reply"}

    def revoked(*args, **kwargs):
        CareAssignment.objects.filter(staff=actor, member=member).update(is_active=False)
        error = APIException("Synthetic mutation rejected")
        error.status_code = failure_code
        raise error

    monkeypatch.setattr("staff_dashboard.care.mutation", revoked)
    response = post(client, f"care_{kind}", item.pk, {"action_key": str(uuid4()), **body})
    assert response.status_code == (403 if failure_code == 403 else 404)
    assert private.encode() not in response.content


def test_stale_checkin_form_returns_conflict_without_duplicate_history():
    actor, member, client = assigned()
    item = check_in(member)
    wellness_services.review_check_in(
        actor=actor, check_in_id=item.pk, expected_version=1, action="start"
    )
    response = post(
        client,
        "care_checkin",
        item.pk,
        {
            "action_key": str(uuid4()),
            "expected_version": 1,
            "action": "complete",
            "note": "Synthetic stale outcome",
        },
    )
    assert response.status_code == 409
    assert ReviewEvent.objects.filter(check_in=item).count() == 1


def test_concern_escalation_followup_and_clinical_closure_workflow():
    care, member, care_client = assigned()
    clinical = user("clinical")
    CareAssignment.objects.create(member=member, staff=clinical)
    concern, _ = concern_services.create_member_concern(
        actor=member,
        submission_id=uuid4(),
        concern_types=["other"],
        details="Synthetic protected concern",
    )
    response = care_client.get(reverse("staff_dashboard:care_concern", args=[concern.pk]))
    assert (
        b"Synthetic protected concern" in response.content
        and b'value="close"' not in response.content
    )
    assert (
        post(
            care_client,
            "care_concern",
            concern.pk,
            {
                "action_key": str(uuid4()),
                "expected_version": 1,
                "action": "escalate",
                "assigned_to": str(clinical.pk),
                "note": "Synthetic escalation",
            },
        ).status_code
        == 302
    )
    assert (
        post(
            care_client,
            "care_concern",
            concern.pk,
            {
                "action_key": str(uuid4()),
                "expected_version": 2,
                "action": "follow_up",
                "follow_up_kind": "callback",
                "note": "Synthetic callback attempt",
            },
        ).status_code
        == 302
    )
    clinician_client = staff_client(clinical)
    closure = {
        "action_key": str(uuid4()),
        "expected_version": 3,
        "action": "close",
        "resolution_code": "support_provided",
        "note": "Synthetic clinical resolution",
    }
    assert post(clinician_client, "care_concern", concern.pk, closure).status_code == 302
    assert post(clinician_client, "care_concern", concern.pk, closure).status_code == 302
    concern.refresh_from_db()
    assert concern.status == "closed" and concern.version == 4
    assert ConcernEvent.objects.filter(concern=concern).count() == 4
    page = clinician_client.get(reverse("staff_dashboard:care_concern", args=[concern.pk]))
    assert b"Synthetic clinical resolution" in page.content


def test_concern_rejects_unassigned_or_nonclinical_escalation_recipient():
    _, member, client = assigned()
    outsider = user("clinical")
    concern, _ = concern_services.create_member_concern(
        actor=member, submission_id=uuid4(), concern_types=["other"]
    )
    response = post(
        client,
        "care_concern",
        concern.pk,
        {
            "action_key": str(uuid4()),
            "expected_version": 1,
            "action": "escalate",
            "assigned_to": str(outsider.pk),
            "note": "Synthetic escalation",
        },
    )
    assert response.status_code == 400
    concern.refresh_from_db()
    assert concern.status == "new"


def test_conversation_reply_retry_resolution_and_reopen_use_existing_services():
    actor, member, client = assigned()
    conversation = message_services.create_conversation(
        actor=member, category="general", body="Synthetic member message", callback_requested=True
    )
    reply = {"mode": "reply", "action_key": str(uuid4()), "body": "Synthetic staff reply"}
    assert post(client, "care_conversation", conversation.pk, reply).status_code == 302
    assert post(client, "care_conversation", conversation.pk, reply).status_code == 302
    assert Message.objects.filter(conversation=conversation, sender=actor).count() == 1
    resolve = {
        "mode": "action",
        "action_key": str(uuid4()),
        "expected_version": 2,
        "action": "resolve",
        "flagged": "false",
    }
    assert post(client, "care_conversation", conversation.pk, resolve).status_code == 302
    assert post(client, "care_conversation", conversation.pk, resolve).status_code == 302
    refused = post(
        client,
        "care_conversation",
        conversation.pk,
        {"mode": "reply", "action_key": str(uuid4()), "body": "Not sent after resolution"},
    )
    assert (
        refused.status_code == 409
        and Message.objects.filter(conversation=conversation).count() == 2
    )
    assert (
        post(
            client,
            "care_conversation",
            conversation.pk,
            {
                "mode": "action",
                "action_key": str(uuid4()),
                "expected_version": 3,
                "action": "reopen",
                "flagged": "false",
            },
        ).status_code
        == 302
    )
    page = client.get(reverse("staff_dashboard:care_conversation", args=[conversation.pk]))
    assert b"Synthetic staff reply" in page.content and b"Callback requested" in page.content


def test_care_notes_and_messages_are_escaped_in_html():
    actor, member, client = assigned()
    item = check_in(member, text='<script>alert("synthetic")</script>')
    wellness_services.review_check_in(
        actor=actor,
        check_in_id=item.pk,
        expected_version=1,
        action="complete",
        note="<img src=x onerror=alert(1)>",
    )
    page = client.get(reverse("staff_dashboard:care_checkin", args=[item.pk]))
    assert b"<script>" not in page.content and b"<img src=x" not in page.content
    assert b"&lt;script&gt;" in page.content and b"&lt;img" in page.content
    conversation = message_services.create_conversation(
        actor=member, category="general", body="<script>synthetic()</script>"
    )
    page = client.get(reverse("staff_dashboard:care_conversation", args=[conversation.pk]))
    assert b"<script>synthetic" not in page.content and b"&lt;script&gt;" in page.content


def test_care_lists_have_constant_query_counts_and_cursor_bounds():
    _, member, client = assigned()
    first = check_in(member)
    path = reverse("staff_dashboard:care_checkins")
    with CaptureQueriesContext(connection) as small:
        response = client.get(path)
    assert response.status_code == 200
    CheckIn.objects.bulk_create(
        [
            CheckIn(
                member=member,
                template=first.template,
                submission_id=uuid4(),
                payload_digest="synthetic",
                answers_ciphertext=encrypt_json({"status": "Synthetic"}),
            )
            for _ in range(29)
        ]
    )
    with CaptureQueriesContext(connection) as large:
        response = client.get(path)
    assert response.status_code == 200 and len(large) == len(small)
    assert len(response.context["items"]) == 25 and response.context["next_cursor"]
    assert b"Synthetic answer" not in response.content


def test_care_detail_history_is_bounded_without_per_event_queries():
    actor, member, client = assigned()
    conversation = message_services.create_conversation(
        actor=member, category="general", body="Synthetic first message"
    )
    path = reverse("staff_dashboard:care_conversation", args=[conversation.pk])
    with CaptureQueriesContext(connection) as small:
        response = client.get(path)
    Message.objects.bulk_create(
        [
            Message(conversation=conversation, sender=actor, body="Synthetic next message")
            for _ in range(29)
        ]
    )
    with CaptureQueriesContext(connection) as large:
        response = client.get(path)
    assert response.status_code == 200 and len(large) == len(small)
    assert (
        len(response.context["history"]["items"]) == 25
        and response.context["history"]["next_cursor"]
    )


@pytest.mark.concurrency
def test_simultaneous_browser_retry_commits_only_one_review_action():
    _, member, client = assigned()
    item = check_in(member)
    path = reverse("staff_dashboard:care_checkin", args=[item.pk])
    body = {
        "action_key": str(uuid4()),
        "expected_version": 1,
        "action": "complete",
        "note": "Synthetic concurrent review",
    }
    barrier = Barrier(2)

    def submit():
        parallel_client = Client()
        parallel_client.cookies = client.cookies.copy()
        try:
            barrier.wait(timeout=5)
            return parallel_client.post(path, body).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: submit(), range(2)))
    assert results == [302, 302]
    item.refresh_from_db()
    assert item.version == 2 and item.review_status == "reviewed"
    assert ReviewEvent.objects.filter(check_in=item).count() == 1
