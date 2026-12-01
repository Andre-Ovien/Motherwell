import uuid
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from django.db import DatabaseError, connection, connections, transaction
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from rest_framework.exceptions import APIException, PermissionDenied
from rest_framework.test import APIClient

from accounts import privacy, services
from accounts.models import AccountClosureEvent, AccountClosureRequest, AuthSession, User
from core.crypto import decrypt_json, encrypt_json
from core.models import AuditEvent, IdempotencyRecord
from notifications.models import PushDevice

pytestmark = pytest.mark.django_db
PASSWORD = "Synthetic-password-394!"


def user(role="member"):
    return User.objects.create_user(
        email=f"{uuid.uuid4()}@example.test",
        password=PASSWORD,
        role=role,
        email_verified_at=timezone.now(),
    )


def values(**changes):
    return {
        "submission_id": uuid.uuid4(),
        "current_password": PASSWORD,
        "acknowledge_retention": True,
        "reason": "Private synthetic request",
        **changes,
    }


def create(actor, **changes):
    return privacy.create_request(actor=actor, **values(**changes))[0]


def api(actor):
    client = APIClient()
    client.force_authenticate(actor)
    return client


def post(actor, name, data, pk=None, key=None):
    return api(actor).post(
        reverse(f"accounts:{name}", kwargs={"pk": pk} if pk else None),
        data,
        format="json",
        HTTP_IDEMPOTENCY_KEY=key or str(uuid.uuid4()),
    )


def test_request_uses_encrypted_evidence_and_truthful_status():
    member = user()
    response = post(member, "closure-list", values())
    assert response.status_code == 201
    assert response.data["status"] == "submitted"
    assert response.data["records_deleted"] is False and response.data["account_closed"] is False
    member.refresh_from_db()
    assert member.is_active
    row = AccountClosureRequest.objects.get()
    assert "Private synthetic request" not in row.reason_ciphertext
    assert decrypt_json(row.reason_ciphertext)["acknowledge_retention"] is True
    assert AccountClosureEvent.objects.get().actor_id == member.pk
    assert PASSWORD not in str(AuditEvent.objects.values())
    assert "Private synthetic request" not in str(AuditEvent.objects.values())


def test_permanent_submission_deduplication_and_conflict_outlive_short_replay_cache():
    member = user()
    data = values()
    first = post(member, "closure-list", data)
    IdempotencyRecord.objects.all().delete()
    second = post(member, "closure-list", data)
    assert first.data["id"] == second.data["id"] and second.status_code == 200
    assert AccountClosureRequest.objects.count() == AccountClosureEvent.objects.count() == 1
    assert post(member, "closure-list", {**data, "reason": "Changed evidence"}).status_code == 409
    assert post(member, "closure-list", values()).status_code == 409


@pytest.mark.parametrize(
    "changes",
    [
        {"current_password": "Wrong"},
        {"acknowledge_retention": False},
        {"status": "closed_retained"},
        {"member_id": str(uuid.uuid4())},
    ],
)
def test_strong_confirmation_and_strict_input(changes):
    assert post(user(), "closure-list", values(**changes)).status_code == 400
    assert AccountClosureRequest.objects.count() == 0
    assert IdempotencyRecord.objects.count() == 0


def test_cross_member_access_and_staff_role_cannot_submit_member_request():
    member, other, admin, care = user(), user(), user("admin"), user("care")
    row = create(member)
    assert (
        api(other).get(reverse("accounts:closure-detail", kwargs={"pk": row.pk})).status_code == 404
    )
    assert api(other).get(reverse("accounts:closure-list")).data["results"] == []
    for actor in [admin, care]:
        assert post(actor, "closure-list", values()).status_code == 403
    for actor in [member, care]:
        assert api(actor).get(reverse("accounts:staff-closure-list")).status_code == 403
        assert (
            post(
                actor,
                "staff-closure-action",
                {"action": "close_retained", "expected_version": 0, "note": "Decision"},
                row.pk,
            ).status_code
            == 403
        )


def test_review_history_versioning_terminal_decision_and_new_request_after_decline():
    member, admin = user(), user("admin")
    row = create(member)
    row = privacy.review_request(
        actor=admin,
        request_id=row.pk,
        action="start_review",
        expected_version=0,
        note="Review opened",
    )
    assert row.status == "in_review" and row.version == 1
    with pytest.raises(privacy.ClosureConflict):
        privacy.review_request(
            actor=admin, request_id=row.pk, action="decline", expected_version=0, note="Old view"
        )
    row = privacy.review_request(
        actor=admin,
        request_id=row.pk,
        action="decline",
        expected_version=1,
        note="Contact support to clarify this request",
    )
    assert row.status == "declined" and row.decided_by_id == admin.pk
    assert (
        api(member).get(reverse("accounts:closure-detail", kwargs={"pk": row.pk})).data["result"]
        == "Contact support to clarify this request"
    )
    with pytest.raises(privacy.ClosureConflict):
        privacy.review_request(
            actor=admin,
            request_id=row.pk,
            action="close_retained",
            expected_version=2,
            note="Cannot overwrite decision",
        )
    assert AccountClosureEvent.objects.filter(request=row).count() == 3
    assert create(member).pk != row.pk


