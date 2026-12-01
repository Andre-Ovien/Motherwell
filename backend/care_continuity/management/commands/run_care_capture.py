import asyncio
import os
import shutil
import subprocess
import time
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone
from livekit import api, rtc

from care_continuity.local_media import destination, seal
from care_continuity.models import LocalCapture
from video.provider import configuration


async def capture(job_id):
    if not await LocalCapture.objects.filter(
        pk=job_id, phase="queued", stop_requested=False
    ).aupdate(phase="starting", heartbeat=timezone.now()):
        return
    job = await LocalCapture.objects.aget(pk=job_id)
    path = destination(job.object_key)
    partial = path.with_suffix(".partial")
    room = rtc.Room()
    mixer = rtc.AudioMixer(48000, 1, blocksize=960, stream_timeout_ms=22)
    streams = {}
    encoder = None
    drain = writer = None
    disconnected = asyncio.Event()

    @room.on("disconnected")
    def lost(*_):
        disconnected.set()

    @room.on("track_published")
    def published(pub, peer):
        if pub.source == rtc.TrackSource.SOURCE_MICROPHONE:
            pub.set_subscribed(True)

    @room.on("track_subscribed")
    def subscribed(track, pub, peer):
        if track.kind != rtc.TrackKind.KIND_AUDIO:
            return
        stream = rtc.AudioStream.from_track(
            track=track, sample_rate=48000, num_channels=1, frame_size_ms=20, capacity=15
        )

        async def frames():
            async for event in stream:
                yield event.frame

        source = frames()
        streams[pub.sid] = (stream, source)
        mixer.add_stream(source)

    @room.on("track_unsubscribed")
    def unsubscribed(track, pub, peer):
        item = streams.pop(pub.sid, None)
        if item:
            mixer.remove_stream(item[1])
            asyncio.create_task(item[0].aclose())

    async def silence():
        # Supplies a clock while participants are muted and keeps silence in the recording.
        tick = time.monotonic()
        while True:
            tick += 960 / 48000
            await asyncio.sleep(max(0, tick - time.monotonic()))
            yield rtc.AudioFrame.create(48000, 1, 960)

    async def feed():
        async for frame in mixer:
            await asyncio.to_thread(encoder.stdin.write, bytes(frame.data))

    try:
        url, key, secret = configuration()
        grant = api.VideoGrants(
            room_join=True,
            room=job.room,
            hidden=True,
            can_publish=False,
            can_subscribe=True,
            can_publish_data=False,
            can_update_own_metadata=False,
        )
        token = (
            api.AccessToken(key, secret)
            .with_identity("rec_" + job.id.hex)
            .with_grants(grant)
            .with_ttl(timedelta(seconds=45))
            .to_jwt()
        )
        await asyncio.wait_for(room.connect(url, token, rtc.RoomOptions(auto_subscribe=False)), 20)
        for peer in room.remote_participants.values():
            for pub in peer.track_publications.values():
                published(pub, peer)
        fmt = (
            ["-c:a", "libopus", "-f", "ogg"]
            if job.object_key.endswith(".ogg")
            else [
                "-c:a",
                "aac",
                "-movflags",
                "frag_keyframe+empty_moov+default_base_moof",
                "-f",
                "mp4",
            ]
        )
        executable = shutil.which("ffmpeg")
        if not executable:
            raise RuntimeError("ffmpeg is unavailable")
        encoder = subprocess.Popen(
            [
                executable,
                "-nostdin",
                "-loglevel",
                "error",
                "-f",
                "s16le",
                "-ar",
                "48000",
                "-ac",
                "1",
                "-i",
                "pipe:0",
                "-vn",
                "-b:a",
                "48k",
                *fmt,
                "pipe:1",
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            close_fds=True,
        )
        drain = asyncio.create_task(
            asyncio.to_thread(seal, encoder.stdout, job.object_key, partial)
        )
        mixer.add_stream(silence())
        writer = asyncio.create_task(feed())
        started = time.monotonic()
        await LocalCapture.objects.filter(pk=job.id, phase="starting").aupdate(
            phase="active", heartbeat=timezone.now()
        )
        while True:
            await asyncio.sleep(0.8)
            job = await LocalCapture.objects.aget(pk=job.id)
            if job.stop_requested or disconnected.is_set():
                break
            if job.phase != "active" or writer.done() or drain.done() or encoder.poll() is not None:
                raise RuntimeError("Recorder stopped")
            if time.monotonic() - started > 4 * 3600:
                raise RuntimeError("Capture exceeded session window")
            await LocalCapture.objects.filter(pk=job.id, phase="active").aupdate(
                heartbeat=timezone.now()
            )
        writer.cancel()
        await asyncio.gather(writer, return_exceptions=True)
        encoder.stdin.close()
        size = await asyncio.wait_for(drain, 12)
        code = await asyncio.to_thread(encoder.wait, 10)
        if code or not size:
            raise RuntimeError("Could not finalize recording")
        os.replace(partial, path)
        await LocalCapture.objects.filter(pk=job.id, phase="active").aupdate(
            phase="complete",
            heartbeat=timezone.now(),
            size=size,
            duration_ns=int((time.monotonic() - started) * 1e9),
        )
    except Exception:
        await LocalCapture.objects.filter(pk=job.id).aupdate(
            phase="failed", heartbeat=timezone.now()
        )
        raise
    finally:
        if writer:
            writer.cancel()
            await asyncio.gather(writer, return_exceptions=True)
        if encoder:
            if encoder.poll() is None:
                encoder.kill()
            await asyncio.to_thread(encoder.wait)
            if encoder.stdin and not encoder.stdin.closed:
                encoder.stdin.close()
        if drain:
            await asyncio.gather(drain, return_exceptions=True)
        if encoder:
            encoder.stdout.close()
        await mixer.aclose()
        await room.disconnect()
        for stream, _ in list(streams.values()):
            await stream.aclose()
        partial.unlink(missing_ok=True)


class Command(BaseCommand):
    help = "Capture one authorized local development room to private encrypted storage."

    def add_arguments(self, parser):
        parser.add_argument("job")

    def handle(self, *args, **kw):
        asyncio.run(capture(kw["job"]))
