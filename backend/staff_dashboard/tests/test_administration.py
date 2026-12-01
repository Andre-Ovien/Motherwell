import re
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from django.db import close_old_connections, connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from accounts.administration import change_assignment, hide_account_from_dashboard, update_account
from accounts.models import AccountClosureRequest, AuthSession, CareAssignment, User
from accounts.privacy import create_request
from accounts.services import begin_login, confirm_password_reset, request_password_reset
from community.models import CommunityModerator
from core.audit import record_event
from core.crypto import decrypt_json
from core.models import AuditEvent, OutboxEvent
from staff_dashboard.tests.helpers import PASSWORD, staff_client

pytestmark = pytest.mark.django_db(transaction=True)


def user(role="admin", **values):
    return User.objects.create_user(
        email=f"admin-{uuid4()}@example.test",
        password=PASSWORD,
        role=role,
        email_verified_at=timezone.now(),
        **values,
    )


def account_payload(target, **changes):
    return {
        "action_key": str(uuid4()),
        "expected_version": target.profile_version,
        "first_name": target.first_name,
        "last_name": target.last_name,
        "role": target.role,
        "is_active": target.is_active,
        **changes,
    }


def update(target, actor, **changes):
    values = account_payload(target, **changes)
    values.pop("action_key")
    return update_account(actor=actor, user_id=target.pk, **values)


@pytest.mark.parametrize(
    "route", ["admin_accounts", "admin_invite", "admin_activity", "admin_privacy_requests"]
)
def test_non_admin_cannot_access_administration(route):
    care = user("care")
    result = staff_client(care).get(reverse(f"staff_dashboard:{route}"))
    assert result.status_code == 403


@pytest.mark.parametrize("has_care_assignment", [False, True])
def test_overview_exposes_add_staff_for_admin_only(has_care_assignment):
    admin, care = user(), user("care")
    if has_care_assignment:
        CareAssignment.objects.create(member=user("member"), staff=admin)

    home_url = reverse("staff_dashboard:home")
    invite_url = reverse("staff_dashboard:admin_invite")
    invite_link = f'href="{invite_url}"'.encode()
    admin_browser = staff_client(admin)
    overview = admin_browser.get(home_url)
    assert overview.status_code == 200
    assert invite_link in overview.content
    assert b"Add staff" in overview.content

    form = admin_browser.get(invite_url)
    assert form.status_code == 200
    assert re.search(rb"<h1\b[^>]*>\s*Add staff\s*</h1>", form.content)
    assert b'name="csrfmiddlewaretoken"' in form.content

    care_browser = staff_client(care)
    overview = care_browser.get(home_url)
    assert overview.status_code == 200
    assert invite_link not in overview.content
    assert care_browser.get(invite_url).status_code == 403


def test_directory_and_metadata_do_not_grant_clinical_access():
    admin, member = user(), user("member")
    client = staff_client(admin)
    page = client.get(reverse("staff_dashboard:admin_account", args=[member.pk]))
    assert page.status_code == 200 and member.email.encode() in page.content
    assert not CareAssignment.objects.filter(member=member, staff=admin).exists()
    assert (
        b"Clinical information requires"
        in client.get(reverse("staff_dashboard:admin_accounts")).content
    )
    assert b"password" not in page.content.lower()


def test_hidden_member_is_removed_from_dashboard_directory_and_worklist():
    admin, care = user(), user("care")
    archived = user("member", first_name="SyntheticHiddenMember", is_active=False)
    inactive = user("member", first_name="SyntheticInactiveMember", is_active=False)
    assignment = CareAssignment.objects.create(member=archived, staff=care)
    CareAssignment.objects.create(member=inactive, staff=care)
    admin_browser = staff_client(admin)
    care_browser = staff_client(care)
    accounts_url = reverse("staff_dashboard:admin_accounts")
    archived_url = reverse("staff_dashboard:admin_account", args=[archived.pk])
    care_url = reverse("staff_dashboard:admin_account", args=[care.pk])
    home_url = reverse("staff_dashboard:home")
    assert archived.first_name.encode() in admin_browser.get(accounts_url).content
    assert archived.first_name.encode() in care_browser.get(home_url).content

    hide_account_from_dashboard(
        actor=admin, user_id=archived.pk, expected_version=archived.profile_version
    )

    search = admin_browser.get(accounts_url, {"q": archived.first_name})
    assert search.status_code == 200 and b"No accounts match." in search.content
    assert admin_browser.get(archived_url).status_code == 404
    assert archived.first_name.encode() not in admin_browser.get(care_url).content
    assert inactive.first_name.encode() in admin_browser.get(accounts_url).content
    overview = care_browser.get(home_url)
    assert overview.status_code == 200
    assert archived.first_name.encode() not in overview.content
    assert inactive.first_name.encode() in overview.content
    assert care_browser.get(home_url, {"member": archived.pk}).status_code == 404
    assert CareAssignment.objects.filter(pk=assignment.pk, is_active=True).exists()
    assert User.objects.filter(pk=archived.pk, is_active=False).exists()


