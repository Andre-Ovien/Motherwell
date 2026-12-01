from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from django.db import DatabaseError, close_old_connections, connection, connections, transaction
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import CareAssignment, User
from core.crypto import decrypt_json
from core.models import AuditEvent, IdempotencyRecord, OutboxEvent
from crisis import services
from crisis.models import Concern, ConcernEvent
from messaging.models import Conversation, Message

pytestmark = pytest.mark.django_db
BASE = "/api/v1/crisis/concerns/"


def user(role=User.Role.MEMBER):
    return User.objects.create_user(
        email=f"{uuid4().hex}@example.test",
        password="Synthetic-password-123!",
        role=role,
        email_verified_at=timezone.now(),
    )


def client(actor):
    result = APIClient()
    result.force_authenticate(actor)
    return result


def write(api, path, data, key=None):
    return api.post(path, data, format="json", HTTP_IDEMPOTENCY_KEY=key or str(uuid4()))


def report(actor, **kwargs):
    return services.create_member_concern(
        actor=actor,
        submission_id=uuid4(),
        concern_types=["other"],
        details="Synthetic member evidence",
        **kwargs,
    )[0]


def route(staff, member):
    return CareAssignment.objects.create(staff=staff, member=member)


def action(api, concern, kind, **kwargs):
    concern.refresh_from_db()
    return write(
        api,
        f"{BASE}staff/{concern.pk}/actions/",
        {"action": kind, "expected_version": concern.version, **kwargs},
    )


def test_manual_concern_security_idempotency_and_permanent_submission_id():
    member = user()
    api = client(member)
    submission = str(uuid4())
    data = {
        "submission_id": submission,
        "concern_types": ["self_harm"],
        "details": "Synthetic private detail",
    }
    key = str(uuid4())
    first = write(api, BASE, data, key)
    replay = write(api, BASE, data, key)
    assert first.status_code == replay.status_code == 201
    assert first.data == replay.data and replay["Idempotency-Replayed"] == "true"
    assert Concern.objects.count() == ConcernEvent.objects.count() == 1
    IdempotencyRecord.objects.all().delete()
    duplicate = write(api, BASE, data)
    assert duplicate.status_code == 200 and duplicate.data["id"] == first.data["id"]
    assert write(api, BASE, {**data, "details": "changed"}).status_code == 409
    stored = Concern.objects.get()
    assert "Synthetic private detail" not in stored.report_ciphertext
    assert decrypt_json(stored.report_ciphertext)["details"] == data["details"]
    assert stored.priority == "urgent"


def test_scope_concern_categories_are_preserved_without_inferred_diagnosis():
    categories = [
        "suicidal_thoughts",
        "self_harm",
        "harm_to_baby_or_others",
        "severe_depression",
        "severe_anxiety_or_panic",
        "hopelessness",
        "other",
    ]
    response = write(
        client(user()), BASE, {"submission_id": str(uuid4()), "concern_types": categories}
    )
    assert response.status_code == 201, response.data
    assert decrypt_json(Concern.objects.get().report_ciphertext)["concern_types"] == sorted(
        categories
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("member_id", str(uuid4())),
        ("priority", "routine"),
        ("status", "closed"),
        ("source_message_id", str(uuid4())),
    ],
)
def test_member_cannot_supply_privileged_fields(field, value):
    response = write(
        client(user()),
        BASE,
        {"submission_id": str(uuid4()), "concern_types": ["other"], field: value},
    )
    assert response.status_code == 400
    assert not Concern.objects.exists()


def test_members_cannot_view_others_or_any_clinical_history():
    member, other, care = user(), user(), user(User.Role.CARE)
    route(care, member)
    concern = report(member)
    response = action(
        client(care), concern, "follow_up", follow_up_kind="note", note="Private clinical follow-up"
    )
    assert response.status_code == 200
    assert client(other).get(f"{BASE}{concern.pk}/").status_code == 404
    own = client(member).get(f"{BASE}{concern.pk}/")
    assert own.status_code == 200
    assert "Private clinical follow-up" not in str(own.data)
    assert "assigned_to_id" not in own.data and "events" not in own.data
    assert client(member).get(f"{BASE}staff/{concern.pk}/events/").status_code == 403
    assert client(other).get(BASE).data["results"] == []


