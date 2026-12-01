# Encrypted relay, version 2

The relay is running locally after74 actual patched native/browser SDK interoperability and persistence checks passed. Root delivered signed iPhone build32 in place and the handset has enrolled its endpoint through the real account authority/relay.32 corrects the native→Dart metadata mismatch found on31;128 focused and489 full mobile tests pass. The user confirmed the handset inbox displays “No messages yet.” This is development validation, not a production-readiness or independent audit claim; human two-sided testing requires an assigned, claimed and explicitly verified staff device. See root `docs/mobile-preview-handoff.md` for current evidence and limits.

`src/e2ee-main.ts` is a separate entry point from the disabled server-readable prototype. It imports no server-side message-decryption vault and accepts no plaintext health-message body. Both endpoint clients use the maintained upstream Matrix Olm/Megolm state machine. The service relays signed public keys, approved verification control traffic, device-encrypted packets and room ciphertext. It never generates, receives or stores an endpoint's private identity keys, ratchet state, room decryption keys, decrypted drafts or clinical message text. The deterministic helper belongs on the member endpoint; the relay has no bot-decryption identity.

## Run the relay

Use the private environment described in `.env.e2ee.example`, a dedicated PostgreSQL database, the existing Redis service and the existing Django authorization bridge. No message-decryption key is configured. `MESSAGING_IDEMPOTENCY_KEY` authenticates permanent request fingerprints and device cursors only; it cannot decrypt Olm/Megolm messages.

```sh
npm ci
npm run lint
npm run typecheck
npm run build
node --env-file=.env.e2ee --import tsx src/e2ee-migrate.ts
node --env-file=.env.e2ee dist/src/e2ee-main.js
```

For an injected environment, use `npm run migrate:e2ee` and `npm run start:e2ee`. Migrations affect only the `messaging_e2ee` schema in the selected messaging database. The old `npm start` remains guarded and does not silently become a plaintext fallback. Loopback is the default. LAN binding and private HTTP require explicit development exceptions. Production requires a trusted HTTPS authorization bridge and HTTPS/WSS termination before the loopback relay; local HTTP remains for synthetic tests only because authentication tokens and routing metadata also need transport protection.

## Wire contract

The shared source of truth is the repository's `docs/messages-e2ee-contract.md`. The service base is `/api/v1/messaging/e2ee/`. All requests require the existing MotherWell bearer token and stable `X-MotherWell-Device-ID`; encryption identity is independent of token refresh. Trailing slashes are accepted.

Canonical identity is `@<lowercase-account-uuid>:motherwell.local`; room identity is `!<conversation-uuid>:motherwell.local`. A device ID is 1–64 ASCII letters/digits/underscore/hyphen. Every public device and signed one-time/fallback key is checked using standard Matrix canonical JSON and the published Ed25519 public signature. The signed identity is immutable. Signature validity establishes key consistency, **not participant trust**: endpoints must require persisted SDK verification/fingerprint comparison and must not silently trust the directory or a replacement device.

| Endpoint | Relay behavior |
|---|---|
| `GET identity/` | Actor UUID/role, canonical user/device ID, enrolled, protocol `matrix-olm-megolm`, version2, authoritative `care_team_linked` |
| `POST keys/upload/` | Standard signed `device_keys`, `one_time_keys`, `fallback_keys`; standard one-time-key counts |
| `POST keys/query/` | Wrapper `{conversation_id?,request}`; standard key-query result |
| `POST keys/claim/` | Wrapper `{conversation_id?,request_id,request}`; atomic key claim and exact permanent retry |
| `PUT to-device/:event_type/:txn_id/` | Wrapper `{conversation_id?,roster_generation?,request}`; empty standard success only after durable accepted delivery |
| `GET sync/` | Device-bound `since` plus `limit` 1–100; standard to-device/device-list/key-count fields with opaque `next_batch` |
| `POST devices/:device_id/revoke/` | Owner-only lifecycle action `{submission_id}`; append-only revocation, immediate roster change |
| `GET/POST conversations/` | Authorized routing list or metadata-only create `{submission_id}` |
| `GET conversations/:id/` | Current authorized routing metadata |
| `POST conversations/:id/actions/` | Explicit `request_care`, `request_urgent`, `set_callback`, `resolve`; no clinical topic labels |
| `POST conversations/:id/claim/` | Currently assigned staff acceptance; fixes intended care account, grants no decryption keys |
| `GET conversations/:id/roster/` | Current generation and signed public bundles for member plus claimed eligible staff only |
| `GET/POST conversations/:id/events/` | Opaque standard `m.room.encrypted` room events; fresh writes require current generation |

Identity response is `{actor_id,actor_role,user_id,device_id,enrolled,protocol,version,care_team_linked}`. Conversation metadata retains `id,member_id,state,topic:null,priority,callback_requested,automation_active:false,version,assigned_to_id,created_at,updated_at,last_event_at`, plus `room_id,roster_generation`. Metadata mutation responses are `{conversation,event:null,created}`. Ciphertext-send responses use the same wrapper with the standard encrypted event. Inbox/history pagination is `{results,next_cursor}`.

