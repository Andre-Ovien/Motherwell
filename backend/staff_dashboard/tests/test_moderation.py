from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from uuid import uuid4

import pytest
from django.db import connection, connections
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from accounts.models import User
from community.models import (
    CommunityEvent,
    CommunityModerator,
    CommunityPost,
    CommunityProfile,
    CommunityReport,
    CommunityRestriction,
)
from community_sessions import services as session_services
from community_sessions.models import CommunitySession, SessionHost, SessionRegistration
from core.crypto import encrypt_json
from core.models import AuditEvent, IdempotencyRecord, OutboxEvent
from staff_dashboard.tests.helpers import staff_client
from video.models import VideoAdmission, VideoOperation, VideoRoom

pytestmark = pytest.mark.django_db


def user(role="member"):
    return User.objects.create_user(
        email=f"{uuid4()}@example.test",
        role=role,
        email_verified_at=timezone.now(),
        first_name="Private legal name" if role == "member" else "Facilitator",
    )


@pytest.fixture
def moderator():
    actor = user("care")
    CommunityModerator.objects.create(user=actor)
    return actor


@pytest.fixture
def client(moderator):
    return staff_client(moderator)


def post():
    author = user()
    CommunityProfile.objects.create(user=author, display_name="Synthetic community alias")
    return CommunityPost.objects.create(
        author=author,
        submission_id=uuid4(),
        payload_digest="synthetic",
        body_ciphertext=encrypt_json({"body": "<script>alert(1)</script> Synthetic post"}),
    )


def report(target):
    reporter = user()
    return CommunityReport.objects.create(
        reporter=reporter,
        submission_id=uuid4(),
        payload_digest="synthetic",
        target_type="post",
        target_id=target.pk,
        statement_ciphertext=encrypt_json(
            {"reason_code": "privacy", "statement": "Synthetic private statement"}
        ),
        snapshot_ciphertext=encrypt_json(
            {
                "author_id": str(target.author_id),
                "body": "<script>alert(1)</script> Synthetic preserved evidence",
            }
        ),
    )


def write(client, name, data, **kwargs):
    return client.post(reverse(f"staff_dashboard:{name}", kwargs=kwargs), data)


def session(actor):
    row, _ = session_services.create_session(
        actor=actor,
        submission_id=uuid4(),
        title="Synthetic group session",
        description="Synthetic private description",
        starts_at=timezone.now() + timedelta(hours=2),
        ends_at=timezone.now() + timedelta(hours=3),
        display_timezone="America/New_York",
        max_members=5,
        host_ids=[actor.pk],
    )
    return row


def test_only_explicit_moderators_can_see_community_data():
    row = report(post())
    for role in ("care", "clinical", "admin"):
        actor = user(role)
        api = staff_client(actor)
        response = api.get(reverse("staff_dashboard:moderation_report", kwargs={"pk": row.pk}))
        assert response.status_code == 403
        assert b"Synthetic private statement" not in response.content


def test_report_detail_preserves_escaped_evidence_without_clinical_identity(client):
    target = post()
    row = report(target)
    response = client.get(reverse("staff_dashboard:moderation_report", kwargs={"pk": row.pk}))
    assert response.status_code == 200
    assert b"Synthetic private statement" in response.content
    assert b"&lt;script&gt;alert(1)&lt;/script&gt;" in response.content
    assert b"<script>alert(1)" not in response.content
    assert target.author.email.encode() not in response.content
    assert b"Private legal name" not in response.content
    assert AuditEvent.objects.filter(
        action="dashboard.community.report.read", target_id=str(row.pk)
    ).exists()


def test_report_resolve_replay_stale_version_and_revoked_grant(client, moderator):
    row = report(post())
    data = {
        "action_key": str(uuid4()),
        "expected_version": 1,
        "action": "resolve",
        "resolution_code": "action_taken",
        "note": "Synthetic action recorded",
    }
    response = write(client, "moderation_report", data, pk=row.pk)
    assert response.status_code == 302
    assert write(client, "moderation_report", data, pk=row.pk).status_code == 302
    row.refresh_from_db()
    assert row.status == "resolved" and row.version == 2
    assert CommunityEvent.objects.filter(target_id=row.pk).count() == 1
    stale = {**data, "action_key": str(uuid4()), "action": "reopen", "resolution_code": ""}
    assert write(client, "moderation_report", stale, pk=row.pk).status_code == 409
    CommunityModerator.objects.filter(user=moderator).update(is_active=False, version=2)
    assert write(client, "moderation_report", data, pk=row.pk).status_code == 403


