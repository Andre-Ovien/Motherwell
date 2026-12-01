from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from threading import Barrier, Event
from unittest.mock import patch
from uuid import uuid4

import pytest
from django.core.management import call_command
from django.db import close_old_connections, connections, transaction
from django.utils import timezone

from accounts.models import User
from crisis import services
from crisis.models import Concern
from messaging.models import Conversation, Message

from .test_concerns import BASE, action, client, report, route, user, write

pytestmark = pytest.mark.django_db


def routine_concern(member, clinical):
    from wellness.models import CheckInTemplate
    from wellness.services import publish_template, submit_check_in

    template = CheckInTemplate.objects.filter(is_current=True).first()
    if template is None:
        template = CheckInTemplate.objects.create(
            version=1,
            title="Synthetic support check-in",
            questions=[
                {
                    "key": "synthetic",
                    "label": "Synthetic question",
                    "type": "boolean",
                    "required": True,
                },
            ],
            flag_rules=[],
        )
        publish_template(template.pk, actor=clinical)
    checkin, _ = submit_check_in(
        actor=member,
        template_id=template.pk,
        submission_id=uuid4(),
        answers={"synthetic": True},
        support_requested=True,
    )
    concern = Concern.objects.get(source_checkin=checkin)
    assert services.ensure_checkin_concern(checkin).pk == concern.pk
    assert concern.priority == "routine"
    return concern


def test_routine_support_can_close_but_escalation_guard_survives_reopen():
    member, care, clinical = user(), user(User.Role.CARE), user(User.Role.CLINICAL)
    route(care, member)
    route(clinical, member)
    care_api, clinical_api = client(care), client(clinical)
    ordinary = routine_concern(member, clinical)
    assert (
        action(
            care_api,
            ordinary,
            "close",
            note="Synthetic support completed",
            resolution_code="support_provided",
        ).status_code
        == 200
    )
    escalated = routine_concern(member, clinical)
    assert (
        action(
            care_api,
            escalated,
            "escalate",
            assigned_to=str(clinical.pk),
            note="Synthetic clinical referral",
        ).status_code
        == 200
    )
    assert (
        action(
            clinical_api,
            escalated,
            "close",
            note="Synthetic clinical disposition",
            resolution_code="referred",
        ).status_code
        == 200
    )
    User.objects.filter(pk=clinical.pk).update(is_active=False)
    assert (
        action(care_api, escalated, "reopen", note="Old recipient no longer eligible").status_code
        == 400
    )
    replacement = user(User.Role.CLINICAL)
    route(replacement, member)
    assert (
        action(
            care_api,
            escalated,
            "reopen",
            assigned_to=str(replacement.pk),
            note="New qualified recipient",
        ).status_code
        == 200
    )
    escalated.refresh_from_db()
    assert escalated.status == "escalated" and escalated.priority == "routine"
    assert (
        action(
            care_api,
            escalated,
            "close",
            note="Still requires clinical review",
            resolution_code="other",
        ).status_code
        == 403
    )


def test_staff_queue_source_filters_remain_scoped_and_validate_ids():
    member, other, care = user(), user(), user(User.Role.CARE)
    route(care, member)
    visible, hidden = report(member), report(other)
    api = client(care)
    response = api.get(f"{BASE}staff/?member={member.pk}")
    assert [row["id"] for row in response.data["results"]] == [str(visible.pk)]
    assert api.get(f"{BASE}staff/?member={other.pk}").data["results"] == []
    assert api.get(f"{BASE}staff/?source_conversation=invalid").status_code == 400
    assert hidden.pk != visible.pk