def test_admin_role_does_not_bypass_member_assignment_or_clinical_closure():
    member, admin = user(), user(User.Role.ADMIN)
    concern = report(member)
    api = client(admin)
    assert api.get(f"{BASE}staff/{concern.pk}/").status_code == 404
    assert api.get(f"{BASE}staff/").data["results"] == []
    route(admin, member)
    assert (
        action(
            api, concern, "close", note="Not a clinical decision", resolution_code="other"
        ).status_code
        == 403
    )


def test_escalation_follow_up_clinical_close_and_reopen_guard():
    member, care, clinical = user(), user(User.Role.CARE), user(User.Role.CLINICAL)
    route(care, member)
    route(clinical, member)
    concern = report(member)
    care_api, clinical_api = client(care), client(clinical)
    assert (
        action(
            care_api,
            concern,
            "escalate",
            assigned_to=str(clinical.pk),
            note="Requested clinical review",
        ).status_code
        == 200
    )
    concern.refresh_from_db()
    assert concern.status == "escalated" and concern.escalated_at
    assert (
        action(
            care_api,
            concern,
            "follow_up",
            follow_up_kind="attempt",
            note="Synthetic contact attempt",
        ).status_code
        == 200
    )
    assert (
        action(
            care_api, concern, "follow_up", follow_up_kind="intervention", note="Not qualified"
        ).status_code
        == 403
    )
    assert (
        action(
            care_api, concern, "close", note="Cannot bypass", resolution_code="other"
        ).status_code
        == 403
    )
    assert (
        action(
            clinical_api,
            concern,
            "close",
            note="Synthetic documented disposition",
            resolution_code="referred",
        ).status_code
        == 200
    )
    assert (
        action(care_api, concern, "reopen", note="Member requested more support").status_code == 200
    )
    concern.refresh_from_db()
    assert concern.status == "escalated"
    assert action(care_api, concern, "assign", assigned_to=str(care.pk)).status_code == 400
    assert (
        action(
            care_api, concern, "close", note="Still cannot bypass", resolution_code="other"
        ).status_code
        == 403
    )
    history = clinical_api.get(f"{BASE}staff/{concern.pk}/events/")
    assert history.status_code == 200
    assert any(
        event["action"] == "close" and event["evidence"]["resolution_code"] == "referred"
        for event in history.data["results"]
    )
    assert "Synthetic documented disposition" not in str(
        list(AuditEvent.objects.values("metadata"))
    )


def test_urgent_concern_cannot_be_closed_without_a_clinician_even_before_escalation():
    member, care = user(), user(User.Role.CARE)
    route(care, member)
    concern = report(member)
    assert concern.escalated_at is None
    assert (
        action(
            client(care), concern, "close", note="Cannot close", resolution_code="other"
        ).status_code
        == 403
    )


def test_escalation_requires_current_active_clinical_recipient_and_evidence():
    member, care, clinical, unassigned = (
        user(),
        user(User.Role.CARE),
        user(User.Role.CLINICAL),
        user(User.Role.CLINICAL),
    )
    route(care, member)
    route(clinical, member)
    concern = report(member)
    api = client(care)
    assert (
        action(api, concern, "escalate", assigned_to=str(care.pk), note="Wrong role").status_code
        == 400
    )
    assert (
        action(
            api, concern, "escalate", assigned_to=str(unassigned.pk), note="No relationship"
        ).status_code
        == 400
    )
    assert action(api, concern, "escalate", assigned_to=str(clinical.pk)).status_code == 400
    User.objects.filter(pk=clinical.pk).update(is_active=False)
    assert (
        action(
            api, concern, "escalate", assigned_to=str(clinical.pk), note="Inactive recipient"
        ).status_code
        == 400
    )
    assert ConcernEvent.objects.filter(concern=concern).count() == 1


