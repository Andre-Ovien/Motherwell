import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import StringIO
from threading import Barrier

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, close_old_connections, connection, transaction
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import CareAssignment
from core.crypto import decrypt_json
from core.models import AuditEvent, OutboxEvent
from enrollment import services
from enrollment.exceptions import EnrollmentConflict
from enrollment.models import (
    ConsentDocument,
    ConsentReceipt,
    Enrollment,
    EnrollmentQuestionnaire,
    EnrollmentTransition,
    MemberProfile,
)
from enrollment.questionnaires import validate_answers, validate_questions

User = get_user_model()
pytestmark = pytest.mark.django_db


def make_user(role=User.Role.MEMBER):
    return User.objects.create_user(
        email=f"{uuid.uuid4().hex}@example.test",
        password="Tests-Only-Password-123!",
        role=role,
        email_verified_at=timezone.now(),
        first_name="Test",
        last_name="Member",
    )


@pytest.fixture
def member():
    return make_user()


@pytest.fixture
def staff():
    return make_user(User.Role.CARE)


@pytest.fixture
def publisher():
    return make_user(User.Role.ADMIN)


@pytest.fixture
def client(member):
    api = APIClient()
    api.force_authenticate(member)
    return api


def make_profile(member):
    return services.update_profile(
        actor=member,
        data={
            "expected_version": 0,
            "pregnancy_status": "postpartum",
            "baby_birth_date": str(timezone.localdate() - timedelta(days=10)),
        },
    )[0]


def make_policy(publisher, *, version=1):
    document = ConsentDocument.objects.create(
        document_key="program-consent",
        version=version,
        title="Test consent only",
        content=f"Synthetic consent version {version}. Not a production policy.",
    )
    services.publish_consent(document.pk, actor=publisher)
    questionnaire = EnrollmentQuestionnaire.objects.create(
        version=version,
        title="Synthetic questionnaire",
        questions=[
            {
                "key": "contact_requested",
                "label": "Synthetic test question",
                "type": "boolean",
                "required": True,
            }
        ],
    )
    services.publish_questionnaire(questionnaire.pk, actor=publisher)
    return document, questionnaire


def prepare_submission(member, publisher):
    make_profile(member)
    document, questionnaire = make_policy(publisher)
    services.sign_consent(actor=member, document_id=document.pk, signed_name="Test Member")
    return document, questionnaire


def post(client, name, data, *, key=None, **kwargs):
    return client.post(
        reverse(name, kwargs=kwargs),
        data,
        format="json",
        HTTP_IDEMPOTENCY_KEY=key or uuid.uuid4().hex,
    )


def test_profile_updates_are_idempotent_and_server_owned(client, member):
    payload = {
        "expected_version": 0,
        "pregnancy_status": "postpartum",
        "baby_birth_date": str(timezone.localdate()),
    }
    key = uuid.uuid4().hex
    url = reverse("enrollment:profile")
    first = client.patch(url, payload, format="json", HTTP_IDEMPOTENCY_KEY=key)
    second = client.patch(url, payload, format="json", HTTP_IDEMPOTENCY_KEY=key)
    assert first.status_code == second.status_code == 200
    assert first.data == second.data
    assert MemberProfile.objects.filter(member=member).count() == 1
    assert Enrollment.objects.filter(member=member).count() == 1
    assert AuditEvent.objects.filter(action="enrollment.profile.updated").count() == 1
    rejected = client.patch(
        url,
        {**payload, "member_id": str(make_user().pk)},
        format="json",
        HTTP_IDEMPOTENCY_KEY=uuid.uuid4().hex,
    )
    assert rejected.status_code == 400


