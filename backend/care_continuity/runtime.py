"""Use the existing LiveKit project, persistent call state and a private recording bucket."""

import asyncio
import logging
import socket
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import AsyncExitStack, asynccontextmanager
from ipaddress import IPv6Address, ip_address
from threading import BoundedSemaphore
from types import SimpleNamespace
from urllib.parse import urlsplit

from aiohttp import ClientSession, ClientTimeout, TCPConnector
from asgiref.sync import sync_to_async
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured, PermissionDenied
from django.db import connection
from livekit import api

from .call_service import RecordedCallService
from .macos_resolver import MacDevelopmentResolver
from .models import RecordingState
from .outreach import act
from .store import DjangoCallStore

log = logging.getLogger(__name__)
# A request deadline can expire while libc is still resolving. Keep that work
# off the request loop's executor so loop teardown doesn't wait for DNS.
_address_lookup_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="care-dns")
_address_lookup_slots = BoundedSemaphore(2)


def log_member_call_stage(stage):
    if settings.LOCAL_DEVELOPMENT:
        log.info("Private call member stage %s", stage)


def storage_output():
    if settings.MOTHERWELL_LOCAL_RECORDING and getattr(settings, "LOCAL_DEVELOPMENT", False):
        return None
    options = getattr(settings, "MOTHERWELL_RECORDING_S3", {})
    if not isinstance(options, dict) or not options.get("bucket"):
        raise ImproperlyConfigured("A private recording bucket must be configured.")
    if options.get("endpoint") and urlsplit(options["endpoint"]).scheme != "https":
        raise ImproperlyConfigured("An HTTPS storage endpoint is required.")
    return api.S3Upload(**options)


@asynccontextmanager
async def client():
    from video.provider import configuration

    url, key, secret = configuration()
    async with AsyncExitStack() as stack:
        session = None
        if sys.platform == "darwin" and getattr(settings, "LOCAL_DEVELOPMENT", False):
            session = await stack.enter_async_context(
                ClientSession(
                    connector=TCPConnector(resolver=MacDevelopmentResolver()),
                    timeout=ClientTimeout(total=10),
                )
            )
        lk = await stack.enter_async_context(api.LiveKitAPI(url, key, secret, session=session))
        if settings.MOTHERWELL_LOCAL_RECORDING and getattr(settings, "LOCAL_DEVELOPMENT", False):
            from .local_media import LocalEgress

            yield SimpleNamespace(room=lk.room, egress=LocalEgress())
        else:
            yield lk


async def close_room(lk, room):
    try:
        await lk.room.delete_room(api.DeleteRoomRequest(room=room))
    except api.TwirpError as error:
        if error.code != "not_found":
            raise


def wire(lk):
    return RecordedCallService(
        DjangoCallStore(), lk.egress, storage_output(), lambda room: close_room(lk, room)
    )


def serialize(offer):
    return {
        "id": str(offer.pk),
        "mode": offer.mode,
        "state": offer.status,
        "expires_at": offer.ring_until.isoformat(),
    }


async def _resolve_media_ips(host):
    if sys.platform == "darwin":
        records = await MacDevelopmentResolver().resolve(host, 443, socket.AF_UNSPEC)
        return [record["host"] for record in records]
    if not _address_lookup_slots.acquire(blocking=False):
        return []
    try:
        lookup = _address_lookup_pool.submit(
            socket.getaddrinfo, host, 443, socket.AF_UNSPEC, socket.SOCK_STREAM, socket.IPPROTO_TCP
        )
    except BaseException:
        _address_lookup_slots.release()
        raise
    # Keep the slot occupied until libc returns, even when the HTTP request times out.
    lookup.add_done_callback(lambda _: _address_lookup_slots.release())
    records = await asyncio.wrap_future(lookup)
    return [record[4][0] for record in records]


