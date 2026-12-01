import re
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import patch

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
from community_sessions import services
from community_sessions.models import (
    CommunitySession,
    RegistrationEvent,
    SessionEvent,
    SessionRegistration,
    SessionReminder,
)
from core.crypto import encrypt_json
from core.models import AuditEvent, OutboxEvent
from enrollment.models import Enrollment, EnrollmentQuestionnaire

pytestmark = pytest.mark.django_db


def user(role=User.Role.MEMBER):
    return User.objects.create_user(
        email=f"{uuid.uuid4()}@example.test",
        password="Synthetic-test-password-384!",
        role=role,
        email_verified_at=timezone.now(),
    )


@pytest.fixture
def moderator():
    actor = user(User.Role.CARE)
    CommunityModerator.objects.create(user=actor)
    return actor


@pytest.fixture
def guidelines(moderator):
    return publish_guidelines(
        actor=moderator,
        version=1,
        title="Synthetic guidelines",
        content="Synthetic policy fixture only.",
    )


@pytest.fixture
def make_member(guidelines):
    form = EnrollmentQuestionnaire.objects.create(
        version=1,
        title="Synthetic",
        questions=[{"key": "test", "label": "Synthetic", "type": "boolean"}],
        published_at=timezone.now(),
        is_current=True,
    )

    def create():
        actor = user()
        Enrollment.objects.create(
            member=actor,
            questionnaire=form,
            status="approved",
            submitted_at=timezone.now(),
            approved_at=timezone.now(),
            answers_ciphertext=encrypt_json({}),
        )
        GuidelineAcceptance.objects.create(
            member=actor,
            guidelines=guidelines,
            content_sha256=guidelines.content_sha256,
            accepted_at=timezone.now(),
        )
        return actor

    return create


def body(moderator, **changes):
    start = timezone.now() + timedelta(hours=2)
    return {
        "submission_id": uuid.uuid4(),
        "title": "Synthetic session",
        "description": "Synthetic description",
        "starts_at": start,
        "ends_at": start + timedelta(hours=1),
        "display_timezone": "America/New_York",
        "max_members": 2,
        "host_ids": [moderator.pk],
        **changes,
    }


def create(moderator, **changes):
    row, _ = services.create_session(actor=moderator, **body(moderator, **changes))
    return row


def schedule(moderator, **changes):
    row = create(moderator, **changes)
    return services.act_on_session(
        actor=moderator, session_id=row.pk, expected_version=1, action="schedule"
    )


def api(actor):
    client = APIClient()
    client.force_authenticate(actor)
    return client


def write(client, name, kwargs, data, key=None):
    return client.post(
        reverse(name, kwargs=kwargs),
        data,
        format="json",
        HTTP_IDEMPOTENCY_KEY=key or str(uuid.uuid4()),
    )


def test_creation_deduplicates_permanent_submission_and_rejects_changed_intent(moderator):
    data = body(moderator)
    first, created = services.create_session(actor=moderator, **data)
    second, repeated = services.create_session(actor=moderator, **data)
    assert first.pk == second.pk and created and not repeated
    with pytest.raises(APIException) as error:
        services.create_session(actor=moderator, **{**data, "title": "Different"})
    assert error.value.status_code == 409
    assert CommunitySession.objects.count() == SessionEvent.objects.count() == 1


@pytest.mark.parametrize("media_mode", ["audio", "video"])
def test_session_title_limit_at_create_and_update(moderator, media_mode):
    title = "Postpartum Support Group"
    client = api(moderator)
    data = body(moderator, media_mode=media_mode, title=title)
    rejected = write(client, "community_sessions:staff-list", {}, {**data, "title": title + "!"})
    assert rejected.status_code == 400
    assert "title" in rejected.data
    accepted = write(client, "community_sessions:staff-list", {}, data)
    assert accepted.status_code == 201
    assert accepted.data["title"] == title

    row = CommunitySession.objects.get(pk=accepted.data["id"])
    changes = {key: value for key, value in data.items() if key != "submission_id"}
    with pytest.raises(APIException, match="24 characters"):
        services.act_on_session(
            actor=moderator,
            session_id=row.pk,
            expected_version=row.version,
            action="update",
            changes={**changes, "title": title + "!"},
        )
    # Older records may keep their title while other scheduling fields are edited.
    legacy = "Preparing for Birth and the First Weeks Home Together"
    with patch("community_sessions.services.SESSION_TITLE_LIMIT", 200):
        row = create(moderator, media_mode=media_mode, title=legacy)
    edited = services.act_on_session(
        actor=moderator,
        session_id=row.pk,
        expected_version=row.version,
        action="update",
        changes={**changes, "title": legacy, "max_members": 3},
    )
    assert edited.title == legacy and edited.max_members == 3


