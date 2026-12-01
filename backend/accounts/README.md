# Accounts API

Base path: `/api/v1/auth/`. Requests and responses use JSON. Registration never accepts staff roles or privilege fields. Emails are normalized to lowercase and trimmed, with canonical form and uniqueness enforced in PostgreSQL.

## Endpoints

| Method and path | Input | Behavior |
| --- | --- | --- |
| `POST register/` | `email`, `password`, optional `first_name`, `last_name` | Returns generic `202`; creates an unverified member and queues verification email when the address is new |
| `POST verification-resend/` | `email` | Generic `202`; requests a six-digit code for an eligible active unverified member, subject to cooldown/budgets |
| `POST verify-email/` | `email`, six-digit string `code` | Consumes the current valid email code; does not issue a session |
| `POST login/` | `email`, `password` | Verified active members receive tokens; staff receive an MFA challenge |
| `POST mfa/verify/` | `challenge`, six-digit `code` | Successful staff TOTP verification issues tokens |
| `POST refresh/` | `refresh` | Rotates both tokens; the old pair immediately becomes invalid |
| `POST logout/` | No body; bearer token required | Revokes the current session and returns `204` |
| `GET me/` | Bearer token required | Returns the current account, role, and `profile_version` |
| `PATCH me/` | `expected_version`, optional `first_name`, `last_name`; bearer token and `Idempotency-Key` required | Locks the user record, rejects stale versions with `409`, and replays matching retries |
| `POST password-reset-request/` | `email` | Generic `202`; queues a reset link for an eligible account |
| `POST password-reset-confirm/` | `user_id`, `token`, `password` | Consumes a valid reset link, updates the password, and revokes existing sessions/challenges |

Registration, resend, and reset-request responses do not reveal account existence. Unknown fields are rejected. Passwords must satisfy the configured Django validators and are limited to 128 characters per request. Public authentication endpoints use the shared authentication throttle.

## Apple and Google member identities

`accounts.federation` provides internal identity verification for a future mobile sign-in flow. Both providers default to disabled. Set `MEMBER_APPLE_CLIENT_ID` to the audience registered for the Apple app or `MEMBER_GOOGLE_CLIENT_ID` to its expected Google ID-token audience when integrating. The settings alone do not expose a login endpoint.

1. Call `begin_member_sign_in(provider)` and pass the returned nonce verbatim in the native provider request. Keep the challenge ID for the callback.
2. Pass the challenge ID and the provider's ID token to `verify_member_identity`. The service verifies the signature against the provider's published keys, checks the issuer, audience, validity period and nonce, and consumes the five-minute challenge once.
3. Use `linked_member()` to find an existing verified, active member by provider and subject. A missing link requires a separate registration or authenticated linking flow. Matching email addresses do not establish ownership of an existing MotherWell account.

Native credentials, public challenge/exchange endpoints, account linking and session issuance are future integration steps. Provider tokens and nonces should stay out of logs.

## Token handling

The iPhone registers its messaging device with `POST messaging-device/` using the
member’s current verified bearer session. The Matrix device signs a
purpose-specific statement binding the member UUID, device ID and both public
identity keys. The account service verifies the signature and stores the pair
once per member and device. Identical registrations return 204, and an
attempt to replace either key returns 409. This record supplies the staff
dashboard with a key source independent of the ciphertext relay.

Authenticated requests use `Authorization: Bearer <access>`. Tokens are opaque random credentials, not JWTs. Only their SHA-256 digests are stored in session records. Authentication reads the current account status, expiry, revocation, and staff MFA state from PostgreSQL.

A token response contains `access`, `refresh`, `token_type`, `expires_in`, `refresh_expires_at`, and `user`. Store both tokens together in the mobile platform's secure credential storage. Serialize refresh requests in the client: concurrent use of the same refresh token permits exactly one rotation. Refresh is intentionally single-use; if a refresh response is lost, the client may need to sign in again. Authentication responses must not be cached or logged.

The implementation uses these Django settings and defaults:

| Setting | Default |
| --- | --- |
| `AUTH_ACCESS_TTL_SECONDS` | `900` |
| `AUTH_REFRESH_TTL_SECONDS` | `2592000` for members, 30 days |
| `AUTH_STAFF_REFRESH_TTL_SECONDS` | `28800`, 8 hours |
| `AUTH_MAX_SESSIONS` | `5`, with an implementation bound of 1 through 20 |
| `AUTH_MFA_CHALLENGE_TTL_SECONDS` | `300` |

