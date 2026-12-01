from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

import pytest
from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.authentication import token_digest
from accounts.models import AuthSession, CareAssignment, User

pytestmark = pytest.mark.django_db
SERVICE_KEY = "synthetic-messages-service-key-for-isolated-tests-only"


@pytest.fixture(autouse=True)
def bridge_config(settings):
    settings.MESSAGING_SERVICE_SHARED_SECRET = SERVICE_KEY


def identity(role="member", **changes):
    values = {
        "email": f"{uuid4()}@example.test",
        "role": role,
        "email_verified_at": timezone.now(),
        **changes,
    }
    return User.objects.create_user(**values)


def credential(actor, **changes):
    token = f"mwa_{uuid4().hex}"
    now = timezone.now()
    session = AuthSession.objects.create(
        user=actor,
        access_digest=token_digest(token),
        refresh_digest=token_digest(uuid4().hex),
        access_expires_at=now + timedelta(minutes=15),
        refresh_expires_at=now + timedelta(days=1),
        mfa_verified_at=now if actor.role != "member" else None,
        **changes,
    )
    return token, session


def authorize(token, body=None, key=SERVICE_KEY):
    client = APIClient()
    return client.post(
        reverse("internal_messaging_authorize"),
        body or {"operation": "member"},
        format="json",
        HTTP_AUTHORIZATION=f"Bearer {token}",
        HTTP_X_MESSAGING_SERVICE_KEY=key,
    )


def test_explicit_request_routes_once_and_respects_existing_and_revoked_assignments(settings):
    member, staff, other = identity(), identity("care"), identity("clinical")
    settings.LOCAL_DEVELOPMENT = True
    settings.LOCAL_CARE_REQUEST_STAFF_ID = str(staff.pk)
    token, _ = credential(member)
    url = reverse("internal_messaging_route_care")

    def route(bearer, data=None):
        return APIClient().post(
            url,
            data or {},
            format="json",
            HTTP_AUTHORIZATION=f"Bearer {bearer}",
            HTTP_X_MESSAGING_SERVICE_KEY=SERVICE_KEY,
        )

    assert authorize(token).data["care_team_linked"] is False
    assert route(credential(staff)[0]).status_code == 403
    assert route(token, {"member_id": str(other.pk)}).status_code == 400
    current = CareAssignment.objects.create(member=member, staff=other)
    assert route(token).status_code == 204
    assert not CareAssignment.objects.filter(member=member, staff=staff).exists()
    current.delete()
    with override_settings(LOCAL_DEVELOPMENT=False):
        assert route(token).status_code == 204
        assert not CareAssignment.objects.exists()
    assert route(token).status_code == route(token).status_code == 204
    assert authorize(token).data["care_team_ids"] == [str(staff.pk)]
    CareAssignment.objects.filter(member=member, staff=staff).update(is_active=False)
    assert route(token).status_code == 204
    assert authorize(token).data["care_team_linked"] is False


@pytest.mark.parametrize("key", ["", "wrong-service-key", "é" * 40, "x" * 257])
def test_service_key_is_required_before_mobile_session_lookup(key, django_assert_num_queries):
    with django_assert_num_queries(0):
        response = authorize("mwa_unknown", key=key)
    assert response.status_code == 403
    assert "session" not in str(response.data).lower()


@pytest.mark.parametrize("configuration", ["", "too-short", "é" * 40, " " * 40])
def test_unconfigured_or_invalid_bridge_fails_closed(settings, configuration):
    settings.MESSAGING_SERVICE_SHARED_SECRET = configuration
    assert authorize("mwa_unknown").status_code == 503


def test_bridge_rejects_reusing_application_secrets(settings):
    for secret in [settings.SECRET_KEY, settings.DATA_ENCRYPTION_KEY]:
        settings.MESSAGING_SERVICE_SHARED_SECRET = secret
        assert authorize("mwa_unknown", key=secret).status_code == 503


