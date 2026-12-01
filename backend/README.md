# MotherWell backend

Django 5.2 LTS, Django REST Framework, PostgreSQL, Celery, and Redis. Python 3.13 and exact dependencies are recorded in `.python-version` and `uv.lock`. The backend covers enrollment, messaging, wellness, concern review/escalation, community discussions, scheduling, group-video control, My Program, and notifications; the complete MVP and production rollout remain in progress.

## Implemented

| Area | Behavior |
| --- | --- |
| Accounts | Registration, verification/resend, login, hashed opaque sessions, rotating refresh tokens, logout, password recovery, versioned name updates |
| Staff authentication | Password plus TOTP, bounded challenges, replay prevention, trusted-terminal MFA provisioning |
| Authorization | Explicit roles and member-care assignments; administrator status alone does not expose protected member records |
| Enrollment | Versioned maternal profile, configurable questionnaire, published consent versions, encrypted signature/answer evidence, staff lifecycle transitions |
| Messaging | Private conversations, five categories, callback requests, paginated history, assignment, flags, resolution/reopening |
| Wellness | Clinically published check-in versions, encrypted evidence, permanent submission IDs, assigned review queues, clinical review for urgent flags, descriptive same-version trends |
| Concerns | Direct reports and linked check-in/message sources, follow-up/referrals, clinical escalation, versioned closure/reopening, immutable internal history |
| Crisis resources | Public reviewed resource publications, regional directory filters, policy/review metadata, independent of member authentication and Redis |
| Community | Approved-member aliases, moderated posts/comments, versioned guidelines, mutual block filtering, encrypted reports/evidence, explicit moderator grants, community-only suspensions |
| Group sessions | Time-zone-aware schedules, host assignments, capacity-safe registration, removal/reinstatement, lifecycle history, versioned reminders |
| Group video | Disabled-by-default LiveKit Cloud adapter, media-disabled initial credentials, host admission, signed webhooks, fenced provider operations, explicit pending revocation |
| My Program | Own enrollment summary, approved program/service publications, bounded session summaries, scheduled/expiring announcements, versioned administrator editorial history |
| Notifications | Authenticated source-filtered inbox, explicit push preferences, encrypted session-bound devices, bounded FCM HTTP v1 dispatch, retries, token invalidation, provider-acceptance status |
| Staff dashboard | MFA browser sessions, scoped overview/queues, enrollment review, wellness/concern/conversation workflows, moderation/session controls, program publishing/history |
| Reliability | Database-backed idempotency, transactional encrypted outbox, leased delivery, finite retries, explicit dead letters |
| Operations | Database migrations, append-only evidence/audit triggers, bounded maintenance, health endpoints, OpenAPI, and CI checks |

Endpoint contracts are in [accounts](accounts/README.md), [enrollment](enrollment/README.md), [messaging](messaging/README.md), [wellness](wellness/README.md), [concerns](crisis/README.md), [public resources](support_resources/README.md), [community](community/README.md), [sessions](community_sessions/README.md), [video](video/README.md), [My Program](programs/README.md), and [notifications](notifications/README.md). Browser workflows and security are documented in the [staff dashboard guide](staff_dashboard/README.md).

## Local setup

Run these commands from `backend/`. Install Python 3.13, uv, and Docker with Compose, or supply equivalent local PostgreSQL and Redis services.

```bash
cp .env.example .env
docker compose up -d
uv sync --frozen
uv run python manage.py migrate
uv run python manage.py runserver 127.0.0.1:8000
```

The Compose credentials and local encryption key are development fixtures only and are rejected by production settings. Local email defaults to an in-memory backend. For explicitly requested device testing, local settings alone accept `DEVELOPMENT_TERMINAL_VERIFICATION_CODES=true`: valid issued six-digit codes are printed by `run_local_delivery` after the normal eligibility/expiry/generation checks. Production never enables that branch. Passwords and reset links are never printed. `DEVELOPMENT_EMAIL_DIRECTORY` can select a private ignored file inbox for reset delivery tests; restrict its permissions and clear consumed synthetic test mail. Run `uv run python manage.py run_local_delivery` only with local settings; it processes bounded batches and closes connections on shutdown. The member web reset is served at `/reset-password`, removes the link secret before rendering, uses a separate encrypted five-minute recovery cookie and CSRF, and reuses the password-reset service to hash the password and revoke old sessions.