def test_profile_rejects_invalid_dates(client):
    url = reverse("enrollment:profile")
    invalid = client.patch(
        url,
        {
            "expected_version": 0,
            "pregnancy_status": "postpartum",
            "baby_birth_date": str(timezone.localdate() + timedelta(days=1)),
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=uuid.uuid4().hex,
    )
    assert invalid.status_code == 400
    inconsistent = client.patch(
        url,
        {
            "expected_version": 0,
            "pregnancy_status": "pregnant",
            "baby_birth_date": str(timezone.localdate()),
            "estimated_delivery_date": str(timezone.localdate() + timedelta(days=20)),
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=uuid.uuid4().hex,
    )
    assert inconsistent.status_code == 400


def test_profile_requires_version_and_rejects_stale_updates(client, member):
    make_profile(member)
    url = reverse("enrollment:profile")
    missing = client.patch(
        url, {"phone_number": "+12025550101"}, format="json", HTTP_IDEMPOTENCY_KEY=uuid.uuid4().hex
    )
    assert missing.status_code == 400
    first = client.patch(
        url,
        {"phone_number": "+12025550101", "expected_version": 1},
        format="json",
        HTTP_IDEMPOTENCY_KEY=uuid.uuid4().hex,
    )
    assert first.status_code == 200
    assert first.data["version"] == 2
    stale = client.patch(
        url,
        {"phone_number": "+12025550102", "expected_version": 1},
        format="json",
        HTTP_IDEMPOTENCY_KEY=uuid.uuid4().hex,
    )
    assert stale.status_code == 409
    profile = MemberProfile.objects.get(member=member)
    assert profile.phone_number == "+12025550101"
    assert profile.version == 2


def test_database_rejects_inconsistent_profile(member):
    with pytest.raises(IntegrityError), transaction.atomic():
        MemberProfile.objects.create(member=member, pregnancy_status="postpartum")


def test_members_only_retrieve_their_own_records(client, member):
    make_profile(member)
    other = make_user()
    make_profile(other)
    mine = client.get(reverse("enrollment:me"))
    assert mine.status_code == 200
    assert mine.data["member"]["id"] == str(member.pk)
    assert (
        client.get(
            reverse("enrollment:staff-detail", kwargs={"pk": other.enrollment.pk})
        ).status_code
        == 403
    )


def test_unpublished_forms_are_hidden(client, publisher):
    draft = ConsentDocument.objects.create(
        document_key="draft", version=1, title="Draft", content="Draft text"
    )
    assert client.get(reverse("enrollment:consent-documents")).data["results"] == []
    assert (
        client.get(reverse("enrollment:consent-document", kwargs={"pk": draft.pk})).status_code
        == 404
    )
    assert client.get(reverse("enrollment:questionnaire")).status_code == 404


def test_signing_requires_explicit_acceptance_and_current_version(client, publisher):
    document, _ = make_policy(publisher)
    rejected = post(
        client,
        "enrollment:consent-receipts",
        {
            "document_id": str(document.pk),
            "signed_name": "Test Member",
            "accepted": False,
        },
    )
    assert rejected.status_code == 400
    replacement = ConsentDocument.objects.create(
        document_key=document.document_key,
        version=2,
        title="Replacement",
        content="New synthetic text",
    )
    services.publish_consent(replacement.pk, actor=publisher)
    rejected = post(
        client,
        "enrollment:consent-receipts",
        {
            "document_id": str(document.pk),
            "signed_name": "Test Member",
            "accepted": True,
        },
    )
    assert rejected.status_code == 404


def test_consent_receipt_is_unique_encrypted_and_immutable(client, member, publisher):
    document, _ = make_policy(publisher)
    payload = {"document_id": str(document.pk), "signed_name": "Test Member", "accepted": True}
    first = post(client, "enrollment:consent-receipts", payload)
    second = post(client, "enrollment:consent-receipts", payload)
    assert first.status_code == 201
    assert second.status_code == 200
    assert first.data["id"] == second.data["id"]
    receipt = ConsentReceipt.objects.get(member=member)
    assert "Test Member" not in receipt.signature_ciphertext
    assert decrypt_json(receipt.signature_ciphertext)["signed_name"] == "Test Member"
    assert receipt.document_sha256 == document.content_sha256
    with pytest.raises(DjangoValidationError):
        receipt.save()
    with pytest.raises(IntegrityError), transaction.atomic():
        ConsentReceipt.objects.filter(pk=receipt.pk).update(document_sha256="0" * 64)
    with pytest.raises(IntegrityError), transaction.atomic():
        ConsentReceipt.objects.filter(pk=receipt.pk).delete()


def test_database_rejects_forged_receipt_hash(member, publisher):
    document, _ = make_policy(publisher)
    with pytest.raises(IntegrityError), transaction.atomic():
        ConsentReceipt.objects.create(
            member=member,
            document=document,
            document_sha256="0" * 64,
            signature_ciphertext="not-real-evidence",
            accepted_at=timezone.now(),
        )


def test_published_content_and_questionnaires_cannot_be_mutated(publisher):
    document, questionnaire = make_policy(publisher)
    with pytest.raises(IntegrityError), transaction.atomic():
        ConsentDocument.objects.filter(pk=document.pk).update(content="Overwritten text")
    with pytest.raises(IntegrityError), transaction.atomic():
        EnrollmentQuestionnaire.objects.filter(pk=questionnaire.pk).update(questions=[])
    document.content = "Overwritten text"
    with pytest.raises(DjangoValidationError):
        document.save()


def test_submission_requires_configured_policy_and_all_current_signatures(
    client, member, publisher
):
    make_profile(member)
    document, questionnaire = make_policy(publisher)
    payload = {
        "questionnaire_id": str(questionnaire.pk),
        "answers": {"contact_requested": False},
        "expected_version": 1,
    }
    assert post(client, "enrollment:submit", payload).status_code == 400
    services.sign_consent(actor=member, document_id=document.pk, signed_name="Test Member")
    replacement = ConsentDocument.objects.create(
        document_key=document.document_key,
        version=2,
        title="New",
        content="New synthetic test consent",
    )
    services.publish_consent(replacement.pk, actor=publisher)
    assert post(client, "enrollment:submit", payload).status_code == 400
    services.sign_consent(actor=member, document_id=replacement.pk, signed_name="Test Member")
    assert post(client, "enrollment:submit", payload).status_code == 200


def test_submission_is_idempotent_and_does_not_duplicate_side_effects(client, member, publisher):
    _, questionnaire = prepare_submission(member, publisher)
    key = uuid.uuid4().hex
    payload = {
        "questionnaire_id": str(questionnaire.pk),
        "answers": {"contact_requested": True},
        "expected_version": 1,
    }
    first = post(client, "enrollment:submit", payload, key=key)
    second = post(client, "enrollment:submit", payload, key=key)
    third = post(client, "enrollment:submit", payload)
    assert first.status_code == second.status_code == 200
    assert third.status_code == 409
    assert first.data == second.data
    enrollment = Enrollment.objects.get(member=member)
    assert enrollment.status == Enrollment.Status.SUBMITTED
    assert enrollment.version == 2
    assert decrypt_json(enrollment.answers_ciphertext) == payload["answers"]
    assert EnrollmentTransition.objects.filter(enrollment=enrollment).count() == 1
    assert OutboxEvent.objects.filter(topic="enrollment.submitted").count() == 1
    changed = post(
        client, "enrollment:submit", {**payload, "answers": {"contact_requested": False}}, key=key
    )
    assert changed.status_code == 409


def test_answers_are_strictly_validated_and_not_logged(client, member, publisher):
    _, questionnaire = prepare_submission(member, publisher)
    for answers in (
        {"contact_requested": "true"},
        {"contact_requested": True, "unknown": "private"},
        {},
    ):
        result = post(
            client,
            "enrollment:submit",
            {"questionnaire_id": str(questionnaire.pk), "answers": answers, "expected_version": 1},
        )
        assert result.status_code == 400
    assert Enrollment.objects.get(member=member).status == Enrollment.Status.DRAFT
    assert "signed_name" not in str(list(AuditEvent.objects.values_list("metadata", flat=True)))


def test_staff_visibility_is_assigned_only_and_no_role_grants_all_data(client, member, staff):
    make_profile(member)
    client.force_authenticate(staff)
    enrollment = Enrollment.objects.get(member=member)
    url = reverse("enrollment:staff-detail", kwargs={"pk": enrollment.pk})
    assert client.get(url).status_code == 404
    assignment = CareAssignment.objects.create(member=member, staff=staff, is_active=True)
    assert client.get(url).status_code == 200
    assignment.is_active = False
    assignment.save()
    assert client.get(url).status_code == 404
    client.force_authenticate(make_user(User.Role.ADMIN))
    assert client.get(url).status_code == 404


def test_staff_transitions_use_version_check_and_cached_replay_rechecks_access(
    client, member, staff, publisher
):
    _, questionnaire = prepare_submission(member, publisher)
    enrollment = services.submit_enrollment(
        actor=member,
        questionnaire_id=questionnaire.pk,
        answers={"contact_requested": False},
        expected_version=1,
    )
    assignment = CareAssignment.objects.create(member=member, staff=staff, is_active=True)
    client.force_authenticate(staff)
    key = uuid.uuid4().hex
    first = post(
        client,
        "enrollment:staff-transition",
        {"status": "approved", "expected_version": 2},
        key=key,
        pk=enrollment.pk,
    )
    assert first.status_code == 200
    stale = post(
        client,
        "enrollment:staff-transition",
        {"status": "suspended", "expected_version": 2},
        pk=enrollment.pk,
    )
    assert stale.status_code == 409
    replay = post(
        client,
        "enrollment:staff-transition",
        {"status": "approved", "expected_version": 2},
        key=key,
        pk=enrollment.pk,
    )
    assert replay.status_code == 200
    assignment.is_active = False
    assignment.save()
    denied = post(
        client,
        "enrollment:staff-transition",
        {"status": "approved", "expected_version": 2},
        key=key,
        pk=enrollment.pk,
    )
    assert denied.status_code == 404
    assert Enrollment.objects.get(pk=enrollment.pk).version == 3
    with pytest.raises(IntegrityError), transaction.atomic():
        EnrollmentTransition.objects.filter(enrollment=enrollment).update(to_status="draft")


def test_staff_list_query_count_does_not_grow_with_members(client, member, staff):
    make_profile(member)
    CareAssignment.objects.create(member=member, staff=staff)
    client.force_authenticate(staff)
    url = reverse("enrollment:staff-list")
    with CaptureQueriesContext(connection) as small:
        response = client.get(url)
        assert response.status_code == 200
        assert len(response.data["results"]) == 1
    for _ in range(19):
        other = make_user()
        make_profile(other)
        CareAssignment.objects.create(member=other, staff=staff)
    with CaptureQueriesContext(connection) as large:
        response = client.get(url)
        assert response.status_code == 200
        assert len(response.data["results"]) == 20
    assert len(large) == len(small)
    assert len(large) <= 3


def test_receipt_list_query_count_is_bounded(client, member, publisher):
    for number in range(12):
        document = ConsentDocument.objects.create(
            document_key=f"test-{number}",
            version=1,
            title="Synthetic",
            content="Synthetic document",
        )
        services.publish_consent(document.pk, actor=publisher)
        services.sign_consent(actor=member, document_id=document.pk, signed_name="Test Member")
    with CaptureQueriesContext(connection) as queries:
        response = client.get(reverse("enrollment:consent-receipts"))
        assert response.status_code == 200
        assert len(response.data["results"]) == 12
    assert len(queries) <= 2


@pytest.mark.parametrize(
    "questions",
    [
        [],
        [{"key": "one", "label": "One", "type": []}],
        [{"key": "one", "label": "One", "type": "choice", "options": ["a", "a"]}],
        [{"key": "one", "label": "One", "type": "text", "max_length": 100000}],
    ],
)
def test_questionnaire_schema_rejects_unbounded_or_invalid_fields(questions):
    with pytest.raises(DjangoValidationError):
        validate_questions(questions)


def test_questionnaire_integer_bounds_do_not_coerce_booleans():
    questions = [{"key": "value", "label": "Synthetic", "type": "integer", "maximum": -1}]
    validate_questions(questions)
    validate_answers(questions, {"value": -2})
    with pytest.raises(DjangoValidationError):
        validate_answers(questions, {"value": True})


def test_approved_policy_can_be_published_through_trusted_commands(tmp_path, publisher):
    consent_path = tmp_path / "approved-test-consent.txt"
    consent_path.write_text("Synthetic command test consent", encoding="utf-8")
    questionnaire_path = tmp_path / "approved-test-questionnaire.json"
    questionnaire_path.write_text(
        '[{"key":"test","label":"Synthetic test","type":"boolean"}]', encoding="utf-8"
    )
    call_command(
        "publish_consent",
        actor=publisher.email,
        key="program",
        revision=1,
        title="Synthetic",
        file=consent_path,
        stdout=StringIO(),
    )
    call_command(
        "publish_questionnaire",
        actor=publisher.email,
        revision=1,
        title="Synthetic",
        file=questionnaire_path,
        stdout=StringIO(),
    )
    assert ConsentDocument.objects.get(document_key="program").is_current is True
    assert EnrollmentQuestionnaire.objects.get(version=1).is_current is True


def test_policy_publication_rejects_a_member_actor(tmp_path, member):
    path = tmp_path / "test.txt"
    path.write_text("Synthetic test consent", encoding="utf-8")
    with pytest.raises(CommandError):
        call_command(
            "publish_consent",
            actor=member.email,
            key="program",
            revision=1,
            title="Synthetic",
            file=path,
            stdout=StringIO(),
        )
    assert ConsentDocument.objects.count() == 0


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_concurrent_profile_updates_have_one_winner():
    member = make_user()
    make_profile(member)
    barrier = Barrier(2)

    def update(phone):
        close_old_connections()
        try:
            actor = User.objects.get(pk=member.pk)
            barrier.wait(timeout=10)
            try:
                services.update_profile(
                    actor=actor, data={"expected_version": 1, "phone_number": phone}
                )
                return "changed"
            except EnrollmentConflict:
                return "conflict"
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(update, phone) for phone in ("+12025550101", "+12025550102")]
        results = [future.result(timeout=20) for future in futures]
    assert sorted(results) == ["changed", "conflict"]
    profile = MemberProfile.objects.get(member=member)
    assert profile.version == 2
    assert AuditEvent.objects.filter(action="enrollment.profile.updated").count() == 2


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_concurrent_submissions_have_one_winner():
    member = make_user()
    publisher = make_user(User.Role.ADMIN)
    _, questionnaire = prepare_submission(member, publisher)
    barrier = Barrier(2)

    def submit():
        close_old_connections()
        try:
            actor = User.objects.get(pk=member.pk)
            barrier.wait(timeout=10)
            try:
                services.submit_enrollment(
                    actor=actor,
                    questionnaire_id=questionnaire.pk,
                    answers={"contact_requested": False},
                    expected_version=1,
                )
                return "submitted"
            except EnrollmentConflict:
                return "conflict"
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(submit) for _ in range(2)]
        results = [future.result(timeout=20) for future in futures]
    assert sorted(results) == ["conflict", "submitted"]
    assert EnrollmentTransition.objects.filter(enrollment__member=member).count() == 1
    assert OutboxEvent.objects.filter(topic="enrollment.submitted").count() == 1


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_concurrent_staff_transitions_cannot_overwrite_each_other():
    member, staff, publisher = make_user(), make_user(User.Role.CARE), make_user(User.Role.ADMIN)
    _, questionnaire = prepare_submission(member, publisher)
    enrollment = services.submit_enrollment(
        actor=member,
        questionnaire_id=questionnaire.pk,
        answers={"contact_requested": False},
        expected_version=1,
    )
    CareAssignment.objects.create(member=member, staff=staff)
    barrier = Barrier(2)

    def transition(target):
        close_old_connections()
        try:
            actor = User.objects.get(pk=staff.pk)
            barrier.wait(timeout=10)
            try:
                services.transition_enrollment(
                    actor=actor, enrollment_id=enrollment.pk, status=target, expected_version=2
                )
                return "changed"
            except EnrollmentConflict:
                return "conflict"
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(transition, target) for target in ("approved", "suspended")]
        results = [future.result(timeout=20) for future in futures]
    assert sorted(results) == ["changed", "conflict"]
    enrollment.refresh_from_db()
    assert enrollment.version == 3


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_concurrent_signatures_produce_one_receipt():
    member, publisher = make_user(), make_user(User.Role.ADMIN)
    document, _ = make_policy(publisher)
    barrier = Barrier(2)

    def sign():
        close_old_connections()
        try:
            actor = User.objects.get(pk=member.pk)
            barrier.wait(timeout=10)
            return services.sign_consent(
                actor=actor, document_id=document.pk, signed_name="Test Member"
            )[1]
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(sign) for _ in range(2)]
        results = [future.result(timeout=20) for future in futures]
    assert sorted(results) == [False, True]
    assert ConsentReceipt.objects.filter(member=member, document=document).count() == 1
