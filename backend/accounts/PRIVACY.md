# Account closure and deletion requests

A verified member may submit a closure/deletion review request after confirming their current password and acknowledging that retained records are not immediately erased. This submits work for an administrator; it does not immediately close the account. The response explicitly reports `account_closed: false` and `records_deleted: false`. An account remains usable during review, including private care and public crisis resources. Members can read their own request/status, with cursor pagination for past requests.

The browser request page is `/account-deletion/request/` on the Django origin. It accepts requests from active, verified members with a usable password and uses the same review queue as the API. Repeated submissions return a receipt for the existing open request. Production defaults to disabled. Enable `WEB_ACCOUNT_DELETION_ENABLED=true` only when the approved deletion, retention, and decision-delivery procedures are ready. A separate verified recovery or reauthentication path is required for members without a usable password.

| Endpoint under `/api/v1/auth/` | Method | Purpose |
| --- | --- | --- |
| `closure-requests/` | GET / POST | Own request history / submit a request |
| `closure-requests/{id}/` | GET | Own request/status and decision explanation |
| `staff/closure-requests/` | GET | Administrator operational queue, optional status filter |
| `staff/closure-requests/{id}/` | GET | Administrator request detail |
| `staff/closure-requests/{id}/history/` | GET | Cursor-paginated immutable review history |
| `staff/closure-requests/{id}/actions/` | POST | Versioned administrator review/decision |

Creation accepts `submission_id`, `current_password`, `acknowledge_retention: true` and optional `reason` (2,000 characters). API writes require an `Idempotency-Key`. Permanent `(member, submission_id)` uniqueness survives short response-cache cleanup; reusing a submission with different evidence conflicts. A database partial unique constraint permits at most one submitted/under-review request per member. No password is saved in the request or event history.

Administrators may `start_review`, `close_retained`, or `decline`, submitting `expected_version` and a mandatory note (4,000 characters). A final decision note is the member-facing explanation; a review-start note is internal history. Administrator access exposes this operational request and member identifier, without granting access to check-ins, messages, consent evidence, or other clinical records. Administrative account roles alone still grant no clinical access.

`close_retained` disables the account in the same transaction as the final decision. Existing database security guards revoke authentication sessions and pending challenges, deactivate push bindings and clear usable push tokens, and queue video-access invalidation. Provider enforcement remains pending until its real acknowledgment. The closed account cannot subsequently authenticate or read its request; the organization must communicate its decision through its approved support process. Requests do not imply an automated email or staff response guarantee. Public crisis resources continue to work independently of account status.

Submitted evidence and event history are encrypted and protected by PostgreSQL against normal updates/deletes. Terminal decisions cannot be overwritten. Account reactivation after `closed_retained` is rejected by a database guard; reopening requires a separately reviewed process. Actors are rechecked under locks, target member locks are nonblocking to avoid reciprocal/parallel reviewer deadlocks, and version checks reject stale decisions.

## Retention procedure and production responsibilities

`closed_retained` means **account closed, records retained**, never deletion completed. The API always reports `records_deleted: false`. This increment deliberately does not bypass protections on consent, clinical records, audit history, or other evidence. No hard-delete endpoint or automatic purge exists.

Before production, MotherWell's responsible privacy/clinical owner must approve the record categories, retention periods, legal-hold rules, lawful deletion/anonymization procedure, request response times, verification of requesters who cannot sign in, identity checks for reopening, and approved decision-delivery process. A privileged data operation must inventory linked records and storage/providers/backups, check holds, operate against an isolated validated backup first, preserve the minimum permitted decision/audit evidence, document what was retained and why, and verify every intended deletion/anonymization. Database owners can remove application guards, so these operations require controlled deployment access and independent review. This workflow supplies the request and account-access controls; it does not assert legal compliance or perform unapproved clinical-record destruction.

Tests exercise current-password confirmation, strict input, permanent deduplication, private access, role-revoked replay, encrypted evidence, session/push revocation, protected SQL history, bounded query counts, and concurrent request/decision behavior against PostgreSQL.
