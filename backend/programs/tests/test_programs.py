import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

import pytest
from django.db import DatabaseError, connection, connections, transaction
from django.db.models import F
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from rest_framework.exceptions import APIException
from rest_framework.test import APIClient

from accounts.models import User
from community.models import CommunityModerator, CommunityRestriction, GuidelineAcceptance
from community.services import publish_guidelines
from community_sessions.models import SessionRegistration
from community_sessions.services import act_on_session, create_session
from core.crypto import decrypt_json, encrypt_json
from core.models import IdempotencyRecord, OutboxEvent
from enrollment.models import Enrollment
from programs import services
from programs.models import (
    Announcement,
    AnnouncementEvent,
    ProgramActivity,
    ProgramPublication,
    PublicationEvent,
)
from programs.policy import announcement_visible_to, visible_announcements

pytestmark = pytest.mark.django_db


def user(role="member", **changes):
    return User.objects.create_user(
        email=f"{uuid.uuid4()}@example.test",
        password="Synthetic-strong-password-234!",
        role=role,
        email_verified_at=timezone.now(),
        **changes,
    )


@pytest.fixture
def editor():
    return user("admin")


@pytest.fixture
def member():
    return user()


def publication_data(**changes):
    return {
        "submission_id": uuid.uuid4(),
        "revision": 1,
        "title": "Synthetic program",
        "overview": "Client-approved content belongs here.",
        "services": [
            {
                "key": "support",
                "title": "Synthetic support",
                "description": "Synthetic information.",
                "url": "https://example.test/support",
            }
        ],
        **changes,
    }


def announcement_data(**changes):
    return {
        "submission_id": uuid.uuid4(),
        "title": "Synthetic announcement",
        "body": "Protected synthetic announcement content.",
        "visible_from": timezone.now(),
        "expires_at": timezone.now() + timedelta(days=1),
        **changes,
    }


def draft(editor, kind="publication", **changes):
    values = publication_data(**changes) if kind == "publication" else announcement_data(**changes)
    return services.create_content(actor=editor, kind=kind, **values)[0]


def publish(editor, row):
    return services.act_on_content(
        actor=editor,
        kind="publication" if isinstance(row, ProgramPublication) else "announcement",
        content_id=row.pk,
        expected_version=row.version,
        action="publish",
    )


def api(actor):
    client = APIClient()
    client.force_authenticate(actor)
    return client


def post(actor, name, data, *, pk=None, key=None):
    return api(actor).post(
        reverse(f"programs:{name}", kwargs={"pk": pk} if pk else None),
        data,
        format="json",
        HTTP_IDEMPOTENCY_KEY=key or str(uuid.uuid4()),
    )


def test_submission_ids_prevent_duplicate_creation_independently_of_short_replays(editor):
    values = publication_data()
    first, created = services.create_content(actor=editor, kind="publication", **values)
    second, repeated = services.create_content(actor=editor, kind="publication", **values)
    assert first.pk == second.pk and created and not repeated
    assert PublicationEvent.objects.filter(publication=first).count() == 1
    with pytest.raises(services.ProgramConflict):
        services.create_content(
            actor=editor, kind="publication", **{**values, "overview": "Changed"}
        )
    values = announcement_data()
    first, created = services.create_content(actor=editor, kind="announcement", **values)
    second, repeated = services.create_content(actor=editor, kind="announcement", **values)
    assert first.pk == second.pk and created and not repeated
    with pytest.raises(services.ProgramConflict):
        services.create_content(actor=editor, kind="announcement", **{**values, "body": "Changed"})


def test_publishing_program_atomically_supersedes_prior_revision_and_retains_evidence(
    editor, member
):
    first = publish(editor, draft(editor))
    second = publish(editor, draft(editor, revision=2, overview="Replacement approved version"))
    first.refresh_from_db()
    assert first.status == "withdrawn" and first.version == 3 and not first.is_current
    assert ProgramPublication.objects.filter(is_current=True).get().pk == second.pk
    assert PublicationEvent.objects.filter(publication=first, action="superseded").count() == 1
    data = api(member).get(reverse("programs:publication")).data
    assert data["revision"] == 2 and data["overview"] == "Replacement approved version"


def test_program_revision_must_advance_and_withdrawal_is_terminal(editor):
    first = draft(editor, revision=1)
    latest = publish(editor, draft(editor, revision=2))
    with pytest.raises(services.ProgramConflict):
        publish(editor, first)
    withdrawn = services.act_on_content(
        actor=editor,
        kind="publication",
        content_id=latest.pk,
        expected_version=latest.version,
        action="withdraw",
        note="Reviewed withdrawal",
    )
    assert withdrawn.status == "withdrawn" and not withdrawn.is_current
    with pytest.raises(services.ProgramConflict):
        publish(editor, withdrawn)


