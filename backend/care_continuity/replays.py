"""Host-controlled public-to-the-circle recordings, isolated from private care-call files."""

from datetime import timedelta
from uuid import UUID, uuid4

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from livekit import api

from .models import SpaceReplay


class ReplayConflict(Exception):
    pass


def prepare_group_replay(session):
    """Called inside the locked transition from scheduled to live."""
    from video.models import VideoRoom

    room = VideoRoom.objects.filter(session=session, status__in=["pending", "ready"]).first()
    SpaceReplay.objects.get_or_create(
        session_id=session.pk,
        defaults={
            "room": room.room_name if room else f"mw_{uuid4().hex}",
            "enabled_at": timezone.now(),
        },
    )


def _require(actor, allowed):
    if not getattr(actor, "is_authenticated", False) or not actor.is_active or not allowed:
        raise PermissionDenied


@transaction.atomic
def enable(host, session, *, room, can_host):
    _require(host, can_host(host, session))
    if session.status not in {"draft", "scheduled"}:
        raise ReplayConflict("Choose recording before the Space goes live.")
    if not room or room.startswith("care_"):
        raise ValidationError("Choose a group Space room.")
    row, _ = SpaceReplay.objects.select_for_update().get_or_create(
        session_id=session.pk, defaults={"room": room, "enabled_at": timezone.now()}
    )
    if row.room != room:
        raise ReplayConflict("The recording belongs to another room.")
    if row.phase == "withdrawn" and not row.started_at:
        row.phase = "enabled"
        row.save(update_fields=["phase"])
    return row


def capture_request(replay, storage):
    if storage is not None and not storage.bucket:
        raise ValueError("A private bucket is required")
    return api.RoomCompositeEgressRequest(
        room_name=replay.room,
        audio_only=True,
        advanced=api.EncodingOptions(audio_codec=api.AudioCodec.AAC),
        file_outputs=[
            api.EncodedFileOutput(
                file_type=api.EncodedFileType.MP4,
                filepath=replay.object_key,
                disable_manifest=True,
                s3=storage,
            )
        ],
    )


@transaction.atomic
def claim_start(session):
    from video.models import VideoRoom

    row = SpaceReplay.objects.select_for_update().filter(pk=session.pk).first()
    if (
        not row
        or row.phase != "enabled"
        or session.status != "live"
        or session.ends_at <= timezone.now()
    ):
        return None
    if not VideoRoom.objects.filter(
        session_id=session.pk, room_name=row.room, status="ready"
    ).exists():
        return None
    row.phase, row.started_at = "starting", timezone.now()
    row.save(update_fields=["phase", "started_at"])
    return row


@transaction.atomic
def retry_missing_start(session):
    """The provider lookup found no matching job after an uncertain start."""
    cutoff = timezone.now() - timedelta(seconds=60)
    row = (
        SpaceReplay.objects.select_for_update()
        .filter(pk=session.pk, phase="starting", egress_id="", started_at__lte=cutoff)
        .first()
    )
    if row:
        row.phase = (
            "enabled" if session.status == "live" and session.ends_at > timezone.now() else "failed"
        )
        row.save(update_fields=["phase"])


def matches(row, info):
    req = info.room_composite
    return (
        info.room_name == row.room
        and info.WhichOneof("request") == "room_composite"
        and req.room_name == row.room
        and req.audio_only
        and not req.video_only
        and len(req.file_outputs) == 1
        and req.file_outputs[0].filepath == row.object_key
        and req.file_outputs[0].file_type == api.EncodedFileType.MP4
        and not req.stream_outputs
        and not req.segment_outputs
        and not req.image_outputs
    )


