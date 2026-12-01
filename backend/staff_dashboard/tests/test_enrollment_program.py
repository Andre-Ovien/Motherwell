from datetime import timedelta
from uuid import uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from accounts.models import CareAssignment, User
from core.crypto import decrypt_json, encrypt_json
from core.models import IdempotencyRecord, OutboxEvent
from enrollment.models import (
    ConsentDocument,
    ConsentReceipt,
    Enrollment,
    EnrollmentQuestionnaire,
    MemberProfile,
)
from programs.models import Announcement, AnnouncementEvent, ProgramPublication
from staff_dashboard.forms_programs import ServiceFormSet
from staff_dashboard.tests.helpers import staff_client

pytestmark = pytest.mark.django_db(transaction=True)


def actor(role="care", suffix=None):
    return User.objects.create_user(
        email=f"dashboard-{suffix or uuid4()}@example.test",
        role=role,
        email_verified_at=timezone.now(),
    )


def enrollment(*, assigned_to=None, member=None):
    member = member or actor("member")
    form, _ = EnrollmentQuestionnaire.objects.get_or_create(
        version=1,
        defaults={
            "title": "Synthetic enrollment",
            "questions": [
                {"key": "support", "label": "Synthetic support question", "type": "text"}
            ],
        },
    )
    MemberProfile.objects.create(
        member=member,
        pregnancy_status="pregnant",
        estimated_delivery_date=timezone.localdate() + timedelta(days=90),
    )
    row = Enrollment.objects.create(
        member=member,
        questionnaire=form,
        status="submitted",
        version=2,
        submitted_at=timezone.now(),
        answers_ciphertext=encrypt_json({"support": "Protected synthetic answer"}),
    )
    if assigned_to:
        CareAssignment.objects.create(member=member, staff=assigned_to)
    return row


def publication_payload(**overrides):
    return {
        "action_key": str(uuid4()),
        "submission_id": str(uuid4()),
        "revision": 1,
        "title": "Synthetic member program",
        "overview": "Approved synthetic program overview",
        "services-TOTAL_FORMS": "1",
        "services-INITIAL_FORMS": "0",
        "services-MIN_NUM_FORMS": "0",
        "services-MAX_NUM_FORMS": "20",
        "services-0-key": "support",
        "services-0-title": "Member support",
        "services-0-description": "Synthetic support service",
        "services-0-url": "https://example.test/support",
        **overrides,
    }


def announcement_payload(**overrides):
    return {
        "action_key": str(uuid4()),
        "submission_id": str(uuid4()),
        "title": "Synthetic event update",
        "body": "Approved synthetic announcement body",
        "visible_from": timezone.now().isoformat(),
        "expires_at": "",
        **overrides,
    }


def test_assigned_enrollment_read_is_escaped_and_unassigned_admin_has_no_access():
    care, admin = actor(), actor("admin")
    row = enrollment(assigned_to=care)
    member = row.member
    member.first_name = "<script>unsafe()</script>"
    member.save(update_fields=["first_name", "updated_at"])
    client, admin_client = staff_client(care), staff_client(admin)
    response = client.get(reverse("staff_dashboard:enrollment_detail", args=[row.pk]))
    assert response.status_code == 200
    assert (
        b"Protected synthetic answer" in response.content
        and b"Synthetic support question" in response.content
    )
    assert b"&lt;script&gt;" in response.content and b"<script>unsafe()" not in response.content
    denied = admin_client.get(reverse("staff_dashboard:enrollment_detail", args=[row.pk]))
    assert denied.status_code == 404 and b"Protected synthetic answer" not in denied.content
    assert (
        b"Protected synthetic answer"
        not in admin_client.get(reverse("staff_dashboard:enrollment_list")).content
    )


