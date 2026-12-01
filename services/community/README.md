# MotherWell Community content service

TypeScript/Fastify owns Community posts, comments, desired-state likes, reports, encrypted evidence, durable mutation receipts and content moderation. It uses a separate PostgreSQL database and restricted runtime role. Redis carries only opaque invalidation metadata from a durable outbox. This service does not import or route through the care-team Messages service.

Django remains the single authority for account/session/MFA/enrollment checks, chosen aliases, approved guidelines/acceptance, participation, blocks, suspensions and moderator grants. Those policies already enforce Spaces access. The service calls only the bounded, signed `/api/v1/internal/community/` policy bridge; no post, comment, like payload, report statement, private moderation note or evidence snapshot crosses that bridge. Django's old content API is disabled outside explicit historical tests. No new policy copies or competing Spaces permissions are introduced.

## HTTP contract

The member and moderator routes retain `/api/v1/community/`. Development listens on loopback and the explicitly configured LAN address at port 8020. The mobile Community client uses that service base; accounts, enrollment summaries, sessions, media and Spaces remain on the original Django client.

| Path | Methods | Data authority |
| --- | --- | --- |
| `profile/` | GET, PATCH | Django chosen alias only |
| `guidelines/`, `guidelines/accept/` | GET, POST | Django approved shared policy |
| `participation/` | GET, POST | Django single-community participation and Spaces cleanup |
| `members/` | GET | Eligible aliases through the policy bridge |
| `blocks/`, `blocks/{member}/` | GET, POST / GET | Django mutual visibility and Spaces policy |
| `posts/`, `posts/{post}/` | GET, POST / GET | Node encrypted content |
| `post-images/`, `posts/{post}/image/` | POST / GET | Node encrypted post photos |
| `posts/{post}/comments/` | GET, POST | Node encrypted replies |
| `posts/{post}/like/` | PUT | Node persistent per-member desired state |
| `bookmarks/`, `posts/{post}/bookmark/` | GET / PUT | Node private bookmarks per member |
| `reports/`, `reports/{report}/` | GET, POST / GET | Node reporter-owned statements, no private evidence exposure |
| `moderation/posts/`, `moderation/posts/{post}/comments/` | GET | Node content, including removed records |
| `moderation/posts/{post}/image/` | GET | Node post photo for current moderators |
| `moderation/reports/`, `moderation/reports/{report}/` | GET | Metadata queue / private statement and evidence |
| `moderation/content/{post-or-comment}/{id}/` | POST | Versioned remove/restore plus private Node note |
| `moderation/reports/{id}/actions/` | POST | Versioned start/resolve/reopen plus private Node note |
| `moderation/members/{member}/` | GET, POST | Shared restriction policy; the private note remains Node-only |
| `moderation/history/{target-type}/{id}/` | GET | Node immutable moderation history |

Posts expose alias, body, status, version, timestamp, engagement counts, `viewer_has_liked`, `viewer_has_bookmarked`, and `has_image`. Replies keep their separate DTO. Counts are derived from actual retained state, exclude removed replies and either-direction blocked peers, and never multiply rows through joins.

For a photo post, `POST post-images/` takes `{image}` containing a standard padded base64 baseline JPEG up to 256 KiB and 2048 pixels per side. It strips ancillary metadata and returns HTTP 201 with `{id}`, including when retried with the same `Idempotency-Key` and photo. `POST posts/` accepts that ID as `image_id`, with an empty `body` supported for a photo-only post. Only the uploading account can attach the photo, and attachment is atomic with post creation. `GET posts/{post}/image/` returns `{image}` after a current post visibility check. Lists and receipts carry `has_image` to avoid embedding JPEG data. Current moderators can view the photo through the staff API, including on removed posts.

A like request is `PUT posts/{id}/like/` with `{submission_id, liked:boolean}` and `Idempotency-Key`. The response is `{post_id, liked, like_count, comment_count}`. This is an acceptance receipt: replaying an older accepted Like does not reverse a newer Unlike, and the old receipt's counts can be historical. Refetch the authorized post/feed after success; do not replace newer UI state from a replay snapshot. Content creation also retains its submission UUID permanently. Changing a retained UUID or HTTP key's payload conflicts. Every replay checks current Community access and current target visibility before returning content.

`PUT posts/{id}/bookmark/` accepts `{bookmarked:boolean}` and an `Idempotency-Key`, and confirms `{post_id, bookmarked}`. `GET bookmarks/` returns the member’s own saved posts, ordered by most recent save, with the same visibility rules as the main feed. Bookmark changes stay private and do not affect engagement counts or send notifications. Refetch after accepting a receipt to read current state.

Posts allow 8000 Unicode characters, replies/statements/private notes 4000. Incoming bodies are bounded to 64 KiB, with 360 KiB for the dedicated photo upload. Cursor pages default to 25 and accept up to 25; mobile requests 20. Every next/previous link retains `page_size`. Node cursors are opaque base64url wrappers around an actor/resource-bound HMAC; policy cursors are forwarded opaquely and their links rewritten to this service. Public report responses never contain private source snapshots. Removed content remains available only to current authorized moderators.

## Staff browser

