from uuid import uuid4

import pyotp
import pytest
from django.db import DatabaseError, transaction
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import CareAssignment, MFADevice, User
from core.crypto import encrypt_json
from crisis.models import Concern
from messaging.models import Message
from wellness.models import CheckInTemplate
from wellness.services import publish_template


def authenticated_actor(email, role):
    password = "Synthetic-journey-password-384!"
    actor = User.objects.create_user(
        email=email, password=password, role=role, email_verified_at=timezone.now()
    )
    secret = None
    if role != User.Role.MEMBER:
        secret = pyotp.random_base32()
        MFADevice.objects.create(user=actor, secret_ciphertext=encrypt_json({"secret": secret}))
    client = APIClient()
    response = client.post(
        "/api/v1/auth/login/", {"email": email, "password": password}, format="json"
    )
    assert response.status_code == 200, response.data
    if secret:
        response = client.post(
            "/api/v1/auth/mfa/verify/",
            {"challenge": response.data["challenge"], "code": pyotp.TOTP(secret).now()},
            format="json",
        )
        assert response.status_code == 200, response.data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
    return actor, client


def write(client, path, body, key=None):
    return client.post(path, body, format="json", HTTP_IDEMPOTENCY_KEY=key or str(uuid4()))


@pytest.mark.django_db
def test_real_authenticated_checkin_review_escalation_and_clinical_closure_journey():
    member, member_api = authenticated_actor(
        "journey-wellness-member@example.test", User.Role.MEMBER
    )
    care, care_api = authenticated_actor("journey-wellness-care@example.test", User.Role.CARE)
    clinician, clinical_api = authenticated_actor(
        "journey-wellness-clinical@example.test", User.Role.CLINICAL
    )
    for staff in (care, clinician):
        CareAssignment.objects.create(member=member, staff=staff)
    template = CheckInTemplate.objects.create(
        version=1,
        title="Synthetic nonclinical fixture",
        questions=[
            {
                "key": "test_signal",
                "label": "Synthetic test question",
                "type": "boolean",
                "required": True,
            },
        ],
        flag_rules=[{"question_key": "test_signal", "equals": True, "action": "urgent"}],
    )
    publish_template(template.pk, actor=clinician)
    submission = {
        "submission_id": str(uuid4()),
        "template_id": str(template.pk),
        "answers": {"test_signal": True},
        "comment": "Synthetic private member comment",
    }
    response = write(member_api, "/api/v1/wellness/check-ins/", submission)
    assert response.status_code == 201, response.data
    checkin_id, concern_id = response.data["id"], str(response.data["concern_id"])
    retry = write(member_api, "/api/v1/wellness/check-ins/", submission)
    assert retry.status_code == 200 and retry.data["id"] == checkin_id
    assert Concern.objects.count() == 1
    queue = care_api.get("/api/v1/crisis/concerns/staff/", {"source_checkin": checkin_id})
    assert queue.status_code == 200 and len(queue.data["results"]) == 1
    assert "report" not in queue.data["results"][0]
    assert "comment" not in queue.data["results"][0]

    review_path = f"/api/v1/wellness/staff/{checkin_id}/review/"
    denied = write(
        care_api,
        review_path,
        {"action": "complete", "expected_version": 1, "note": "Private review outcome"},
    )
    assert denied.status_code == 403
    reviewed = write(
        clinical_api,
        review_path,
        {"action": "complete", "expected_version": 1, "note": "Private clinical review outcome"},
    )
    assert reviewed.status_code == 200
    assert Concern.objects.get(pk=concern_id).status == Concern.Status.NEW

    action_path = f"/api/v1/crisis/concerns/staff/{concern_id}/actions/"
    denied = write(
        care_api,
        action_path,
        {
            "action": "close",
            "expected_version": 1,
            "resolution_code": "other",
            "note": "Not authorized to close",
        },
    )
    assert denied.status_code == 403
    escalated = write(
        care_api,
        action_path,
        {
            "action": "escalate",
            "expected_version": 1,
            "assigned_to": str(clinician.pk),
            "note": "Private care coordination escalation",
        },
    )
    assert escalated.status_code == 200 and escalated.data["status"] == "escalated"
    followed = write(
        clinical_api,
        action_path,
        {
            "action": "follow_up",
            "expected_version": 2,
            "follow_up_kind": "referral",
            "note": "Private referral details",
        },
    )
    assert followed.status_code == 200
    closed = write(
        clinical_api,
        action_path,
        {
            "action": "close",
            "expected_version": 3,
            "resolution_code": "referred",
            "note": "Private documented outcome",
        },
    )
    assert closed.status_code == 200 and closed.data["status"] == "closed"
    member_case = member_api.get(f"/api/v1/crisis/concerns/{concern_id}/")
    member_checkin = member_api.get(f"/api/v1/wellness/check-ins/{checkin_id}/")
    assert member_case.status_code == member_checkin.status_code == 200
    assert member_case.data["continuously_monitored"] is False
    assert "Private" not in str(member_case.data)
    assert "Private clinical" not in str(member_checkin.data)
    assert member_api.get(f"/api/v1/crisis/concerns/staff/{concern_id}/events/").status_code == 403


@pytest.mark.django_db
def test_message_provenance_under_linked_concern_is_append_only():
    member, member_api = authenticated_actor(
        "source-evidence-member@example.test", User.Role.MEMBER
    )
    response = write(
        member_api,
        "/api/v1/messaging/conversations/",
        {"category": "urgent", "body": "Synthetic original source"},
    )
    assert response.status_code == 201
    case = Concern.objects.get(source_conversation_id=response.data["id"])
    with pytest.raises(DatabaseError), transaction.atomic():
        Message.objects.filter(pk=case.source_message_id).update(body="Rewritten evidence")
    with pytest.raises(DatabaseError), transaction.atomic():
        Message.objects.filter(pk=case.source_message_id)._raw_delete("default")
    case.refresh_from_db()
    assert case.source_message.body == "Synthetic original source"


@pytest.mark.django_db
def test_real_urgent_message_case_reuse_and_new_work_after_closure():
    member, member_api = authenticated_actor(
        "journey-message-member@example.test", User.Role.MEMBER
    )
    clinician, clinical_api = authenticated_actor(
        "journey-message-clinical@example.test", User.Role.CLINICAL
    )
    CareAssignment.objects.create(member=member, staff=clinician)
    response = write(
        member_api,
        "/api/v1/messaging/conversations/",
        {"category": "urgent", "body": "Synthetic urgent request"},
    )
    assert response.status_code == 201, response.data
    conversation_id = response.data["id"]
    case = Concern.objects.get(source_conversation_id=conversation_id)
    response = write(
        member_api,
        f"/api/v1/messaging/conversations/{conversation_id}/messages/",
        {"body": "Synthetic member update"},
    )
    assert response.status_code == 201
    case.refresh_from_db()
    assert case.version == 2 and Concern.objects.count() == 1
    response = write(
        clinical_api,
        f"/api/v1/crisis/concerns/staff/{case.pk}/actions/",
        {
            "action": "close",
            "expected_version": 2,
            "note": "Private documented follow-up",
            "resolution_code": "contact_completed",
        },
    )
    assert response.status_code == 200, response.data
    response = write(
        member_api,
        f"/api/v1/messaging/conversations/{conversation_id}/messages/",
        {"body": "Synthetic new urgent request"},
    )
    assert response.status_code == 201, response.data
    assert Concern.objects.filter(source_conversation_id=conversation_id).count() == 2
    assert (
        Concern.objects.filter(source_conversation_id=conversation_id)
        .exclude(status="closed")
        .count()
        == 1
    )
