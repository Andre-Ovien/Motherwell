import uuid
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from threading import Barrier
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import DatabaseError, connection, connections, transaction
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from rest_framework.exceptions import APIException
from rest_framework.test import APIClient

from accounts.models import CareAssignment, User
from core.crypto import decrypt_json, encrypt_json
from core.models import AuditEvent, OutboxEvent
from wellness import services
from wellness.models import CheckIn, CheckInTemplate, ReviewEvent
from wellness.rules import evaluate_rules, validate_rules

pytestmark = pytest.mark.django_db


def make_user(role=User.Role.MEMBER):
    return User.objects.create_user(
        email=f"{uuid.uuid4()}@example.test",
        password="Synthetic-only-password-123!",
        role=role,
        email_verified_at=timezone.now(),
    )


def api(actor):
    client = APIClient()
    client.force_authenticate(actor)
    return client


def write(client, route, data, key=None):
    return client.post(route, data, format="json", HTTP_IDEMPOTENCY_KEY=key or str(uuid.uuid4()))


@pytest.fixture
def member():
    return make_user()


@pytest.fixture
def care(member):
    actor = make_user(User.Role.CARE)
    CareAssignment.objects.create(member=member, staff=actor)
    return actor


@pytest.fixture
def clinician(member):
    actor = make_user(User.Role.CLINICAL)
    CareAssignment.objects.create(member=member, staff=actor)
    return actor


def make_template(clinician, version=1):
    template = CheckInTemplate.objects.create(
        version=version,
        title="Synthetic test form",
        questions=[
            {
                "key": "signal",
                "label": "Synthetic signal",
                "type": "choice",
                "options": ["none", "review", "urgent"],
                "required": True,
            },
            {"key": "optional", "label": "Synthetic optional answer", "type": "boolean"},
        ],
        flag_rules=[
            {"question_key": "signal", "equals": "review", "action": "review"},
            {"question_key": "signal", "equals": "urgent", "action": "urgent"},
        ],
    )
    return services.publish_template(template.pk, actor=clinician)


@pytest.fixture
def template(clinician):
    return make_template(clinician)


def body(template, **changes):
    return {
        "template_id": str(template.pk),
        "submission_id": str(uuid.uuid4()),
        "answers": {"signal": "none"},
        **changes,
    }


def submit(member, template, **changes):
    data = body(template, **changes)
    return services.submit_check_in(
        actor=member,
        template_id=template.pk,
        submission_id=uuid.UUID(data["submission_id"]),
        answers=data["answers"],
        comment=data.get("comment", ""),
        support_requested=data.get("support_requested", False),
    )[0]


def test_unconfigured_and_published_template_access(member, template):
    client = api(member)
    response = client.get(reverse("wellness:template"))
    assert response.status_code == 200
    assert response.data["id"] == str(template.pk)
    assert "flag_rules" not in response.data and "approved_by" not in response.data
    assert APIClient().get(reverse("wellness:template")).status_code == 401


def test_only_verified_clinician_can_publish_and_no_defaults_are_seeded(member, care):
    assert not CheckInTemplate.objects.exists()
    template = CheckInTemplate.objects.create(
        version=1,
        title="Synthetic",
        questions=[{"key": "test", "label": "Synthetic", "type": "boolean"}],
        flag_rules=[],
    )
    for actor in [member, care, make_user(User.Role.ADMIN)]:
        with pytest.raises(APIException) as error:
            services.publish_template(template.pk, actor=actor)
        assert error.value.status_code == 403
    unverified = make_user(User.Role.CLINICAL)
    User.objects.filter(pk=unverified.pk).update(email_verified_at=None)
    with pytest.raises(APIException):
        services.publish_template(template.pk, actor=unverified)