def test_update_is_versioned_idempotent_revokes_target_and_rechecks_admin():
    admin, member = user(), user("member")
    client = staff_client(admin)
    token = AuthSession.objects.create(
        user=member,
        access_digest="a" * 64,
        refresh_digest="b" * 64,
        access_expires_at=timezone.now() + timezone.timedelta(hours=1),
        refresh_expires_at=timezone.now() + timezone.timedelta(days=1),
    )
    url = reverse("staff_dashboard:admin_account", args=[member.pk])
    payload = account_payload(member, is_active=False)
    assert client.post(url, payload).status_code == 302
    assert client.post(url, payload).status_code == 302
    member.refresh_from_db()
    token.refresh_from_db()
    assert not member.is_active and member.profile_version == 1 and token.revoked_at
    assert (
        AuditEvent.objects.filter(
            action="accounts.administration.updated", target_id=str(member.pk)
        ).count()
        == 1
    )
    assert client.post(url, {**payload, "action_key": str(uuid4())}).status_code == 409
    User.objects.filter(pk=admin.pk).update(role="care")
    assert (
        client.post(url, payload).status_code == 302
    )  # revoked browser binding redirects to sign-in
    member.refresh_from_db()
    assert member.profile_version == 1


def test_self_demotion_and_member_staff_conversion_are_rejected():
    admin, member = user(), user("member")
    staff_client(admin)
    with pytest.raises(ValidationError):
        update(admin, admin, role="care")
    with pytest.raises(ValidationError):
        update(member, admin, role="admin")
    admin.refresh_from_db()
    assert admin.role == "admin" and admin.is_active


def test_disabling_last_confirmed_admin_is_rejected():
    actor, target = user(), user()
    staff_client(target)
    # Actor need not be confirmed merely by calling a domain helper. Target must
    # not be disabled when no other usable, MFA-confirmed administrator exists.
    with pytest.raises(ValidationError):
        update(target, actor, is_active=False)
    staff_client(actor)
    saved = update(target, actor, is_active=False)
    assert not saved.is_active


def test_staff_invite_is_unique_queues_setup_and_discloses_no_password():
    admin = user()
    client = staff_client(admin)
    values = {
        "action_key": str(uuid4()),
        "email": "newstaff@example.test",
        "first_name": "New",
        "last_name": "Staff",
        "role": "care",
    }
    url = reverse("staff_dashboard:admin_invite")
    response = client.post(url, values)
    assert response.status_code == 302
    assert client.post(url, values).status_code == 302
    target = User.objects.get(email=values["email"])
    assert target.role == "care" and not target.is_superuser and target.is_staff
    assert target.email_verified_at is None
    assert not target.check_password(PASSWORD)
    events = OutboxEvent.objects.filter(topic="accounts.reset_password")
    assert events.count() == 1
    event = events.get()
    payload = decrypt_json(event.payload_ciphertext)
    assert payload["user_id"] == str(target.pk)
    assert target.password.encode() not in response.content
    duplicate = client.post(url, {**values, "action_key": str(uuid4())})
    assert duplicate.status_code == 400 and User.objects.filter(email=values["email"]).count() == 1
    assert client.get(response.url).status_code == 200
    request_password_reset(target.email)
    assert events.count() == 1  # public reset cannot resend a pending invitation
    with pytest.raises(ValidationError):
        confirm_password_reset(user_id=target.pk, token="invalid", password=PASSWORD)
    confirm_password_reset(user_id=target.pk, token=payload["token"], password=PASSWORD)
    target.refresh_from_db()
    assert target.email_verified_at is not None
    assert begin_login(target.email, PASSWORD)["mfa_required"]
    assert (
        AuditEvent.objects.filter(action="auth.staff_invitation_accepted", actor=target).count()
        == 1
    )
    with pytest.raises(ValidationError):
        confirm_password_reset(user_id=target.pk, token=payload["token"], password=PASSWORD)