def test_post_remove_restore_and_reply_read_escape(client):
    row = post()
    data = {
        "action_key": str(uuid4()),
        "expected_version": 1,
        "action": "remove",
        "note": "Synthetic reason",
    }
    assert write(client, "moderation_post", data, pk=row.pk).status_code == 302
    assert write(client, "moderation_post", data, pk=row.pk).status_code == 302
    row.refresh_from_db()
    assert row.status == "removed" and row.version == 2
    response = client.get(reverse("staff_dashboard:moderation_post", kwargs={"pk": row.pk}))
    assert response.status_code == 200 and b"Synthetic post" in response.content
    assert b"<script>alert(1)" not in response.content
    assert (
        write(
            client,
            "moderation_post",
            {**data, "action_key": str(uuid4()), "expected_version": 2, "action": "restore"},
            pk=row.pk,
        ).status_code
        == 302
    )
    row.refresh_from_db()
    assert row.status == "visible" and row.version == 3


def test_member_suspension_preserves_account_and_excludes_clinical_identity(client):
    target = post().author
    response = client.get(
        reverse("staff_dashboard:moderation_member", kwargs={"member_id": target.pk})
    )
    assert response.status_code == 200 and b"Synthetic community alias" in response.content
    assert (
        target.email.encode() not in response.content
        and b"Private legal name" not in response.content
    )
    data = {
        "action_key": str(uuid4()),
        "expected_version": 0,
        "action": "suspend",
        "suspended_until": "",
        "note": "Synthetic community policy reason",
    }
    assert write(client, "moderation_member", data, member_id=target.pk).status_code == 302
    target.refresh_from_db()
    assert target.is_active and CommunityRestriction.objects.get(user=target).is_suspended
    assert (
        write(
            client,
            "moderation_member",
            {**data, "action_key": str(uuid4()), "expected_version": 1, "action": "reinstate"},
            member_id=target.pk,
        ).status_code
        == 302
    )
    assert not CommunityRestriction.objects.get(user=target).is_suspended


def test_mutations_require_csrf(moderator):
    browser = staff_client(moderator, enforce_csrf_checks=True)
    target = post()
    response = write(
        browser,
        "moderation_post",
        {
            "action_key": str(uuid4()),
            "expected_version": 1,
            "action": "remove",
            "note": "Synthetic",
        },
        pk=target.pk,
    )
    assert response.status_code == 403
    target.refresh_from_db()
    assert target.version == 1


def test_session_create_publish_and_duplicate_submission_are_safe(client, moderator):
    now = timezone.now()
    submission = str(uuid4())
    data = {
        "action_key": str(uuid4()),
        "submission_id": submission,
        "title": "Postpartum Support Group",
        "description": "Synthetic description",
        "starts_at": (now + timedelta(hours=2)).isoformat(),
        "ends_at": (now + timedelta(hours=3)).isoformat(),
        "display_timezone": "America/New_York",
        "max_members": 7,
        "primary_host": str(moderator.pk),
        "cohost_ids": [],
    }
    for media_mode in ["audio", "video"]:
        rejected = write(
            client,
            "moderation_sessions",
            {**data, "title": data["title"] + "!", "media_mode": media_mode},
        )
        assert rejected.status_code == 400
        assert b"Use a title of at most 24 characters." in rejected.content
        assert b'maxlength="24"' in rejected.content
    response = write(client, "moderation_sessions", data)
    assert response.status_code == 302
    row = CommunitySession.objects.get(submission_id=submission)
    assert row.media_mode == "audio"
    assert row.status == "draft" and SessionHost.objects.get(session=row).user_id == moderator.pk
    assert write(client, "moderation_sessions", data).status_code == 302
    assert (
        write(client, "moderation_session_create", {**data, "action_key": str(uuid4())}).status_code
        == 302
    )
    assert CommunitySession.objects.filter(submission_id=submission).count() == 1
    action = {"action_key": str(uuid4()), "expected_version": 1, "action": "schedule", "note": ""}
    assert write(client, "moderation_session", action, pk=row.pk).status_code == 302
    assert write(client, "moderation_session", action, pk=row.pk).status_code == 302
    row.refresh_from_db()
    assert row.status == "scheduled" and row.version == 2
    assert OutboxEvent.objects.filter(topic="community.session_schedule").count() == 1


