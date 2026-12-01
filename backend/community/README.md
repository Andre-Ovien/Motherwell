# Community backend

The member community includes moderated discussions and scheduled group sessions. Participation requires an active verified member account and no current Community suspension or explicit opt-out. Discussions and video Spaces require acceptance of the current guidelines. Private care, wellness, and crisis support remain available during a Community suspension.

## Setup

No placeholder approved guidelines are seeded. A trusted administrator explicitly grants staff moderation capability, and an active moderator publishes client-approved guidelines:

```bash
uv run python manage.py set_community_moderator --actor admin@example.test --user STAFF_UUID
uv run python manage.py publish_community_guidelines --actor moderator@example.test --revision 1 --title 'Community guidelines' --file /path/to/approved-guidelines.txt
```

Use `--inactive` to revoke a moderation grant. A care/clinical/administrator role or superuser status alone is insufficient for moderation. Network staff authentication retains the existing MFA requirement. Commands require trusted deployment access and record actual changes in audit history.

## Member endpoints

Paths are relative to `/api/v1/community/`.

| Path | Methods | Purpose |
| --- | --- | --- |
| `profile/` | GET, PATCH | Own chosen display alias and optimistic version |
| `participation/` | GET, POST | Own join/leave state for the single community, with optimistic version |
| `guidelines/` | GET | Current immutable guideline text/version |
| `guidelines/accept/` | POST | Explicit acceptance of the exact current version |
| `members/` | GET | Eligible peer aliases and opaque IDs, excluding either-direction blocks |
| `posts/` | GET, POST | Cursor-paginated feed and new post |
| `posts/{id}/` | GET | Visible post detail |
| `posts/{id}/comments/` | GET, POST | Separate paginated comment list and reply |
| `blocks/` | GET, POST | Own active peer blocks and versioned block/unblock action |
| `blocks/{blocked-user-id}/` | GET | Own current block relation, including inactive, for safe re-block version lookup; 404 if absent |
| `reports/` | GET, POST | Own reports and new report |
| `reports/{id}/` | GET | Own report status and original submitted statement |

Profile/guideline endpoints allow an otherwise eligible member to set up their alias and accept guidelines before participating. Other endpoints require current acceptance. Publishing a replacement requires members to accept the new version before their next community action. The policy check uses indexed `Exists` subqueries rather than loading each member's related records.

## Joining and leaving the single community

There is one community for this MVP, with no group selection or member-created Spaces. Creating sessions and assigning facilitators remain explicit moderator actions. `GET participation/` returns only the caller's `is_joined`, `version`, `updated_at`, and `video_enforcement_pending`. No membership rows are seeded: absence retains the existing approved-member/current-guidelines eligibility behavior and reads as joined/version0. An explicit choice creates a retained per-user participation record.

`POST participation/` accepts only `expected_version` and `is_joined`, plus the standard `Idempotency-Key`. Leaving records a real opt-out; it denies feed, directory, session and media participation without disabling the account, withdrawing enrollment, changing care-team messaging, wellness, crisis access, or deleting old posts/replies/evidence. Rejoining requires current guideline acceptance and the current state version. Both reading and accepting guidelines remain available after opt-out, including after a guideline replacement. Stale writes and cached responses from an older participation version return409.

Leaving marks existing Space admissions `revoke_pending`; the response keeps `video_enforcement_pending=true` until the provider acknowledges removal. A provider outage is not a confirmed disconnect. Rejoining never revives old credentials or admissions: cleanup, a fresh admission identity, and host admission are still required. PostgreSQL state/version/identity guards prevent deleting or reassigning the preference to bypass an opt-out, and raw opt-out changes also invalidate media access. Members cannot inspect or change another member's participation state.

Profiles expose chosen aliases and UUID identifiers, never legal names, emails, maternal dates, enrollment details, or clinical records. A post creates a safe default alias if the member has not chosen one. Member-to-member direct messaging, attachments, reactions, and post/comment editing are not implemented.