def test_enrollment_transition_is_idempotent_versioned_and_replay_checks_assignment():
    care = actor()
    row = enrollment(assigned_to=care)
    client = staff_client(care)
    url = reverse("staff_dashboard:enrollment_detail", args=[row.pk])
    values = {
        "action_key": str(uuid4()),
        "expected_version": 2,
        "status": "approved",
        "reason": "Synthetic review complete",
    }
    first = client.post(url, values)
    second = client.post(url, values)
    row.refresh_from_db()
    assert (
        first.status_code == second.status_code == 302
        and row.version == 3
        and row.status == "approved"
    )
    assert row.transitions.count() == 1
    assert OutboxEvent.objects.filter(topic="enrollment.status_changed").count() == 1
    conflict = client.post(url, {**values, "action_key": str(uuid4()), "status": "suspended"})
    assert conflict.status_code == 409
    CareAssignment.objects.filter(member=row.member, staff=care).update(is_active=False)
    denied = client.post(url, values)
    assert denied.status_code == 404 and b"Protected synthetic answer" not in denied.content


def test_enrollment_history_and_consents_are_paginated_and_do_not_expose_signature_text():
    care = actor()
    row = enrollment(assigned_to=care)
    document = ConsentDocument.objects.create(
        document_key="synthetic",
        version=1,
        title="Synthetic consent",
        content="Synthetic consent terms",
        published_at=timezone.now(),
        is_current=True,
    )
    ConsentReceipt.objects.create(
        member=row.member,
        document=document,
        document_sha256=document.content_sha256,
        signature_ciphertext=encrypt_json(
            {"signed_name": "Secret typed signature", "method": "typed_name"}
        ),
        accepted_at=timezone.now(),
    )
    client = staff_client(care)
    response = client.get(reverse("staff_dashboard:enrollment_consents", args=[row.pk]))
    assert response.status_code == 200 and b"Synthetic consent" in response.content
    assert (
        b"Secret typed signature" not in response.content
        and document.content_sha256.encode() in response.content
    )
    assert (
        client.get(reverse("staff_dashboard:enrollment_history", args=[row.pk])).status_code == 200
    )


def test_enrollment_list_is_bounded_and_has_constant_queries_with_more_members():
    care = actor()
    enrollment(assigned_to=care)
    client = staff_client(care)
    url = reverse("staff_dashboard:enrollment_list")
    with CaptureQueriesContext(connection) as small:
        first = client.get(url)
    for _ in range(30):
        enrollment(assigned_to=care)
    with CaptureQueriesContext(connection) as large:
        response = client.get(url)
    assert first.status_code == response.status_code == 200
    assert len(response.context["items"]) == 25 and len(large) == len(small)
    assert response.context["next_url"]
    next_page = client.get(response.context["next_url"])
    assert next_page.status_code == 200 and len(next_page.context["items"]) == 6


@pytest.mark.parametrize(
    "route",
    [
        "program_publications",
        "program_publication_create",
        "program_announcements",
        "program_announcement_create",
    ],
)
def test_program_administration_requires_admin_role(route):
    care = actor()
    assert staff_client(care).get(reverse(f"staff_dashboard:{route}")).status_code == 403


def test_admin_can_create_edit_publish_and_withdraw_program_with_permanent_retry_protection():
    admin = actor("admin")
    client = staff_client(admin)
    payload = publication_payload()
    url = reverse("staff_dashboard:program_publication_create")
    created = client.post(url, payload)
    assert created.status_code == 302
    retry = client.post(url, {**payload, "action_key": str(uuid4())})
    assert retry.status_code == 302 and ProgramPublication.objects.count() == 1
    row = ProgramPublication.objects.get()
    assert decrypt_json(row.content_ciphertext)["services"][0]["key"] == "support"
    edit = publication_payload(
        action_key=str(uuid4()), expected_version=1, overview="Updated approved overview"
    )
    edit.pop("submission_id")
    edit.pop("revision")
    edit["services-INITIAL_FORMS"] = "1"
    edited = client.post(reverse("staff_dashboard:program_publication_edit", args=[row.pk]), edit)
    assert edited.status_code == 302
    detail_url = reverse("staff_dashboard:program_publication_detail", args=[row.pk])
    action = {
        "action_key": str(uuid4()),
        "expected_version": 2,
        "action": "publish",
        "note": "Approved synthetic wording",
    }
    assert (
        client.post(detail_url, action).status_code
        == client.post(detail_url, action).status_code
        == 302
    )
    row.refresh_from_db()
    assert row.status == "published" and row.version == 3 and row.is_current
    assert (
        client.get(reverse("staff_dashboard:program_publication_edit", args=[row.pk])).status_code
        == 404
    )
    withdrawn = client.post(
        detail_url,
        {
            "action_key": str(uuid4()),
            "expected_version": 3,
            "action": "withdraw",
            "note": "Approved replacement pending",
        },
    )
    assert withdrawn.status_code == 302
    row.refresh_from_db()
    assert row.status == "withdrawn" and not row.is_current
    history = client.get(reverse("staff_dashboard:program_publication_history", args=[row.pk]))
    assert history.status_code == 200 and b"Updated approved overview" in history.content