Encrypted-event POST accepts only `{submission_id,roster_generation,type:'m.room.encrypted',content}`. Content is the upstream Megolm algorithm/ciphertext/session ID plus optional sender key/device ID. Sender identity, event ID, room ID and timestamp are derived by the relay. Sender/device mismatch, unclaimed recipient, resolved conversation and stale generation are rejected. A packet is not decrypted or reencrypted on the server. The client must durably stage exact ciphertext and ratchet advancement; retry reuses the same permanent submission and packet. Changed input under the same actor/device/request ID conflicts.

A conversation-specific to-device wrapper **requires** its roster generation. Cross-account delivery is limited to its owner and current claimed, actively assigned staff. Only encrypted Olm packets or bounded standard SAS/key-management control messages are accepted; `m.room.message` and plaintext `m.room_key` are rejected. Recipient curve keys must match the addressed signed device. Wildcard recipients are rejected in favor of explicit device IDs. SAS/fingerprint trust is still decided at the endpoints.

One narrow SDK-compatibility extension permits a no-conversation **public key query** to batch the caller's own identity and currently claimed peers across existing E2EE conversations. Each peer relationship is derived and freshly authorized by the bridge; there is no public directory, candidate-staff access or administrator bypass. An explicit conversation stays restricted to that conversation. Cross-account one-time-key claims, room key sharing, and ciphertext writes remain conversation scoped. A no-conversation key claim/to-device operation can target only the caller's own devices.

The upstream SDK retains former users in dirty-device batches after a participant leaves. A global batch that also requests at least one authorized target receives an empty device map for each unavailable target, allowing the SDK to retire stale devices. No public key for such a target is returned. A wholly unrelated global query and every out-of-roster explicit-conversation query remain forbidden. Previously verified history is retained only in encrypted endpoint journals, bound to the exact ciphertext/event envelope; new or modified events still require full SDK authentication and participant trust.

## Storage, delivery and revocation

PostgreSQL stores immutable opaque event/packet JSON and exact request receipts. Signed identity rows, event evidence, receipts, delivered device packets and revocation records reject UPDATE/DELETE. One-time keys are consumed atomically and can never be claimed again by a different request. Standard reusable fallback-key behavior is preserved separately from single-use keys. Replay returns the original claimed public bundle only after current participant checks.

Device enrollment and revocation take an exclusive roster lifecycle advisory lock; ordinary encrypted operations hold its shared side. This prevents a new or revoked device from slipping between roster inspection and a service-database commit. Each affected conversation advances generation immediately. Current care-assignment eligibility is reconciled through the Django bridge before key exchange/room operations. Membership changes also advance generation. Clients must invalidate the outbound group session and verify the replacement device set before a fresh send. An old pending generation cannot be newly submitted.

Device revocation is account-authenticated lifecycle metadata, not cryptographic approval of a replacement. It excludes the device from queries, claims, new device packets, incoming synchronization and future request contexts. Existing live sockets check enrollment again before notifications and on their heartbeat. An active owner's exact revocation retry is idempotent; self-revocation succeeds but subsequent requests/replays from that now-revoked device fail. The old device ID cannot be reenrolled with replacement keys. Revocation cannot erase plaintext or keys an endpoint already received.

The authorization bridge remains a bounded snapshot, at most five seconds and no cross-operation permission cache. It is rechecked per operation and protected response. Only current assignment permits staff access; administrator role alone never does. Cross-database revocation is not claimed to be an atomic transaction. A request already authorized before a concurrent external revocation may finish within its in-flight window.

Redis/outbox notifications contain only conversation/member IDs and version invalidations. PostgreSQL is authoritative. `/live` uses first-message `{type:'authenticate',token,device_id}`, then `authenticated`/`resync_required`; optional `subscribe`/`unsubscribe` uses conversation IDs. Authorized online inboxes receive `inbox_changed`; subscribed conversations also receive `conversation_changed`. Reconnect refetches durable data. Crypto device mailboxes use HTTP synchronization; clients acknowledge their cursor only after durable SDK processing. Cursors are actor/device bound and HMAC authenticated. Retries with the old cursor repeat the same device packets safely. Server/global revocation does not fabricate SDK decryption success.

## Validation and remaining gates

Run `npm test` with `MESSAGING_TEST_DATABASE_URL`, `MESSAGING_TEST_REDIS_URL`, and `MESSAGING_TEST_ALLOW_RESET=true` for real relay storage/delivery checks. The selected database must end `_test`; the fixture owns/drops only its test schema and uses a unique Redis namespace. Redis database numbers alone do not isolate pubsub channels. The relay tests validate signed standard public key objects and structural ciphertext fixtures; those fixtures deliberately do **not** claim cryptographic end-to-end proof. The independent cross-client harness must use the actual maintained Apple and browser SDKs for both directions, trust rejection, tampering and endpoint restart gates.

Current bounds: 20 lifetime device identities per account, 200 public keys per upload, up to100 claimed conversations for crypto sync/global key-query scope, up to100 requested key-query users, 20 explicit devices per user and maximum100 items per page. A staff inbox whose bridge assignment list requires pagination fails closed instead of silently hiding requests. Production pagination/retention and endpoint recovery are separate work. Unsupported cross-signing signature-upload and backup requests do not receive fabricated success. A clean install or lost crypto store needs a new unverified identity or a separately implemented user-held encrypted recovery/device-transfer flow; an administrator/password reset cannot recover E2EE history.