Start the worker and scheduler in separate terminals:

```bash
uv run celery -A config worker --loglevel=WARNING --concurrency=2
uv run celery -A config beat --loglevel=WARNING
```

Set `DJANGO_SETTINGS_MODULE=config.settings.local` in those terminals, or export the development `.env` settings through your local runner. Worker entry points otherwise default to production and require its explicit configuration. Run one scheduler instance. Requests write outbox events directly to PostgreSQL, so a broker outage does not turn a committed record into a lost notification.

Create the first privileged account with the normal interactive command, then provision its TOTP device from a trusted terminal:

```bash
uv run python manage.py createsuperuser
uv run python manage.py enroll_staff_mfa --email your-admin-address
```

The provisioning URI is a secret. Store and deliver it through the authorized account-recovery process; do not paste it into tickets or logs. Open `/staff/` and sign in with the staff password and TOTP code. Standard Django admin HTTP routes are not exposed. Administrator-only dashboard workflows now manage accounts, staff invitations, care assignments, moderator grants, privacy requests, and safe administrative activity. MFA secret provisioning/recovery remains a trusted deployment operation. Administrator access alone does not grant clinical detail or moderation privileges.

Enrollment stays closed until approved documents and a questionnaire are published with the [enrollment management commands](enrollment/README.md). No clinical questions, consent wording, eligibility policy, or fake approved content is seeded.

## Care operations configuration

Provision verified care/clinical accounts through the trusted staff-account process and enroll their MFA devices. Clinical users publish approved check-in templates and crisis-resource bundles; administrator status alone cannot approve those clinical definitions. Activate/revoke member access through a trusted administrator terminal:

```bash
uv run python manage.py set_care_assignment --actor admin@example.test --member MEMBER_UUID --staff STAFF_UUID
uv run python manage.py set_care_assignment --actor admin@example.test --member MEMBER_UUID --staff STAFF_UUID --inactive
uv run python manage.py crisis_queue_status
```

Assignment updates are role-validated, nonblocking when eligibility is changing, idempotent, and audited only when the state changes. Revocation keeps historical records and removes staff API/dashboard visibility, including cached mutation replay access.

Check-in review and concern resolution are separate. Urgent or ever-escalated concerns require a clinical actor to close; urgent check-ins require clinical completion. These are conservative authorization defaults for client review, not diagnostic rules or a clinical protocol. Internal notes are shared assigned-team coordination records, not private psychotherapy notes; a separate restricted-note feature would require explicit policy and access controls.

A first report from an unassigned member remains durable but is not visible to staff APIs until a current member assignment is established. The aggregate queue command highlights unstaffed work and missing clinical coverage without exposing identifiers/evidence. Reviewed routing, staffing, response expectations, current public resources, and actual alert delivery must be established before a live pilot. No part of the backend promises continuous emergency monitoring.

## Community and video operations

The MVP community includes scheduled sessions plus moderated posts/comments. Provision an explicit community-moderator grant and publish client-approved guidelines before opening participation:

```bash
uv run python manage.py set_community_moderator --actor admin@example.test --user STAFF_UUID
uv run python manage.py publish_community_guidelines --actor moderator@example.test --revision 1 --title 'Community guidelines' --file /path/to/approved-guidelines.txt
```

Member participation requires a verified, active account without a Community suspension or an explicit opt-out. Verified members can browse both session formats and Discussions before enrollment approval or guidelines acceptance. Video admission still requires registration. Staff need a moderator grant for moderation and hosting. Community suspension restricts Community participation while preserving private care, wellness, and crisis-support access. Posts, comments, original report evidence, and private moderation notes are encrypted. Aliases and opaque identifiers protect clinical and legal-name records in peer responses.

Session registrations reserve capacity under a session lock. All scheduling and admission-policy mutations use a shared transaction-scoped policy gate, then domain row locks. The gate is exclusive for these short mutations; it serializes competing admission, block, suspension, and scheduling changes. Database invalidation triggers also mark existing media grants pending when upstream eligibility changes. Provider calls run outside transactions, and repair/reconciliation workers process bounded batches. Cursor lists project related state in SQL, with query-count regression coverage.

