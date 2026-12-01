# Concern review and escalation backend

The concern backend connects member requests, urgent check-ins, and urgent care-team conversations to durable staff work. It records routing, follow-up, referral/intervention documentation, closure, and reopening. It does not diagnose, contact emergency services, or imply continuously staffed monitoring. Actual clinical protocols, staffing, and response expectations remain MotherWell's responsibility.

## Endpoints

All routes below are relative to `/api/v1/crisis/concerns/` and require authentication. Members see only their own reports and public workflow metadata. Care, clinical, and administrator roles need a current care assignment to the member; role or superuser status alone does not grant access.

| Route | Methods | Access and purpose |
| --- | --- | --- |
| `/` | GET, POST | Member list and direct concern submission |
| `/<id>/` | GET | Member's own concern details |
| `/staff/` | GET | Scoped staff queue, with status, priority, origin, assigned_to, member, source_checkin, and source_conversation filters |
| `/staff/<id>/` | GET | Scoped staff concern details and original report |
| `/staff/<id>/actions/` | POST | Versioned assignment, escalation, follow-up, closure, and reopening |
| `/staff/<id>/events/` | GET | Separate paginated internal history with encrypted notes decrypted for authorized staff |

Member responses explicitly report `continuously_monitored: false` and never contain internal follow-up notes, intervention/referral documentation, staff history, or staff-only assignee information. Source IDs link to separately authorized check-in/message endpoints; their clinical contents are not copied into concern notifications or nested into queue responses.

## Member submission and duplicate protection

A direct report accepts `submission_id` (a fresh UUID), `concern_types` (one or more distinct member-reported codes), and optional `details` (up to 4000 characters). Supported codes are `self_harm`, `harm_to_baby_or_others`, `severe_distress`, and `other`; they classify what the member reports and do not calculate a diagnosis or severity score. Direct crisis reports have urgent priority. The client cannot supply a different owner, source, assignee, workflow state, or priority.

All HTTP writes require `Idempotency-Key`. In addition, `(member, submission_id)` remains permanently unique after idempotency snapshots expire. A retry under a new key returns the same concern if its keyed content fingerprint agrees; changed content under the same submission ID returns 409. Concern priority and source/report evidence cannot be rewritten.

## Care actions

Every action supplies `expected_version`; stale state returns 409 instead of overwriting another action or a new member update. Inputs reject unknown fields and fields that do not belong to the selected action.

- `assign`: requires `assigned_to`, an active verified care/clinical/administrator account assigned to that member. Assigning an ever-escalated concern requires a clinical recipient.
- `escalate`: requires a nonblank `note` and an active verified clinical `assigned_to` recipient with a current member assignment. Escalation history is retained permanently; reassignment cannot remove it.
- `follow_up`: requires a nonblank `note` and `follow_up_kind` of `attempt`, `callback`, `referral`, `intervention`, or `note`. Only clinical personnel may record an intervention. A follow-up does not automatically close a concern.
- `close`: requires a nonblank documented outcome and `resolution_code` of `contact_completed`, `referred`, `support_provided`, `duplicate`, `unable_to_reach`, or `other`. Urgent concerns and all ever-escalated concerns require a clinical actor. Assigned care staff can close routine support/callback concerns that have never been escalated.
- `reopen`: requires a nonblank reason. An ever-escalated concern reopens as escalated with an eligible clinical recipient; if the old clinician is no longer eligible, supply a replacement. A closed conversation-sourced concern cannot reopen alongside another open concern for the same conversation.

These are conservative operational defaults for client review, not a clinical treatment or escalation protocol. A resolution code records a qualified staff member's documented action; the system does not infer a medical outcome.

## Check-in and messaging integration

`ensure_checkin_concern(checkin)` creates at most one concern per check-in when support was requested or an approved template explicitly flagged urgency. A support-only request creates routine work; an urgent flag creates urgent work. Answers and comments remain in the immutable check-in evidence rather than being copied. Repeating the helper returns its original concern, including after closure.

`ensure_message_concern(message)` handles member messages in urgent-category conversations. Staff replies do not create member concerns. One open concern is allowed per urgent conversation. A later member reply reuses that open concern, appends a source-message event, and advances its version so a stale staff closure fails. If closure commits first, the later urgent reply creates new open work. Duplicate helper calls for the same message cannot duplicate a case or source event.

Conversation locks precede concern locks for both source integration and staff actions. This serializes new replies, closure, and reopening. User/session locks precede domain locks, current care assignments are locked, and recipient account eligibility uses a shared NOWAIT lock. A busy recipient returns a controlled 409 rather than waiting across cross-assignment actor locks.

## Security and operations

Reported details, follow-up notes, and closure evidence are encrypted. Audit metadata and outbox events contain identifiers/status/version only. Queue/history reads are audited, cursor-paginated, and avoid unbounded nested histories. Queue serializers do not fetch encrypted report columns; query-count regression tests cover growth in returned rows.

PostgreSQL constraints protect source relationships, permanent submission/source uniqueness, at most one open conversation concern, valid states, and escalation persistence. Database triggers protect original evidence and append-only history, verify source ownership, enforce version progression, and validate event consistency. Privileged database-owner operations remain outside these application safeguards and require controlled retention/migration procedures.

`crisis.concern_created`, `crisis.concern_updated`, and `crisis.concern_escalated` outbox events commit in the same transaction as the concern and history. Provider delivery is a separate integration. An unconfigured adapter remains an explicit retained delivery failure; it never removes unresolved work or claims that staff were notified.

Trusted deployment operators can run `uv run python manage.py crisis_queue_status` to see aggregate open counts by priority/status, including concerns with no eligible current care assignment or no eligible clinician. The command exposes no member identifiers or evidence. It supports staffing/routing checks without a global staff data-access bypass; assignment routing and reviewed alert delivery must be operational before launch.

Tests use actual PostgreSQL for concurrency and database-trigger behavior, including permanent retry deduplication, same-version actions, recipient changes, cross-assignment, revoked replay, source immutability, and urgent-message/closure/reopening races.
