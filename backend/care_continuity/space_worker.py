"""Idempotent reconciliation of a host-enabled recording with the group's lifecycle."""

from asgiref.sync import sync_to_async
from django.utils import timezone
from livekit import api

from . import replays
from .models import SpaceReplay


async def reconcile_space(session, egress, storage_output, private_storage):
    candidate = await sync_to_async(replays.claim_start)(session)
    row = candidate or await SpaceReplay.objects.filter(pk=session.pk).afirst()
    if not row or row.phase in {"enabled", "ready", "failed"}:
        return row
    if candidate:
        # Persist 'starting' before the network call. A timeout is recovered by lookup next tick.
        info = await egress.start_room_composite_egress(
            replays.capture_request(row, storage_output)
        )
    else:
        query = api.ListEgressRequest(room_name=row.room)
        if row.egress_id:
            query.egress_id = row.egress_id
        matches = []
        tokens = set()
        while True:
            batch = await egress.list_egress(query)
            matches.extend(item for item in batch.items if replays.matches(row, item))
            cursor = batch.next_page_token.token
            if not cursor:
                break
            if cursor in tokens:
                raise replays.ReplayConflict("Unexpected recording pagination.")
            tokens.add(cursor)
            query.page_token.token = cursor
        if not matches:
            await sync_to_async(replays.retry_missing_start)(session)
            return row
        if len(matches) != 1:
            raise replays.ReplayConflict("More than one recording matched this Space.")
        info = matches[0]
    if not replays.matches(row, info):
        raise replays.ReplayConflict("Unexpected recording destination.")
    size = 0
    if info.status == api.EgressStatus.EGRESS_COMPLETE and row.phase != "withdrawn":
        size = await sync_to_async(private_storage.size, thread_sensitive=False)(row.object_key)
    row = await sync_to_async(replays.observe)(row.pk, info, stored_size=size)
    if (
        row.phase == "withdrawn" or session.status != "live" or session.ends_at <= timezone.now()
    ) and info.status in {api.EgressStatus.EGRESS_STARTING, api.EgressStatus.EGRESS_ACTIVE}:
        await egress.stop_egress(api.StopEgressRequest(egress_id=info.egress_id))
    return row