def test_staff_invite_lists_only_staff_in_bounded_pages_even_with_form_errors():
    admin = user()
    recent_staff = [user("care") for _ in range(23)]
    recent_staff.append(user("clinical"))
    recent_staff.append(user("care", is_active=False))
    member = user("member")
    url = reverse("staff_dashboard:admin_invite")
    client = staff_client(admin)

    page = client.get(url)
    assert page.status_code == 200
    assert page.context["staff_items"] == list(reversed(recent_staff))
    assert member.email.encode() not in page.content
    assert recent_staff[-1].email.encode() in page.content
    assert b"Clinical personnel" in page.content and b"Disabled" in page.content
    assert all(
        "password" in account.get_deferred_fields() for account in page.context["staff_items"]
    )
    next_url = page.context["staff_next_url"]
    assert next_url and "?staff_cursor=" in next_url
    assert next_url.encode() in page.content

    following = client.get(next_url)
    assert following.status_code == 200
    assert following.context["staff_items"] == [admin]
    assert following.context["staff_next_url"] is None
    account_url = reverse("staff_dashboard:admin_account", args=[admin.pk])
    assert f'href="{account_url}"'.encode() in following.content
    assert b"Administrator" in following.content

    invalid = client.post(next_url, {"action_key": str(uuid4()), "email": "invalid"})
    assert invalid.status_code == 400 and invalid.context["form"].errors
    assert invalid.context["staff_items"] == [admin]
    assert f'href="{account_url}"'.encode() in invalid.content
    assert not OutboxEvent.objects.filter(topic="accounts.reset_password").exists()


def test_assignment_grant_revoke_and_moderator_versions():
    admin, care, member = user(), user("care"), user("member")
    client = staff_client(admin)
    url = reverse("staff_dashboard:admin_assignment", args=[member.pk])
    values = {
        "action_key": str(uuid4()),
        "staff_id": str(care.pk),
        "expected_active": False,
        "is_active": True,
    }
    assert client.post(url, values).status_code == 302
    assert client.post(url, values).status_code == 302
    assert CareAssignment.objects.filter(member=member, staff=care, is_active=True).count() == 1
    assert client.post(url, {**values, "action_key": str(uuid4())}).status_code == 409
    assert (
        client.post(
            url,
            {
                **values,
                "action_key": str(uuid4()),
                "expected_active": True,
                "expected_updated_at": CareAssignment.objects.get(
                    member=member, staff=care
                ).updated_at.isoformat(),
                "is_active": False,
            },
        ).status_code
        == 302
    )
    assert not CareAssignment.objects.get(member=member, staff=care).is_active
    mod_url = reverse("staff_dashboard:admin_moderator", args=[care.pk])
    mod = {"action_key": str(uuid4()), "expected_version": 0, "is_active": True}
    assert client.post(mod_url, mod).status_code == 302
    assert CommunityModerator.objects.get(user=care).is_active
    assert client.post(mod_url, {**mod, "action_key": str(uuid4())}).status_code == 409


def test_assignment_rejects_ineligible_target_and_staff_member_swap():
    admin, care, member = user(), user("care", is_active=False), user("member")
    with pytest.raises(ValidationError):
        change_assignment(
            actor=admin,
            member_id=member.pk,
            staff_id=care.pk,
            expected_active=False,
            is_active=True,
        )
    with pytest.raises(ValidationError):
        change_assignment(
            actor=admin,
            member_id=care.pk,
            staff_id=member.pk,
            expected_active=False,
            is_active=True,
        )
    assert not CareAssignment.objects.exists()


def test_assignment_revoke_reactivate_does_not_make_an_old_form_current():
    admin, care, member = user(), user("care"), user("member")
    row = change_assignment(
        actor=admin, member_id=member.pk, staff_id=care.pk, expected_active=False, is_active=True
    )
    old_stamp = row.updated_at
    row = change_assignment(
        actor=admin,
        member_id=member.pk,
        staff_id=care.pk,
        expected_active=True,
        expected_updated_at=old_stamp,
        is_active=False,
    )
    row = change_assignment(
        actor=admin,
        member_id=member.pk,
        staff_id=care.pk,
        expected_active=False,
        expected_updated_at=row.updated_at,
        is_active=True,
    )
    with pytest.raises(APIException) as error:
        change_assignment(
            actor=admin,
            member_id=member.pk,
            staff_id=care.pk,
            expected_active=True,
            expected_updated_at=old_stamp,
            is_active=False,
        )
    assert error.value.status_code == 409
    row.refresh_from_db()
    assert row.is_active


