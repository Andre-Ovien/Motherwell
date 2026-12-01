from datetime import timedelta
from uuid import uuid4

import pyotp
import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import CareAssignment, MFADevice, User
from core.crypto import decrypt_json, encrypt_json
from core.models import OutboxEvent
from enrollment.models import ConsentDocument, EnrollmentQuestionnaire
from enrollment.services import publish_consent, publish_questionnaire


@pytest.mark.django_db
def test_real_bearer_member_and_mfa_staff_complete_enrollment_and_message_journey():
    """Use HTTP authentication throughout; domain tests also test scoped denials."""
    password = "Synthetic-only-strong-pass-384!"
    member_client = APIClient()
    response = member_client.post(
        "/api/v1/auth/register/",
        {
            "email": "journey-member@example.test",
            "password": password,
            "first_name": "Synthetic",
            "last_name": "Member",
        },
        format="json",
    )
    assert response.status_code == 202
    event = OutboxEvent.objects.get(topic="accounts.verify_email")
    verification = decrypt_json(event.payload_ciphertext)
    assert (
        member_client.post(
            "/api/v1/auth/verify-email/",
            {"email": "journey-member@example.test", "code": verification["code"]},
            format="json",
        ).status_code
        == 200
    )
    response = member_client.post(
        "/api/v1/auth/login/",
        {"email": "journey-member@example.test", "password": password},
        format="json",
    )
    assert response.status_code == 200
    member_client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
    member = User.objects.get(email="journey-member@example.test")

    publisher = User.objects.create_superuser(email="journey-admin@example.test", password=password)
    document = ConsentDocument.objects.create(
        document_key="test-only",
        version=1,
        title="Synthetic test consent",
        content="Synthetic evidence fixture; not a production document.",
    )
    publish_consent(document.pk, actor=publisher)
    questionnaire = EnrollmentQuestionnaire.objects.create(
        version=1,
        title="Synthetic test questionnaire",
        questions=[
            {
                "key": "contact_requested",
                "label": "Synthetic question",
                "type": "boolean",
                "required": True,
            },
        ],
    )
    publish_questionnaire(questionnaire.pk, actor=publisher)

    def write(client, method, path, data):
        return getattr(client, method)(path, data, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid4()))

    response = write(
        member_client,
        "patch",
        "/api/v1/enrollment/profile/",
        {
            "expected_version": 0,
            "pregnancy_status": "postpartum",
            "baby_birth_date": str(timezone.localdate() - timedelta(days=10)),
        },
    )
    assert response.status_code == 200, response.data
    response = write(
        member_client,
        "post",
        "/api/v1/enrollment/consent-receipts/",
        {
            "document_id": str(document.pk),
            "signed_name": "Synthetic Member",
            "accepted": True,
        },
    )
    assert response.status_code == 201, response.data
    response = write(
        member_client,
        "post",
        "/api/v1/enrollment/submit/",
        {
            "questionnaire_id": str(questionnaire.pk),
            "answers": {"contact_requested": True},
            "expected_version": 1,
        },
    )
    assert response.status_code == 200, response.data
    enrollment_id = response.data["id"]

    staff = User.objects.create_user(
        email="journey-staff@example.test",
        password=password,
        role=User.Role.CARE,
        is_staff=True,
        email_verified_at=timezone.now(),
    )
    CareAssignment.objects.create(member=member, staff=staff)
    secret = pyotp.random_base32()
    MFADevice.objects.create(user=staff, secret_ciphertext=encrypt_json({"secret": secret}))
    staff_client = APIClient()
    response = staff_client.post(
        "/api/v1/auth/login/", {"email": staff.email, "password": password}, format="json"
    )
    assert response.status_code == 200 and response.data["mfa_required"] is True
    response = staff_client.post(
        "/api/v1/auth/mfa/verify/",
        {"challenge": response.data["challenge"], "code": pyotp.TOTP(secret).now()},
        format="json",
    )
    assert response.status_code == 200, response.data
    staff_client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
    response = write(
        staff_client,
        "post",
        f"/api/v1/enrollment/staff/{enrollment_id}/transition/",
        {
            "status": "approved",
            "expected_version": 2,
        },
    )
    assert response.status_code == 200 and response.data["status"] == "approved", response.data

    response = write(
        member_client,
        "post",
        "/api/v1/messaging/conversations/",
        {"category": "general", "body": "Synthetic member question"},
    )
    assert response.status_code == 201, response.data
    conversation_id = response.data["id"]
    response = write(
        staff_client,
        "post",
        f"/api/v1/messaging/conversations/{conversation_id}/messages/",
        {"body": "Synthetic care team response"},
    )
    assert response.status_code == 201, response.data
    response = member_client.get(f"/api/v1/messaging/conversations/{conversation_id}/messages/")
    assert response.status_code == 200
    assert {item["body"] for item in response.data["results"]} == {
        "Synthetic member question",
        "Synthetic care team response",
    }