def test_stale_version_and_revoked_access_cannot_replay_sensitive_actions():
    member, care = user(), user(User.Role.CARE)
    assignment = route(care, member)
    concern = report(member)
    api = client(care)
    data = {
        "expected_version": 1,
        "action": "follow_up",
        "follow_up_kind": "note",
        "note": "Synthetic private staff note",
    }
    key = str(uuid4())
    assert write(api, f"{BASE}staff/{concern.pk}/actions/", data, key).status_code == 200
    assert write(api, f"{BASE}staff/{concern.pk}/actions/", data).status_code == 409
    assignment.is_active = False
    assignment.save(update_fields=["is_active"])
    assert write(api, f"{BASE}staff/{concern.pk}/actions/", data, key).status_code == 404
    assert api.get(f"{BASE}staff/{concern.pk}/events/").status_code == 404


def test_database_prevents_source_rewrite_history_tampering_and_escalation_reset():
    member, care, clinical = user(), user(User.Role.CARE), user(User.Role.CLINICAL)
    route(care, member)
    route(clinical, member)
    concern = report(member)
    with pytest.raises(DatabaseError), transaction.atomic():
        Concern.objects.filter(pk=concern.pk).update(report_ciphertext="forged", version=2)
    with pytest.raises(DatabaseError), transaction.atomic():
        ConcernEvent.objects.filter(concern=concern).update(note_ciphertext="forged")
    assert (
        action(
            client(care), concern, "escalate", assigned_to=str(clinical.pk), note="Synthetic review"
        ).status_code
        == 200
    )
    concern.refresh_from_db()
    with pytest.raises(DatabaseError), transaction.atomic():
        Concern.objects.filter(pk=concern.pk).update(
            escalated_at=None, status="new", assigned_to=None, version=concern.version + 1
        )
    with pytest.raises(DatabaseError), transaction.atomic():
        Concern.objects.filter(pk=concern.pk).delete()


def test_message_sources_are_deduplicated_and_new_activity_advances_case_version():
    member = user()
    conversation = Conversation.objects.create(
        member=member, category="urgent", last_message_at=timezone.now()
    )
    first = Message.objects.create(
        conversation=conversation, sender=member, body="Synthetic initial request"
    )
    concern = services.ensure_message_concern(first)
    assert services.ensure_message_concern(first).pk == concern.pk
    second = Message.objects.create(
        conversation=conversation, sender=member, body="Synthetic follow-up request"
    )
    assert services.ensure_message_concern(second).pk == concern.pk
    assert services.ensure_message_concern(second).pk == concern.pk
    concern.refresh_from_db()
    assert concern.version == 2 and Concern.objects.count() == 1
    assert ConcernEvent.objects.filter(concern=concern).count() == 2
    assert decrypt_json(concern.report_ciphertext) == {}


def test_later_urgent_message_after_closure_creates_new_open_case_and_old_reopen_conflicts():
    member, clinical = user(), user(User.Role.CLINICAL)
    route(clinical, member)
    conversation = Conversation.objects.create(
        member=member, category="urgent", last_message_at=timezone.now()
    )
    first = Message.objects.create(
        conversation=conversation, sender=member, body="Synthetic request"
    )
    closed = services.ensure_message_concern(first)
    api = client(clinical)
    assert (
        action(
            api, closed, "close", note="Synthetic completed review", resolution_code="other"
        ).status_code
        == 200
    )
    second = Message.objects.create(
        conversation=conversation, sender=member, body="New synthetic request"
    )
    new = services.ensure_message_concern(second)
    assert new.pk != closed.pk and new.status == "new"
    assert services.ensure_message_concern(first).pk == closed.pk
    assert action(api, closed, "reopen", note="Would duplicate open work").status_code == 409


def test_outbox_and_concern_roll_back_together_and_private_evidence_never_leaks():
    member = user()
    with pytest.raises(RuntimeError), transaction.atomic():
        report(member)
        raise RuntimeError("Synthetic rollback")
    assert not Concern.objects.exists()
    assert not OutboxEvent.objects.filter(topic="crisis.concern_created").exists()


