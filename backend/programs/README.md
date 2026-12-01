# My Program backend

My Program exposes published program information and support services, announcements, and links into the existing community-session workflow. No approved program wording or service catalog is seeded.

## Member access

Routes are relative to `/api/v1/program/`:

| Method and path | Purpose |
| --- | --- |
| `GET /` | Current published program, up to five upcoming sessions if community-eligible, and links to paginated announcements and own registration history. Includes any legacy enrollment summary for API compatibility. |
| `GET publication/` | Current published overview and support-service catalog |
| `GET announcements/` | Cursor-paginated currently visible announcement summaries |
| `GET announcements/{id}/` | Visible announcement body |
| `GET participation/` | Own paginated video connection attempts and provider-confirmed media admission evidence |
| `GET staff/members/{member_id}/participation/` | Current assigned care team's view of that member's same participation evidence |

Program information and announcements require an active verified member account. Staff roles use their authorized staff routes. Community eligibility governs session summaries independently. Session history records the member's own reservations and their status.

Draft, future, expired, and withdrawn announcements are absent from member querysets and return 404 on detail. Summary/list responses exclude announcement bodies; detail fetches the protected body after current authorization. No legal names, contact information, clinical fields, or peer rosters are included.

Participation history remains available to the member after enrollment or community eligibility changes, provided their account remains active and verified. Each entry identifies the session and one video access attempt. `connected_at` records the signed provider connection to the waiting room; `admitted_at` records the first valid media-enable acknowledgment after host admission; `provider_access_revoked_at` records provider-confirmed revocation, not actual departure time. Empty timestamps mean unconfirmed, including historical admissions predating this evidence field. No duration, attendance certification, clinical engagement, or connection is inferred from a registration. A failed or invalidated enable acknowledgment never establishes admission evidence. Provider identities, participant SIDs, peer records, session descriptions, and internal moderation reasons are excluded. Evidence timestamps are write-once in PostgreSQL; ordinary application deletion of admission history is prohibited. An indexed per-member cursor bounds history reads without per-entry related queries.

## Program administration

Editorial routes require an active verified `admin` role, using the existing staff MFA authentication. A care/clinical role or `is_staff` flag alone grants no access. Administrative program permissions do not confer clinical record access.

| Method and path | Purpose |
| --- | --- |
| `GET, POST staff/publications/` | List program revisions or create a draft |
| `GET staff/publications/{id}/` | Draft/published/withdrawn program content |
| `POST staff/publications/{id}/actions/` | Versioned update/publish/withdraw |
| `GET staff/publications/{id}/history/` | Immutable editorial evidence/history |
| `GET, POST staff/announcements/` | List announcements or create a draft |
| `GET staff/announcements/{id}/` | Full editorial announcement content |
| `POST staff/announcements/{id}/actions/` | Versioned update/publish/withdraw |
| `GET staff/announcements/{id}/history/` | Immutable editorial evidence/history |

All mutations require `Idempotency-Key`. Creation also requires a permanent `submission_id` UUID; a changed payload under the same creator/submission ID conflicts even after transient replay snapshots expire. Program creation takes a unique positive `revision`, `title`, `overview`, and `services` list. Services contain distinct slug `key`, `title`, `description`, and optional HTTPS `url`; at most 20 services are accepted. The catalog describes approved program services; no appointment booking, referral integration, or clinical assessment is implied.

Announcement creation takes `submission_id`, `title`, `body`, `visible_from`, and optional `expires_at`. Datetimes require explicit UTC offsets, and expiry must follow visibility. Publishing an already expired draft is rejected. A published future announcement becomes visible at `visible_from` and expires automatically through query-time filtering; no scheduler transition is needed for visibility.

Actions take `expected_version`, `action` (`update`, `publish`, or `withdraw`), optional private `note`, and full `changes` only for draft updates. Withdrawal requires a nonblank reason. Only drafts can be edited or published. Published content and its visibility window remain immutable; publish a replacement for changes. Withdrawal is terminal. Publishing a program revision atomically supersedes the current publication and requires a revision greater than the current one. At most one publication is current.

## Security and reliability

Bodies, program service descriptions, and editorial evidence/notes are encrypted at rest. Audit entries contain only identifiers, state, and version. PostgreSQL guards retain original creator/submission identity, enforce version progression and terminal states, prevent rewriting published content, and protect append-only history. These guards do not protect against a database owner who can remove them; retention/erasure requires a reviewed privileged process.

Writes lock the fresh actor first, then a short transaction-scoped program publication gate, then content rows. This gate serializes current-publication swaps and concurrent draft actions without peer-account lock inversion. Stale versions return 409. Authentication and current admin eligibility are rechecked before a cached mutation response is replayed. Queries use cursor pages capped at 100 and bounded summary slices; related session counts and own registration projections are calculated in SQL.

Publishing an announcement emits `programs.announcement_published` with only `announcement_id` and publication `version`. Its outbox availability is delayed until `visible_from`. Notification fanout/push delivery is handled by the notifications backend, which must recheck current publication, expiry, and recipient eligibility. A queued event does not mean a device received a notification. Withdrawal or expiry removes source visibility; sensitive content is always fetched through authorized endpoints.

Tests use actual PostgreSQL for publication/version races, uniqueness and evidence triggers, current-publication consistency, permanent submission deduplication, revoked-role replays, schedule boundaries, bounded input, query counts, community-restriction independence, and private session summaries.