@pytest.mark.parametrize(
    "rules",
    [
        [{"question_key": "boolean", "equals": 1, "action": "review"}],
        [{"question_key": "integer", "equals": True, "action": "review"}],
        [{"question_key": "integer", "equals": 11, "action": "review"}],
        [{"question_key": "missing", "equals": True, "action": "review"}],
        [{"question_key": "boolean", "equals": True, "action": []}],
        [{"question_key": "boolean", "equals": True, "action": "score"}],
        [{"question_key": "boolean", "equals": True, "action": "review", "code": "eval"}],
    ],
)
def test_rules_reject_coercion_unknown_keys_and_code(rules):
    questions = [
        {"key": "boolean", "label": "Synthetic", "type": "boolean"},
        {"key": "integer", "label": "Synthetic", "type": "integer", "minimum": 0, "maximum": 10},
    ]
    with pytest.raises(DjangoValidationError):
        validate_rules(questions, rules)


def test_rule_evaluation_absent_optional_and_exact_type():
    rules = [{"question_key": "optional", "equals": True, "action": "urgent"}]
    assert evaluate_rules(rules, {}) == (False, False)
    assert evaluate_rules(rules, {"optional": 1}) == (False, False)
    assert evaluate_rules(rules, {"optional": True}) == (True, True)


def test_submission_encryption_and_permanent_retry_identity(member, template):
    client = api(member)
    data = body(template, comment="Synthetic private comment")
    first = write(client, reverse("wellness:checkins"), data, "stable-checkin-key")
    repeated = write(client, reverse("wellness:checkins"), data, "stable-checkin-key")
    new_key_repeat = write(client, reverse("wellness:checkins"), data)
    assert first.status_code == repeated.status_code == 201
    assert first.data == repeated.data == new_key_repeat.data
    assert new_key_repeat.status_code == 200
    assert repeated["Idempotency-Replayed"] == "true"
    assert CheckIn.objects.count() == 1
    check_in = CheckIn.objects.get()
    assert "Synthetic private comment" not in check_in.comment_ciphertext
    assert decrypt_json(check_in.answers_ciphertext) == data["answers"]
    assert OutboxEvent.objects.filter(topic="wellness.checkin_submitted").count() == 1
    assert "Synthetic private comment" not in str(list(AuditEvent.objects.values("metadata")))
    changed = {**data, "comment": "Another comment"}
    assert write(client, reverse("wellness:checkins"), changed).status_code == 409
    assert (
        write(client, reverse("wellness:checkins"), changed, "stable-checkin-key").status_code
        == 409
    )


def test_answers_and_flag_sources_cannot_be_spoofed(member, template):
    client = api(member)
    for changes in [
        {"is_urgent": True},
        {"member_id": str(member.pk)},
        {"review_status": "reviewed"},
        {"answers": {"signal": "unknown"}},
        {"answers": {"signal": "none", "unknown": "hidden"}},
    ]:
        response = write(client, reverse("wellness:checkins"), body(template, **changes))
        assert response.status_code == 400
    assert not CheckIn.objects.exists()


def test_support_and_urgent_checkins_create_exactly_one_durable_concern(member, template):
    from crisis.models import Concern

    support = submit(member, template, support_requested=True)
    urgent = submit(member, template, answers={"signal": "urgent"})
    assert support.flagged_for_review and not support.is_urgent
    assert urgent.is_urgent and urgent.flagged_for_review
    assert Concern.objects.filter(source_checkin_id=support.pk).count() == 1
    assert Concern.objects.filter(source_checkin_id=urgent.pk).count() == 1
    response = api(member).get(reverse("wellness:detail", kwargs={"pk": urgent.pk}))
    assert response.data["concern_id"] == str(Concern.objects.get(source_checkin_id=urgent.pk).pk)


def test_review_flag_only_does_not_create_a_crisis_case(member, template):
    from crisis.models import Concern

    check_in = submit(member, template, answers={"signal": "review"})
    assert check_in.flagged_for_review and not check_in.is_urgent
    assert not Concern.objects.filter(source_checkin_id=check_in.pk).exists()