def test_queue_query_count_and_page_size_are_bounded_and_evidence_is_not_fetched():
    member, care = user(), user(User.Role.CARE)
    route(care, member)
    report(member)
    api = client(care)
    with CaptureQueriesContext(connection) as first:
        response = api.get(f"{BASE}staff/?page_size=1000000")
    assert response.status_code == 200
    for _ in range(35):
        report(member)
    with CaptureQueriesContext(connection) as many:
        response = api.get(f"{BASE}staff/?page_size=1000000")
    assert response.status_code == 200 and len(response.data["results"]) == 36
    assert len(many) == len(first)
    selected = [
        q["sql"]
        for q in many
        if q["sql"].startswith("SELECT") and 'FROM "crisis_concern"' in q["sql"]
    ]
    assert selected and all('"report_ciphertext"' not in sql for sql in selected)
    assert "Synthetic member evidence" not in str(response.data)


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_concurrent_same_submission_uuid_creates_one_case_with_different_retry_keys():
    member = user()
    submission = uuid4()
    barrier = Barrier(2)

    def run(_):
        close_old_connections()
        try:
            api = client(User.objects.get(pk=member.pk))
            barrier.wait(timeout=5)
            response = write(
                api, BASE, {"submission_id": str(submission), "concern_types": ["other"]}
            )
            return response.status_code, response.data["id"]
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(run, range(2)))
    assert sorted(status for status, _ in results) == [200, 201]
    assert results[0][1] == results[1][1]
    assert Concern.objects.count() == 1


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_two_staff_actions_with_same_version_have_exactly_one_winner():
    member, care = user(), user(User.Role.CARE)
    route(care, member)
    concern = report(member)
    barrier = Barrier(2)

    def run(_):
        close_old_connections()
        try:
            api = client(User.objects.get(pk=care.pk))
            barrier.wait(timeout=5)
            return write(
                api,
                f"{BASE}staff/{concern.pk}/actions/",
                {
                    "expected_version": 1,
                    "action": "follow_up",
                    "follow_up_kind": "attempt",
                    "note": "Synthetic attempt",
                },
            ).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(run, range(2)))
    assert sorted(results) == [200, 409]
    concern.refresh_from_db()
    assert concern.version == 2


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_cross_assignment_requests_do_not_deadlock_with_actor_locks():
    member, a, b = user(), user(User.Role.CLINICAL), user(User.Role.CLINICAL)
    route(a, member)
    route(b, member)
    first, second = report(member), report(member)
    barrier = Barrier(2)

    def run(data):
        actor_id, target_id, concern_id = data
        close_old_connections()
        try:
            api = client(User.objects.get(pk=actor_id))
            barrier.wait(timeout=5)
            return write(
                api,
                f"{BASE}staff/{concern_id}/actions/",
                {"expected_version": 1, "action": "assign", "assigned_to": str(target_id)},
            ).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(run, [(a.pk, b.pk, first.pk), (b.pk, a.pk, second.pk)]))
    assert all(result in {200, 409} for result in results)


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_close_and_new_urgent_reply_cannot_lose_a_request():
    member, clinical = user(), user(User.Role.CLINICAL)
    route(clinical, member)
    conversation = Conversation.objects.create(
        member=member, category="urgent", last_message_at=timezone.now()
    )
    initial = Message.objects.create(
        conversation=conversation, sender=member, body="Synthetic initial request"
    )
    concern = services.ensure_message_concern(initial)
    barrier = Barrier(2)

    def close():
        close_old_connections()
        try:
            api = client(User.objects.get(pk=clinical.pk))
            barrier.wait(timeout=5)
            return write(
                api,
                f"{BASE}staff/{concern.pk}/actions/",
                {
                    "expected_version": 1,
                    "action": "close",
                    "resolution_code": "other",
                    "note": "Synthetic completed review",
                },
            ).status_code
        finally:
            connections.close_all()

    def reply():
        close_old_connections()
        try:
            actor = User.objects.get(pk=member.pk)
            barrier.wait(timeout=5)
            from messaging.services import create_message

            create_message(
                actor=actor, conversation_id=conversation.pk, body="New synthetic urgent update"
            )
            return 201
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = [
            future.result(timeout=10) for future in [executor.submit(close), executor.submit(reply)]
        ]
    assert results[0] in {200, 409} and results[1] == 201
    assert (
        Concern.objects.filter(source_conversation=conversation).exclude(status="closed").count()
        == 1
    )
