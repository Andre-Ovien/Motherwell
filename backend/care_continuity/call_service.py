"""Glue for the host app's authenticated handlers and its periodic room worker."""

import asyncio
import logging
import time
from uuid import UUID

from aiohttp import ClientError
from asgiref.sync import sync_to_async
from livekit.api import TwirpError

from . import livekit_recording as recorder

log = logging.getLogger(__name__)


class RecordedCallService:
    def __init__(self, store, egress, storage, close_room, *, clock=time.time):
        self.store = store
        self.egress = egress
        self.storage = storage
        self.close_room = close_room
        self.clock = clock

    def _update(self, key, transition):
        return self.store.update(str(UUID(str(key))), transition)

    async def enter(self, key, mode):
        call, created = await sync_to_async(self.store.create)(key, mode, self.clock())
        if created:
            try:
                job = await asyncio.wait_for(recorder.start(self.egress, call, self.storage), 8)
            except (OSError, ClientError, TwirpError):
                # Provider SDK errors may also arrive after the request has reached the service.
                # Keep the pending job discoverable. Publication stays disabled until confirmed.
                log.info("Recorder start unconfirmed; reconciling with the provider.")
            else:
                await sync_to_async(self._update)(key, lambda c: c.bind_job(job))
        return await self.refresh(key)

    async def refresh(self, key):
        now = self.clock
        call = await sync_to_async(self._update)(key, lambda c: c.check(now()))
        state = None
        try:
            if not call.job:
                job = await asyncio.wait_for(recorder.recover_start(self.egress, call), 5)
                if job:
                    call = await sync_to_async(self._update)(key, lambda c: c.bind_job(job))
            if call.job:
                state, stored = await asyncio.wait_for(recorder.inspect(self.egress, call), 5)
                call = await sync_to_async(self._update)(
                    key,
                    lambda c: c.observe(call.job, state, now(), stored_audio=stored),
                )
        except (ValueError, KeyError):
            call = await sync_to_async(self._update)(key, lambda c: c.end("recorder_unavailable"))
        except (OSError, ClientError, TwirpError):
            # A transient provider read cannot extend the last confirmed recording window.
            call = await sync_to_async(self._update)(key, lambda c: c.check(now()))
        if call.ended:
            await self._disconnect(call, state)
        return call

    async def _disconnect(self, call, state=None):
        # Retried by refresh after an outage. The room adapter treats an absent room as success.
        work = [self.close_room(call.room)]
        if call.job and state not in {
            "ending",
            "complete",
            "failed",
            "aborted",
            "limit_reached",
        }:
            work.append(recorder.stop(self.egress, call))
        await asyncio.gather(*(asyncio.wait_for(task, 5) for task in work), return_exceptions=True)

    def begin_member_notice(self, key):
        return self._update(key, lambda c: c.begin_notice(self.clock()))

    def member_heard_notice(self, key):
        return self._update(key, lambda c: c.finish_notice(self.clock()))

    def may_publish(self, key):
        allowed = False

        def check(call):
            nonlocal allowed
            # Another request may refresh last_active before we acquire the lock.
            now = self.clock()
            call = call.check(now)
            allowed = call.may_publish(now)
            return call

        self._update(key, check)
        return allowed

    async def hang_up(self, key):
        call = await sync_to_async(self._update)(key, lambda c: c.end())
        await self._disconnect(call)
        return call