def test_member_and_unassigned_staff_cannot_read_other_records(member, care, template):
    check_in = submit(member, template)
    other = make_user()
    unassigned = make_user(User.Role.CARE)
    assert api(other).get(reverse("wellness:detail", kwargs={"pk": check_in.pk})).status_code == 404
    assert (
        api(unassigned)
        .get(reverse("wellness:staff-detail", kwargs={"pk": check_in.pk}))
        .status_code
        == 404
    )
    assert api(unassigned).get(reverse("wellness:staff-list")).data["results"] == []
    assert (
        api(member).get(reverse("wellness:history", kwargs={"pk": check_in.pk})).status_code == 403
    )
    assert (
        api(care).get(reverse("wellness:staff-detail", kwargs={"pk": check_in.pk})).status_code
        == 200
    )


def test_stale_review_and_member_view_never_exposes_staff_notes(member, care, template):
    check_in = submit(member, template)
    route = reverse("wellness:review", kwargs={"pk": check_in.pk})
    client = api(care)
    started = write(client, route, {"expected_version": 1, "action": "start"})
    assert started.status_code == 200 and started.data["version"] == 2
    assert (
        write(
            client, route, {"expected_version": 1, "action": "complete", "note": "stale"}
        ).status_code
        == 409
    )
    completed = write(
        client,
        route,
        {"expected_version": 2, "action": "complete", "note": "Synthetic staff-only review note"},
    )
    assert completed.status_code == 200
    detail = api(member).get(reverse("wellness:detail", kwargs={"pk": check_in.pk}))
    assert "staff-only" not in str(detail.data)
    assert "reviewed_by_id" not in detail.data and "assigned_to_id" not in detail.data
    history = client.get(reverse("wellness:history", kwargs={"pk": check_in.pk}))
    assert history.data["results"][0]["note"] == "Synthetic staff-only review note"


def test_urgent_review_cannot_be_completed_by_care_or_admin_even_after_reopen(
    member, care, clinician, template
):
    check_in = submit(member, template, answers={"signal": "urgent"})
    route = reverse("wellness:review", kwargs={"pk": check_in.pk})
    admin = make_user(User.Role.ADMIN)
    CareAssignment.objects.create(member=member, staff=admin)
    for actor in (care, admin):
        assert (
            write(
                api(actor),
                route,
                {"expected_version": 1, "action": "complete", "note": "Attempted completion"},
            ).status_code
            == 403
        )
    reviewed = write(
        api(clinician),
        route,
        {"expected_version": 1, "action": "complete", "note": "Synthetic clinical review"},
    )
    assert reviewed.status_code == 200
    reopened = write(
        api(care),
        route,
        {"expected_version": 2, "action": "reopen", "note": "Synthetic follow-up needed"},
    )
    assert reopened.status_code == 200
    assert (
        write(
            api(care),
            route,
            {"expected_version": 3, "action": "complete", "note": "Bypass attempt"},
        ).status_code
        == 403
    )


def test_assignment_checks_target_account_and_member_relationship(member, care, template):
    check_in = submit(member, template)
    route = reverse("wellness:review", kwargs={"pk": check_in.pk})
    target = make_user(User.Role.CARE)
    assert (
        write(
            api(care),
            route,
            {"expected_version": 1, "action": "assign", "assigned_to": str(target.pk)},
        ).status_code
        == 400
    )
    CareAssignment.objects.create(member=member, staff=target)
    User.objects.filter(pk=target.pk).update(is_active=False)
    assert (
        write(
            api(care),
            route,
            {"expected_version": 1, "action": "assign", "assigned_to": str(target.pk)},
        ).status_code
        == 400
    )


def test_revoked_assignment_blocks_cached_review_replay(member, care, template):
    check_in = submit(member, template)
    route = reverse("wellness:review", kwargs={"pk": check_in.pk})
    payload = {"expected_version": 1, "action": "start"}
    assert write(api(care), route, payload, "review-replay-key").status_code == 200
    CareAssignment.objects.filter(member=member, staff=care).update(is_active=False)
    assert write(api(care), route, payload, "review-replay-key").status_code == 404