def test_moderator_grant_is_required_even_for_admin(moderator):
    admin = user(User.Role.ADMIN)
    with pytest.raises(APIException) as error:
        services.create_session(actor=admin, **body(moderator))
    assert error.value.status_code == 403
    invalid = user(User.Role.CARE)
    with pytest.raises(APIException):
        services.create_session(actor=moderator, **body(moderator, host_ids=[invalid.pk]))


def test_scheduled_host_overlap_conflicts_and_adjacent_sessions_are_allowed(moderator):
    first = schedule(moderator)
    overlapping = create(
        moderator,
        starts_at=first.starts_at + timedelta(minutes=20),
        ends_at=first.ends_at + timedelta(minutes=20),
    )
    with pytest.raises(APIException) as error:
        services.act_on_session(
            actor=moderator, session_id=overlapping.pk, expected_version=1, action="schedule"
        )
    assert error.value.status_code == 409
    adjacent = create(
        moderator, starts_at=first.ends_at, ends_at=first.ends_at + timedelta(hours=1)
    )
    assert (
        services.act_on_session(
            actor=moderator, session_id=adjacent.pk, expected_version=1, action="schedule"
        ).status
        == "scheduled"
    )


def test_registration_capacity_cancel_rejoin_and_removal(moderator, make_member):
    session = schedule(moderator, max_members=1)
    first, second = make_member(), make_member()
    row = services.registration_action(
        actor=first, session_id=session.pk, expected_version=0, action="register"
    )
    repeat = services.registration_action(
        actor=first, session_id=session.pk, expected_version=0, action="register"
    )
    assert repeat.pk == row.pk and RegistrationEvent.objects.count() == 1
    with pytest.raises(APIException):
        services.registration_action(
            actor=second, session_id=session.pk, expected_version=0, action="register"
        )
    services.registration_action(
        actor=first, session_id=session.pk, expected_version=1, action="cancel"
    )
    other = services.registration_action(
        actor=second, session_id=session.pk, expected_version=0, action="register"
    )
    services.moderate_registration(
        actor=moderator,
        session_id=session.pk,
        registration_id=other.pk,
        expected_version=1,
        action="remove",
        note="Synthetic moderation",
    )
    with pytest.raises(APIException) as error:
        services.registration_action(
            actor=second, session_id=session.pk, expected_version=2, action="register"
        )
    assert error.value.status_code == 403
    services.moderate_registration(
        actor=moderator,
        session_id=session.pk,
        registration_id=other.pk,
        expected_version=2,
        action="reinstate",
        note="Synthetic reinstatement",
    )
    assert (
        services.registration_action(
            actor=second, session_id=session.pk, expected_version=3, action="register"
        ).version
        == 4
    )


def test_current_eligibility_and_suspension_apply_to_cached_replays(moderator, make_member):
    member = make_member()
    session = schedule(moderator)
    key = str(uuid.uuid4())
    route = "community_sessions:registration"
    data = {"action": "register", "expected_version": 0}
    assert write(api(member), route, {"pk": session.pk}, data, key).status_code == 200
    CommunityRestriction.objects.create(user=member, is_suspended=True)
    assert write(api(member), route, {"pk": session.pk}, data, key).status_code == 403
    assert api(member).get(reverse("community_sessions:list")).status_code == 403
    new_member = user()
    response = api(new_member).get(reverse("community_sessions:list"))
    assert response.status_code == 200
    assert [item["id"] for item in response.data["results"]] == [str(session.pk)]


def test_session_lifecycle_is_versioned_host_only_and_time_bounded(moderator):
    session = schedule(moderator)
    stranger = user(User.Role.CARE)
    CommunityModerator.objects.create(user=stranger)
    with pytest.raises(APIException):
        services.act_on_session(
            actor=moderator, session_id=session.pk, expected_version=2, action="start"
        )
    with patch(
        "community_sessions.services.timezone.now",
        return_value=session.starts_at + timedelta(minutes=1),
    ):
        with pytest.raises(APIException) as error:
            services.act_on_session(
                actor=stranger, session_id=session.pk, expected_version=2, action="start"
            )
        assert error.value.status_code == 403
        session = services.act_on_session(
            actor=moderator, session_id=session.pk, expected_version=2, action="start"
        )
    with pytest.raises(APIException) as error:
        services.act_on_session(
            actor=moderator, session_id=session.pk, expected_version=2, action="complete"
        )
    assert error.value.status_code == 409
    assert (
        services.act_on_session(
            actor=moderator, session_id=session.pk, expected_version=3, action="complete"
        ).status
        == "completed"
    )