def test_draft_updates_retain_original_and_revised_evidence_and_stale_versions_conflict(editor):
    row = draft(editor, kind="announcement")
    changes = announcement_data(title="Changed title", body="Revised draft body")
    changes.pop("submission_id")
    row = services.act_on_content(
        actor=editor,
        kind="announcement",
        content_id=row.pk,
        expected_version=1,
        action="update",
        changes=changes,
    )
    events = list(AnnouncementEvent.objects.filter(announcement=row).order_by("version"))
    assert (
        decrypt_json(events[0].evidence_ciphertext)["content"]["body"]
        == "Protected synthetic announcement content."
    )
    assert decrypt_json(events[1].evidence_ciphertext)["content"]["body"] == "Revised draft body"
    with pytest.raises(services.ProgramConflict):
        services.act_on_content(
            actor=editor,
            kind="announcement",
            content_id=row.pk,
            expected_version=1,
            action="publish",
        )
    row = publish(editor, row)
    with pytest.raises(services.ProgramConflict):
        services.act_on_content(
            actor=editor,
            kind="announcement",
            content_id=row.pk,
            expected_version=row.version,
            action="update",
            changes=changes,
        )


def test_announcement_visibility_schedule_expiry_withdrawal_and_delayed_safe_outbox(editor, member):
    now = timezone.now()
    row = publish(
        editor,
        draft(
            editor,
            kind="announcement",
            visible_from=now + timedelta(hours=1),
            expires_at=now + timedelta(hours=2),
        ),
    )
    event = OutboxEvent.objects.get(topic="programs.announcement_published")
    assert event.available_at == row.visible_from
    assert decrypt_json(event.payload_ciphertext) == {
        "announcement_id": str(row.pk),
        "version": row.version,
    }
    assert "Protected synthetic" not in event.payload_ciphertext
    assert not announcement_visible_to(member, row)
    assert not visible_announcements(member, now=now).exists()
    assert visible_announcements(member, now=now + timedelta(minutes=90)).get().pk == row.pk
    assert not visible_announcements(member, now=now + timedelta(hours=2)).exists()
    services.act_on_content(
        actor=editor,
        kind="announcement",
        content_id=row.pk,
        expected_version=row.version,
        action="withdraw",
        note="Withdraw scheduled update",
    )
    assert not visible_announcements(member, now=now + timedelta(minutes=90)).exists()
    assert OutboxEvent.objects.filter(topic="programs.announcement_published").count() == 1


def test_expired_announcement_cannot_be_published(editor):
    row = draft(
        editor,
        kind="announcement",
        visible_from=timezone.now() - timedelta(days=2),
        expires_at=timezone.now() - timedelta(days=1),
    )
    with pytest.raises(APIException) as error:
        publish(editor, row)
    assert error.value.status_code == 400
    assert not OutboxEvent.objects.filter(topic="programs.announcement_published").exists()


@pytest.mark.parametrize("role", ["member", "care", "clinical"])
def test_only_program_admin_role_can_edit_or_read_editorial_content(role):
    actor = user(role)
    response = api(actor).get(reverse("programs:staff-announcements"))
    assert response.status_code == 403
    response = post(actor, "staff-publications", publication_data())
    assert response.status_code == 403


def test_staff_flag_alone_does_not_grant_program_administration():
    actor = user("care", is_staff=True)
    assert api(actor).get(reverse("programs:staff-publications")).status_code == 403


def test_unverified_admin_cannot_edit(editor):
    User.objects.filter(pk=editor.pk).update(email_verified_at=None)
    assert api(editor).get(reverse("programs:staff-publications")).status_code == 403


def test_personal_activities_are_upcoming_member_only_and_separate_from_spaces():
    member, other = user(), user()
    now = timezone.now()
    for owner, hours in [(member, 2), (other, 1), (member, -2)]:
        ProgramActivity.objects.create(
            member=owner,
            title=f"Activity {hours}",
            starts_at=now + timedelta(hours=hours),
            ends_at=now + timedelta(hours=hours, minutes=20),
        )
    summary = api(member).get(reverse("programs:summary")).data
    assert [activity["title"] for activity in summary["activities"]] == ["Activity 2"]
    assert summary["upcoming_sessions"] == []


