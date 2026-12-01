# Care team messaging API

Routes are relative to `/api/v1/messaging/`. All require authenticated active users. The bearer authentication layer enforces verified email and staff MFA. Staff access requires a current care assignment to the member; administrative status does not grant access to all members.

| Method and path | Behavior |
| --- | --- |
| `GET conversations/` | Cursor-paginated inbox scoped to the member or assigned care team; optional `status` and `category` filters |
| `POST conversations/` | Member-only creation with an initial message; accepts `category`, `body`, optional `callback_requested`, and optional durable `submission_id` UUID |
| `GET conversations/{id}/` | Scoped conversation metadata |
| `GET conversations/{id}/messages/` | Separate cursor-paginated history, newest first |
| `POST conversations/{id}/messages/` | Send `body` and optional durable `submission_id` UUID; sender and conversation ownership are determined by the server |
| `POST conversations/{id}/transition/` | Assigned staff-only `assign`, `resolve`, `reopen`, or `flag` action with the current `version` |
| `POST staff/follow-up-requests/` | Assigned staff starts a deliberate member-facing conversation with `member_id`, permanent `submission_id`, a non-urgent category, and `body` |

Staff follow-up never sends internal review/concern notes automatically. It creates a normal private conversation, assigns the initiating staff member, and queues the same generic inbox/push notification as a staff reply. A permanent actor/submission identity prevents another message on retry. Current member eligibility and care assignment are locked/rechecked for new writes and cached replay. The dashboard exposes the form from the member's enrollment detail.

New mobile clients must generate and persist one `submission_id` UUID for each intended conversation or message before sending it, and retain it through ambiguous responses, app restarts, and retries. Reuse the same UUID with the same content; generate a new UUID only for a new intended message. Permanent submission receipts retain the original actor, operation, source identifiers, and keyed payload fingerprint independently of the short response cache. A retry with a new HTTP idempotency key after cache cleanup returns the original authorized conversation/message without another message, notification, concern, or version increment. Changing content or destination under that UUID returns HTTP 409. Retrying an already-saved message may return that message after its conversation was resolved; this never reopens the conversation. Original conversation owner/category, message evidence, and submission receipts are protected by database guards.

`submission_id` remains optional for compatibility with older API callers. Callers omitting it have only the configured response-cache retention window (24 hours by default); a new key or retry after cleanup can create a new message. Staff dashboard reply forms include a stable submission UUID, while legacy forms remain accepted.

All POST routes require `Idempotency-Key`. A retry with the same actor, operation, key, path, and payload returns the original successful response. A different payload using that key returns HTTP 409. Current object authorization is rechecked before cached responses are returned. On replay, clients should use the replay header and reload conversation metadata when they need its latest version.

Categories are `general`, `mental_health`, `therapist`, `program`, and `urgent`. An urgent member message sets the inbox flag and creates or updates a linked concern through the crisis workflow. One open concern tracks an urgent conversation; a later member update advances its version, while staff replies do not fabricate member concerns. This does not perform clinical diagnosis or imply continuously monitored emergency support. Published care-hours/response notices remain a separate approved configuration.

Bodies are nonblank text with an 8000-character maximum. Attachments, member-to-member messages, edits, and deletion are not exposed. Lists contain identifiers and metadata rather than nested message histories. Unknown input fields are rejected, including attempts to set a different member or sender.

Staff transition examples:

```json
{"version": 3, "action": "assign", "assigned_to": "a-current-care-staff-UUID"}
```

```json
{"version": 4, "action": "resolve"}
```

```json
{"version": 5, "action": "reopen"}
```

```json
{"version": 6, "action": "flag", "flagged": true}
```

Use JSON `null` for `assigned_to` to unassign. An assignee must be active care staff with a current assignment to the same member. Members cannot change assignment, flags, or conversation state. A resolved conversation rejects replies until authorized staff explicitly reopen it. A stale version returns HTTP 409 instead of overwriting newer activity.

Writes lock the conversation row. Staff writes also lock the relevant care-assignment rows in a stable order, so revocation and reassignment do not silently race the write. A new message increments the conversation version, making a stale resolution conflict. Audit records and the encrypted `messaging.message_created` outbox event commit in the same transaction; only identifiers go into the event, and message bodies stay out of audit metadata.

The dispatcher materializes generic authenticated inbox notifications and eligible push-delivery work for `messaging.message_created`. Member messages route to currently assigned staff; staff replies route to the member. Source access is rechecked during materialization and immediately before sending. Provider credentials and real-device validation remain required for actual push delivery. Conversation history remains available independently of notification delivery.

Indexes support member inbox pagination, status queues, assignee/status filters, and conversation message pagination. Read serializers access scalar fields and foreign-key identifiers directly; their query count does not grow with the number of returned conversations or senders.

Message bodies are encrypted at rest through an authenticated-encryption model field, including bulk ORM inserts. Authorized application reads see the original text; corrupt or unexpected stored formats fail closed. Migration 0003 backfills legacy plaintext in bounded 500-row batches under a transaction/DDL lock and restores the evidence guard before commit. It is deliberately irreversible; production rollout requires a validated encrypted backup, deployment access that can perform the guarded migration, and an appropriate maintenance window. Message rows are append-only in PostgreSQL, including through bulk ORM updates and deletes. Linked concern evidence therefore retains the original sender, conversation, and body. Corrections belong in new messages; a future read-receipt feature must use separate records. Controlled retention and erasure need a reviewed privileged procedure.
