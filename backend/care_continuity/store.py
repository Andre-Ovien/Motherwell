"""Run synchronous ORM transitions in their own transactions from the async recorder."""

from dataclasses import asdict
from uuid import UUID

from django.db import transaction

from .models import RecordingState
from .recorded_call import Call


class DjangoCallStore:
    def create(self, key, mode, now):
        if mode not in {"audio", "video"}:
            raise ValueError("Choose audio or video")
        key = str(UUID(str(key)))
        call = Call(key, mode, now)
        with transaction.atomic():
            row, won = RecordingState.objects.select_for_update().get_or_create(
                pk=key, defaults={"snapshot": asdict(call)}
            )
            current = Call(**row.snapshot)
            if current.mode != mode:
                raise ValueError("Call mode changed")
            return current, won

    @transaction.atomic
    def update(self, key, change):
        row = RecordingState.objects.select_for_update().get(pk=key)
        call = change(Call(**row.snapshot))
        row.snapshot = asdict(call)
        row.save(update_fields=["snapshot"])
        return call
