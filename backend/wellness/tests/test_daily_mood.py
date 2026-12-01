"""Personal diary behavior uses isolated synthetic accounts, not clinical approval."""

import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from threading import Barrier
from unittest.mock import patch

import pytest
from django.db import DatabaseError, close_old_connections, transaction
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import CareAssignment, User
from core.crypto import decrypt_json, encrypt_json
from core.models import AuditEvent, IdempotencyRecord, OutboxEvent
from crisis.models import Concern
from notifications.models import Notification
from wellness import daily_mood_services as services
from wellness.daily_mood_models import DailyMood, DailyMoodSubmission
from wellness.models import CheckIn, CheckInTemplate

pytestmark = pytest.mark.django_db(transaction=True)
TODAY = reverse("wellness:daily-mood-today")
HISTORY = reverse("wellness:daily-mood-history")


def actor(role="member"):
    return User.objects.create_user(
        email=f"personal-mood-{uuid.uuid4()}@example.test",
        role=role,
        email_verified_at=timezone.now(),
    )


def api(user=None):
    client = APIClient()
    if user is not None:
        client.force_authenticate(user)
    return client


def body(**changes):
    return {
        "submission_id": str(uuid.uuid4()),
        "day": timezone.now().date().isoformat(),
        "offset_minutes": 0,
        "mood": "happy",
        "expected_version": 0,
        **changes,
    }


def put(client, payload, *, key=None):
    return client.put(TODAY, payload, format="json", HTTP_IDEMPOTENCY_KEY=key or str(uuid.uuid4()))


def history(client, *, start=None, end=None, route=HISTORY):
    start = start or timezone.now().date()
    return client.get(
        route, {"start": start.isoformat(), "end": (end or start + timedelta(days=1)).isoformat()}
    )


def test_personal_check_in_needs_no_template_and_does_not_change_clinical_guards():
    member = actor()
    assert api().get(TODAY, {"offset_minutes": 0}).status_code == 401
    empty = api(member).get(TODAY, {"offset_minutes": 0})
    assert empty.status_code == 200 and empty.data["record"] is None
    assert empty.data["day"] == timezone.now().date().isoformat()
    assert api(member).get(reverse("wellness:template")).status_code == 404
    assert not CheckInTemplate.objects.exists()
    assert put(api(actor("admin")), body()).status_code == 403


@pytest.mark.parametrize("mood", DailyMood.Mood.values)
def test_six_personal_moods_save_privately_without_clinical_or_notification_effects(mood):
    member = actor()
    request = body(mood=mood)
    response = put(api(member), request)
    assert response.status_code == 201
    value = response.data["record"]
    assert value["mood"] == mood and value["day"] == request["day"] and value["version"] == 1
    assert set(value) == {
        "id",
        "day",
        "offset_minutes",
        "mood",
        "version",
        "created_at",
        "updated_at",
    }
    row = DailyMood.objects.get()
    receipt = DailyMoodSubmission.objects.get()
    assert decrypt_json(row.mood_ciphertext) == {"mood": mood}
    assert decrypt_json(receipt.response_ciphertext) == response.data
    assert '"mood"' not in row.mood_ciphertext and '"mood"' not in receipt.response_ciphertext
    assert api(member).get(TODAY, {"offset_minutes": 0}).data["record"] == value
    assert history(api(member)).data == {"results": [value]}
    assert not CheckIn.objects.exists() and not Concern.objects.exists()
    assert not Notification.objects.exists() and not OutboxEvent.objects.exists()
    audit = AuditEvent.objects.get(action="wellness.daily_mood.saved")
    assert audit.metadata == {"version": 1}


def test_same_day_version_update_and_permanent_original_receipt_do_not_overwrite_later_mood():
    member = actor()
    client = api(member)
    first_body = body(mood="calm")
    first = put(client, first_body)
    updated = put(client, body(mood="worried", expected_version=1))
    assert updated.status_code == 200 and updated.data["record"]["version"] == 2
    assert updated.data["record"]["id"] == first.data["record"]["id"]
    assert put(client, body(mood="sad", expected_version=1)).status_code == 409
    # The permanent receipt remains after the short-lived generic replay cache.
    IdempotencyRecord.objects.all().delete()
    replay = put(client, first_body)
    assert replay.status_code == 201 and replay.data == first.data
    assert api(member).get(TODAY, {"offset_minutes": 0}).data["record"] == updated.data["record"]
    assert put(client, {**first_body, "mood": "happy"}).status_code == 409
    assert DailyMood.objects.count() == 1 and DailyMoodSubmission.objects.count() == 2
    assert AuditEvent.objects.filter(action="wellness.daily_mood.saved").count() == 2


def test_member_isolation_includes_reused_submission_id_and_input_identity_rejection():
    member, other = actor(), actor()
    payload = body()
    saved = put(api(member), payload)
    assert history(api(other)).data == {"results": []}
    assert api(other).get(TODAY, {"offset_minutes": 0}).data["record"] is None
    own_other = put(api(other), payload)
    assert (
        own_other.status_code == 201
        and own_other.data["record"]["id"] != saved.data["record"]["id"]
    )
    assert put(api(member), body(member_id=str(other.pk))).status_code == 400
    assert history(api(member)).data["results"] == [saved.data["record"]]


