# Community sessions backend

The session backend schedules facilitated group meetings, reserves member places, records moderation and lifecycle history, and prepares versioned reminder events. Media credentials and provider enforcement belong to the separate video backend. A registration is a reservation, not proof of attendance or permission to bypass admission checks.

## Access and privacy

Member routes require an active verified member, approved enrollment, no active community suspension, and acceptance of the current community guidelines. Staff routes require an explicit current community-moderator grant; administrator or staff status alone is insufficient. Starting and completing a live session additionally require an assigned host/cohost role.

Members see session metadata, a bounded description on detail, and their own registration state. They never receive attendee rosters, other members' registration identities, facilitator internal notes, or session/registration moderation history. Explicit moderators can access separate paginated rosters and histories. Session reporting accepts a member's own historical registration, including removal/cancellation, so removal does not erase report provenance.

Descriptions and internal event notes/evidence are encrypted. Audit/outbox metadata contain IDs, states and versions only. Session/registration history and original ownership are protected against ordinary bulk ORM/SQL rewrites or deletes. Controlled database-owner retention procedures remain a separate operational responsibility.

## Scheduling API

Routes below are relative to `/api/v1/community/sessions/`:

| Method and path | Purpose |
| --- | --- |
| `GET /` | Approved-member upcoming scheduled/live sessions; `scope=mine` includes the member's historical reservations; optional `media_mode=audio` or `video` filters before pagination |
| `GET {id}/` | Member session details and own registration metadata |
| `POST {id}/registration/` | Member `register` or `cancel` with `expected_version` (0 for a new reservation) |
| `GET, POST staff/` | Moderator schedule list or draft creation |
| `GET staff/{id}/` | Moderator details including facilitator IDs |
| `POST staff/{id}/actions/` | Versioned `update`, `schedule`, `start`, `complete`, or `cancel` |
| `GET staff/{id}/history/` | Immutable session-event history |
| `GET staff/{id}/registrations/` | Private paginated registration roster |
| `POST staff/{id}/registrations/{registration_id}/actions/` | Versioned `remove` or `reinstate`, with a documented reason |
| `GET staff/{id}/registrations/{registration_id}/history/` | Private registration-event history |

All POST routes require `Idempotency-Key`. Draft creation additionally uses a permanent `(creator, submission_id)` UUID constraint and keyed payload fingerprint. A retry with a new key cannot create a duplicate draft; changed creation content under the same submission ID conflicts. Current community eligibility and moderator grants are checked before cached responses are returned.

Creation requires `submission_id`, `title`, optional `description`, aware `starts_at`/`ends_at`, `display_timezone`, `max_members`, and 1-5 distinct `host_ids`. Optional `media_mode` selects `audio` (the new-session default) or `video`. Existing rows migrate to video; mode is immutable in both the service and PostgreSQL, and appears in member and staff session responses. A legacy creation retry without a mode can return its original video session, but cannot change that session's mode. Dates must contain explicit UTC offsets; a valid IANA zone identifies the display context. The session must be in the future, have a positive window of at most 24 hours, and reserve 1-100 member places. Facilitators need active verified staff accounts and current moderator grants. Facilitator places are separate from the member limit.

New sessions are drafts. A `schedule` action publishes a future draft after checking facilitator conflicts. `update` accepts a full `changes` object with all scheduling fields (without submission ID) and reruns capacity/host checks. Scheduled/live overlaps for any common facilitator return409; adjacent sessions are allowed. A live session cannot be rescheduled. Reducing capacity below registered places is rejected.

`start` is allowed only within `[starts_at, ends_at)` and only to an assigned facilitator. `complete` ends a live session; moderators may `cancel` other non-ended sessions with a nonblank note. Each state change requires the current `expected_version`; stale mutations return409. Ended sessions remain retained and cannot be reopened or rewritten.

Member registration is unique per session/member. Capacity is counted under the session lock, so concurrent requests cannot oversubscribe. A repeated request for an already-desired registered/cancelled state returns the existing row without another event. A stale cancel cannot undo a later rejoin. Moderator removal prevents member re-registration; `reinstate` clears the ban to a cancelled state, after which the member must explicitly reserve again subject to eligibility and capacity.

Cancellation, completion, rescheduling, member withdrawal, and participant removal invalidate relevant video access locally in the same transaction. Provider disconnect/revocation is a separately tracked operation; these API responses do not claim an external disconnect completed before provider acknowledgment.

## Background work

Celery tasks `community_sessions.tasks.expire_sessions` and `community_sessions.tasks.queue_session_reminders` process bounded batches. Both acquire the shared community policy gate before domain row locks. Expiry ends overdue scheduled/live sessions and queues media invalidation; it does not infer attendance or clinical participation from a reservation.

Reminder rows capture session schedule version and registration version. The default lead is 30 minutes, configurable with `COMMUNITY_REMINDER_LEAD_MINUTES` (bounded1-1440). Rescheduling, cancellation and registration changes invalidate old generations. A due task enqueues one `community.session_reminder_due` event per valid reminder and marks it queued. The notifications backend checks `reminder_still_valid(reminder_id)` before materializing and applies the equivalent current session/generation/registration/member predicate before inbox access and each external push. The reminder expires at session start. Unconfigured push remains an explicit dispatch failure with an available authorized inbox, not a claimed send.

The global community policy lock serializes short scheduling/admission-policy transactions; there is no provider network I/O under database locks. User locks precede the policy gate and session row locks. Facilitator account eligibility uses nonblocking shared locks to avoid cross-actor lock inversions. Indexed lists use cursor pages capped at100, and related counts/own reservations are projected in SQL rather than per-row queries.

Tests use actual PostgreSQL for capacity, same-version mutation and overlapping-host races; they also cover permanent retries, removal/reinstatement, suspended and unapproved access, cached replay revocation, source/history immutability, naive/DST-offset timestamps, obsolete reminders and constant query counts.