def test_admin_post_requires_csrf():
    admin, member = user(), user("member")
    client = staff_client(admin, enforce_csrf_checks=True)
    url = reverse("staff_dashboard:admin_account", args=[member.pk])
    assert client.post(url, account_payload(member)).status_code == 403
    page = client.get(url)
    assert (
        client.post(
            url, {**account_payload(member), "csrfmiddlewaretoken": page.context["csrf_token"]}
        ).status_code
        == 302
    )


def test_lists_have_constant_queries_and_bounded_pages():
    admin = user()
    client = staff_client(admin)
    url = reverse("staff_dashboard:admin_accounts")
    with CaptureQueriesContext(connection) as small:
        assert client.get(url).status_code == 200
    for _ in range(30):
        user("member")
    with CaptureQueriesContext(connection) as large:
        page = client.get(url)
    assert len(small) == len(large)
    assert len(page.context["items"]) == 25 and page.context["next_url"]
    assert client.get(reverse("staff_dashboard:admin_activity")).status_code == 200


def test_audit_action_options_cover_the_log_and_preserve_exact_filter_across_pages():
    admin = user()
    client = staff_client(admin)
    action = "accounts.staff.invited"
    outside_action = "accounts.staff.invited_again"
    outside = record_event(admin, outside_action, admin)
    matches = [record_event(admin, action, admin) for _ in range(26)]
    url = reverse("staff_dashboard:admin_activity")

    response = client.get(url, {"action": action})
    assert response.status_code == 200
    assert response.context["items"] == list(reversed(matches[1:]))
    assert response.context["selected_action"] == action
    options = response.context["action_options"]
    assert options == sorted(set(options))
    assert (action, "Accounts / staff / invited") in options
    assert (outside.action, "Accounts / staff / invited again") in options

    next_page = client.get(response.context["next_url"])
    assert next_page.status_code == 200
    assert next_page.context["items"] == [matches[0]]
    assert next_page.context["selected_action"] == action
    assert next_page.context["action_options"] == options


def test_audit_dropdown_preserves_a_manual_filter_with_no_matches():
    admin = user()
    client = staff_client(admin)
    url = reverse("staff_dashboard:admin_activity")
    unmatched_action = "accounts.staff.unknown"

    response = client.get(url, {"action": unmatched_action})
    assert response.status_code == 200
    assert response.context["items"] == []
    assert response.context["selected_action"] == unmatched_action
    assert (unmatched_action, "Accounts / staff / unknown") in response.context["action_options"]
    assert not AuditEvent.objects.filter(action=unmatched_action).exists()


def test_privacy_review_does_not_erase_evidence_or_allow_generic_reactivation():
    admin, member = user(), user("member")
    row, _ = create_request(
        actor=member,
        submission_id=uuid4(),
        current_password=PASSWORD,
        acknowledge_retention=True,
        reason="Synthetic closure reason",
    )
    client = staff_client(admin)
    url = reverse("staff_dashboard:admin_privacy_request", args=[row.pk])
    page = client.get(url)
    assert page.status_code == 200 and b"Synthetic closure reason" in page.content
    values = {
        "action_key": str(uuid4()),
        "expected_version": row.version,
        "action": "close_retained",
        "note": "Reviewed synthetic retention policy",
    }
    assert client.post(url, values).status_code == 302
    assert client.post(url, values).status_code == 302
    row.refresh_from_db()
    member.refresh_from_db()
    assert row.status == "closed_retained" and not member.is_active
    assert AccountClosureRequest.objects.filter(pk=row.pk).exists()
    with pytest.raises(ValidationError):
        update(member, admin, is_active=True)
    assert client.get(reverse("staff_dashboard:admin_privacy_requests")).status_code == 200


@pytest.mark.concurrency
def test_reciprocal_administrator_disable_cannot_deadlock_or_disable_both():
    first, second = user(), user()
    staff_client(first)
    staff_client(second)
    barrier = Barrier(2)

    def run(actor_id, target_id):
        close_old_connections()
        try:
            actor, target = User.objects.get(pk=actor_id), User.objects.get(pk=target_id)
            barrier.wait(timeout=5)
            try:
                update(target, actor, is_active=False)
                return "ok"
            except APIException as error:
                return error.status_code
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(run, first.pk, second.pk), pool.submit(run, second.pk, first.pk)]
        results = [future.result(timeout=10) for future in futures]
    assert results.count("ok") <= 1
    assert User.objects.filter(role="admin", is_active=True).count() >= 1
