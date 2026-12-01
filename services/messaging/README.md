# MotherWell Messages service

The new server-blind relay is documented in [E2EE.md](E2EE.md). Use its separate `start:e2ee`/`migrate:e2ee` entry points. The older server-readable prototype below remains disabled and is not a fallback.

**UNSHIPPED SERVER-READABLE PROTOTYPE.** The approved product direction is now true end-to-end encryption, which this prototype does not provide. The executable and migration launcher fail closed unless `MESSAGING_ALLOW_SERVER_READABLE_PROTOTYPE=true` is explicitly supplied in a nonproduction synthetic-test environment. Production startup is always rejected. The private development runtime deliberately omits this flag. No live member messaging or phone deployment is authorized through this prototype. The reusable authorization, durable receipt, outbox, and invalidation infrastructure will be adapted to the selected reviewed client-encryption protocol.

A separate TypeScript/Node.js service using Fastify, standard WebSockets, PostgreSQL, and Redis. Django remains the authority for existing accounts, revocable mobile sessions, and care-team assignments. The new service does not mint a second login or alter account relationships.

## Current delivery

Implemented: member inbox, first text plus explicitly automated five-topic welcome, durable ordered history, topic/callback/urgent care requests, assigned-staff acceptance, staff replies, resolution, exact immutable submission replay, and live inbox/conversation invalidations. A currently assigned staff member can accept a thread left active under a revoked former assignment; another currently assigned staff member cannot steal an active thread.

The structured assistant is not a clinical AI. It offers routing topics and saved-request acknowledgements. It does not diagnose, classify clinical urgency from free text, promise response times, create care assignments, or claim staff are monitoring. An urgent action immediately returns instructions to open the existing Emergency & Crisis Support route without making the user finish topic questions. Unassigned requests remain `awaiting_assignment` and require the existing administrator assignment workflow. There is no general clinical pickup queue and no administrator content-access bypass.

An online assigned staff socket receives `inbox_changed` when an eligible new request arrives. A saved request is not proof that offline staff received or accepted an alert. Push/email delivery and an administrator assignment-metadata queue are not implemented. Existing Django conversation history is not imported or silently merged. The new service starts its own conversation IDs/history. Attachments, recordings, images, read receipts, typing indicators, and external generative AI are not implemented.

## Run locally

Use a supported Node.js runtime (engine requires 22.12 or later), PostgreSQL, and Redis. The database role must own a dedicated messaging database/schema, not the accounts database. For isolated synthetic prototype evaluation only, copy `.env.example` to a private `.env`, explicitly opt in to the prototype guard, and fill it with independently generated secrets. Do not commit it. The Django bridge's secret must match the bridge key here; see the backend README for bridge setup.

```sh
npm ci
npm run typecheck
npm run build
node --env-file=.env --import tsx src/migrate.ts
node --env-file=.env dist/src/main.js
```

For an environment already populated by a private launcher, `npm run migrate` and `npm start` use the injected values. The service never generates replacement keys at startup. Stop it with SIGTERM/SIGINT; this does not stop the existing account server. The only schema touched by migrations is `messaging_service` in the configured database. The initial migration is transactionally idempotent and guarded by a migration advisory lock.

Default binding is loopback only. An explicit private development address plus `MESSAGING_ALLOW_LAN=true` is required for direct LAN binding. `0.0.0.0` is intentionally rejected. HTTP to the authorization bridge requires the explicit local-development exception and a private address; production requires HTTPS. A shared/production installation must terminate verified HTTPS/WSS in front of the loopback service and inject keys using the deployment's managed secret system. No TLS certificate or external provider is provisioned here. Proxy headers are not trusted automatically; per-IP limits therefore apply to the direct peer address until a specific trusted-proxy deployment is configured.

## Encryption and key rotation