def test_member_snapshot_contains_only_scope_ids_and_a_five_second_bound():
    member = identity(first_name="Private member")
    staff, disabled, unverified, unrelated = (
        identity("care"),
        identity("care", is_active=False),
        identity("clinical", email_verified_at=None),
        identity("care"),
    )
    for recipient in [staff, disabled, unverified]:
        CareAssignment.objects.create(member=member, staff=recipient)
    token, session = credential(member)
    response = authorize(token)
    assert response.status_code == 200, response.data
    data = response.json()
    assert data["actor_id"] == data["member_id"] == str(member.pk)
    assert data["actor_role"] == "member" and data["session_id"] == str(session.pk)
    assert data["care_team_ids"] == [str(staff.pk)] and data["care_team_linked"] is True
    assert str(unrelated.pk) not in str(data)
    checked = timezone.datetime.fromisoformat(data["checked_at"])
    expires = timezone.datetime.fromisoformat(data["valid_until"])
    assert expires - checked == timedelta(seconds=5)
    assert token not in str(data) and member.email not in str(data)
    assert "Private member" not in str(data) and "password" not in str(data)
    assert response["Cache-Control"] == "no-store, private"
    assert CareAssignment.objects.count() == 3  # The bridge never assigns staff.


def test_member_scope_is_own_only_and_never_lists_staff_scope():
    member, other = identity(), identity()
    token, _ = credential(member)
    own = authorize(token, {"operation": "scope", "member_id": str(member.pk)})
    assert own.status_code == 200 and own.data["care_team_linked"] is False
    for body in [
        {"operation": "scope", "member_id": str(other.pk)},
        {"operation": "scope", "member_id": str(uuid4())},
        {"operation": "staff_list"},
    ]:
        assert authorize(token, body).status_code == 403


@pytest.mark.parametrize("role", ["care", "clinical", "admin"])
def test_staff_requires_current_assignment_even_when_admin(role):
    staff, member, other = identity(role), identity(), identity()
    token, _ = credential(staff)
    assignment = CareAssignment.objects.create(member=member, staff=staff)
    body = {"operation": "scope", "member_id": str(member.pk)}
    response = authorize(token, body)
    assert response.status_code == 200 and response.data["actor_role"] == "staff"
    assert authorize(token, {"operation": "scope", "member_id": str(other.pk)}).status_code == 403
    assert authorize(token).status_code == 403
    assignment.is_active = False
    assignment.save(update_fields=["is_active"])
    assert authorize(token, body).status_code == 403
    assert authorize(token, {"operation": "staff_list"}).data["assigned_member_ids"] == []


def test_batched_scopes_keep_a_constant_query_count_and_enforce_assignments():
    care, other_care, member, other, unassigned = (
        identity("care"),
        identity("clinical"),
        identity(),
        identity(),
        identity(),
    )
    disabled = identity(is_active=False)
    CareAssignment.objects.bulk_create(
        [
            CareAssignment(member=member, staff=care),
            CareAssignment(member=member, staff=other_care),
            CareAssignment(member=other, staff=care),
            CareAssignment(member=disabled, staff=care),
        ]
    )
    token, _ = credential(care)
    with CaptureQueriesContext(connection) as single:
        first = authorize(token, {"operation": "scopes", "member_ids": [str(member.pk)]})
    with CaptureQueriesContext(connection) as multiple:
        page = authorize(
            token,
            {
                "operation": "scopes",
                "member_ids": [str(user.pk) for user in (member, other, unassigned, disabled)],
            },
        )
    assert first.status_code == page.status_code == 200
    assert len(single) == len(multiple)
    assert page.data["scopes"] == {
        str(member.pk): sorted([str(care.pk), str(other_care.pk)]),
        str(other.pk): [str(care.pk)],
    }

    member_token, _ = credential(unassigned)
    own = authorize(
        member_token, {"operation": "scopes", "member_ids": [str(member.pk), str(unassigned.pk)]}
    )
    assert own.status_code == 200
    assert own.data["scopes"] == {str(unassigned.pk): []}