def test_expired_generic_cache_still_present_replays_original_receipt_with_same_key():
    member = actor()
    client = api(member)
    key = str(uuid.uuid4())
    payload = body(mood="calm", submission_id=key)
    original = put(client, payload, key=key)
    newer = put(client, body(mood="worried", expected_version=1))
    assert original.status_code == 201 and newer.status_code == 200
    IdempotencyRecord.objects.filter(actor=member).update(
        expires_at=timezone.now() - timedelta(seconds=1)
    )
    assert IdempotencyRecord.objects.filter(actor=member).count() == 2
    with patch(
        "wellness.daily_mood_services.timezone.now", return_value=timezone.now() + timedelta(days=2)
    ):
        replay = put(client, payload, key=key)
        assert replay.status_code == 201 and replay.data == original.data
        assert replay["Idempotency-Replayed"] == "true"
        assert put(client, {**payload, "mood": "happy"}, key=key).status_code == 409
    record = DailyMood.objects.get()
    assert record.version == 2 and decrypt_json(record.mood_ciphertext) == {"mood": "worried"}
    assert DailyMoodSubmission.objects.count() == 2
    assert AuditEvent.objects.filter(action="wellness.daily_mood.saved").count() == 2
    # Opt-in replay still rechecks the account instead of trusting old auth.
    User.objects.filter(pk=member.pk).update(is_active=False)
    assert put(client, payload, key=key).status_code == 403


def test_offset_and_midnight_contract_replays_old_acceptance_before_checking_new_today():
    member = actor()
    client = api(member)
    before = datetime(2026, 11, 20, 22, 59, tzinfo=UTC)
    after = before + timedelta(minutes=2)
    with patch("wellness.daily_mood_services.timezone.now", return_value=before):
        day = client.get(TODAY, {"offset_minutes": 60}).data["day"]
        assert day == "2026-11-20"
        payload = body(day=day, offset_minutes=60)
        saved = put(client, payload)
        assert saved.status_code == 201
    with patch("wellness.daily_mood_services.timezone.now", return_value=after):
        today = client.get(TODAY, {"offset_minutes": 60})
        assert today.data["day"] == "2026-11-21" and today.data["record"] is None
        replay = put(client, payload)
        assert replay.status_code == 201 and replay.data == saved.data
        assert put(client, {**payload, "submission_id": str(uuid.uuid4())}).status_code == 409
        assert put(client, body(day="2026-11-21", offset_minutes=60)).status_code == 201
    assert DailyMood.objects.count() == 2


@pytest.mark.parametrize(
    "change",
    [
        {"mood": "diagnosis"},
        {"mood": "Happy"},
        {"expected_version": True},
        {"expected_version": "0"},
        {"offset_minutes": 1.5},
        {"offset_minutes": 841},
        {"offset_minutes": -841},
        {"day": "20261120"},
        {"day": "2026-02-30"},
        {"created_at": "2026-11-20T00:00:00Z"},
        {"flagged_for_review": True},
    ],
)
def test_unrecognized_or_clinical_write_fields_and_coercions_are_rejected(change):
    response = put(api(actor()), body(**change))
    assert response.status_code == 400
    assert not DailyMood.objects.exists() and not DailyMoodSubmission.objects.exists()


def test_query_bounds_missing_timezone_and_repeated_values_are_rejected():
    client = api(actor())
    for path in (
        TODAY,
        TODAY + "?offset_minutes=841",
        TODAY + "?offset_minutes=0&offset_minutes=60",
    ):
        assert client.get(path).status_code == 400
    for query in (
        {"start": "2026-11-20", "end": "2026-11-20"},
        {"start": "2026-10-01", "end": "2026-11-20"},
        {"start": "2026-11-20", "end": "2026-11-21", "offset_minutes": 0},
    ):
        assert client.get(HISTORY, query).status_code == 400
    assert put(client, body(), key="bad").status_code == 400


def test_staff_reads_today_in_members_last_saved_offset_and_requires_current_assignment():
    member, care, administrator, unrelated = actor(), actor("care"), actor("admin"), actor("care")
    assignment = CareAssignment.objects.create(staff=care, member=member)
    route = reverse("wellness:staff-daily-mood-today", args=[member.pk])
    staff_history = reverse("wellness:staff-daily-mood-history", args=[member.pk])
    assert api(care).get(route).data == {"day": None, "offset_minutes": None, "record": None}
    moment = datetime(2026, 11, 20, 23, 30, tzinfo=UTC)
    with patch("wellness.daily_mood_services.timezone.now", return_value=moment):
        saved = put(api(member), body(day="2026-11-21", offset_minutes=120, mood="okay"))
        assert saved.status_code == 201
        response = api(care).get(route)
        assert response.data == {
            "day": "2026-11-21",
            "offset_minutes": 120,
            "record": saved.data["record"],
        }
        assert api(care).get(route, {"offset_minutes": 0}).status_code == 400
        assert history(api(care), start=date(2026, 11, 21), route=staff_history).data[
            "results"
        ] == [saved.data["record"]]
    for user in (administrator, unrelated):
        assert api(user).get(route).status_code == 404
        assert history(api(user), route=staff_history).status_code == 404
    assert api(member).get(route).status_code == 403
    CareAssignment.objects.filter(pk=assignment.pk).update(is_active=False)
    assert api(care).get(route).status_code == 404
    assert history(api(care), route=staff_history).status_code == 404