This implementation provides **server-side encryption at rest, not end-to-end encryption**. Message text, topic-option content, and receipt response bodies use Node's standard AES-256-GCM implementation, a fresh random 96-bit nonce, a versioned envelope/key identifier, and authenticated row-specific context. The application server can decrypt them to perform the agreed structured intake and serve authorized clients. Routing metadata (member IDs, topic code, request priority/state, timestamps and staff linkage) is present in database columns. Database/infrastructure backup protection and access control are still required. Local development HTTP is explicitly unencrypted in transit; use synthetic data there.

Use different encryption, stable idempotency-HMAC, and bridge secrets. For an encryption-key rotation, change `MESSAGING_ENCRYPTION_KEY` and its key ID, retain old key material in `MESSAGING_PREVIOUS_ENCRYPTION_KEYS_JSON` (`{"old-id":"base64-key"}`), and retain the separate idempotency key. Old records/receipts stay readable; new records use the new key. Do not remove old keys until evidence and receipts have been safely reencrypted through a separately reviewed migration. Losing the keys loses access to encrypted history. This service does not implement a KMS connector or a bulk reencryption job. A future E2EE requirement needs a reviewed client protocol, staff-device keys, recovery and bot design; this AES wrapper must never be presented as E2EE.

No body or token is logged. HTTP errors are generic and do not echo rejected inputs or SQL exceptions. Redis carries only conversation/member IDs and version invalidations, never message text, bot content, or credentials. PostgreSQL is the source of truth; a transactional outbox durably records each invalidation. Publication may repeat after a crash, so clients treat it as a resync hint. The events and permanent receipts tables reject UPDATE/DELETE at the database level. Conversation routing state is mutable under a row lock; clinical event history is append-only. Production runtime-role privileges and migration credentials should be separated by the deployment administrator.

## Authorization semantics

Every operation uses the current opaque `mwa_` access token through the private Django bridge. No JWT assumptions, cached user roles, or secondary credential system are used. Members access only their own content. Staff need an active care assignment and the bridge's verified MFA staff session. Administrator role alone never grants clinical access. Exact receipt replay rechecks current scope before returning its encrypted result. Resource/operation/body/version differences under the same actor/submission UUID produce a conflict.

The bridge returns a snapshot valid for at most five seconds, bounded further by session expiry. The service rechecks after acquiring the database transaction lock, before a mutation, checks snapshot validity before committing, and checks again for each outbound socket invalidation/read response. Bridge failure, expired snapshots, Redis failure and database failure fail closed. Socket sessions are rechecked every three seconds; access to an individual conversation is rechecked per outgoing event. Pubsub reconnect forces clients to reconnect/resync rather than pretending no updates were missed.

This is a **bounded authorization snapshot**, not an atomic transaction across the Django and messaging databases. A revocation just after a successful check can race with the already-authorized in-flight operation; no cross-operation snapshot cache extends that window. Immediate linearizable cross-database revocation is not claimed. Deployments requiring that property need a shared transactional authorization boundary. The staff inbox currently rejects a paginated assignment scope instead of silently presenting a partial list; the mobile MVP is member-facing. Per-conversation staff access/claims still work for any currently authorized assignment. Expanding a very large staff inbox requires an explicit paginated scope contract.

## HTTP contract

Base: `/api/v1/messaging/`. Both trailing-slash variants work. All clinical endpoints require `Authorization: Bearer <existing access token>`. Responses have `Cache-Control: no-store`.

| Endpoint | Request / response |
|---|---|
| `GET readiness/` | `{mode:'structured',flow_version:1,urgent_action_supported:true,free_text_triage_configured:false,care_team_linked}` |
| `GET conversations/` | `limit` 1–100 (default25), optional opaque `cursor`; `{results,next_cursor}` |
| `POST conversations/` | `{body,submission_id}` →201 on first write; `{conversation,event,welcome_event,created}` |
| `GET conversations/:id/` | Conversation |
| `GET conversations/:id/events/` | Chronological events with same paging contract |
| `POST conversations/:id/events/` | `{body,submission_id}` → mutation |
| `POST conversations/:id/actions/` | `{action,expected_version,submission_id,topic?,callback_requested?}` → mutation |
| `POST conversations/:id/claim/` | Assigned staff only; `{expected_version,submission_id}` → mutation |