@pytest.mark.parametrize("legacy_draft", [False, True])
def test_current_program_and_updates_are_available_without_legacy_enrollment_approval(
    editor, legacy_draft
):
    publication = publish(editor, draft(editor))
    announcement = publish(editor, draft(editor, kind="announcement"))
    actor = user()
    if legacy_draft:
        Enrollment.objects.create(member=actor)

    client = api(actor)
    response = client.get(reverse("programs:summary"))
    assert response.status_code == 200
    assert response.data["program"]["id"] == str(publication.pk)
    assert response.data["community_access"] is True
    assert response.data["upcoming_sessions"] == []
    assert response.data["announcements_url"] == reverse("programs:announcements")
    if legacy_draft:
        assert response.data["enrollment"]["status"] == "draft"
        assert set(response.data["enrollment"]) == {
            "id",
            "status",
            "version",
            "submitted_at",
            "approved_at",
        }
    else:
        assert response.data["enrollment"] is None
    assert client.get(reverse("programs:publication")).status_code == 200
    feed = client.get(reverse("programs:announcements"))
    assert feed.status_code == 200
    assert [item["id"] for item in feed.data["results"]] == [str(announcement.pk)]
    assert (
        client.get(reverse("programs:announcement", kwargs={"pk": announcement.pk})).status_code
        == 200
    )


def test_community_restriction_preserves_program_access_but_removes_session_listing(editor, member):
    row = publish(editor, draft(editor))
    announcement = publish(editor, draft(editor, kind="announcement"))
    CommunityRestriction.objects.create(user=member, is_suspended=True)
    response = api(member).get(reverse("programs:summary"))
    assert response.status_code == 200 and response.data["program"]["id"] == str(row.pk)
    assert response.data["community_access"] is False and response.data["upcoming_sessions"] == []
    assert (
        api(member)
        .get(reverse("programs:announcement", kwargs={"pk": announcement.pk}))
        .status_code
        == 200
    )


def test_summary_sessions_are_bounded_and_have_no_peer_identities_or_attendance_inference(
    editor, member
):
    host = user("care")
    CommunityModerator.objects.create(user=host)
    rules = publish_guidelines(
        actor=host, version=1, title="Synthetic", content="Synthetic guidelines"
    )
    GuidelineAcceptance.objects.create(
        member=member,
        guidelines=rules,
        content_sha256=rules.content_sha256,
        accepted_at=timezone.now(),
    )
    for index in range(7):
        starts = timezone.now() + timedelta(days=1, hours=index * 2)
        session, _ = create_session(
            actor=host,
            submission_id=uuid.uuid4(),
            title=f"Session {index}",
            description="Synthetic details",
            starts_at=starts,
            ends_at=starts + timedelta(hours=1),
            display_timezone="UTC",
            max_members=4,
            host_ids=[host.pk],
        )
        act_on_session(actor=host, session_id=session.pk, expected_version=1, action="schedule")
        if index == 0:
            SessionRegistration.objects.create(session=session, member=member)
            with CaptureQueriesContext(connection) as small:
                initial = api(member).get(reverse("programs:summary"))
            assert initial.status_code == 200 and len(initial.data["upcoming_sessions"]) == 1
    with CaptureQueriesContext(connection) as larger:
        response = api(member).get(reverse("programs:summary"))
    assert response.status_code == 200 and response.data["community_access"] is True
    assert len(response.data["upcoming_sessions"]) == 5
    assert response.data["upcoming_sessions"][0]["registration_status"] == "registered"
    assert len(larger) == len(small)
    assert "attended" not in str(response.data).lower()
    for entry in response.data["upcoming_sessions"]:
        assert not {"member_id", "host_ids", "registrations", "description"} & set(entry)


def test_inactive_or_staff_users_cannot_get_member_program_summary(editor):
    assert api(editor).get(reverse("programs:summary")).status_code == 403
    actor = user()
    User.objects.filter(pk=actor.pk).update(is_active=False)
    assert api(actor).get(reverse("programs:summary")).status_code == 403


def test_cached_admin_mutation_cannot_be_replayed_after_role_revocation(editor):
    key = str(uuid.uuid4())
    data = publication_data()
    response = post(editor, "staff-publications", data, key=key)
    replay = post(editor, "staff-publications", data, key=key)
    assert response.status_code == replay.status_code == 201
    assert replay["Idempotency-Replayed"] == "true"
    User.objects.filter(pk=editor.pk).update(role="care")
    assert post(editor, "staff-publications", data, key=key).status_code == 403
    assert ProgramPublication.objects.count() == 1


def test_permanent_submission_guard_survives_idempotency_snapshot_cleanup(editor):
    data = announcement_data()
    first = post(editor, "staff-announcements", data)
    IdempotencyRecord.objects.all().delete()
    second = post(editor, "staff-announcements", data)
    assert first.status_code == 201 and second.status_code == 200
    assert first.data["id"] == second.data["id"]
    assert Announcement.objects.count() == 1