def test_members_never_receive_roster_or_host_private_notes(moderator, make_member):
    member = make_member()
    session = schedule(moderator)
    services.registration_action(
        actor=member, session_id=session.pk, expected_version=0, action="register"
    )
    response = api(member).get(reverse("community_sessions:detail", kwargs={"pk": session.pk}))
    assert response.status_code == 200
    assert "host_ids" not in response.data and "member_id" not in str(response.data)
    assert response.data["registration_status"] == "registered"
    assert (
        api(member)
        .get(reverse("community_sessions:staff-registrations", kwargs={"pk": session.pk}))
        .status_code
        == 403
    )
    response = api(moderator).get(
        reverse("community_sessions:staff-registrations", kwargs={"pk": session.pk})
    )
    assert response.data["results"][0]["member_id"] == str(member.pk)


def test_member_revision_tracks_publication_start_and_expiry_without_a_list_audit(
    moderator, make_member
):
    member = make_member()
    client = api(member)
    url = reverse("community_sessions:revision")

    def revision():
        response = client.get(url)
        assert response.status_code == 200
        assert {"private", "no-store"} <= {
            value.strip() for value in response.headers["Cache-Control"].split(",")
        }
        assert set(response.data) == {"audio", "video"}
        assert all(re.fullmatch(r"[0-9a-f]{64}", digest) for digest in response.data.values())
        assert not AuditEvent.objects.filter(actor=member).exists()
        return response.data

    empty = revision()
    draft = create(moderator)
    assert revision() == empty

    scheduled = services.act_on_session(
        actor=moderator, session_id=draft.pk, expected_version=draft.version, action="schedule"
    )
    scheduled_revision = revision()
    assert scheduled_revision["audio"] != empty["audio"]
    assert scheduled_revision["video"] == empty["video"]
    assert revision() == scheduled_revision

    with patch("community_sessions.services.timezone.now", return_value=scheduled.starts_at):
        services.act_on_session(
            actor=moderator,
            session_id=scheduled.pk,
            expected_version=scheduled.version,
            action="start",
        )
        live_revision = revision()
        assert live_revision["audio"] != scheduled_revision["audio"]
        assert live_revision["video"] == scheduled_revision["video"]

    # An expired row disappears from the member directory before a worker completes it.
    with patch("community_sessions.services.timezone.now", return_value=scheduled.ends_at):
        assert revision() == empty


def test_session_revisions_allow_new_members_and_hide_suspended_access(moderator, make_member):
    allowed = make_member()
    new_member = user()
    audio = schedule(moderator)
    schedule(
        moderator,
        starts_at=audio.ends_at,
        ends_at=audio.ends_at + timedelta(hours=1),
        media_mode=CommunitySession.MediaMode.VIDEO,
    )
    url = reverse("community_sessions:revision")
    assert APIClient().get(url).status_code == 401

    all_response = api(allowed).get(url)
    assert all_response.status_code == 200
    assert all_response.data["audio"] and all_response.data["video"]
    new_member_response = api(new_member).get(url)
    assert new_member_response.status_code == 200
    assert new_member_response.data == all_response.data

    CommunityRestriction.objects.create(user=allowed, is_suspended=True)
    suspended = api(allowed).get(url)
    assert suspended.status_code == 200
    assert suspended.data == {"audio": None, "video": None}


def test_schedule_and_roster_queries_stay_constant_as_rows_grow(moderator, make_member):
    member = make_member()
    start = timezone.now() + timedelta(hours=2)
    for number in range(8):
        schedule(
            moderator,
            starts_at=start + timedelta(hours=number),
            ends_at=start + timedelta(hours=number + 1),
        )
    client = api(member)
    with CaptureQueriesContext(connection) as small:
        response = client.get(reverse("community_sessions:list"), {"page_size": 1})
    assert response.status_code == 200
    with CaptureQueriesContext(connection) as large:
        response = client.get(reverse("community_sessions:list"), {"page_size": 8})
    assert len(response.data["results"]) == 8
    assert len(small) == len(large)
    assert not any(
        '"description_ciphertext"' in query["sql"].split(" FROM ")[0]
        for query in large.captured_queries
        if "SELECT" in query["sql"] and "communitysession" in query["sql"]
    )