Post/comment/report creation requires a fresh UUID `submission_id`, plus the standard `Idempotency-Key` header. Permanent author/reporter submission uniqueness continues to prevent duplicate creation after short-term replay snapshots expire. Reusing a submission identifier with different content returns 409. Posts allow up to 8000 characters, comments/statements up to 4000. Original content and report snapshots are encrypted and immutable. Plain body text never enters audit metadata or notification events.

## Blocking and reports

A block request accepts `blocked_id` (the peer's opaque User UUID), `expected_version` (0 for the first block), and optional `is_active` (default true). The relation is directional for the requesting member's management, but visibility filtering is mutual: neither member sees the other's posts, replies, or directory entry. Unblocking requires the current version and does not automatically re-admit anyone to video. Members cannot block themselves or staff facilitators; facilitator/session concerns can be reported through the session target.

When a new block affects an already shared video room, the requester leaves that shared room; blocking is not a mechanism for ejecting another member. Local video access is invalidated in the transaction. `video_enforcement_pending` reports that provider-side removal still needs confirmation; the response does not claim a remote disconnect has already occurred.

A report accepts `target_type` (`post`, `comment`, `member`, or `session`), `target_id`, `reason_code` (`harassment`, `inappropriate_content`, `privacy`, `safety`, or `other`), and a nonblank statement. Session reports require registration/participation history through the session backend. Known blocked or removed content can still be reported without returning its hidden text to the reporter. Moderator-only encrypted snapshots preserve the original evidence. Member report responses never include snapshots, internal notes, or another member's reports.

Community reports route to moderation; they do not automatically create clinical assessments or promise an emergency response. Clinical crisis resources remain available through the separate crisis-support endpoints.

## Moderator endpoints

| Path | Methods | Purpose |
| --- | --- | --- |
| `moderation/posts/` | GET | Community feed including removed content; optional status filter |
| `moderation/posts/{id}/` | GET | Original content for review |
| `moderation/posts/{id}/comments/` | GET | Paginated comments including removed replies |
| `moderation/content/{post-or-comment}/{id}/` | POST | Versioned remove/restore with private reason |
| `moderation/reports/` | GET | Metadata-only queue; optional status filter |
| `moderation/reports/{id}/` | GET | Original statement and encrypted source snapshot |
| `moderation/reports/{id}/actions/` | POST | Versioned start/resolve/reopen with private note |
| `moderation/members/{member-id}/` | POST | Versioned community suspension/reinstatement |
| `moderation/history/{model-name}/{id}/` | GET | Paginated immutable action history |

All mutations require `Idempotency-Key` and `expected_version`. A stale client gets 409. Report resolution requires `resolution_code` (`action_taken`, `dismissed`, or `escalated`). Moderator notes are nonblank and bounded; only moderators can read them. Suspension can be indefinite or have a future `suspended_until`; expired temporary restrictions no longer block participation. Reinstatement does not restore old video grants.

Original content is retained when removed, and report evidence/history cannot be overwritten or deleted through normal bulk ORM operations. PostgreSQL checks/unique constraints protect block pairs, permanent submission IDs, report states, current guideline versions, and version progression. Retention and erasure require a reviewed privileged procedure; database owners remain outside application protections.

## Concurrency and operations

Writes acquire the actor's existing no-key update lock, then the shared transaction-scoped community policy gate, then domain rows. Peer/staff account eligibility uses a nonblocking shared lock to avoid reciprocal actor deadlocks. The same policy gate serializes admissions against blocks/suspensions and guidelines changes. Current membership/moderator/content permissions are rechecked before cached mutation responses are returned.

Feed/directory/comment/report/history pages are bounded cursor queries. Alias lookups and block filtering remain in SQL; there are no per-row User lookups or nested full comment histories. Provider hooks modify local admission/revocation state only and perform no network calls within the database transaction.

`community.post_created` and `community.report_created` notifications are durable identifiers-only outbox events. External notification delivery remains a configured adapter; failed delivery does not remove reports or claim moderators were notified. Moderation staffing, approved policy/content, delivery operations, and live-provider verification remain launch requirements.
