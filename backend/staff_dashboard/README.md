# Staff dashboard

The staff workspace is served at `/staff/`. It uses Django templates and native HTML forms, with a responsive layout, labelled controls, keyboard focus, escaped content, and no external scripts/CDN assets. Its domain actions call the same services as the API. A dashboard page never grants access to a record by itself.

## Sign-in and access

Use a verified active care, clinical, or administrator account with a provisioned TOTP device. Sign in with email/password and then the authenticator code. Password-only Django sessions and member accounts cannot enter the workspace. Provision/recover staff accounts and MFA through the existing trusted terminal process; no browser endpoint grants staff roles, care assignments, or moderator privileges.

```bash
uv run python manage.py migrate
uv run python manage.py createsuperuser
uv run python manage.py enroll_staff_mfa --email your-admin-address
```

Care assignments and explicit community-moderator grants remain managed with `set_care_assignment` and `set_community_moderator`; see the backend setup documentation. Administrator status alone does not expose protected care records or confer moderation rights. No approved clinical, consent, community, or program wording is seeded.

Browser authentication uses a database-backed Django session cookie and a separate MFA-verified `AuthSession` with channel `browser`. The password stage flushes pre-login state and stores only an encrypted short-lived challenge. Successful login rotates the session/CSRF state. Raw access/refresh credentials are discarded and never appear in HTML, cookies, JavaScript, or browser storage. Browser-channel credentials cannot authenticate or refresh through the bearer API; API-channel sessions cannot be used as dashboard bindings. The mobile API continues to require bearer authentication.

Production cookies are Secure, HttpOnly, SameSite=Strict, host-only, and scoped to `/staff/`. Current account, channel, MFA, revocation, hard expiry, and idle state are checked on each staff request. The default idle timeout is 20 minutes and the staff session's default hard expiry is eight hours; browser activity does not extend the hard expiry. Sign-out is a CSRF-protected POST and revokes the backing session. Password/role/account/MFA changes use existing credential revocation controls. Expired Django session records are removed in bounded maintenance batches.

Every form, including password and MFA forms, uses Django CSRF protection. Staff pages use `Referrer-Policy: same-origin` so native form origin/referrer checks work while external sites receive no staff URL. Opaque/cross-origin POSTs remain rejected. Responses are private/no-store with a request identifier, frame protection, and a restrictive CSP allowing local styles and same-origin forms. Authentication and authenticated page requests use the existing fail-closed Redis throttles. Configure HTTPS and trusted proxy headers as described in the main backend README.

## Workflows

All paths below are relative to `/staff/`.

| Area | Routes and behavior |
| --- | --- |
| Overview | `/`: counts and navigation limited to current assignments, roles, and moderator grants |
| Enrollment | `enrollments/`: assigned-member queue, status filters, profile/answers, consent receipt metadata, transition history, versioned approval/suspension/completion |
| Wellness | `care/check-ins/`: assigned-member queue/detail, response evidence, bounded history, assignment/start/completion/reopening; urgent completion remains clinical-only |
| Concerns | `care/concerns/`: assigned queue/detail, follow-up/referral records, assignment/escalation/closure/reopening; urgent or escalated closure remains clinical-only |
| Conversations | `care/conversations/`: assigned inbox, paginated messages, replies, assignment/flags/resolution/reopening, callback/urgent context |
| Moderation | `moderation/reports/`, `moderation/posts/`: reports/evidence, review/resolution/reopening, post/comment removal/restoration, retained history, community-only restrictions |
| Group sessions | `moderation/sessions/`: scheduling with explicit offsets and IANA display zone, publish/edit/cancel/start/complete, host assignments, registrations/removal/reinstatement/history |
| Live audio | A live Audio Space's detail page gives assigned hosts browser audio, an explicit microphone control, listener microphone approval, and Leave audio |
| Video controls | A session's host-only video link: provision/roster/admit/remove/leave state through existing services; pending provider enforcement is explicit; client media credentials are never rendered |
| Program | `program/publications/`: overview/support-service drafts, bounded service forms, review/publish/supersede/withdraw, editorial history |
| Announcements | `program/announcements/`: drafts, scheduled visibility/expiry, publishing/withdrawal and editorial history; notifications retain their separate delivery states |

Member-to-member discussion aliases remain separate from legal account records. Moderator pages show the evidence necessary for moderation, not enrollment/clinical records. Community suspension preserves private care, wellness, and crisis access. A session registration is not proof of attendance. The video controls operate the backend queue. For Audio Spaces, the assigned host uses **Start session**, then **Join audio** on the same detail page. The microphone stays off until the host enables it. Safari may require **Enable playback** before playing other participants. Browser audio needs a secure context (HTTPS or loopback during local development), a ready provider room, the media worker, and a reachable signed LiveKit webhook.

The dashboard serves the official LiveKit JavaScript UMD bundle, pinned to 2.24.1, from its own static files. The vendored package includes the upstream Apache 2.0 license. The source map reference is omitted because the source map is outside the deployed bundle. Temporary room credentials stay in memory. Only the live audio host page permits LiveKit signaling under the dashboard content security policy.

## Consistency and operations

Forms carry an action UUID and the current optimistic version. Creation forms also retain the domain's permanent submission UUID. The browser adapter reuses `core.idempotency.idempotent`: actor/session locks, current role/object authorization, encrypted replay snapshots, domain changes, audit, and outbox work commit together. Exact retries do not repeat actions; changed payloads or stale versions produce a conflict. Failed forms recheck source permissions before rendering protected content; revoked access never returns a cached detail page or mutation snapshot.

Lists, histories, messages, and video rosters use bounded cursor pages of 25 records. The live audio roster is bounded by room capacity and includes current connected participants. Team/host selectors are bounded to 100 candidates. Program forms accept up to 20 services and remain within the global field/body limits. Querysets select or project related labels in SQL, and query-count tests cover growing lists. Domain locks and background provider operations retain their established order and bounds. The browser polls audio admission and access while hosting or releasing a connection. These automatic checks do not extend the staff idle timeout.

Expected database conflicts and temporary lock/connection failures return generic 409/503 pages; a temporary failure includes `Retry-After` and preserves the original action key for retry. Unexpected errors use the application's generic error handling. Framework/security logs exclude submitted text, URLs, SQL, credentials, and exception values. Monitor worker queues, pool saturation, errors, authentication failures, and expired-session cleanup lag before launch.

The group-session history action field was widened in a new migration so cancelling sessions with registrations can retain the `session_cancelled` event instead of rolling back. Apply all migrations before enabling the dashboard.

## Verification

Actual PostgreSQL tests cover password/MFA/channel separation, session fixation/revocation/expiry, CSRF including origin checks, safe failures, current assignment/grant checks, revoked-access response confidentiality, concurrent double submits, permanent deduplication, stale updates, clinical role rules, XSS escaping, bounded forms/cursors, and query counts. Browser checks used isolated synthetic data to exercise sign-in, navigation, and rendered staff workflows at desktop and narrow widths. The screenshot under `docs/screenshots/` contains synthetic records only.

Production deployment, accessibility/user acceptance review with the care team, workload/load/memory validation, client-approved content, provider credentials, and live push/video checks remain release work. This workspace does not establish staffing coverage or an emergency-response guarantee.