def test_session_rejects_naive_time_and_ineligible_host(client):
    outsider = user("care")
    now = timezone.now()
    data = {
        "action_key": str(uuid4()),
        "submission_id": str(uuid4()),
        "title": "Synthetic",
        "description": "",
        "starts_at": (now + timedelta(hours=2)).replace(tzinfo=None).isoformat(),
        "ends_at": (now + timedelta(hours=3)).isoformat(),
        "display_timezone": "America/New_York",
        "max_members": 7,
        "primary_host": str(outsider.pk),
        "cohost_ids": [],
    }
    response = write(client, "moderation_session_create", data)
    assert response.status_code == 400
    assert not CommunitySession.objects.exists() and not IdempotencyRecord.objects.exists()


def test_invalid_session_dialog_preserves_filter_and_submission(client):
    listing = client.get(reverse("staff_dashboard:moderation_sessions"), {"status": "draft"})
    assert listing.status_code == 200
    assert b'<dialog id="create-session-dialog"' in listing.content
    assert b'<option value="draft" selected>' in listing.content
    assert "script-src 'self'" in listing["Content-Security-Policy"]
    token = client.cookies["csrftoken"].value
    form = listing.context["create_session_form"]
    action = str(form.initial["action_key"])
    submission = str(form.initial["submission_id"])
    url = reverse("staff_dashboard:moderation_sessions") + "?status=draft"
    response = client.post(
        url,
        {"action_key": action, "submission_id": submission, "title": "Draft title"},
        HTTP_X_CSRFTOKEN=token,
    )
    assert response.status_code == 400
    assert b"data-reopen" in response.content
    assert b'<option value="draft" selected>' in response.content
    assert b'value="Draft title"' in response.content
    assert action.encode() in response.content and submission.encode() in response.content
    assert not CommunitySession.objects.exists()


def test_registration_remove_reinstate_is_scoped_to_session(client, moderator):
    first, second = session(moderator), session(moderator)
    member = post().author
    registration = SessionRegistration.objects.create(session=first, member=member)
    data = {
        "action_key": str(uuid4()),
        "expected_version": 1,
        "action": "remove",
        "note": "Synthetic policy enforcement",
    }
    assert (
        write(
            client, "moderation_registration", data, pk=second.pk, registration_id=registration.pk
        ).status_code
        == 404
    )
    assert (
        write(
            client, "moderation_registration", data, pk=first.pk, registration_id=registration.pk
        ).status_code
        == 302
    )
    registration.refresh_from_db()
    assert registration.status == "removed" and registration.version == 2
    assert (
        write(
            client, "moderation_registration", data, pk=first.pk, registration_id=registration.pk
        ).status_code
        == 302
    )
    assert (
        write(
            client,
            "moderation_registration",
            {**data, "action_key": str(uuid4()), "expected_version": 2, "action": "reinstate"},
            pk=first.pk,
            registration_id=registration.pk,
        ).status_code
        == 302
    )
    registration.refresh_from_db()
    assert registration.status == "cancelled"


def test_video_roster_requires_assigned_host_and_never_renders_credentials(client, moderator):
    row = session(moderator)
    room = VideoRoom.objects.create(
        session=row, room_name="mw_synthetic_dashboard_room", status="ready"
    )
    member = post().author
    VideoAdmission.objects.create(
        session=row,
        user=member,
        room_name=room.room_name,
        identity="opaque-secret-identity",
        participant_sid="PA_secret",
    )
    response = client.get(reverse("staff_dashboard:moderation_video", kwargs={"pk": row.pk}))
    assert response.status_code == 200
    assert (
        b"opaque-secret-identity" not in response.content and b"PA_secret" not in response.content
    )
    assert b"Synthetic community alias" in response.content
    other = user("care")
    CommunityModerator.objects.create(user=other)
    other_client = staff_client(other)
    assert (
        other_client.get(
            reverse("staff_dashboard:moderation_video", kwargs={"pk": row.pk})
        ).status_code
        == 403
    )