def test_staff_list_is_bounded_cursor_scoped_and_filters_ineligible_members():
    staff, other_staff = identity("care"), identity("care")
    members = [identity() for _ in range(4)]
    inactive = identity(is_active=False)
    unverified = identity(email_verified_at=None)
    for member in [*members, inactive, unverified]:
        CareAssignment.objects.create(member=member, staff=staff)
    CareAssignment.objects.create(member=identity(), staff=other_staff)
    token, _ = credential(staff)
    first = authorize(token, {"operation": "staff_list", "limit": 2})
    assert first.status_code == 200
    assert len(first.data["assigned_member_ids"]) == 2 and first.data["next_after"]
    second = authorize(
        token, {"operation": "staff_list", "limit": 2, "after": first.data["next_after"]}
    )
    assert second.status_code == 200 and second.data["next_after"] is None
    assert set(first.data["assigned_member_ids"] + second.data["assigned_member_ids"]) == {
        str(member.pk) for member in members
    }


@pytest.mark.parametrize(
    "body",
    [
        {"operation": "scope"},
        {"operation": "member", "member_id": str(uuid4())},
        {"operation": "member", "limit": 1},
        {"operation": "member", "after": str(uuid4())},
        {"operation": "staff_list", "limit": 0},
        {"operation": "staff_list", "limit": 101},
        {"operation": "staff_list", "after": "bad"},
        {"operation": "member", "body": "Health text must never enter this bridge"},
        {"operation": "member", "session_token": "mwa_token-in-wrong-place"},
    ],
)
def test_bridge_input_is_strict_and_pagination_is_bounded(body):
    token, _ = credential(identity())
    assert authorize(token, body).status_code == 400


@pytest.mark.parametrize(
    "change", ["revoked", "expired", "refresh_expired", "disabled", "unverified"]
)
def test_each_call_rechecks_revocable_session_and_account(change):
    member = identity()
    token, session = credential(member)
    assert authorize(token).status_code == 200
    now = timezone.now()
    if change == "revoked":
        AuthSession.objects.filter(pk=session.pk).update(revoked_at=now)
    elif change == "expired":
        AuthSession.objects.filter(pk=session.pk).update(
            access_expires_at=now - timedelta(seconds=1)
        )
    elif change == "refresh_expired":
        AuthSession.objects.filter(pk=session.pk).update(
            access_expires_at=now - timedelta(seconds=2),
            refresh_expires_at=now - timedelta(seconds=1),
        )
    elif change == "disabled":
        User.objects.filter(pk=member.pk).update(is_active=False)
    else:
        User.objects.filter(pk=member.pk).update(email_verified_at=None)
    assert authorize(token).status_code == 401


def test_staff_mfa_and_api_channel_are_required():
    staff = identity("admin")
    token, session = credential(staff)
    body = {"operation": "staff_list"}
    AuthSession.objects.filter(pk=session.pk).update(mfa_verified_at=None)
    assert authorize(token, body).status_code == 401
    AuthSession.objects.filter(pk=session.pk).update(
        mfa_verified_at=timezone.now(), channel=AuthSession.Channel.BROWSER
    )
    assert authorize(token, body).status_code == 401


def test_expiry_caps_snapshot_and_slow_authorization_cannot_extend_its_lifetime():
    member = identity()
    token, session = credential(member)
    now = timezone.now()
    AuthSession.objects.filter(pk=session.pk).update(access_expires_at=now + timedelta(seconds=2))
    response = authorize(token)
    assert response.status_code == 200
    assert timezone.datetime.fromisoformat(response.data["valid_until"]) == now + timedelta(
        seconds=2
    )
    with patch(
        "core.internal_messaging.timezone.now", side_effect=[now, now, now + timedelta(seconds=6)]
    ):
        assert authorize(token).status_code == 503


def test_ineligible_member_removes_staff_scope_without_granting_new_relationships():
    member, staff = identity(), identity("care")
    assignment = CareAssignment.objects.create(member=member, staff=staff)
    token, _ = credential(staff)
    User.objects.filter(pk=member.pk).update(is_active=False)
    assert authorize(token, {"operation": "scope", "member_id": str(member.pk)}).status_code == 403
    assignment.refresh_from_db()
    assert assignment.is_active and CareAssignment.objects.count() == 1
