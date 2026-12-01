"""Server-side LiveKit adapter. All provider reads are made with the service SDK."""

from livekit import api

from .recorded_call import Call


def request_for(call: Call, storage: api.S3Upload):
    if storage is not None and not storage.bucket:
        raise ValueError("A private recording bucket is required")
    return api.RoomCompositeEgressRequest(
        room_name=call.room,
        audio_only=True,
        file_outputs=[
            api.EncodedFileOutput(
                file_type=api.EncodedFileType.OGG,
                filepath=call.object_key,
                disable_manifest=True,
                s3=storage,
            )
        ],
    )


async def start(service, call, storage):
    """Only the winner of the durable create operation may dispatch a start."""
    if call.job or call.ended:
        raise ValueError("This call already has a recorder or has ended")
    result = await service.start_room_composite_egress(request_for(call, storage))
    if result.room_name != call.room:
        raise ValueError("Recorder returned a different room")
    return result.egress_id


def _matches_request(call, info):
    if info.room_name != call.room or info.WhichOneof("request") != "room_composite":
        return False
    request = info.room_composite
    return (
        request.room_name == call.room
        and request.audio_only
        and not request.video_only
        and len(request.file_outputs) == 1
        and request.file_outputs[0].filepath == call.object_key
        and request.file_outputs[0].file_type == api.EncodedFileType.OGG
        and not request.stream_outputs
        and not request.segment_outputs
        and not request.image_outputs
    )


async def recover_start(service, call):
    """After an ambiguous start, look up the original job. Never issue a blind second start."""
    matches = set()
    query = api.ListEgressRequest(room_name=call.room)
    seen_tokens = set()
    while True:
        batch = await service.list_egress(query)
        matches.update(info.egress_id for info in batch.items if _matches_request(call, info))
        cursor = batch.next_page_token.token
        if not cursor:
            break
        if cursor in seen_tokens:
            raise ValueError("Repeated recorder pagination token")
        seen_tokens.add(cursor)
        query.page_token.token = cursor
    if len(matches) > 1:
        raise ValueError("Ambiguous recorder ownership")
    return next(iter(matches), None)


async def inspect(service, call):
    result = await service.list_egress(api.ListEgressRequest(egress_id=call.job))
    if not call.job or len(result.items) != 1:
        raise ValueError("Recorder not found")
    info = result.items[0]
    if info.egress_id != call.job or not _matches_request(call, info):
        raise ValueError("Recorder does not match this call")
    state = api.EgressStatus.Name(info.status).removeprefix("EGRESS_").lower()
    stored = any(f.filename == call.object_key and f.size > 0 for f in info.file_results)
    return state, stored


async def stop(service, call):
    if call.job:
        await service.stop_egress(api.StopEgressRequest(egress_id=call.job))