@pytest.mark.parametrize(
    "speaker,label", [(False, b"Invite to speak"), (True, b"Move to listeners")]
)
def test_audio_host_dashboard_offers_confirmed_role_controls(client, moderator, speaker, label):
    row = session(moderator)
    room = VideoRoom.objects.create(session=row, room_name=f"mw_{uuid4().hex}", status="ready")
    target = post().author
    admission = VideoAdmission.objects.create(
        session=row,
        user=target,
        room_name=room.room_name,
        identity=f"ad_{uuid4().hex}",
        status="admitted",
        is_speaker=speaker,
        desired_speaker=speaker,
        admitted_at=timezone.now(),
    )
    response = client.get(
        reverse(
            "staff_dashboard:moderation_video_admission",
            kwargs={"pk": row.pk, "admission_id": admission.pk},
        )
    )
    assert response.status_code == 200 and label in response.content


def test_video_member_removal_queues_provider_work_without_claiming_disconnect(
    client, moderator, monkeypatch
):
    row = session(moderator)
    room = VideoRoom.objects.create(
        session=row, room_name="mw_synthetic_dashboard_room", status="ready"
    )
    member = post().author
    registration = SessionRegistration.objects.create(session=row, member=member)
    admission = VideoAdmission.objects.create(
        session=row, user=member, room_name=room.room_name, identity="opaque-dashboard-id"
    )
    monkeypatch.setattr(
        "video.provider.get_provider",
        lambda: pytest.fail("Dashboard must not perform provider I/O"),
    )
    response = write(
        client,
        "moderation_video_admission",
        {"action_key": str(uuid4()), "expected_version": 1, "action": "remove"},
        pk=row.pk,
        admission_id=admission.pk,
    )
    assert response.status_code == 302
    admission.refresh_from_db()
    registration.refresh_from_db()
    assert admission.status == "revoke_pending" and registration.status == "removed"
    assert VideoOperation.objects.filter(admission=admission, action="revoke").count() == 1


def test_content_list_and_session_roster_query_counts_do_not_grow_per_row(client, moderator):
    post()
    with CaptureQueriesContext(connection) as small:
        response = client.get(reverse("staff_dashboard:moderation_posts"))
    assert response.status_code == 200
    for _ in range(12):
        post()
    with CaptureQueriesContext(connection) as large:
        response = client.get(reverse("staff_dashboard:moderation_posts"))
    assert response.status_code == 200 and len(small) == len(large)
    row = session(moderator)
    with CaptureQueriesContext(connection) as schedule_queries:
        response = client.get(reverse("staff_dashboard:moderation_sessions"))
    assert response.status_code == 200
    assert row.title.encode() in response.content
    assert not any(
        'FROM "community_sessions_sessionhost"' in query["sql"] for query in schedule_queries
    )
    SessionRegistration.objects.create(session=row, member=post().author)
    with CaptureQueriesContext(connection) as small:
        response = client.get(
            reverse("staff_dashboard:moderation_registrations", kwargs={"pk": row.pk})
        )
    assert response.status_code == 200
    assert not any('FROM "community_sessions_sessionhost"' in query["sql"] for query in small)
    for _ in range(12):
        SessionRegistration.objects.create(session=row, member=post().author)
    with CaptureQueriesContext(connection) as large:
        response = client.get(
            reverse("staff_dashboard:moderation_registrations", kwargs={"pk": row.pk})
        )
    assert response.status_code == 200 and len(small) == len(large)


def test_cursor_pages_are_bounded_and_followable(client):
    for _ in range(29):
        report(post())
    response = client.get(reverse("staff_dashboard:moderation_reports"))
    assert response.status_code == 200 and len(response.context["page"]["items"]) == 25
    next_url = response.context["page"]["next_url"]
    assert next_url and next_url.encode().replace(b"&", b"&amp;") in response.content
    following = client.get(next_url)
    assert following.status_code == 200 and len(following.context["page"]["items"]) == 4


def test_authorization_loss_during_post_never_renders_prefetched_private_evidence(
    client, moderator, monkeypatch
):
    row = report(post())

    def revoke_before_mutation(*args, **kwargs):
        CommunityModerator.objects.filter(user=moderator).update(is_active=False, version=2)
        raise PermissionDenied("Current moderator access was removed.")

    monkeypatch.setattr("staff_dashboard.moderation.mutation", revoke_before_mutation)
    response = write(
        client,
        "moderation_report",
        {
            "action_key": str(uuid4()),
            "expected_version": 1,
            "action": "start",
            "resolution_code": "",
            "note": "Synthetic",
        },
        pk=row.pk,
    )
    assert response.status_code == 403
    assert b"Synthetic private statement" not in response.content
    assert b"Synthetic preserved evidence" not in response.content
    row.refresh_from_db()
    assert row.version == 1