def test_queue_query_count_constant_and_does_not_fetch_encrypted_payloads(member, care, template):
    submit(member, template)
    client = api(care)
    with CaptureQueriesContext(connection) as small:
        response = client.get(reverse("wellness:staff-list"))
    assert response.status_code == 200
    for _ in range(20):
        submit(member, template)
    with CaptureQueriesContext(connection) as large:
        response = client.get(reverse("wellness:staff-list"))
    assert len(response.data["results"]) == 21
    assert len(small) == len(large)
    assert all(
        "answers_ciphertext" not in query["sql"] and "comment_ciphertext" not in query["sql"]
        for query in large.captured_queries
    )


def test_snapshot_limits_and_query_filters_are_bounded(member, care, template):
    check_in = submit(member, template)
    for parameter in ("is_urgent=invalid", "flagged_for_review=1", "review_status=invalid"):
        assert api(care).get(reverse("wellness:staff-list") + "?" + parameter).status_code == 400
    assert (
        write(
            api(member), reverse("wellness:checkins"), body(template, comment="x" * 4001)
        ).status_code
        == 400
    )
    assert api(member).get(reverse("wellness:checkins") + "?page_size=1000000").status_code == 200
    assert CheckIn.objects.get(pk=check_in.pk).version == 1


def test_aggregate_answer_limit_leaves_snapshot_headroom(member, clinician):
    template = CheckInTemplate.objects.create(
        version=1,
        title="Synthetic bounded form",
        questions=[
            {"key": f"q{number}", "label": "Synthetic", "type": "text", "max_length": 4000}
            for number in range(14)
        ],
        flag_rules=[],
    )
    services.publish_template(template.pk, actor=clinician)
    response = write(
        api(member),
        reverse("wellness:checkins"),
        body(template, answers={f"q{number}": "x" * 3900 for number in range(14)}),
    )
    assert response.status_code == 400
    assert not CheckIn.objects.exists()


def test_permanent_submission_retry_keeps_original_template_after_publication(
    member, clinician, template
):
    payload = body(template)
    first = write(api(member), reverse("wellness:checkins"), payload)
    make_template(clinician, version=2)
    repeated = write(api(member), reverse("wellness:checkins"), payload)
    assert first.status_code == 201 and repeated.status_code == 200
    assert first.data == repeated.data


