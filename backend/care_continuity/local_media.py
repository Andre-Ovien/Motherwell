"""Private disk-backed capture for the development Mac. No microphones are opened on the Mac."""

import base64
import hmac
import os
import re
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils import timezone
from livekit import api

from .models import LocalCapture

CHUNK = 65536
MAGIC = b"MWRA1"
KEY = re.compile(
    r"(?:private-care-calls/[a-f0-9]{32}/audio\.ogg|space-replays/[a-f0-9]{32}/[a-f0-9]{32}\.m4a)"
)
STATES = {
    "queued": "STARTING",
    "starting": "STARTING",
    "active": "ACTIVE",
    "complete": "COMPLETE",
    "failed": "FAILED",
}


def destination(key):
    if (
        not getattr(settings, "LOCAL_DEVELOPMENT", False)
        or not settings.MOTHERWELL_LOCAL_RECORDING
        or not KEY.fullmatch(key)
    ):
        raise ImproperlyConfigured("Invalid development recording destination.")
    root = Path(settings.MOTHERWELL_LOCAL_RECORDING_DIR)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    return root / (key.replace("/", "_") + ".sealed")


def cipher():
    key = hmac.digest(
        base64.urlsafe_b64decode(settings.DATA_ENCRYPTION_KEY),
        b"motherwell.local-recording.v1",
        "sha256",
    )
    return AESGCM(key)


def seal(source, key, path):
    box = cipher()
    seed = os.urandom(8)
    size = 0
    with path.open("xb") as out:
        os.fchmod(out.fileno(), 0o600)
        out.write(MAGIC + seed)
        index = 0
        while data := source.read(CHUNK):
            nonce = seed + index.to_bytes(4, "big")
            out.write(box.encrypt(nonce, data, key.encode()))
            index += 1
            size += len(data)
        out.flush()
        os.fsync(out.fileno())
    return size


def read_range(key, size, start, end):
    if not 0 <= start <= end < size:
        raise ValueError("Invalid audio range")
    box = cipher()
    with destination(key).open("rb") as f:
        if f.read(len(MAGIC)) != MAGIC:
            raise ValueError("Invalid recording")
        seed = f.read(8)
        for idx in range(start // CHUNK, end // CHUNK + 1):
            offset = idx * CHUNK
            f.seek(len(MAGIC) + 8 + idx * (CHUNK + 16))
            length = min(CHUNK, size - offset)
            data = box.decrypt(seed + idx.to_bytes(4, "big"), f.read(length + 16), key.encode())
            yield data[max(0, start - offset) : min(length, end + 1 - offset)]


def _info(job):
    typ = api.EncodedFileType.OGG if job.object_key.endswith(".ogg") else api.EncodedFileType.MP4
    req = api.RoomCompositeEgressRequest(
        room_name=job.room,
        audio_only=True,
        file_outputs=[
            api.EncodedFileOutput(filepath=job.object_key, file_type=typ, disable_manifest=True)
        ],
    )
    info = api.EgressInfo(
        egress_id=str(job.pk),
        room_name=job.room,
        room_composite=req,
        status=api.EgressStatus.Value("EGRESS_" + STATES[job.phase]),
    )
    if job.phase == "complete":
        info.file_results.add(filename=job.object_key, size=job.size, duration=job.duration_ns)
    return info


class LocalStorage:
    read_range = staticmethod(read_range)

    def size(self, key):
        row = LocalCapture.objects.get(object_key=key, phase="complete")
        return row.size if destination(key).is_file() else 0


class LocalEgress:
    async def start_room_composite_egress(self, req):
        key = req.file_outputs[0].filepath
        destination(key)
        if not req.audio_only or len(req.file_outputs) != 1:
            raise ValueError("Audio-only capture required")
        row, created = await LocalCapture.objects.aget_or_create(
            room=req.room_name, defaults={"object_key": key}
        )
        if row.object_key != key:
            raise ValueError("Capture destination changed")
        if created:
            subprocess.Popen(
                [
                    sys.executable,
                    str(settings.BASE_DIR / "manage.py"),
                    "run_care_capture",
                    str(row.pk),
                ],
                cwd=settings.BASE_DIR,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
                close_fds=True,
            )
        return _info(row)

    async def list_egress(self, req):
        query = LocalCapture.objects.all()
        if req.egress_id:
            query = query.filter(pk=req.egress_id)
        if req.room_name:
            query = query.filter(room=req.room_name)
        await query.filter(
            phase__in=["queued", "starting"], heartbeat__lt=timezone.now() - timedelta(seconds=45)
        ).aupdate(phase="failed")
        await query.filter(
            phase="active", heartbeat__lt=timezone.now() - timedelta(seconds=12)
        ).aupdate(phase="failed")
        return api.ListEgressResponse(items=[_info(row) async for row in query[:2]])

    async def stop_egress(self, req):
        await LocalCapture.objects.filter(pk=req.egress_id).aupdate(stop_requested=True)
