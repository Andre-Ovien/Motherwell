"""No scores, triage, automatic concerns, or notifications belong to this flow."""

import hmac
from datetime import date, timedelta

from cryptography.fernet import InvalidToken
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, NotFound, PermissionDenied, ValidationError

from accounts.models import User
from core.audit import record_event
from core.crypto import decrypt_json, encrypt_json, fingerprint_json

from .daily_mood_models import DailyMood, DailyMoodSubmission

STAFF_ROLES = (User.Role.CARE, User.Role.CLINICAL, User.Role.ADMIN)


class DailyMoodConflict(APIException):
    status_code = 409
    default_detail = "The daily mood changed. Refresh it before saving."
    default_code = "daily_mood_conflict"


class DailyMoodUnavailable(APIException):
    status_code = 503
    default_detail = "Daily moods are temporarily unavailable."
    default_code = "daily_mood_unavailable"


def local_day(offset_minutes, *, at=None):
    return ((at or timezone.now()) + timedelta(minutes=offset_minutes)).date()


def mood_data(record):
    try:
        value = decrypt_json(record.mood_ciphertext)["mood"]
        if value not in DailyMood.Mood.values:
            raise ValueError()
    except (InvalidToken, ValueError, KeyError, TypeError):
        raise DailyMoodUnavailable() from None
    return {
        "id": str(record.pk),
        "day": record.day.isoformat(),
        "offset_minutes": record.offset_minutes,
        "mood": value,
        "version": record.version,
        "created_at": record.created_at.isoformat(),
        "updated_at": record.updated_at.isoformat(),
    }


def _member(actor):
    if not User.objects.filter(
        pk=actor.pk, role=User.Role.MEMBER, is_active=True, email_verified_at__isnull=False
    ).exists():
        raise PermissionDenied("An active verified member account is required.")


def _assigned_member(actor, member_id):
    if not User.objects.filter(
        pk=actor.pk, role__in=STAFF_ROLES, is_active=True, email_verified_at__isnull=False
    ).exists():
        raise PermissionDenied("Current care-team access is required.")
    member = (
        User.objects.filter(
            pk=member_id,
            role=User.Role.MEMBER,
            is_active=True,
            email_verified_at__isnull=False,
            staff_assignments__staff_id=actor.pk,
            staff_assignments__is_active=True,
        )
        .only("pk")
        .first()
    )
    if member is None:
        raise NotFound("This member is unavailable.")
    return member


def member_today(*, actor, offset_minutes):
    _member(actor)
    day = local_day(offset_minutes)
    record = DailyMood.objects.filter(member_id=actor.pk, day=day).first()
    return {
        "day": day.isoformat(),
        "offset_minutes": offset_minutes,
        "record": mood_data(record) if record else None,
    }


def member_history(*, actor, start, end):
    _member(actor)
    _history_range(start, end)
    return {
        "results": [
            mood_data(row)
            for row in DailyMood.objects.filter(
                member_id=actor.pk, day__gte=start, day__lt=end
            ).order_by("day")
        ]
    }


def staff_today(*, actor, member_id):
    member = _assigned_member(actor, member_id)
    last = (
        DailyMood.objects.filter(member=member)
        .order_by("-updated_at", "-id")
        .only("offset_minutes")
        .first()
    )
    if last is None:
        result = {"day": None, "offset_minutes": None, "record": None}
    else:
        day = local_day(last.offset_minutes)
        record = DailyMood.objects.filter(member=member, day=day).first()
        result = {
            "day": day.isoformat(),
            "offset_minutes": last.offset_minutes,
            "record": mood_data(record) if record else None,
        }
    _assigned_member(actor, member_id)
    record_event(actor, "wellness.daily_mood.staff_today.read", member)
    return result


def staff_history(*, actor, member_id, start, end):
    member = _assigned_member(actor, member_id)
    _history_range(start, end)
    result = {
        "results": [
            mood_data(row)
            for row in DailyMood.objects.filter(
                member=member, day__gte=start, day__lt=end
            ).order_by("day")
        ]
    }
    _assigned_member(actor, member_id)
    record_event(actor, "wellness.daily_mood.staff_history.read", member)
    return result


def _history_range(start, end):
    if type(start) is not date or type(end) is not date or not 1 <= (end - start).days <= 31:
        raise ValidationError("Use a calendar-day range of 1 to 31 days.")


@transaction.atomic
def save_daily_mood(*, actor, submission_id, day, mood, expected_version, offset_minutes):
    if (
        type(day) is not date
        or mood not in DailyMood.Mood.values
        or type(expected_version) is not int
        or not 0 <= expected_version <= 2147483647
        or type(offset_minutes) is not int
        or not -840 <= offset_minutes <= 840
    ):
        raise ValidationError("Use a supported personal mood, day, offset and version.")
    member = User.objects.select_for_update(no_key=True).get(pk=actor.pk)
    _member(member)
    digest = fingerprint_json(
        {
            "day": day.isoformat(),
            "mood": mood,
            "expected_version": expected_version,
            "offset_minutes": offset_minutes,
        }
    )
    previous = DailyMoodSubmission.objects.filter(
        member=member, submission_id=submission_id
    ).first()
    if previous is not None:
        if not hmac.compare_digest(previous.payload_digest, digest):
            raise DailyMoodConflict(
                {
                    "code": "submission_conflict",
                    "detail": "This submission belongs to another daily mood update.",
                }
            )
        try:
            return decrypt_json(previous.response_ciphertext), previous.response_status
        except (InvalidToken, ValueError, TypeError):
            raise DailyMoodUnavailable() from None
    if day != local_day(offset_minutes):
        raise DailyMoodConflict(
            {"code": "day_changed", "detail": "Today changed. Refresh before saving."}
        )
    record = DailyMood.objects.select_for_update().filter(member=member, day=day).first()
    if (record.version if record else 0) != expected_version:
        raise DailyMoodConflict(
            {
                "code": "version_conflict",
                "detail": "This daily mood changed. Refresh before saving.",
            }
        )
    if record is not None and record.version >= 2147483647:
        raise DailyMoodConflict()
    created = record is None
    if created:
        record = DailyMood(member=member, day=day, version=1)
    else:
        record.version += 1
    record.offset_minutes = offset_minutes
    record.mood_ciphertext = encrypt_json({"mood": mood})
    record.save()
    response, status = {"record": mood_data(record)}, 201 if created else 200
    DailyMoodSubmission.objects.create(
        member=member,
        submission_id=submission_id,
        payload_digest=digest,
        record=record,
        response_ciphertext=encrypt_json(response),
        response_status=status,
    )
    record_event(member, "wellness.daily_mood.saved", record, {"version": record.version})
    return response, status