def test_published_template_checkin_and_review_history_are_immutable_in_database(
    member, care, template
):
    check_in = submit(member, template)
    services.review_check_in(
        actor=care, check_in_id=check_in.pk, expected_version=1, action="start"
    )
    for queryset, changes in [
        (CheckInTemplate.objects.filter(pk=template.pk), {"flag_rules": []}),
        (CheckIn.objects.filter(pk=check_in.pk), {"is_urgent": True}),
        (
            CheckIn.objects.filter(pk=check_in.pk),
            {"answers_ciphertext": encrypt_json({"signal": "urgent"})},
        ),
        (ReviewEvent.objects.filter(check_in=check_in), {"note_ciphertext": "tampered"}),
    ]:
        with pytest.raises(DatabaseError), transaction.atomic():
            queryset.update(**changes)
    with pytest.raises(DatabaseError), transaction.atomic():
        ReviewEvent.objects.filter(check_in=check_in).delete()


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_concurrent_same_submission_with_different_idempotency_keys_has_one_record():
    clinician = make_user(User.Role.CLINICAL)
    template = make_template(clinician)
    member = make_user()
    data = body(template)
    barrier = Barrier(2)

    def worker():
        try:
            actor = User.objects.get(pk=member.pk)
            barrier.wait(timeout=10)
            response = write(api(actor), reverse("wellness:checkins"), data)
            return response.status_code, response.data["id"]
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: worker(), range(2)))
    assert sorted(status for status, _ in results) == [200, 201]
    assert len({identifier for _, identifier in results}) == 1
    assert CheckIn.objects.count() == 1
    assert OutboxEvent.objects.filter(topic="wellness.checkin_submitted").count() == 1


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_concurrent_same_version_reviews_have_one_winner():
    member, clinician, care = make_user(), make_user(User.Role.CLINICAL), make_user(User.Role.CARE)
    CareAssignment.objects.create(member=member, staff=care)
    template = make_template(clinician)
    check_in = submit(member, template)
    barrier = Barrier(2)

    def worker():
        try:
            actor = User.objects.get(pk=care.pk)
            barrier.wait(timeout=10)
            response = write(
                api(actor),
                reverse("wellness:review", kwargs={"pk": check_in.pk}),
                {"expected_version": 1, "action": "start"},
            )
            return response.status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: worker(), range(2)))
    assert sorted(results) == [200, 409]
    assert ReviewEvent.objects.count() == 1


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_cross_staff_assignments_do_not_deadlock():
    member, clinician = make_user(), make_user(User.Role.CLINICAL)
    first, second = make_user(User.Role.CARE), make_user(User.Role.CARE)
    for actor in (first, second):
        CareAssignment.objects.create(member=member, staff=actor)
    template = make_template(clinician)
    first_checkin, second_checkin = submit(member, template), submit(member, template)
    barrier = Barrier(2)
    original = services.lock_staff_recipient

    def synchronized(*args, **kwargs):
        barrier.wait(timeout=10)
        return original(*args, **kwargs)

    def worker(pair):
        actor, target, check_in = pair
        try:
            response = write(
                api(User.objects.get(pk=actor.pk)),
                reverse("wellness:review", kwargs={"pk": check_in.pk}),
                {"expected_version": 1, "action": "assign", "assigned_to": str(target.pk)},
            )
            return response.status_code
        finally:
            connections.close_all()

    with (
        patch("wellness.services.lock_staff_recipient", side_effect=synchronized),
        ThreadPoolExecutor(max_workers=2) as executor,
    ):
        results = list(
            executor.map(worker, [(first, second, first_checkin), (second, first, second_checkin)])
        )
    assert all(status in {200, 409} for status in results)


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_publication_and_submission_cannot_mix_template_versions():
    member, clinician = make_user(), make_user(User.Role.CLINICAL)
    old = make_template(clinician)
    new = CheckInTemplate.objects.create(
        version=2,
        title="Synthetic replacement",
        questions=[
            {
                "key": "replacement",
                "label": "Synthetic new answer",
                "type": "boolean",
                "required": True,
            }
        ],
        flag_rules=[],
    )
    barrier = Barrier(2)

    def publisher():
        try:
            actor = User.objects.get(pk=clinician.pk)
            barrier.wait(timeout=10)
            services.publish_template(new.pk, actor=actor)
            return "published"
        finally:
            connections.close_all()

    def submitter():
        try:
            actor = User.objects.get(pk=member.pk)
            barrier.wait(timeout=10)
            response = write(api(actor), reverse("wellness:checkins"), body(old))
            return response.status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = [
            future.result(timeout=15)
            for future in [executor.submit(publisher), executor.submit(submitter)]
        ]
    assert results[0] == "published" and results[1] in {201, 400}
    if CheckIn.objects.exists():
        check_in = CheckIn.objects.get()
        assert check_in.template_id == old.pk
        assert decrypt_json(check_in.answers_ciphertext) == {"signal": "none"}
    assert CheckInTemplate.objects.get(is_current=True).pk == new.pk


def test_trusted_publish_command_accepts_only_approved_form_file(clinician, tmp_path):
    definition = tmp_path / "checkin.json"
    definition.write_text(
        '{"questions":[{"key":"synthetic","label":"Synthetic test","type":"boolean"}],"flag_rules":[]}'
    )
    output = StringIO()
    call_command(
        "publish_checkin_template",
        actor=clinician.email,
        revision=1,
        title="Synthetic test template",
        file=definition,
        stdout=output,
    )
    assert CheckInTemplate.objects.get().is_current


def test_trusted_publish_command_rejects_duplicate_json_keys(clinician, tmp_path):
    definition = tmp_path / "ambiguous.json"
    definition.write_text(
        '{"questions":[],"questions":[{"key":"synthetic","label":"Synthetic test","type":"boolean"}],"flag_rules":[]}'
    )
    with pytest.raises(CommandError):
        call_command(
            "publish_checkin_template",
            actor=clinician.email,
            revision=1,
            title="Synthetic",
            file=definition,
        )
    assert not CheckInTemplate.objects.exists()