def test_reminders_are_invalidated_on_reschedule_cancel_and_member_cancel(moderator, make_member):
    member = make_member()
    session = schedule(moderator)
    services.registration_action(
        actor=member, session_id=session.pk, expected_version=0, action="register"
    )
    old = SessionReminder.objects.get()
    replacement = body(
        moderator,
        starts_at=session.starts_at + timedelta(hours=1),
        ends_at=session.ends_at + timedelta(hours=1),
    )
    replacement.pop("submission_id")
    session = services.act_on_session(
        actor=moderator,
        session_id=session.pk,
        expected_version=2,
        action="update",
        changes=replacement,
    )
    old.refresh_from_db()
    assert old.is_cancelled
    assert (
        SessionReminder.objects.filter(is_cancelled=False, schedule_version=session.version).count()
        == 1
    )
    services.registration_action(
        actor=member, session_id=session.pk, expected_version=1, action="cancel"
    )
    assert not SessionReminder.objects.filter(is_cancelled=False).exists()


def test_due_reminder_enqueue_is_repeat_safe_and_obsolete_generation_never_queues(
    moderator, make_member
):
    member = make_member()
    session = schedule(moderator)
    services.registration_action(
        actor=member, session_id=session.pk, expected_version=0, action="register"
    )
    reminder = SessionReminder.objects.get()
    with patch(
        "community_sessions.services.timezone.now",
        return_value=reminder.due_at + timedelta(seconds=1),
    ):
        assert services.enqueue_due_reminders() == 1
        assert services.enqueue_due_reminders() == 0
    assert OutboxEvent.objects.filter(topic="community.session_reminder_due").count() == 1


def test_immutable_history_and_registration_owner_are_guarded_in_database(moderator, make_member):
    member = make_member()
    session = schedule(moderator)
    row = services.registration_action(
        actor=member, session_id=session.pk, expected_version=0, action="register"
    )
    with pytest.raises(DatabaseError), transaction.atomic():
        RegistrationEvent.objects.update(action="changed")
    with pytest.raises(DatabaseError), transaction.atomic():
        SessionEvent.objects.update(action="changed")
    with pytest.raises(DatabaseError), transaction.atomic():
        SessionRegistration.objects.filter(pk=row.pk).update(member=moderator, version=2)


def test_expired_sessions_end_in_bounded_repeat_safe_batches(moderator):
    session = schedule(moderator)
    with patch(
        "community_sessions.services.timezone.now",
        return_value=session.ends_at + timedelta(seconds=1),
    ):
        assert services.expire_due_sessions(limit=1) == 1
        assert services.expire_due_sessions(limit=1) == 0
    session.refresh_from_db()
    assert session.status == "completed" and session.version == 3


def test_report_target_requires_own_registration(moderator, make_member):
    first, second = make_member(), make_member()
    session = schedule(moderator)
    assert services.can_report_session(first, session.pk) is False
    services.registration_action(
        actor=first, session_id=session.pk, expected_version=0, action="register"
    )
    assert services.can_report_session(first, session.pk)
    assert not services.can_report_session(second, session.pk)


def test_mine_view_counts_all_reserved_places_not_only_own(moderator, make_member):
    first, second = make_member(), make_member()
    session = schedule(moderator, max_members=2)
    for actor in (first, second):
        services.registration_action(
            actor=actor, session_id=session.pk, expected_version=0, action="register"
        )
    response = api(first).get(reverse("community_sessions:list"), {"scope": "mine"})
    assert response.status_code == 200
    assert response.data["results"][0]["registered_count"] == 2


def test_api_creation_replay_and_revoked_moderator_access(moderator):
    data = body(moderator)
    data = {
        key: [str(item) for item in value]
        if key == "host_ids"
        else str(value)
        if key == "submission_id"
        else value.isoformat()
        if key in {"starts_at", "ends_at"}
        else value
        for key, value in data.items()
    }
    client = api(moderator)
    key = str(uuid.uuid4())
    first = write(client, "community_sessions:staff-list", {}, data, key)
    replay = write(client, "community_sessions:staff-list", {}, data, key)
    assert first.status_code == replay.status_code == 201
    assert first.data == replay.data
    assert replay["Idempotency-Replayed"] == "true"
    repeated = write(client, "community_sessions:staff-list", {}, data)
    assert repeated.status_code == 200 and repeated.data["id"] == first.data["id"]
    assert CommunitySession.objects.count() == 1
    CommunityModerator.objects.filter(user=moderator).update(
        is_active=False, version=F("version") + 1
    )
    assert write(client, "community_sessions:staff-list", {}, data, key).status_code == 403