`body` is nonblank and at most 4,000 characters. `submission_id` is a permanent UUID. Send matching `Idempotency-Key` when available; a mismatch is400. Exact replay returns200 with `created:false` and the original response (including original welcome on first-send retry). Store an immutable action and UUID for a retry, never a different body under the same identifier. `expected_version` conflicts return409; refresh before making a new action rather than changing a pending retry. Accepted actions: `select_topic` (requires only `topic`), `request_care`, `request_urgent`, `set_callback` (requires only boolean `callback_requested`), `resolve`. A fresh send to a resolved thread is409; an authorized exact old receipt remains replayable.

Conversation fields: `id, member_id, state, topic, priority, callback_requested, automation_active, version, assigned_to_id, created_at, updated_at, last_event_at`. States: `bot_intake, awaiting_assignment, awaiting_staff, staff_active, resolved`. Topic is null or `general, mental_health, therapist, program, urgent`. Priority is `routine` or `urgent_requested`. `staff_active` has a staff ID and automation false; resolved also has automation false.

Event fields: `id, conversation_id, origin, sender_id, body, kind, options, created_at`. Origins: `member, automated_assistant, system, staff`. Member/staff events have the real sender UUID; automation/system have null. Kinds: `text, welcome, handover, status`. Only the welcome has five `{code,label}` options; other events have an empty options list. All dates are ISO UTC strings. Mutation: `{conversation,event,created}`, with `welcome_event` additionally present for first-send/create receipts. Error: `{code,message}`; typical status400 invalid input,401 invalid/revoked session,403 no scope,404 missing conversation,409 version/submission conflict,429 limit,503 dependency unavailable. Failed requests are never represented as empty inboxes.

Health: `/health/live` is process liveness only. `/health/ready` checks PostgreSQL schema and Redis; authenticated `readiness/` additionally checks the account bridge. A green process health check is not proof a particular member session is valid.

## WebSocket contract

Connect to `/api/v1/messaging/live`. Within five seconds send `{type:'authenticate',token:'<current token>'}`. Tokens are not placed in URLs. Server sends `authenticated`, then `resync_required`; refetch inbox/history from PostgreSQL-backed HTTP endpoints after every connection. Send `{type:'subscribe',conversation_id:'uuid'}` (maximum20) or `unsubscribe`; `subscribed` confirms access. `ping` yields `pong` after a fresh authorization check.

Every authorized changed conversation sends `inbox_changed` with `conversation_id,version`, including new conversations not subscribed yet. A subscribed conversation also sends `conversation_changed` with the same IDs/version. Fetch durable data over HTTP; there are no message bodies in these live notifications. Unauthorized staff never receive another member's metadata. Session revocation closes1008; service/pubsub gaps close1013 and require reconnect/resync. Reconnection/backoff is a client responsibility. This is an at-least-once invalidation path, not an exactly-once socket delivery claim. Message sends use durable HTTP submissions rather than fire-and-forget WebSocket writes.

## Validation

```sh
npm run typecheck
npm run build
npm test
```

The unit/HTTP tests use injected controlled authority/storage. Real integration tests additionally exercise PostgreSQL, encrypted evidence/receipts, Redis outbox publication, actual WebSockets, retries, handover, account scope, revocation, reconnect and dependency failures.

For real tests set `MESSAGING_TEST_DATABASE_URL`, `MESSAGING_TEST_REDIS_URL`, and `MESSAGING_TEST_ALLOW_RESET=true`. The database name must end `_test` and its role must be separate from the development runtime role. The integration fixture **drops and recreates only the `messaging_service` schema in that explicitly selected test database**, then cleans it up. Never point it at a shared/live database. A random Redis namespace isolates its pubsub channel; Redis database numbers alone do not isolate pubsub. No live accounts or staff assignments are created by these tests. Cross-service tests with the real Django bridge are owned by the backend integration reviewer.