Refresh expiry is absolute from session creation; refreshing does not extend it. PostgreSQL row locks serialize login, refresh, MFA verification, and password-reset changes per user. Security-state changes, including direct database updates to password, role, active status, email, verification status, or staff privileges, revoke existing credentials. Re-enabling an account does not revive those credentials.

## Six-digit email verification

Email verification uses exactly six ASCII digits as a JSON string, preserving leading zeroes. Numbers, Unicode digits, surrounding whitespace and retired `user_id`/`token` verification payloads are rejected. `POST verify-email/` accepts the normalized account email and code; invalid, expired, consumed, unknown and ineligible accounts share a generic failure. Success marks the address verified and does not issue tokens or sign the member in. Resend/registration responses remain generic and return no account identifier or code.

A cryptographically random code expires **10 minutes after request**. Each account has one rotating challenge row, a **60-second resend cooldown**, at most **five sends per hour** (including the first registration email), and at most **five verification guesses per hour**. Resending rotates the code without resetting failed guesses. The standard authentication limiter also bounds requests per IP and normalized email; its failure remains closed when Redis is unavailable. The client may show a resend timer but must not infer account existence or email delivery from a generic acceptance response.

Only a purpose-separated keyed digest is stored in the challenge, bound to the account, current email/password state and generation. The code appears only inside the encrypted durable email outbox until delivery/expiration cleanup. Codes are single-use, consumed atomically under the same user-first lock order as other credential changes. Concurrent correct submissions permit one verification; competing resends issue at most one new generation. Database triggers invalidate pending codes on account security-state changes, including direct updates. Guess/send bounds and one row per account are database-enforced where applicable.

Email delivery checks current generation, eligibility, consumption and expiry before sending and suppresses retired link jobs. SMTP is forbidden inside a database transaction. An email already in flight can race a resend after this check; its superseded code is invalid server-side. Successful outbox acknowledgement erases the encrypted payload. Bounded auth maintenance also erases undelivered verification payloads older than code expiry plus a one-minute grace period, keeps failure/dispatch metadata, and fences any old worker lease. A narrow partial index supports that cleanup. Expired challenge rows are removed after the existing seven-day grace period; cleanup must be scheduled in the deployment.

Password reset still uses `user_id`, an opaque `token`, and the new password through the **web reset flow**; its token lifetime remains Django's `PASSWORD_RESET_TIMEOUT` of one hour. No mobile password-reset code is accepted. Configure the real email provider, approved sender, and `PUBLIC_APP_URL` for reset links before external delivery. No live email provider is configured or accepted by these local tests.

## Staff MFA and operations

Staff-role accounts are created through privileged operations; there is no public staff-registration or role-change endpoint. A staff password alone never creates an authenticated API session. Provision a TOTP device from a trusted operator terminal:

```sh
uv run python manage.py enroll_staff_mfa --email staff@example.test
```

The command prints an enrollment URI containing a secret. Deliver it through a trusted channel and avoid captured/shared terminal output. The database stores the TOTP secret encrypted using the configured data encryption key. Authorized device recovery uses the same command with `--replace`; provisioning, replacement, or removal invalidates sessions and pending challenges.

An MFA challenge expires after five minutes and allows at most five failed attempts. Accepted TOTP time steps cannot be reused, including across newly issued challenges. MFA verification must complete before any staff API token is issued.

The scheduled maintenance task calls `cleanup_expired_auth()` with bounded batches. The following operator command uses the same cleanup service:

```sh
uv run python manage.py purge_auth_records --batch-size 500 --max-batches 10
```

Cleanup removes authentication records expired or revoked beyond the seven-day grace period and redacts expired verification payloads; it does not remove member accounts or audit events. Its returned/printed progress count includes both deleted authentication rows and redacted payloads, so a backlog of email payloads alone continues across the command's bounded batches.

## Verification

`accounts/tests/test_authentication.py` and `accounts/tests/test_email_verification.py` exercise role-elevation rejection, canonical email constraints, email-code/reset replay, code attempt/send limits and strict input, stale delivery/secret cleanup, token hashing/revocation, profile idempotency/version conflicts, staff MFA failure/replay, bounded retention, and actual PostgreSQL concurrency for verification, resend, refresh, session caps, registration, password reset, and MFA verification.

## Account closure requests

The [closure/deletion review workflow](PRIVACY.md) accepts verified member requests with current-password confirmation, permanent submission deduplication, and one open request per member. Administrators review requests through versioned actions; `closed_retained` disables access and revokes credentials while retaining protected evidence. This state does not claim that records have been deleted. Approved retention, purge, support communications, and reopening procedures remain production responsibilities.