@pytest.mark.parametrize(
    "changes",
    [
        {"unknown": True},
        {"overview": ""},
        {
            "services": [
                {"key": "x", "title": "A", "description": "B", "url": "http://example.test"}
            ]
        },
        {"services": [{"key": "x", "title": "A", "description": "B"}] * 2},
        {
            "services": [
                {"key": str(index), "title": "A", "description": "B"} for index in range(21)
            ]
        },
    ],
)
def test_strict_bounded_program_fields(editor, changes):
    response = post(editor, "staff-publications", publication_data(**changes))
    assert response.status_code == 400
    assert not ProgramPublication.objects.exists()


def test_naive_schedule_and_invalid_windows_are_rejected(editor):
    data = announcement_data(visible_from="2027-01-01T12:00:00")
    assert post(editor, "staff-announcements", data).status_code == 400
    data = announcement_data(
        visible_from=timezone.now(), expires_at=timezone.now() - timedelta(seconds=1)
    )
    assert post(editor, "staff-announcements", data).status_code == 400


@pytest.mark.parametrize("kind", ["publication", "announcement"])
def test_database_guards_protect_published_content_identity_and_history(editor, kind):
    row = publish(editor, draft(editor, kind=kind))
    for changes in [
        {"title": "Tampered", "version": F("version") + 1},
        {"creator": user("admin"), "version": F("version") + 1},
        {"status": "draft", "version": F("version") + 1},
    ]:
        with pytest.raises(DatabaseError), transaction.atomic():
            type(row).objects.filter(pk=row.pk).update(**changes)
    with pytest.raises(DatabaseError), transaction.atomic():
        type(row).objects.filter(pk=row.pk).delete()
    model = PublicationEvent if kind == "publication" else AnnouncementEvent
    history = model.objects.first()
    with pytest.raises(DatabaseError), transaction.atomic():
        model.objects.filter(pk=history.pk).update(
            evidence_ciphertext=encrypt_json({"tampered": True})
        )
    with pytest.raises(DatabaseError), transaction.atomic():
        model.objects.filter(pk=history.pk).delete()


def test_history_insert_must_match_current_record_version_and_state(editor):
    row = draft(editor)
    with pytest.raises(DatabaseError), transaction.atomic():
        PublicationEvent.objects.create(
            publication=row,
            actor=editor,
            action="published",
            to_status="published",
            version=2,
            evidence_ciphertext=encrypt_json({}),
        )


def test_announcement_lists_have_constant_query_counts_and_do_not_decrypt_nested_content(
    editor, member
):
    publish(editor, draft(editor, kind="announcement"))
    client = api(member)
    with CaptureQueriesContext(connection) as small:
        result = client.get(reverse("programs:announcements"))
    assert result.status_code == 200 and "body" not in result.data["results"][0]
    for _ in range(12):
        publish(editor, draft(editor, kind="announcement"))
    with CaptureQueriesContext(connection) as larger:
        result = client.get(reverse("programs:announcements"))
    assert result.status_code == 200 and len(result.data["results"]) == 13
    assert len(larger) == len(small)


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_two_editors_cannot_publish_the_same_draft_version_twice(editor):
    second_editor = user("admin")
    row = draft(editor, kind="announcement")
    barrier = Barrier(2)

    def act(actor_id):
        try:
            actor = User.objects.get(pk=actor_id)
            barrier.wait(timeout=5)
            try:
                services.act_on_content(
                    actor=actor,
                    kind="announcement",
                    content_id=row.pk,
                    expected_version=1,
                    action="publish",
                )
                return 200
            except APIException as error:
                return error.status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        result = list(pool.map(act, [editor.pk, second_editor.pk]))
    assert sorted(result) == [200, 409]
    row.refresh_from_db()
    assert row.version == 2 and row.status == "published"
    assert OutboxEvent.objects.filter(topic="programs.announcement_published").count() == 1


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_concurrent_program_publications_keep_one_current_and_do_not_regress_revisions(editor):
    second_editor = user("admin")
    first, second = draft(editor), draft(second_editor, revision=2)
    barrier = Barrier(2)

    def act(pair):
        actor_id, row_id = pair
        try:
            actor = User.objects.get(pk=actor_id)
            barrier.wait(timeout=5)
            try:
                services.act_on_content(
                    actor=actor,
                    kind="publication",
                    content_id=row_id,
                    expected_version=1,
                    action="publish",
                )
                return 200
            except APIException as error:
                return error.status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(act, [(editor.pk, first.pk), (second_editor.pk, second.pk)]))
    assert all(status in {200, 409} for status in results) and 200 in results
    assert ProgramPublication.objects.filter(is_current=True).count() == 1
    assert ProgramPublication.objects.get(is_current=True).revision == 2
