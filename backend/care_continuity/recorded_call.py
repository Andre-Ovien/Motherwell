"""Recorded care-call rules. Times are trusted server epoch seconds."""

import json
import sqlite3
from contextlib import closing
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from uuid import UUID

NOTICE = (
    "You're on a recorded line with your MotherWell care provider. "
    "Only audio is recorded, including during video calls. "
    "If you don't want to be recorded, you can end the call now."
)
NOTICE_SECONDS = 10.116  # Length of the bundled spoken notice.
FRESH_SECONDS = 15
START_SECONDS = 45
FINISHED = {"complete", "ending", "failed", "aborted", "limit_reached"}


@dataclass(frozen=True)
class Call:
    id: str
    mode: str
    created: float
    job: str = ""
    first_active: float | None = None
    last_active: float | None = None
    notice_started: float | None = None
    notice_finished: bool = False
    ended: str = ""
    recording_ready: bool = False

    @property
    def room(self):
        return f"care_{UUID(self.id).hex}"

    @property
    def object_key(self):
        return f"private-care-calls/{UUID(self.id).hex}/audio.ogg"

    def bind_job(self, job):
        if not job or (self.job and self.job != job):
            raise ValueError("Recorder identity changed")
        return replace(self, job=job)

    def end(self, reason="hangup"):
        return self if self.ended else replace(self, ended=reason)

    def check(self, now):
        if self.ended:
            return self
        if self.last_active is None:
            stale = now < self.created or now - self.created >= START_SECONDS
        else:
            stale = not 0 <= now - self.last_active < FRESH_SECONDS
        return self.end("recorder_unavailable") if stale else self

    def observe(self, job, state, now, *, stored_audio=False):
        """Consume an authoritative provider read, never an unchecked client callback."""
        if not job or self.job != job:
            raise ValueError("Unknown recording job")
        call = self.check(now)
        if state == "active":
            if call.ended:
                return call
            return replace(
                call,
                first_active=now if call.first_active is None else call.first_active,
                last_active=now,
            )
        if state == "starting" and call.first_active is None:
            return call
        if state in FINISHED:
            call = call.end(
                "recorder_stopped" if state in {"ending", "complete"} else "recorder_failed"
            )
            if (
                state == "complete"
                and stored_audio
                and call.notice_finished
                and call.ended in {"hangup", "recorder_stopped"}
            ):
                return replace(call, recording_ready=True)
            return call
        return call.end("recorder_unavailable")

    def begin_notice(self, now):
        call = self.check(now)
        if call.ended or call.last_active is None or call.notice_started is not None:
            return call
        return replace(call, notice_started=now)

    def finish_notice(self, now):
        # Only the authenticated member's completed audio playback supplies this event.
        call = self.check(now)
        if call.ended or call.notice_started is None or now - call.notice_started < NOTICE_SECONDS:
            return call
        return replace(call, notice_finished=True)

    def may_publish(self, now):
        return self.notice_finished and self.last_active is not None and not self.check(now).ended


class CallStore:
    """Durable single-Mac harness. The app can run the same transitions under its row lock."""

    def __init__(self, path: Path):
        self.path = path
        with closing(self._connection()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS calls (id TEXT PRIMARY KEY, snapshot TEXT NOT NULL)"
            )

    def _connection(self):
        return sqlite3.connect(self.path, timeout=5)

    def create(self, call_id, mode, now):
        key = str(UUID(str(call_id)))
        if mode not in {"audio", "video"}:
            raise ValueError("Choose audio or video")
        call = Call(key, mode, now)
        with closing(self._connection()) as db, db:
            result = db.execute(
                "INSERT OR IGNORE INTO calls VALUES (?, ?)",
                (key, json.dumps(asdict(call))),
            )
            created = result.rowcount == 1
            current = self._read(db, key)
            if current.mode != mode:
                raise ValueError("Call mode changed")
        return current, created

    @staticmethod
    def _read(db, key):
        found = db.execute("SELECT snapshot FROM calls WHERE id = ?", (key,)).fetchone()
        if found is None:
            raise KeyError(key)
        return Call(**json.loads(found[0]))

    def update(self, key, transition):
        with closing(self._connection()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            call = transition(self._read(db, key))
            db.execute(
                "UPDATE calls SET snapshot = ? WHERE id = ?",
                (json.dumps(asdict(call)), key),
            )
            return call