`GET /staff/` authenticates the existing same-host HttpOnly Django staff cookie, requires current browser MFA and an active moderator grant, and renders frozen actor/session-binding/CSRF attributes. The staff script fetches content directly from Node under the browser-only `/staff/api/v1/community/` prefix. That transport requires the cookie channel; the public mobile `/api/v1/community/` paths remain unchanged. All subsequent cookie API reads and writes require `X-Community-Browser-Binding` and `X-Community-CSRF`; mutations also require an explicitly configured exact Origin. Only the configured Django session cookie is sent to the internal bridge. A replacement/expired session locks the page instead of silently acquiring new identity for an old draft. The page uses self-hosted script/styles and renders Community text with `textContent`.

The normal Django cookie is named `motherwell_staff_session` and has `Path=/staff/`; the isolated preview overrides its name to `motherwell_dashboard_preview_session`. The runtime helper reads Django's configured name and verifies its path instead of assuming `sessionid`. Browser cookies are host-scoped across ports, so Dashboard and Node must use the same hostname (`127.0.0.1` and the LAN IP are distinct cookie hosts). Both the Django session cookie and Node's HttpOnly/SameSiteStrict CSRF cookie stay under `/staff/`. Do not broaden Django's cookie to `/` to authenticate the public API. The staff prefix lets an ordinary browser or CookieJar send the scoped cookies automatically.

`GET /staff/api/v1/community/staff/bootstrap/` validates the original page headers and returns `{actor_id,browser_binding,csrf_token}` for an equality check; it is not a binding-free reauthentication endpoint. Staff content never travels through a Django template or proxy. Staff pagination links are rewritten beneath the same browser prefix and hostname.

The launch page accepts only `?queue=posts` or `?queue=reports` and defaults to Posts when absent. The requested queue opens only after the original actor/binding/CSRF bootstrap check succeeds; the query never selects an arbitrary route or changes permissions.

## Storage, configuration and operation

Content and receipt snapshots use AES-256-GCM with random nonces, purpose/record-bound additional authenticated data and an external keyring. Keep old key IDs available during rotation; deleting their keys makes retained evidence unreadable. This moderated Community encryption is server-side, separate from end-to-end care-team Messages. Plain content is not logged, put into Redis or sent as policy metadata.

The NOLOGIN migration owner owns the schema and tables. The HTTP app role has schema usage, required SELECT and INSERT, column-specific state and version updates, and outbox sequence access. Its DELETE grants allow removing bookmarks and pruning abandoned photo uploads. A database guard permits deletion of photo uploads only after their 24-hour expiry and only while unattached. Attached photos follow the same authorization as the parent post. The HTTP launch helper strips inherited datastore and provider secrets and supplies its reviewed Community environment. Privileged migration credentials stay in the operator environment.

Required environment: `COMMUNITY_DATABASE_URL`, `COMMUNITY_REDIS_URL`, `COMMUNITY_AUTH_BRIDGE_URL`, independent `COMMUNITY_AUTH_BRIDGE_KEY`, `COMMUNITY_RECEIPT_KEY`, `COMMUNITY_CONTENT_KEYS` (key-ID → canonical 32-byte base64 JSON), `COMMUNITY_ACTIVE_CONTENT_KEY`, `COMMUNITY_PUBLIC_ORIGIN`. Optional binding/namespace/cookie settings are explicit. `COMMUNITY_STAFF_ORIGINS` is an exact origin JSON allowlist. Production requires HTTPS origins/bridge and verified TLS for every non-loopback PostgreSQL/Redis connection, including private LAN addresses. Local HTTP requires an explicit development flag and real private IP/loopback hosts; lookalike DNS names are rejected.

Normal provisioning is a separately reviewed operation after backup. The ignored `.local/runtime/bootstrap.py` creates only a dedicated Community database, NOLOGIN owner and app role, applies the reviewed content migration, verifies restricted grants and writes 0600 configuration. It never changes Django tables, existing Django roles or approvals. The normal helper must not be run as part of tests or ordinary startup. Root merges the separate private bridge-env artifact and restarts Django only after review. `.local/runtime/run.py start --normal` starts the built service; it does not migrate.

Run `npm run migrate` with `COMMUNITY_MIGRATION_DATABASE_URL`, `COMMUNITY_MIGRATION_OWNER`, and `COMMUNITY_MIGRATION_APP_ROLE` before starting a release. The command enters the NOLOGIN owner role, verifies each applied migration checksum, and grants the restricted application role the schema, table, column, and sequence privileges it needs. This operation requires an operator connection.

`/health/live` reports process liveness. `/health/ready` checks Community PostgreSQL and Redis; an actual signed policy/API request must additionally prove that the Django bridge configuration and access rules work. No sample posts, fake approvals or automatic guideline publication are created at startup.

## Validation

```sh
npm ci --ignore-scripts
npm run typecheck
npm run build
npm test
```

The full integration test requires explicitly isolated `COMMUNITY_TEST_DATABASE_URL`, `COMMUNITY_TEST_ADMIN_DATABASE_URL`, `COMMUNITY_TEST_REDIS_URL` and `COMMUNITY_TEST_ALLOW_RESET=true`; it refuses a non-test database or the normal cluster. HTTP operations use the restricted app role; only the fixture-reset connection is privileged. Unit tests cover authenticated encryption/tampering/purpose/rotation, signed bridge nonce/expiry/signature, safe origins/TLS, Unicode token rejection and outbox recovery. The separate real-HTTP QA gate uses Django 8090, a different Community QA database and Node 8021 with synthetic identities only. Private evidence/runtime files remain under ignored `.local/`.

Existing live Spaces membership, microphone, and audio remain on the original service and shared Django policy authority.