def test_stale_cancel_does_not_undo_later_rejoin(moderator, make_member):
    actor = make_member()
    session = schedule(moderator)
    services.registration_action(
        actor=actor, session_id=session.pk, expected_version=0, action="register"
    )
    services.registration_action(
        actor=actor, session_id=session.pk, expected_version=1, action="cancel"
    )
    services.registration_action(
        actor=actor, session_id=session.pk, expected_version=2, action="register"
    )
    with pytest.raises(APIException) as error:
        services.registration_action(
            actor=actor, session_id=session.pk, expected_version=1, action="cancel"
        )
    assert error.value.status_code == 409
    assert SessionRegistration.objects.get().status == "registered"


def test_reminder_delivery_rechecks_current_eligibility_and_registration_generation(
    moderator, make_member
):
    actor = make_member()
    session = schedule(moderator)
    services.registration_action(
        actor=actor, session_id=session.pk, expected_version=0, action="register"
    )
    reminder = SessionReminder.objects.get()
    with patch(
        "community_sessions.services.timezone.now",
        return_value=reminder.due_at + timedelta(seconds=1),
    ):
        services.enqueue_due_reminders()
        assert services.reminder_still_valid(reminder.pk)
        CommunityRestriction.objects.create(user=actor, is_suspended=True)
        assert not services.reminder_still_valid(reminder.pk)


def test_explicit_offsets_disambiguate_identical_wall_clock_times(moderator):
    from community_sessions.serializers import SessionFieldsSerializer

    data = body(moderator)
    data.pop("submission_id")
    data.update(
        starts_at="2030-11-03T01:30:00-04:00",
        ends_at="2030-11-03T01:30:00-05:00",
        host_ids=[str(moderator.pk)],
    )
    serializer = SessionFieldsSerializer(data=data)
    assert serializer.is_valid(), serializer.errors
    assert serializer.validated_data["ends_at"] - serializer.validated_data[
        "starts_at"
    ] == timedelta(hours=1)


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_two_overlapping_sessions_for_same_facilitator_have_one_scheduling_winner(moderator):
    start = timezone.now() + timedelta(hours=2)
    sessions = [
        create(moderator, starts_at=start, ends_at=start + timedelta(hours=1)) for _ in range(2)
    ]
    barrier = Barrier(2)

    def worker(session_id):
        try:
            actor = User.objects.get(pk=moderator.pk)
            barrier.wait(timeout=5)
            try:
                services.act_on_session(
                    actor=actor, session_id=session_id, expected_version=1, action="schedule"
                )
                return 200
            except APIException as error:
                return error.status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        statuses = list(executor.map(worker, [row.pk for row in sessions]))
    assert sorted(statuses) == [200, 409]
    assert CommunitySession.objects.filter(status="scheduled").count() == 1


@pytest.mark.parametrize(
    "field,value",
    [("display_timezone", "Not/AZone"), ("starts_at", "2026-11-08T09:00:00"), ("max_members", 101)],
)
def test_api_rejects_invalid_zone_ambiguous_time_and_capacity(moderator, field, value):
    data = body(moderator)
    data = {
        key: (
            [str(item) for item in val]
            if key == "host_ids"
            else str(val)
            if key == "submission_id"
            else val.isoformat()
            if key in {"starts_at", "ends_at"}
            else val
        )
        for key, val in data.items()
    }
    data[field] = value
    response = write(api(moderator), "community_sessions:staff-list", {}, data)
    assert response.status_code == 400, response.data


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_simultaneous_registrations_do_not_oversubscribe(moderator, make_member):
    session = schedule(moderator, max_members=1)
    members = [make_member(), make_member()]
    barrier = Barrier(2)

    def worker(member_id):
        try:
            actor = User.objects.get(pk=member_id)
            barrier.wait(timeout=5)
            try:
                services.registration_action(
                    actor=actor, session_id=session.pk, expected_version=0, action="register"
                )
                return 200
            except APIException as error:
                return error.status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        statuses = list(executor.map(worker, [member.pk for member in members]))
    assert sorted(statuses) == [200, 409]
    assert SessionRegistration.objects.filter(status="registered").count() == 1


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_same_version_lifecycle_race_has_one_winner(moderator):
    session = create(moderator)
    barrier = Barrier(2)

    def worker(_):
        try:
            actor = User.objects.get(pk=moderator.pk)
            barrier.wait(timeout=5)
            try:
                services.act_on_session(
                    actor=actor, session_id=session.pk, expected_version=1, action="schedule"
                )
                return 200
            except APIException as error:
                return error.status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        statuses = list(executor.map(worker, range(2)))
    assert sorted(statuses) == [200, 409]
    assert SessionEvent.objects.filter(session=session).count() == 2