async def _media_addresses(url):
    try:
        answers = await asyncio.wait_for(_resolve_media_ips(urlsplit(url).hostname), timeout=2)
    except (OSError, ValueError):
        return []

    candidates = []
    for answer in answers:
        try:
            address = ip_address(answer)
        except ValueError:
            continue
        if not address.is_global or address.is_multicast or address.is_reserved:
            continue
        if isinstance(address, IPv6Address) and (
            address.is_site_local or address.scope_id is not None or address.ipv4_mapped is not None
        ):
            continue
        candidate = str(address)
        if candidate not in candidates:
            candidates.append(candidate)
            if len(candidates) == 4:
                break
    return candidates


async def media_action(actor, call_id, action):
    lookup = sync_to_async(act)
    offer = await lookup(actor, call_id, "read")
    if offer.status != "answered" or offer.ended:
        raise PermissionDenied
    is_member = actor.pk == offer.member_id
    if action in {"notice", "heard"} and not is_member:
        raise PermissionDenied

    def still_authorized():
        fresh = act(actor, call_id, "read")
        return fresh.status == "answered" and not fresh.ended

    result = await private_media(call_id, offer.mode, is_member, action, still_authorized)
    if result.get("state") == "ended":
        await lookup(actor, call_id, "hangup")
    return result


async def private_media(call_id, mode, is_member, action, still_authorized):
    if action in {"heard", "notice"} and not is_member:
        raise PermissionDenied
    async with client() as lk:
        service = wire(lk)
        if not await RecordingState.objects.filter(pk=call_id).aexists():
            # CreateRoom is idempotent for an existing room. No participant credentials exist yet.
            await lk.room.create_room(
                api.CreateRoomRequest(
                    name=f"care_{call_id.hex}", empty_timeout=120, departure_timeout=15
                )
            )
        state = await service.enter(call_id, mode)
        if action == "notice" and not state.notice_finished:
            state = await sync_to_async(service.begin_member_notice)(call_id)
        if action == "heard":
            state = await sync_to_async(service.member_heard_notice)(call_id)
        # Media provisioning is asynchronous. Check the current assignment and offer again.
        if not await sync_to_async(still_authorized)():
            await service.hang_up(call_id)
            raise PermissionDenied
        if state.ended:
            return {"state": "ended"}
        if action == "notice" and state.notice_started is not None:
            log_member_call_stage("notice started")
        if action == "heard" and state.notice_finished:
            log_member_call_stage("notice heard")
        if state.first_active is None:
            return {"state": "preparing"}
        if not await sync_to_async(service.may_publish)(call_id):
            return {"state": "notice" if is_member else "waiting_for_member"}
        if action != "join":
            return {"state": "ready"}
        from video import provider

        regional_url = candidate_url = None
        media_addresses = []
        # Never wait on optional discovery while the caller holds database locks.
        if (
            is_member
            and settings.SPACES_REGIONAL_DISCOVERY_ENABLED
            and not await sync_to_async(lambda: connection.in_atomic_block)()
        ):
            candidate_url, _, _ = provider.configuration()
            regional_url, media_addresses = await asyncio.gather(
                sync_to_async(provider.audio_regional_url, thread_sensitive=False)(
                    mac_web_worker=sys.platform == "darwin"
                ),
                _media_addresses(candidate_url),
            )
            if not await sync_to_async(still_authorized)():
                await service.hang_up(call_id)
                raise PermissionDenied
            if not await sync_to_async(service.may_publish)(call_id):
                return {"state": "notice"}

        url, token, _ = provider.join_token(
            state.room,
            "member" if is_member else "provider",
            30,
            media_mode=mode,
            private_call=True,
        )
        credentials = {"state": "ready", "mode": mode, "url": url, "token": token}
        if regional_url:
            credentials["regional_url"] = regional_url
        if media_addresses and url == candidate_url:
            credentials["media_addresses"] = media_addresses
        if is_member:
            log_member_call_stage("media grant issued")
        return credentials


async def stop_private(call_id):
    if await RecordingState.objects.filter(pk=call_id).aexists():
        async with client() as lk:
            await wire(lk).hang_up(call_id)