def test_program_service_formset_accepts_twenty_distinct_services_with_bounded_fields():
    admin = actor("admin")
    client = staff_client(admin)
    payload = publication_payload(**{"services-TOTAL_FORMS": "20"})
    for number in range(20):
        payload.update(
            {
                f"services-{number}-key": f"service-{number}",
                f"services-{number}-title": f"Service {number}",
                f"services-{number}-description": "Approved support description",
                f"services-{number}-url": "",
            }
        )
    assert len(payload) < 100
    assert (
        client.post(reverse("staff_dashboard:program_publication_create"), payload).status_code
        == 302
    )
    assert len(decrypt_json(ProgramPublication.objects.get().content_ciphertext)["services"]) == 20
    excessive = ServiceFormSet(
        {"services-TOTAL_FORMS": "1000000", "services-INITIAL_FORMS": "0"}, prefix="services"
    )
    assert not excessive.is_valid() and len(excessive.forms) == 20


def test_program_editor_rejects_duplicate_service_keys_and_non_https_urls():
    admin = actor("admin")
    client = staff_client(admin)
    url = reverse("staff_dashboard:program_publication_create")
    bad_url = client.post(
        url, publication_payload(**{"services-0-url": "http://example.test/unsafe"})
    )
    assert bad_url.status_code == 400 and not ProgramPublication.objects.exists()
    payload = publication_payload(**{"services-TOTAL_FORMS": "2"})
    payload.update(
        {
            "services-1-key": "support",
            "services-1-title": "Another",
            "services-1-description": "Approved description",
            "services-1-url": "",
        }
    )
    duplicate = client.post(url, payload)
    assert (
        duplicate.status_code == 400
        and b"distinct key" in duplicate.content
        and not ProgramPublication.objects.exists()
    )


def test_clearing_an_existing_service_row_removes_it_from_the_draft():
    admin = actor("admin")
    client = staff_client(admin)
    assert (
        client.post(
            reverse("staff_dashboard:program_publication_create"), publication_payload()
        ).status_code
        == 302
    )
    row = ProgramPublication.objects.get()
    values = publication_payload(expected_version=1, **{"services-INITIAL_FORMS": "1"})
    values.pop("revision")
    values.pop("submission_id")
    for field in ("key", "title", "description", "url"):
        values[f"services-0-{field}"] = ""
    assert (
        client.post(
            reverse("staff_dashboard:program_publication_edit", args=[row.pk]), values
        ).status_code
        == 302
    )
    row.refresh_from_db()
    assert decrypt_json(row.content_ciphertext)["services"] == []


def test_announcement_schedule_edit_publish_and_escaped_content():
    admin = actor("admin")
    client = staff_client(admin)
    values = announcement_payload(
        title="<script>unsafe()</script>",
        visible_from=(timezone.now() + timedelta(hours=1)).isoformat(),
    )
    response = client.post(reverse("staff_dashboard:program_announcement_create"), values)
    assert response.status_code == 302
    row = Announcement.objects.get()
    detail_url = reverse("staff_dashboard:program_announcement_detail", args=[row.pk])
    detail = client.get(detail_url)
    assert b"&lt;script&gt;" in detail.content and b"<script>unsafe()" not in detail.content
    edit_url = reverse("staff_dashboard:program_announcement_edit", args=[row.pk])
    edit = {**values, "action_key": str(uuid4()), "expected_version": row.version}
    edit.pop("submission_id")
    edit["body"] = "Updated synthetic announcement body"
    assert client.get(edit_url).status_code == 200
    assert client.post(edit_url, edit).url == detail_url
    row.refresh_from_db()
    assert decrypt_json(row.content_ciphertext)["body"] == edit["body"]
    payload = {
        "action_key": str(uuid4()),
        "expected_version": row.version,
        "action": "publish",
        "note": "Approved",
    }
    assert client.post(detail_url, payload).status_code == 302
    event = OutboxEvent.objects.get(topic="programs.announcement_published")
    assert event.available_at == row.visible_from
    assert AnnouncementEvent.objects.filter(announcement=row).count() == 3
    assert (
        client.get(
            reverse("staff_dashboard:program_announcement_history", args=[row.pk])
        ).status_code
        == 200
    )