def test_session_edit_cancel_and_history_reuse_existing_lifecycle_services(client, moderator):
    row = session(moderator)
    row = session_services.act_on_session(
        actor=moderator, session_id=row.pk, expected_version=1, action="schedule"
    )
    registration = SessionRegistration.objects.create(session=row, member=post().author)
    now = timezone.now()
    data = {
        "action_key": str(uuid4()),
        "expected_version": 2,
        "title": "Edited schedule",
        "description": "New synthetic description",
        "starts_at": (now + timedelta(hours=4)).isoformat(),
        "ends_at": (now + timedelta(hours=5)).isoformat(),
        "display_timezone": "America/Chicago",
        "max_members": 7,
        "primary_host": str(moderator.pk),
        "cohost_ids": [],
    }
    assert write(client, "moderation_session_edit", data, pk=row.pk).status_code == 302
    row.refresh_from_db()
    assert row.version == 3 and row.display_timezone == "America/Chicago"
    cancellation = {
        "action_key": str(uuid4()),
        "expected_version": 3,
        "action": "cancel",
        "note": "Synthetic cancellation reason",
    }
    assert write(client, "moderation_session", cancellation, pk=row.pk).status_code == 302
    assert write(client, "moderation_session", cancellation, pk=row.pk).status_code == 302
    registration.refresh_from_db()
    assert registration.status == "cancelled"
    response = client.get(
        reverse("staff_dashboard:moderation_session_history", kwargs={"pk": row.pk})
    )
    assert response.status_code == 200 and b"Synthetic cancellation reason" in response.content
    assert OutboxEvent.objects.filter(topic="community.session_cancel").count() == 1


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_concurrent_duplicate_browser_actions_commit_one_effect(client):
    row = post()
    data = {
        "action_key": str(uuid4()),
        "expected_version": 1,
        "action": "remove",
        "note": "Synthetic concurrent moderation",
    }
    barrier = Barrier(2)
    cookies = client.cookies.copy()

    def worker():
        try:
            browser = Client()
            browser.cookies = cookies.copy()
            barrier.wait(timeout=10)
            return write(browser, "moderation_post", data, pk=row.pk).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(lambda _: worker(), range(2)))
    assert outcomes == [302, 302]
    row.refresh_from_db()
    assert row.version == 2 and row.status == "removed"
    assert CommunityEvent.objects.filter(target_id=row.pk).count() == 1


def test_session_picker_uses_zone_and_handles_clock_changes(client, moderator):
    url = reverse("staff_dashboard:moderation_sessions")
    listing = client.get(url)
    assert listing.content.count(b'type="datetime-local"') == 2
    data = {
        "title": "Picker test",
        "action_key": str(uuid4()),
        "submission_id": str(uuid4()),
        "display_timezone": "America/New_York",
        "starts_at": "2029-03-11T02:25",
        "ends_at": "2029-03-11T03:00",
        "max_members": 6,
        "primary_host": str(moderator.pk),
    }
    token = client.cookies["csrftoken"].value
    response = client.post(url, data, HTTP_X_CSRFTOKEN=token)
    assert response.status_code == 400 and b"clocks skip this time" in response.content
    data.update(starts_at="2029-11-04T01:25", ends_at="2029-11-04T02:00")
    response = client.post(url, data, HTTP_X_CSRFTOKEN=token)
    assert response.status_code == 400 and b"Second occurrence" in response.content
    data["starts_at_occurrence"] = "1"
    assert client.post(url, data, HTTP_X_CSRFTOKEN=token).status_code == 302
    row = CommunitySession.objects.get(title="Picker test")
    assert row.starts_at.isoformat() == "2029-11-04T06:25:00+00:00"
    assert row.ends_at.isoformat() == "2029-11-04T07:00:00+00:00"
    edit = client.get(reverse("staff_dashboard:moderation_session_edit", args=[row.pk]))
    assert b'value="2029-11-04T01:25:00"' in edit.content
    data.update(
        action_key=str(uuid4()),
        submission_id=str(uuid4()),
        title="Lagos session",
        display_timezone="Africa/Lagos",
        starts_at="2029-11-05T06:25",
        ends_at="2029-11-05T07:00",
    )
    assert client.post(url, data, HTTP_X_CSRFTOKEN=token).status_code == 302
    assert (
        CommunitySession.objects.get(title="Lagos session").starts_at.isoformat()
        == "2029-11-05T05:25:00+00:00"
    )