def test_closure_disables_account_revokes_tokens_and_clears_push_without_deleting_history():
    member, admin = user(), user("admin")
    issued = services.begin_login(member.email, PASSWORD)
    device = PushDevice.objects.create(
        user=member,
        auth_session=issued.session,
        installation_id=uuid.uuid4(),
        platform="ios",
        token_digest="a" * 64,
        token_ciphertext=encrypt_json({"token": "synthetic"}),
    )
    row = create(member)
    row = privacy.review_request(
        actor=admin,
        request_id=row.pk,
        action="close_retained",
        expected_version=0,
        note="Account closed. Records retained for policy review.",
    )
    member.refresh_from_db()
    issued.session.refresh_from_db()
    device.refresh_from_db()
    assert not member.is_active and issued.session.revoked_at is not None
    assert not device.is_active and device.token_ciphertext == ""
    assert row.status == "closed_retained" and AccountClosureEvent.objects.count() == 2
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {issued.access}")
    assert client.get(reverse("accounts:me")).status_code == 401
    assert (
        client.post(
            reverse("accounts:refresh"), {"refresh": issued.refresh}, format="json"
        ).status_code
        == 401
    )
    with pytest.raises(DatabaseError), transaction.atomic():
        User.objects.filter(pk=member.pk).update(is_active=True)
    assert AuthSession.objects.filter(user=member).count() == 1


def test_admin_role_revocation_rejects_idempotent_replay():
    admin, member = user("admin"), user()
    row = create(member)
    data, key = (
        {"action": "start_review", "expected_version": 0, "note": "Review"},
        str(uuid.uuid4()),
    )
    assert post(admin, "staff-closure-action", data, row.pk, key).status_code == 200
    assert post(admin, "staff-closure-action", data, row.pk, key)["Idempotency-Replayed"] == "true"
    User.objects.filter(pk=admin.pk).update(role="care")
    assert post(admin, "staff-closure-action", data, row.pk, key).status_code == 403


def test_postgresql_guards_protect_original_request_and_append_only_events():
    row = create(user())
    forbidden = [
        lambda: AccountClosureRequest.objects.filter(pk=row.pk).update(
            reason_ciphertext=encrypt_json({"reason": "Changed"})
        ),
        lambda: AccountClosureRequest.objects.filter(pk=row.pk).update(status="in_review"),
        lambda: AccountClosureRequest.objects.filter(pk=row.pk).delete(),
        lambda: AccountClosureEvent.objects.filter(request=row).update(action="decline"),
        lambda: AccountClosureEvent.objects.filter(request=row).delete(),
        lambda: AccountClosureEvent.objects.create(
            request=row,
            actor=user("admin"),
            action="close_retained",
            from_status="submitted",
            to_status="closed_retained",
            version=1,
            evidence_ciphertext=encrypt_json({"note": "Forged"}),
        ),
    ]
    for change in forbidden:
        with pytest.raises(DatabaseError), transaction.atomic():
            change()
    assert AccountClosureRequest.objects.get(pk=row.pk).status == "submitted"


def test_admin_summaries_are_bounded_and_no_n_plus_one():
    admin = user("admin")
    for _ in range(3):
        create(user())

    def read():
        with CaptureQueriesContext(connection) as queries:
            response = api(admin).get(reverse("accounts:staff-closure-list"), {"page_size": 100})
            assert response.status_code == 200
        return len(queries)

    small = read()
    for _ in range(7):
        create(user())
    assert read() == small
    assert "reason" not in api(admin).get(reverse("accounts:staff-closure-list")).data["results"][0]
    assert (
        api(admin).get(reverse("accounts:staff-closure-list"), {"status": "unknown"}).status_code
        == 400
    )


def test_disabled_or_unverified_actor_cannot_use_domain_service():
    member, admin = user(), user("admin")
    row = create(member)
    User.objects.filter(pk=admin.pk).update(is_active=False)
    with pytest.raises(PermissionDenied):
        privacy.review_request(
            actor=admin,
            request_id=row.pk,
            action="close_retained",
            expected_version=0,
            note="No access",
        )
    User.objects.filter(pk=member.pk).update(email_verified_at=None)
    with pytest.raises(PermissionDenied):
        privacy.create_request(actor=member, **values())


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_concurrent_member_submissions_create_only_one_open_request():
    member, gate = user(), Barrier(2)

    def submit():
        connections.close_all()
        try:
            gate.wait(timeout=10)
            try:
                privacy.create_request(actor=member, **values())
                return "created"
            except privacy.ClosureConflict:
                return "conflict"
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(lambda _: submit(), range(2)))
    assert sorted(outcomes) == ["conflict", "created"]
    assert AccountClosureRequest.objects.count() == 1


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_concurrent_admin_decisions_have_one_terminal_outcome():
    row, admins, gate = create(user()), [user("admin"), user("admin")], Barrier(2)

    def decide(index):
        connections.close_all()
        try:
            gate.wait(timeout=10)
            try:
                privacy.review_request(
                    actor=admins[index],
                    request_id=row.pk,
                    action=["decline", "close_retained"][index],
                    expected_version=0,
                    note="Reviewed decision",
                )
                return "decided"
            except APIException as error:
                assert error.status_code == 409
                return "conflict"
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(decide, range(2)))
    assert sorted(outcomes) == ["conflict", "decided"]
    assert AccountClosureEvent.objects.filter(request=row).count() == 2
