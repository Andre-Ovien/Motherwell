# Personal daily mood

This is the member's self-reported daily diary, separate from clinically approved questionnaires. It requires no template, clinical publisher, score, flag rule or diagnostic interpretation. Happy, Calm, Okay, Worried, Sad and Overwhelmed are the fixed choices; the wire values are lowercase.

## Member API

`GET /api/v1/wellness/daily-mood/today/?offset_minutes=60` returns `{day, offset_minutes, record}`. The server computes the day from its clock and the member's current UTC offset, bounded to −840…840 minutes. An absent record is `null`; it does not prevent choosing or saving a mood.

`PUT /api/v1/wellness/daily-mood/today/` requires `Idempotency-Key` and this exact body:

```json
{
  "submission_id": "00000000-0000-4000-8000-000000000001",
  "day": "2026-11-20",
  "offset_minutes": 60,
  "mood": "calm",
  "expected_version": 0
}
```

The supplied day must equal the server-derived current local day. Version0 means create; subsequent changes on that day require the current positive version. The server supplies timestamps and returns `{record}` with201 for creation or200 for update. A record has `id`, `day`, `offset_minutes`, `mood`, `version`, `created_at` and `updated_at`.

Keep a pending submission's UUID, body and idempotency key unchanged. Permanent encrypted receipts are checked before the day boundary, so a successful request retried after midnight returns its original record/version without overwriting a later mood. Reusing that UUID with different values conflicts. A stale version or a new request for a past/future day returns409; refresh and obtain an explicit new choice before creating a new submission.

For this endpoint only, a successful exact-match response may also replay from an expired generic response-cache row that has not yet been cleaned up. Cache cleanup then falls back to the permanent submission receipt. Current account/session permissions and exact request-body matching are always rechecked. Other endpoints retain their existing expiry policy, and explicit credential replay-age limits remain hard limits.

`GET /api/v1/wellness/daily-mood/?start=2026-11-16&end=2026-11-23` returns `{results}` for start-inclusive, end-exclusive local calendar days. A range is limited to31days and one row per day, so there is no pagination. Historical stored days are authoritative; do not send an offset in this query. Only the signed-in member's records can be read/written.

## Care-team context

Assigned staff can read the same record DTO at `/api/v1/wellness/staff/members/<member UUID>/daily-mood/today/` and history at the sibling `/daily-mood/?start=…&end=…`. Each request checks active verified accounts and current care assignment; administrator status alone grants no access.

Staff today uses the offset from the member's most recently saved mood as the **last-known** member offset, never the staff browser's timezone. No previous mood means `{day:null, offset_minutes:null, record:null}`. A previous day is never relabelled today. A member who changes timezone without saving has not yet supplied a newer offset; staff presentation must not claim location/timezone tracking.

The selected-member staff Dashboard shows this read-only context in its existing messaging header: “Today’s mood: Calm · Self-reported”. No current record and unavailable data have distinct messages. It uses the same assignment-checking service and does not change the end-to-end encrypted message client, staff authentication or conversation routing. The label is available as care context before unlocking a conversation.

## Storage and boundaries

Mood values and permanent response receipts are encrypted using the existing application encryption key. This is server encryption, not the separate end-to-end Messages protocol. Operational dates, offsets, identifiers and versions remain available for bounded queries. Audit events contain identifiers/version only. Saves do not create clinical CheckIn rows, concerns, notifications, outbox deliveries or clinical classifications. Existing questionnaire publication and review guards remain unchanged.

Migration0005 adds only the daily record and durable submission tables, constraints and database guards. Normal development must be privately backed up before applying it. The ignored helper `backend/.local/backup_before_daily_mood.py` prepares and verifies a full custom-format backup without applying any migration. Execute that helper and the migration only after validation and authorized rollout; it is not invoked by application startup.