@transaction.atomic
def observe(session_id, info, *, stored_size):
    """A trusted provider poll or verified webhook supplies info. HEAD validates the real object."""
    row = SpaceReplay.objects.select_for_update().get(pk=session_id)
    if (
        not matches(row, info)
        or not info.egress_id
        or (row.egress_id and row.egress_id != info.egress_id)
    ):
        raise ReplayConflict("Unexpected recorder.")
    if row.phase in {"withdrawn", "ready", "failed"}:
        return row
    if row.phase == "enabled":
        raise ReplayConflict("Recording has not been started.")
    row.egress_id = info.egress_id
    state = api.EgressStatus.Name(info.status)
    if state == "EGRESS_ACTIVE" and row.phase == "starting":
        row.phase = "recording"
    elif state == "EGRESS_ENDING":
        row.phase = "processing"
    elif state == "EGRESS_COMPLETE":
        row.phase = "processing"
        result = next(
            (
                f
                for f in info.file_results
                if f.filename == row.object_key and f.size > 0 and f.duration > 0
            ),
            None,
        )
        if result and stored_size == result.size:
            row.phase = "ready"
            row.bytes_stored = result.size
            row.duration_ns = result.duration
            row.completed_at = timezone.now()
    elif state in {"EGRESS_ABORTED", "EGRESS_FAILED", "EGRESS_LIMIT_REACHED"}:
        row.phase = "failed"
    row.save()
    return row


@transaction.atomic
def withdraw(host, session, *, can_host):
    _require(host, can_host(host, session))
    row = SpaceReplay.objects.select_for_update().get(pk=session.pk)
    row.phase = "withdrawn"
    row.save(update_fields=["phase"])
    return row


def list_for(member, eligible_completed_sessions, *, before=None, limit=20):
    _require(member, True)
    if not 1 <= limit <= 50:
        raise ValidationError("Invalid page size")
    allowed = eligible_completed_sessions(member).filter(status="completed")
    rows = SpaceReplay.objects.filter(session_id__in=allowed.values("pk"), phase="ready")
    if before:
        from django.db.models import Q

        timestamp, item_id = before
        rows = rows.filter(
            Q(completed_at__lt=timestamp)
            | Q(completed_at=timestamp, session_id__lt=UUID(str(item_id)))
        )
    entries = list(rows.order_by("-completed_at", "-session_id")[: limit + 1])
    titles = dict(allowed.filter(pk__in=[r.session_id for r in entries]).values_list("pk", "title"))
    return (
        [
            {
                "id": str(r.session_id),
                "title": titles[r.session_id],
                "size_bytes": r.bytes_stored,
                "duration_seconds": r.duration_ns // 1_000_000_000,
                "completed_at": r.completed_at.isoformat(),
            }
            for r in entries[:limit]
            if r.session_id in titles
        ],
        (entries[limit - 1].completed_at, entries[limit - 1].session_id)
        if len(entries) > limit
        else None,
    )


def playable_replay(member, session_id, eligible_completed_sessions):
    _require(member, True)
    allowed = eligible_completed_sessions(member).filter(pk=session_id, status="completed")
    row = SpaceReplay.objects.filter(phase="ready", session_id__in=allowed.values("pk")).first()
    if not row:
        raise PermissionDenied
    return row


def playback(member, session_id, *, eligible_completed_sessions, storage):
    row = playable_replay(member, session_id, eligible_completed_sessions)
    if not hasattr(storage, "short_url"):
        from django.urls import reverse

        return {
            "url": reverse("space-replay-play", args=[session_id]),
            "requires_authentication": True,
        }
    return {"url": storage.short_url(row.object_key), "expires_in": 90}


class PrivateReplayStorage:
    def __init__(self, s3, bucket):
        if not bucket:
            raise ValueError("Missing replay bucket")
        self.s3, self.bucket = s3, bucket

    def size(self, key):
        return self.s3.head_object(Bucket=self.bucket, Key=key)["ContentLength"]

    def read_range(self, key, size, start, end):
        body = self.s3.get_object(Bucket=self.bucket, Key=key, Range=f"bytes={start}-{end}")["Body"]
        try:
            yield from body.iter_chunks(chunk_size=64 * 1024)
        finally:
            body.close()

    def short_url(self, key):
        if not key.startswith("space-replays/"):
            raise ValueError("Expected Space replay")
        url = self.s3.generate_presigned_url(
            "get_object", Params={"Bucket": self.bucket, "Key": key}, ExpiresIn=90, HttpMethod="GET"
        )
        from urllib.parse import urlsplit

        if urlsplit(url).scheme != "https":
            raise ValueError("HTTPS playback required")
        return url