def test_announcement_dialog_saves_one_draft_and_opens_its_review():
    client = staff_client(actor("admin"), enforce_csrf_checks=True)
    url = reverse("staff_dashboard:program_announcements")
    page = client.get(url)
    assert page.status_code == 200
    assert page.context["form_url"] == url
    assert page.context["reopen_draft_dialog"] is False
    assert page.context["services_formset"] is None
    form = page.context["form"]
    assert not form.is_bound
    values = announcement_payload(
        action_key=str(form.initial["action_key"]),
        submission_id=str(form.initial["submission_id"]),
        visible_from=form.initial["visible_from"],
    )
    assert client.post(url, values).status_code == 403
    values["csrfmiddlewaretoken"] = page.context["csrf_token"]
    created = client.post(url, values)
    row = Announcement.objects.get()
    review_url = reverse("staff_dashboard:program_announcement_detail", args=[row.pk])
    assert created.status_code == 302 and created.url == review_url
    assert client.post(url, values).url == review_url
    assert Announcement.objects.count() == 1 and row.status == "draft"
    assert not OutboxEvent.objects.filter(topic="programs.announcement_published").exists()

    conflict = client.post(
        url, {**values, "action_key": str(uuid4()), "title": "Conflicting title"}
    )
    assert conflict.status_code == 409 and conflict.context["reopen_draft_dialog"]
    assert conflict.context["form"].non_field_errors()
    assert Announcement.objects.count() == 1


def test_program_publication_dialog_saves_services_and_opens_draft_review():
    client = staff_client(actor("admin"), enforce_csrf_checks=True)
    url = reverse("staff_dashboard:program_publications")
    page = client.get(url)
    assert page.status_code == 200
    assert page.context["form_url"] == url and page.context["reopen_draft_dialog"] is False
    assert page.context["services_formset"].prefix == "services"
    form = page.context["form"]
    assert not form.is_bound
    values = publication_payload(
        action_key=str(form.initial["action_key"]), submission_id=str(form.initial["submission_id"])
    )
    assert client.post(url, values).status_code == 403
    values["csrfmiddlewaretoken"] = page.context["csrf_token"]
    created = client.post(url, values)
    row = ProgramPublication.objects.get()
    review_url = reverse("staff_dashboard:program_publication_detail", args=[row.pk])
    assert created.status_code == 302 and created.url == review_url
    assert client.post(url, values).url == review_url
    assert ProgramPublication.objects.count() == 1 and row.status == "draft"
    assert decrypt_json(row.content_ciphertext)["services"] == [
        {
            "key": "support",
            "title": "Member support",
            "description": "Synthetic support service",
            "url": "https://example.test/support",
        }
    ]


def test_program_publication_dialog_keeps_filter_and_service_validation_errors():
    client = staff_client(actor("admin"))
    url = f"{reverse('staff_dashboard:program_publications')}?status=draft"
    values = publication_payload(**{"services-0-url": "http://example.test/unsafe"})
    response = client.post(url, values)
    assert response.status_code == 400 and response.context["reopen_draft_dialog"]
    assert response.context["form_url"] == url and response.context["selected_status"] == "draft"
    assert response.context["form"]["title"].value() == values["title"]
    service = response.context["services_formset"].forms[0]
    assert service["url"].errors and service["url"].value() == values["services-0-url"]
    assert service["title"].value() == values["services-0-title"]
    assert not ProgramPublication.objects.exists()


def test_program_publication_list_accepts_get_head_and_post_only():
    client = staff_client(actor("admin"))
    url = reverse("staff_dashboard:program_publications")
    assert client.head(url).status_code == 200
    for response in (client.put(url), client.delete(url)):
        assert response.status_code == 405 and response.headers["Allow"] == "GET, HEAD, POST"


