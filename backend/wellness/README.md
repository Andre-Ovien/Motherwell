# Wellness check-ins backend

The backend stores check-ins against immutable, clinically approved question/rule versions. No clinical assessment, score, question wording, or emergency threshold is seeded. Questions use the same bounded typed vocabulary as enrollment, through `core.questionnaires`.

## Clinical configuration

An active verified user with the clinical role must publish each template through the trusted deployment command:

```bash
uv run python manage.py publish_checkin_template --actor clinician@example.test --revision 1 --title 'Approved check-in' --file /path/to/approved-check-in.json
```

The file is a JSON object containing `questions` and `flag_rules`. The question vocabulary is documented in the enrollment backend. A flag rule contains only `question_key`, `equals`, and `action`. Actions are `review` or `urgent`. The referenced question must exist, and the comparison value must exactly match that question's type, options, and bounds. Optional absent answers never match. Rules support typed equality only; there is no executable rule language, inferred diagnosis, numeric scoring, or automatic text classification. Duplicate rules and JSON keys are rejected.

Both form definitions and combined submitted answers/comments have an aggregate 48 KiB limit. Comments are limited to 4000 characters. Publication requires increasing versions and uses an exclusive transaction-scoped policy lock; submissions use its shared counterpart, so publishing cannot change the meaning of an in-progress check-in. Published versions are immutable even through normal bulk ORM/SQL updates.

## Member API

Routes are relative to `/api/v1/wellness/` and require a verified active member session:

| Method and path | Purpose |
| --- | --- |
| `GET template/` | Current published question version; internal flag definitions and approver identity are not exposed |
| `GET check-ins/` | Cursor-paginated own history, with flags and review status but no nested answers or staff notes |
| `POST check-ins/` | Submit `template_id`, UUID `submission_id`, `answers`, optional `comment`, and optional `support_requested` |
| `GET check-ins/{id}/` | Own immutable answers/comments and review status |
| `GET trends/` | Bounded descriptive points for one non-text question in one published template version |

POST requires `Idempotency-Key`. The permanent `(member, submission_id)` constraint additionally prevents duplicate submissions after short-term replay records expire. A new-key retry with the original submission identifier and identical payload returns the existing check-in; changing that payload returns 409. A retry keeps its original template version even after a replacement is published.

Answers and comments are encrypted. Members cannot submit staff status, derived flags, another member identifier, assignee, timestamps, or review outcome. They cannot access staff review notes or actor identities through member endpoints.

A published `urgent` rule creates a durable urgent concern in the crisis backend. An explicit support request creates a routine concern. A `review` rule alone flags the check-in queue without creating a crisis concern. Responses include a scoped `concern_id` where one exists, allowing staff to navigate to the case without extra per-row queries. These records and audit/outbox events commit together; notification failure cannot remove the concern. Check-in review and crisis concern resolution are separate workflows: marking a check-in reviewed does not close or hide its related concern.

## Staff API

Staff access requires a current care assignment to the member. An administrator role alone grants no access to member health information.

| Method and path | Purpose |
| --- | --- |
| `GET staff/` | Assigned-member review queue; filters `review_status`, `flagged_for_review=true/false`, `is_urgent=true/false` |
| `GET staff/{id}/` | Authorized check-in answers/comments and review metadata |
| `POST staff/{id}/review/` | Versioned `assign`, `start`, `complete`, or `reopen` action |
| `GET staff/{id}/history/` | Cursor-paginated immutable review history and private review notes |
| `GET staff/members/{member_id}/trends/` | The same descriptive projection for a currently assigned member |

Review mutations require `Idempotency-Key`, the current `expected_version`, and an `action`. Assignment also requires `assigned_to` (an eligible assigned staff UUID or null). `complete` and `reopen` require a nonblank `note`. Starting a pending review assigns it to the acting staff member. Completed check-ins must be reopened before reassignment.

Urgent check-ins can only be completed by a clinical user, including after reopening. Care and administrator roles cannot bypass this by changing assignment or clearing flags; the source evidence and urgent flag are immutable, and a database trigger also guards urgent completion. These are conservative backend authorization defaults for review, not a clinical escalation policy or response-time promise.

The actor, recipient eligibility, assignment rows, and check-in state are locked/rechecked. Staff recipient selection uses the shared nonblocking account guard to avoid cross-staff lock inversions. Optimistic versions reject stale changes. Current assignment is checked before returning cached mutation responses, so revoked access cannot replay protected detail.

Queue queries select scalar metadata without fetching/decrypting answers or comments. Lists and event history are bounded cursor pages, with indexed member/status/assignee/history ordering. Read access and changes are audited without answers, comments, or review notes in audit metadata. Review events are encrypted and append-only in PostgreSQL.

Outbox topics are `wellness.checkin_submitted` and `wellness.review_changed`, with identifiers/version only. Delivery remains an explicit integration; no external notification is claimed before its adapter is configured.

## Descriptive history projections

Both `trends/` routes require `template_id`, `question_key`, `since`, and `until`. The time bounds must be explicit timezone-aware ISO timestamps, form a positive window of at most 90 days, and use inclusive `since` and exclusive `until`. Results are cursor-paginated, newest first, with default 25 and maximum 100 points. Unknown/repeated parameters, invalid cursors or page sizes, free-text questions, and undefined question keys are rejected.

The response contains `metric` metadata (template ID/version, question key/label/type, and choice options where relevant), the `window`, and `results` points containing only `id`, `created_at`, and the typed `value`. An absent optional answer becomes null; actual false and zero remain false and zero. No comments, review notes, clinical scoring, diagnosis, or statistical inference are included.

Each request uses one immutable published template version, including historical versions. Definitions with reused keys across different versions are never merged. The member route always uses the authenticated member. Staff routes require current care assignment and have no administrator bypass. Queries select only needed identifiers, timestamps, and encrypted answers, backed by the member/template/time index. Decryption is bounded by page size with no per-point related-record queries. Protected reads are audited using IDs only.