Configure `VIDEO_ENABLED=true`, `LIVEKIT_URL=wss://PROJECT.livekit.cloud`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`, and the signed webhook endpoint only after provisioning the Cloud project. Initial tokens last 30-120 seconds and grant no publishing, subscription, or administrative privileges. A signed connection event and explicit host admission precede provider-confirmed media enablement. LiveKit Cloud token revocation is required; this adapter does not support self-hosted LiveKit. Recording is disabled in application grants; verify the project defaults as part of deployment.

Blocks filter discussion visibility in both directions. The first video reservation keeps its place; a block created while both members share a room revokes the requester's access. Removal remains `revoke_pending` until the provider confirms enforcement. Pending revocations quarantine new room access, and a provider failure never counts as a confirmed disconnect. A full reconnect after the initial credential window requires release, a fresh admission/identity, and host readmission. Disabling video stops new access and schedules cleanup; retain valid provider credentials until that cleanup is confirmed.

Run the worker and beat for session expiry/reminders, video-operation processing, and eligibility reconciliation. Inspect `video_queue_status` and use `retry_video_operation OPERATION_UUID` after correcting a provider failure. No live media or Cloud account was used in automated verification. Physical-device media, webhook propagation, removal/token revocation, reconnection, provider capacity, and vendor arrangements require staging validation with the actual project.

## My Program and push operations

Program administrators use `/api/v1/program/staff/` to create and publish approved overview and service revisions and announcements. Published content is immutable. A replacement program revision supersedes the current one, and announcements can be withdrawn. Announcement visibility and outbox availability respect their `visible_from` time and optional expiry. Active verified members can read published program information and currently visible announcements. Community restrictions suppress session summaries while preserving program and private care access. Reservations record participation intent.

`/api/v1/notifications/` provides owned device registration, preferences, inbox, unread counts, and read receipts. Push requires explicit account opt-in and device permission. At most five usable installations are permitted; tokens are encrypted/write-only and bound to the registering authentication session. Logout revokes the binding; login/token rotation requires re-registration. Shared-device account switching requires a fresh installation UUID for the new account. Old queued work never retargets a rotated binding, and new devices do not receive historical inbox broadcasts.

Configure `PUSH_ENABLED=true`, `FCM_PROJECT_ID`, `FCM_SERVICE_ACCOUNT_FILE` (an absolute secret-mounted service-account JSON path), and `FCM_PUSH_TTL_SECONDS` (60-86400). Production startup checks the project, credential-file structure, fixed OAuth endpoint, and lifetime. The adapter uses scoped Google service-account authorization and fixed verified HTTPS FCM endpoints. Apple delivery goes through Firebase and requires APNs credentials and application configuration in that project. See the [FCM setup contract](notifications/providers/README.md).

Every push has generic text and only a notification UUID/schema version. Protected detail is retrieved after authentication, with fresh source authorization. Push is at least once; clients deduplicate UUIDs and refresh the inbox. Provider acceptance, actual device delivery/display, and read receipts are separate. Collapse behavior may combine generic hints. A notification already in provider transit can arrive after logout or source withdrawal; it contains no protected detail. Live FCM/APNs delivery, permission handling, account switching, token refresh, foreground/background behavior, and navigation still require physical-device staging tests.

## API conventions

- Base path: `/api/v1/`. Bearer authentication uses `Authorization: Bearer <access>`.
- Access tokens expire after 15 minutes by default. Refresh rotates both tokens; synchronize refreshes in the Flutter client because exactly one concurrent refresh of the old token succeeds. Member refresh expiry is 30 days; staff expiry is 8 hours, with no sliding extension.
- Domain mutations, including enrollment, messaging, community, scheduling, video, program publishing, and notification settings/read actions, require an `Idempotency-Key` containing 8-200 non-space printable ASCII characters. Generate a fresh high-entropy key for each intended action and retain it for retries.
- Reusing the same actor/operation/key with the same path and JSON payload returns the original successful body and status with `Idempotency-Replayed: true`. A different request returns 409. Current authentication and object permissions are rechecked before replay.
- Successful idempotency records are retained for 24 hours; after cleanup, a reused key can represent new work. Never depend on keys to prevent duplicates forever. Business uniqueness constraints protect permanent invariants independently.
- Posts, comments, reports, session drafts, and program/announcement drafts additionally use permanent submission UUIDs. Video credential replay has a shorter lifetime and rechecks the exact credential expiry and admission version before returning a cached token.
- Updates that expose a version require the current version. A stale version returns 409; reload before intentionally submitting a new update. Retry a transport failure with the original key and body.
- Lists use cursor pagination, default 25 and maximum 100 items. Follow the returned `next` link; message history is a separate endpoint, not an unbounded nested array.
- Inputs accept JSON objects only. The API rejects unknown/read-only fields, duplicate JSON keys, nonfinite numbers, excessive nesting, and bodies over 64 KiB. Uploads are not exposed.
- API responses are `no-store` and include `X-Request-ID`. Unexpected errors return a generic code and correlation identifier, not SQL, exception text, credentials, or health information.
- All datetimes are timezone-aware UTC. Display-time conversion belongs in the client.

Generate the OpenAPI contract locally:

```bash
uv run python manage.py spectacular --validate --fail-on-warn --file /tmp/motherwell-openapi.yaml
```

The HTTP schema endpoint is restricted to authenticated administrators.

## Transactions and database design

Business logic lives in service functions rather than being repeated in API views. A write, its audit event, its outbox events, and the idempotency snapshot commit in one transaction. External network calls run outside that transaction.

Database uniqueness and check constraints enforce canonical email identity, one enrollment/profile per member, one signature per member/document version, valid state/date combinations, and versioned history. Immutable-evidence and audit triggers protect against ordinary SQL or bulk-ORM rewrites, not a privileged database owner who can remove triggers. Production uses a separate least-privilege application role and a controlled migration role.

Row locks serialize token rotation, signing, enrollment transitions, conversation activity, and staff assignment access checks. Protected writes and cached replays lock and recheck the actor/session before domain changes, with a consistent user-to-session-to-domain lock order. Optimistic versions reject stale clients. Shared/exclusive transaction-scoped advisory locks serialize publishing consent requirements against member submissions without serializing all members against one another.

Querysets apply member ownership/assignment restrictions before listing or retrieving data. Related objects are selected explicitly; tests compare query counts as the number of returned records grows. Composite indexes match member history, inbox/state filters, cursor ordering, assignment checks, and the runnable outbox queue. Inspect query plans with representative data before changing indexes for new workloads; constant query counts alone do not establish production latency.

## Connection and memory bounds

The PostgreSQL pool has a default maximum of five connections **per process**, zero persistent Django connection age, five-second checkout/connect timeouts, connection health checks, and idle/lifetime limits. Transactions have statement, lock, and idle-in-transaction timeouts. Server-side cursors are disabled for pool compatibility.

Budget connections as `web processes x web pool maximum + worker processes x worker pool maximum + scheduler/management connections + operational reserve`. The default Gunicorn configuration uses two processes and four threads each. Adjust pool sizes and process counts together against the database limit; adding workers increases the total pool budget. Do not stack this application pool with another pooling layer without revisiting the deployment design.

Gunicorn preload is disabled so open pools are not shared across forks. The Redis throttle client has a ten-connection limit and socket timeouts. Worker prefetch, task time limits, process recycling, memory recycling, finite retry budgets, and bounded cleanup/delivery batches limit resource growth. No unbounded per-member cache or request-spawned thread is used.

The outer ASGI guard rejects excessive bodies before Django accumulates them, including unknown and health paths. WSGI/ASGI deployments also require hard edge body, connection, and timeout limits. These measures bound known growth paths; they do not substitute for load tests and long-running memory monitoring at the agreed launch workload.

## Background delivery and maintenance

The dispatcher claims small batches with `SELECT FOR UPDATE SKIP LOCKED`, finite leases, and lease identifiers that prevent a stale worker from acknowledging a newer claim. Expired leases can be reclaimed. Repeated failures or hard crashes exhaust a finite delivery budget and retain an explicit failure for operators.

Email verification and recovery delivery are implemented with Django's email backend. SMTP delivery is **at least once**: a crash after an external send but before acknowledgment can resend an email. Database effects are protected independently; exactly-once external delivery requires a provider idempotency mechanism.

Domain notification events now materialize an authenticated inbox and per-device push operations. Outbox `delivered_at` for these topics means the bounded fanout completed, not that a device received anything. Recipient routing is server-owned:

| Event | Recipients |
| --- | --- |
| Enrollment submitted/status changed | Member and currently assigned eligible staff |
| Member message | Currently assigned eligible care staff |
| Staff reply | Conversation member |
| Check-in/review and concern/follow-up/escalation | Currently assigned eligible staff; internal notes are never sent to members |
| Community posts/reports | Explicit active moderators |
| Session changes | Current registered community-eligible members and assigned eligible hosts |
| Registration changes / session reminders | Own eligible member; reminder generation, registration, and future session are rechecked |
| Published announcements | Approved members within the bounded broadcast audience |

Fanout pages at most 100 recipients, using SQL recipient selection and bulk device work. A permanent business-source checkpoint survives seven-day delivered-outbox cleanup, preventing duplicate events from notifying later accounts/devices or resetting a completed broadcast. Current membership and source visibility are checked on inbox access and immediately before every push attempt. Withdrawn/expired announcements, revoked assignments, superseded generations, opted-out devices, and logged-out sessions cannot gain access through cached work. Source filters and broadcast eligibility use current policy; the inbox is not a frozen membership snapshot.

The push worker handles at most three operations per task, with fenced leases, finite attempts, bounded backoff/Retry-After scheduling, safe failure codes, and conditional invalid-token deactivation. No network I/O occurs inside a database transaction. Disabled/misconfigured push leaves explicit failed dispatch work and an available inbox. Unknown outbox topics remain `delivery_not_configured`. Previously failed supported domain events can be reviewed/requeued after upgrade; stale sources are suppressed. Inspect aggregate status and retry corrected work without printing payloads:

```bash
uv run python manage.py outbox_status
uv run python manage.py requeue_outbox EVENT_UUID
uv run python manage.py push_queue_status
uv run python manage.py retry_push_delivery DELIVERY_UUID
uv run python manage.py purge_auth_records --help
```

Celery beat runs bounded cleanup for expired idempotency snapshots, old delivered outbox records, and expired/revoked authentication records. Failed events need an operational review/requeue/retention procedure; monitor their age and count. Clinical records, consent evidence, audit history, notification routing/read history, device metadata, push operations, and permanent fanout checkpoints are not automatically purged. Inactive device token ciphertext is cleared; retained operational metadata needs a reviewed retention/erasure procedure.

Expired server-side Django browser sessions also receive bounded cleanup. Staff cookies are Secure/HttpOnly/SameSite=Strict and scoped to `/staff/`; browser sessions require current staff eligibility and MFA, expire after 20 idle minutes by default, and retain the fixed eight-hour staff hard expiry. Browser-channel credentials cannot be used as API bearer/refresh credentials. Native forms use CSRF and same-origin referrer checks; the API retains its separate bearer authentication and no-referrer policy.

## Production configuration

Use `DJANGO_SETTINGS_MODULE=config.settings.production` and `uv sync --frozen --no-dev`. Configure an independent strong secret key, Fernet data key, explicit allowed hostnames, HTTPS app URL, sender/SMTP credentials, PostgreSQL URL, `DB_SSL_ROOT_CERT`, and TLS Redis/broker URLs. No secrets belong in Git. Staff setup emails use `PUBLIC_STAFF_URL`, an explicit HTTPS origin whose hostname exactly matches an allowed host; it must identify the backend/staff deployment. Tokens are removed from the address before the password form renders, expire from the anonymous browser session after five minutes, and remain single use through the password-reset service. Production rejects known local/test keys, non-PostgreSQL databases, plaintext Redis, weakening Redis query overrides, and invalid pool limits.

Generate new keys with `secrets.token_urlsafe(64)` and `cryptography.fernet.Fernet.generate_key()` in your secret-management workflow. Back up encryption keys separately under controlled access. Losing the data key makes encrypted evidence unreadable; do not rotate it without a migration/re-encryption procedure. Secret-key rotation also affects signed recovery links, idempotency/business fingerprints, and push-token deduplication digests. Recompute or retire affected device bindings through a reviewed migration before accepting new registrations under a replacement key; rotation needs an explicit rollout policy.

PostgreSQL uses `verify-full` with the supplied root certificate. Redis and Celery enforce certificate and hostname verification; `REDIS_CA_CERTS` can supply a private CA. Configure verified SMTP transport. Hosting/storage encryption, network restrictions, private backups, retention, restore drills, vendor agreements, and the client's clinical operating policies remain deployment responsibilities.

Terminate HTTPS at a trusted edge that overwrites forwarded scheme and client-IP headers and prevents direct access to Gunicorn. Only then enable `TRUST_HTTPS_PROXY=true` and set `TRUSTED_PROXY_IPS` to its exact source addresses. The edge must overwrite `X-Forwarded-Proto` and the single-value `X-Real-IP`; arbitrary client `X-Forwarded-For` is ignored. Without explicit trust, use end-to-end TLS rather than accepting forwarded headers. Rate limiting must also run at the edge for connection floods and distributed abuse.

Serve collected static files and start the API behind that edge:

```bash
uv run --no-dev python manage.py check --deploy --fail-level WARNING
uv run --no-dev python manage.py migrate
uv run --no-dev python manage.py collectstatic --noinput
uv run --no-dev gunicorn config.wsgi:application -c gunicorn.conf.py
```

Liveness is `/health/live/`. Readiness is `/health/ready/` and checks PostgreSQL and Redis without disclosing internal details. The scheduler, worker, queue lag/dead letters, database/pool saturation, email failures, and API error metrics need their own monitoring. Keep request bodies, query strings, passwords, tokens, email links, and message contents out of edge/application/APM logs.

## Verification

Use a disposable PostgreSQL database role with permission to create a test database. SQLite is intentionally not used because it cannot verify these locks, constraints, and PostgreSQL triggers.

```bash
DATABASE_URL=postgresql://motherwell:motherwell@127.0.0.1:5432/motherwell uv run pytest -q
uv run ruff check .
uv run ruff format --check --quiet .
uv run python manage.py makemigrations --check --dry-run
uv run pip-audit
```

The GitHub workflow runs the same checks against PostgreSQL. Tests cover cross-member/staff access, token/MFA/reset races, stale updates, duplicate retries, revoked-access replay, evidence immutability, query-count regressions, outbox leases/crashes, body/JSON limits, production configuration, and generic error handling. Community/session/video coverage adds reciprocal block and suspension races, capacity and host-overlap races, signed events, provider failure/lease recovery, stale enable acknowledgments, raw upstream invalidation, and an authenticated member/host/moderator journey. Program/notification tests cover publication and device-limit races, current-source authorization, bounded concurrent broadcast retries, outbox-retention deduplication, cancellation/withdrawal suppression, encrypted token rotation, expired sessions, provider response classification, OAuth cache bounds, and an authenticated announcement/inbox/push journey. Provider transport and signing use synthetic inputs; these checks do not establish live device/media behavior or production memory/latency limits.

## Launch readiness

Before enrolling members, confirm approved clinical, privacy, retention and deletion procedures, configure the deployment and provider accounts, rehearse backup recovery, and verify security, accessibility and device behavior at the expected load. Urgent member conversations create or update durable concerns for the care team to review under the approved escalation procedures.

The backend is built to support those workflows without inventing clinical thresholds or treating framework choices as a compliance determination.

See [operations and recovery](OPERATIONS.md), [privacy requests and retention](accounts/PRIVACY.md), and the [Render staging runbook](../docs/render-deployment.md) for deployment checks.

## Internal authorization for the separate Messages service

The TypeScript Messages service uses the existing mobile sign-in session. Django remains the account and care-assignment authority; this bridge stores no conversations, bot responses, message bodies, or new assignments. Existing legacy history retains its current ownership and care-assignment authorization.

New care-message writes now use the separate endpoint-encrypted transport. `MESSAGING_ALLOW_SERVER_READABLE_LEGACY` defaults to **false** in base and local configuration; production rejects an attempt to enable it. The isolated test settings explicitly enable historical synthetic API fixtures, and a developer may opt in only for controlled synthetic local compatibility checks. Keep this flag absent/false in a connected development or production Messages deployment.

With the default cutover, legacy member conversation creation, member/staff message appends, staff follow-up creation, direct domain calls, and cached/permanent write replays return HTTP 409 requiring the encrypted client. Staff reply/outreach forms are disabled. Current authorized historical reads and metadata-only management remain available, with staff pages labelled as legacy server-readable history. No historical content is deleted, converted to E2EE, re-encrypted, or automatically shared. New clients never fall back to these plaintext-body write APIs. Loading the guard requires a normal reviewed server restart; an existing worker does not change behavior merely because source or an environment file changed. A deployment must stop/drain old write-capable workers before declaring the cutover complete. No database migration is needed.

Configure `MESSAGING_SERVICE_SHARED_SECRET` with an independent random 32–256 character ASCII secret in both server processes. Keep it out of Flutter builds and client responses. Blank, malformed, or reused Django/data-encryption secrets disable the bridge with HTTP 503. Restarting a server to load this setting is an operator step; no database migration is required. Restrict the route to trusted server networking at the edge, use authenticated TLS between separate hosts, and do not log either credential header. Local development may use loopback HTTP between the two processes on the same Mac.

`POST /api/v1/internal/messaging/authorize/` requires both headers:

```http
X-Messaging-Service-Key: <independent server secret>
Authorization: Bearer <existing mobile access token>
Content-Type: application/json
```

The strict JSON body selects one operation:

| Operation | Request | Authorized scope |
| --- | --- | --- |
| `member` | `{"operation":"member"}` | The active verified member's own ID. |
| `scope` | `{"operation":"scope","member_id":"<uuid>"}` | The member's own ID, or an active verified staff account with MFA and a current active care assignment to that eligible member. |
| `staff_list` | `{"operation":"staff_list","limit":25,"after":"<optional last member uuid>"}` | Current assigned eligible member IDs only, in UUID order; default page size 25, maximum 100. |

Administrative status alone never grants access to member content. Browser-channel sessions are rejected. The bridge retains existing messaging eligibility rules and does not introduce an enrollment-approval requirement. Unknown fields, message text, and tokens in the JSON body are rejected.

Every successful response includes `actor_id`, normalized `actor_role` (`member` or `staff`), `session_id`, `checked_at`, and `valid_until`. `member` and `scope` additionally return `member_id`, `care_team_linked`, and `care_team_ids` containing current active verified assigned staff IDs. A roster above 100 fails closed instead of silently dropping recipients. `staff_list` returns `assigned_member_ids` and `next_after` (null on the last page). These IDs are internal authorization data; forward only the client-facing state a member actually needs. There are no names, email addresses, health bodies, raw tokens, or token digests in responses.

`valid_until` is the earliest of access expiry, refresh expiry, and five seconds after authorization began. A slow check that consumes this bound returns 503. Treat each response as a single-operation snapshot: do not cache across operations, persist it as a grant, or use a connect-time socket check for later deliveries. The Messages service must authorize each HTTP read/write, recheck immediately before a mutation, and recheck before every content response or outbound socket event. Expired decisions and bridge failures must prevent protected reads, writes, and delivery; authenticated responses use `Cache-Control: no-store, private`. Keep both service clocks synchronized and reject decisions older than the five-second bound.

This is deliberately bounded in-flight authorization, **not atomic revocation across databases**. A logout, disable, role change, or assignment revocation immediately after a successful check can race with the one operation already in flight. Its authorization window is at most five seconds and must not be extended by queues, retries, or socket buffers. Future stricter revocation guarantees require a shared transactional authority or an explicitly designed cancellation protocol. Members without assigned staff remain unassigned; this bridge creates no general pickup queue and promises no staffing availability.

The private route has a separate fail-closed Redis throttle of 600 checks per actor per minute, leaving the public API budget unchanged. It is excluded from the public API schema. Focused validation uses synthetic accounts and a disposable PostgreSQL database:

```bash
DATABASE_URL=postgresql://motherwell_test@127.0.0.1:55434/motherwell_test uv run pytest -q tests/test_internal_messaging.py
uv run ruff check core/internal_messaging.py tests/test_internal_messaging.py config/urls.py
uv run ruff format --check core/internal_messaging.py tests/test_internal_messaging.py config/urls.py
```
