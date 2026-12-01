"""A compact, read-only diary label alongside the separate encrypted conversation."""

from django.db import DatabaseError, transaction
from rest_framework.exceptions import APIException

from wellness.daily_mood_models import DailyMood
from wellness.daily_mood_services import staff_today


def personal_mood_context(*, actor, member_id):
    try:
        # A missing/unavailable mood table must not poison the rest of the
        # dashboard transaction or be represented as an empty diary.
        with transaction.atomic():
            snapshot = staff_today(actor=actor, member_id=member_id)
        record = snapshot["record"]
        if record is None:
            return {"state": "empty"}
        label = DailyMood.Mood(record["mood"]).label
        return {"state": "available", "label": label, "day": snapshot["day"]}
    except (APIException, DatabaseError, KeyError, ValueError, TypeError):
        return {"state": "unavailable"}