@pytest.mark.parametrize("date", ["2026-11-10T09:00:00", "not-a-date"])
def test_announcement_form_rejects_naive_or_malformed_times(date):
    admin = actor("admin")
    client = staff_client(admin)
    response = client.post(
        reverse("staff_dashboard:program_announcement_create"),
        announcement_payload(visible_from=date),
    )
    assert response.status_code == 400 and not Announcement.objects.exists()


def test_revoked_editor_role_cannot_replay_a_successful_program_action():
    admin = actor("admin")
    client = staff_client(admin)
    payload = announcement_payload()
    url = reverse("staff_dashboard:program_announcement_create")
    assert client.post(url, payload).status_code == 302
    assert IdempotencyRecord.objects.filter(actor=admin).exists()
    User.objects.filter(pk=admin.pk).update(role="care")
    denied = client.post(url, payload)
    assert denied.status_code in {302, 403} and Announcement.objects.count() == 1


def test_program_list_query_count_does_not_grow_with_rows_and_cursor_is_usable():
    admin = actor("admin")
    client = staff_client(admin)
    create_url = reverse("staff_dashboard:program_announcement_create")
    assert client.post(create_url, announcement_payload()).status_code == 302
    list_url = f"{reverse('staff_dashboard:program_announcements')}?status=draft"
    with CaptureQueriesContext(connection) as small:
        first = client.get(list_url)
    for _ in range(28):
        assert client.post(create_url, announcement_payload()).status_code == 302
    with CaptureQueriesContext(connection) as large:
        page = client.get(list_url)
    assert first.status_code == page.status_code == 200 and len(small) == len(large)
    assert len(page.context["items"]) == 25
    next_url = page.context["next_url"]
    following = client.get(next_url)
    assert following.status_code == 200

    values = announcement_payload(visible_from="2026-11-10T09:00:00")
    invalid = client.post(next_url, values)
    assert invalid.status_code == 400 and invalid.context["reopen_draft_dialog"]
    assert invalid.context["selected_status"] == "draft"
    assert invalid.context["form_url"] == following.context["form_url"]
    assert invalid.context["items"] == following.context["items"]
    form = invalid.context["form"]
    assert form["visible_from"].errors and form["visible_from"].value() == values["visible_from"]
    assert form["title"].value() == values["title"] and form["body"].value() == values["body"]
    assert Announcement.objects.count() == 29


def test_failed_enrollment_action_rechecks_assignment_before_rendering_detail(monkeypatch):
    care = actor()
    row = enrollment(assigned_to=care)
    client = staff_client(care)

    def rejected(*args, **kwargs):
        CareAssignment.objects.filter(member=row.member, staff=care).update(is_active=False)
        raise ValidationError({"detail": "Synthetic post-rollback validation failure"})

    monkeypatch.setattr("staff_dashboard.enrollment.mutation", rejected)
    response = client.post(
        reverse("staff_dashboard:enrollment_detail", args=[row.pk]),
        {
            "action_key": str(uuid4()),
            "expected_version": 2,
            "status": "approved",
            "reason": "Synthetic",
        },
    )
    assert response.status_code == 404 and b"Protected synthetic answer" not in response.content


def test_failed_program_action_rechecks_editor_role_before_rendering_content(monkeypatch):
    admin = actor("admin")
    client = staff_client(admin)
    assert (
        client.post(
            reverse("staff_dashboard:program_announcement_create"), announcement_payload()
        ).status_code
        == 302
    )
    row = Announcement.objects.get()

    def rejected(*args, **kwargs):
        User.objects.filter(pk=admin.pk).update(role="care")
        raise ValidationError({"detail": "Synthetic post-rollback validation failure"})

    monkeypatch.setattr("staff_dashboard.programs.mutation", rejected)
    response = client.post(
        reverse("staff_dashboard:program_announcement_detail", args=[row.pk]),
        {
            "action_key": str(uuid4()),
            "expected_version": 1,
            "action": "publish",
            "note": "Synthetic",
        },
    )
    assert (
        response.status_code in {302, 403}
        and b"Approved synthetic announcement body" not in response.content
    )
