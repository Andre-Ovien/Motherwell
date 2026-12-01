import asyncio
import socket
from concurrent.futures import Future
from dataclasses import replace
from threading import BoundedSemaphore
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

from care_continuity import runtime
from care_continuity.call_service import RecordedCallService
from care_continuity.recorded_call import Call


def test_publication_check_uses_time_after_concurrent_recorder_update():
    call_id = uuid4()
    now = 100
    snapshot = Call(
        str(call_id),
        "audio",
        created=80,
        first_active=84,
        last_active=99,
        notice_started=85,
        notice_finished=True,
    )

    def update(key, transition):
        nonlocal now, snapshot
        assert key == str(call_id)
        # Another request confirms recording while this update waits for the row lock.
        now = 102
        snapshot = transition(replace(snapshot, last_active=101))
        return snapshot

    service = RecordedCallService(
        SimpleNamespace(update=update), None, None, None, clock=lambda: now
    )

    assert service.may_publish(call_id)
    assert not snapshot.ended


def test_private_media_addresses_keep_only_distinct_public_dns_results(monkeypatch):
    answers = [
        "127.0.0.1",
        "10.0.0.2",
        "100.64.0.2",
        "203.0.113.10",
        "224.0.0.1",
        "240.0.0.1",
        "fd00::1",
        "fec0::1",
        "ff00::1",
        "::ffff:8.8.8.8",
        "2001:4860::1%en0",
        "invalid",
        "8.8.8.8",
        "2001:4860:0:0:0:0:0:1",
        "8.8.8.8",
        "1.1.1.1",
        "9.9.9.9",
        "4.2.2.2",
    ]
    lookup = AsyncMock(return_value=[{"host": answer} for answer in answers])
    monkeypatch.setattr(runtime, "sys", SimpleNamespace(platform="darwin"))
    monkeypatch.setattr(runtime, "MacDevelopmentResolver", lambda: SimpleNamespace(resolve=lookup))

    assert asyncio.run(runtime._media_addresses("wss://test.livekit.cloud")) == [
        "8.8.8.8",
        "2001:4860::1",
        "1.1.1.1",
        "9.9.9.9",
    ]
    lookup.assert_awaited_once_with("test.livekit.cloud", 443, socket.AF_UNSPEC)


def test_private_media_addresses_use_getaddrinfo_outside_macos(monkeypatch):
    lookup = Mock(
        return_value=[
            (
                socket.AF_INET6,
                socket.SOCK_STREAM,
                socket.IPPROTO_TCP,
                "",
                ("2001:4860::1", 443, 0, 0),
            )
        ]
    )
    monkeypatch.setattr(runtime, "sys", SimpleNamespace(platform="linux"))
    monkeypatch.setattr(socket, "getaddrinfo", lookup)

    assert asyncio.run(runtime._media_addresses("wss://test.livekit.cloud")) == ["2001:4860::1"]
    lookup.assert_called_once_with(
        "test.livekit.cloud", 443, socket.AF_UNSPEC, socket.SOCK_STREAM, socket.IPPROTO_TCP
    )


def test_private_media_address_timeout_cancels_optional_lookup(monkeypatch):
    finished = False

    async def resolve(_host):
        nonlocal finished
        try:
            await asyncio.Event().wait()
        finally:
            finished = True

    monkeypatch.setattr(runtime, "_resolve_media_ips", resolve)

    assert asyncio.run(runtime._media_addresses("wss://test.livekit.cloud")) == []
    assert finished


def test_slow_dns_cannot_queue_more_lookups_after_request_cancellation(monkeypatch):
    lookup = Future()
    assert lookup.set_running_or_notify_cancel()
    pool = SimpleNamespace(submit=Mock(return_value=lookup))
    monkeypatch.setattr(runtime, "sys", SimpleNamespace(platform="linux"))
    monkeypatch.setattr(runtime, "_address_lookup_pool", pool)
    monkeypatch.setattr(runtime, "_address_lookup_slots", BoundedSemaphore(1))

    async def check():
        request = asyncio.create_task(runtime._resolve_media_ips("test.livekit.cloud"))
        await asyncio.sleep(0)
        request.cancel()
        await asyncio.gather(request, return_exceptions=True)
        for _ in range(30):
            assert await runtime._resolve_media_ips("test.livekit.cloud") == []
        pool.submit.assert_called_once()
        lookup.set_result([])
        assert await runtime._resolve_media_ips("test.livekit.cloud") == []
        assert pool.submit.call_count == 2

    asyncio.run(check())