def test_last_known_timezone_does_not_present_yesterdays_mood_as_today():
    member, care = actor(), actor("care")
    CareAssignment.objects.create(staff=care, member=member)
    with patch(
        "wellness.daily_mood_services.timezone.now",
        return_value=datetime(2026, 11, 20, 10, tzinfo=UTC),
    ):
        assert put(api(member), body(day="2026-11-20", offset_minutes=60)).status_code == 201
    with patch(
        "wellness.daily_mood_services.timezone.now",
        return_value=datetime(2026, 11, 21, 10, tzinfo=UTC),
    ):
        result = api(care).get(reverse("wellness:staff-daily-mood-today", args=[member.pk]))
        assert result.data == {"day": "2026-11-21", "offset_minutes": 60, "record": None}


def test_database_identity_version_and_permanent_receipt_guards_hold():
    member = actor()
    assert put(api(member), body()).status_code == 201
    record, receipt = DailyMood.objects.get(), DailyMoodSubmission.objects.get()
    for action in (
        lambda: DailyMood.objects.filter(pk=record.pk).update(
            day=record.day - timedelta(days=1), version=2
        ),
        lambda: DailyMood.objects.filter(pk=record.pk).update(version=3),
        lambda: DailyMood.objects.filter(pk=record.pk).delete(),
        lambda: DailyMoodSubmission.objects.filter(pk=receipt.pk).update(
            payload_digest="replacement"
        ),
        lambda: DailyMoodSubmission.objects.filter(pk=receipt.pk).delete(),
    ):
        with pytest.raises(DatabaseError), transaction.atomic():
            action()
    record.refresh_from_db()
    assert record.version == 1


@pytest.mark.parametrize("same_submission", [False, True])
def test_parallel_first_saves_serialize_by_member_and_do_not_lose_or_duplicate_updates(
    same_submission,
):
    member = actor()
    gate = Barrier(2)
    submission = uuid.uuid4()
    day = timezone.now().date()

    def worker(index):
        close_old_connections()
        try:
            current = User.objects.get(pk=member.pk)
            gate.wait(timeout=10)
            result, status = services.save_daily_mood(
                actor=current,
                submission_id=submission if same_submission else uuid.uuid4(),
                day=day,
                mood="calm",
                expected_version=0,
                offset_minutes=0,
            )
            return status, result["record"]["id"]
        except services.DailyMoodConflict:
            return 409, None
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(worker, range(2)))
    assert sorted(status for status, _ in results) == (
        [201, 201] if same_submission else [201, 409]
    )
    assert DailyMood.objects.count() == 1 and DailyMoodSubmission.objects.count() == 1
    assert DailyMood.objects.get().version == 1


def test_history_is_start_inclusive_end_exclusive_and_bounded_to_personal_days():
    member, other = actor(), actor()
    start = date(2026, 10, 1)
    for owner in (member, other):
        for index in range(32):
            DailyMood.objects.create(
                member=owner,
                day=start + timedelta(days=index),
                offset_minutes=0,
                mood_ciphertext=encrypt_json({"mood": "happy"}),
            )
    response = history(api(member), start=start, end=start + timedelta(days=31))
    assert response.status_code == 200 and len(response.data["results"]) == 31
    assert response.data["results"][0]["day"] == start.isoformat()
    assert response.data["results"][-1]["day"] == (start + timedelta(days=30)).isoformat()
    assert not set(row["id"] for row in response.data["results"]) & set(
        str(pk) for pk in DailyMood.objects.filter(member=other).values_list("pk", flat=True)
    )


def test_parallel_same_day_updates_reject_the_stale_version_instead_of_overwriting():
    member = actor()
    first = put(api(member), body())
    assert first.status_code == 201
    gate = Barrier(2)

    def worker(mood):
        close_old_connections()
        try:
            current = User.objects.get(pk=member.pk)
            gate.wait(timeout=10)
            _, status = services.save_daily_mood(
                actor=current,
                submission_id=uuid.uuid4(),
                day=timezone.now().date(),
                mood=mood,
                expected_version=1,
                offset_minutes=0,
            )
            return status
        except services.DailyMoodConflict:
            return 409
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(worker, ["calm", "worried"]))
    assert sorted(results) == [200, 409]
    row = DailyMood.objects.get()
    assert row.version == 2 and decrypt_json(row.mood_ciphertext)["mood"] in {"calm", "worried"}
    assert DailyMoodSubmission.objects.count() == 2