def test_operator_queue_summary_exposes_counts_without_patient_details():
    first, second, third, care, clinical = (
        user(),
        user(),
        user(),
        user(User.Role.CARE),
        user(User.Role.CLINICAL),
    )
    report(first)
    report(second)
    report(third)
    route(care, second)
    route(clinical, third)
    output = StringIO()
    call_command("crisis_queue_status", stdout=output)
    text = output.getvalue()
    assert "total=3 unstaffed=1 no_clinician=2" in text
    assert str(first.pk) not in text and first.email not in text
    assert "Synthetic member evidence" not in text


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_cross_assignment_waits_at_recipient_boundary_do_not_deadlock():
    member, a, b = user(), user(User.Role.CLINICAL), user(User.Role.CLINICAL)
    route(a, member)
    route(b, member)
    first, second = report(member), report(member)
    barrier = Barrier(2)
    original_lock = services.lock_staff_recipient

    def simultaneous_recipient_check(*args, **kwargs):
        # Both requests already hold actor/session/domain locks before this call.
        barrier.wait(timeout=5)
        return original_lock(*args, **kwargs)

    def run(data):
        actor_id, target_id, concern_id = data
        close_old_connections()
        try:
            api = client(User.objects.get(pk=actor_id))
            return write(
                api,
                f"{BASE}staff/{concern_id}/actions/",
                {
                    "expected_version": 1,
                    "action": "assign",
                    "assigned_to": str(target_id),
                },
            ).status_code
        finally:
            connections.close_all()

    with (
        patch("crisis.services.lock_staff_recipient", side_effect=simultaneous_recipient_check),
        ThreadPoolExecutor(max_workers=2) as executor,
    ):
        results = list(executor.map(run, [(a.pk, b.pk, first.pk), (b.pk, a.pk, second.pk)]))
    assert all(result in {200, 409} for result in results)


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_recipient_security_change_returns_busy_conflict_without_waiting():
    member, care, clinical = user(), user(User.Role.CARE), user(User.Role.CLINICAL)
    route(care, member)
    route(clinical, member)
    concern = report(member)
    ready, release = Event(), Event()

    def change_recipient():
        close_old_connections()
        try:
            with transaction.atomic():
                User.objects.select_for_update(no_key=True).get(pk=clinical.pk)
                ready.set()
                assert release.wait(timeout=8)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(change_recipient)
        assert ready.wait(timeout=5)
        try:
            response = action(
                client(care),
                concern,
                "escalate",
                assigned_to=str(clinical.pk),
                note="Synthetic clinical request",
            )
            assert response.status_code == 409, response.data
        finally:
            release.set()
        future.result(timeout=5)
    concern.refresh_from_db()
    assert concern.version == 1 and concern.status == "new"


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_reopening_old_case_and_new_urgent_message_preserve_one_open_case():
    member, clinical = user(), user(User.Role.CLINICAL)
    route(clinical, member)
    conversation = Conversation.objects.create(
        member=member, category="urgent", last_message_at=timezone.now()
    )
    initial = Message.objects.create(
        conversation=conversation, sender=member, body="Synthetic initial request"
    )
    concern = services.ensure_message_concern(initial)
    assert (
        action(
            client(clinical),
            concern,
            "close",
            note="Synthetic clinical review",
            resolution_code="other",
        ).status_code
        == 200
    )
    concern.refresh_from_db()
    closed_version = concern.version
    barrier = Barrier(2)

    def reopen():
        close_old_connections()
        try:
            api = client(User.objects.get(pk=clinical.pk))
            barrier.wait(timeout=5)
            return write(
                api,
                f"{BASE}staff/{concern.pk}/actions/",
                {
                    "expected_version": closed_version,
                    "action": "reopen",
                    "note": "Synthetic resumed follow-up",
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
                actor=actor, conversation_id=conversation.pk, body="Synthetic new urgent request"
            )
            return 201
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = [
            future.result(timeout=10)
            for future in [executor.submit(reopen), executor.submit(reply)]
        ]
    assert results[0] in {200, 409} and results[1] == 201
    assert (
        Concern.objects.filter(source_conversation=conversation).exclude(status="closed").count()
        == 1
    )
