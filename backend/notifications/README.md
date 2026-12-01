# Notifications backend

Notifications have a durable authenticated inbox and a separate FCM HTTP v1 dispatch queue. Inbox materialization, provider acceptance, and a member reading a notification are distinct states. No provider delivery or device display is claimed from an HTTP request being queued.

## Device registration and preferences

Paths are relative to `/api/v1/notifications/`:

| Method/path | Purpose |
| --- | --- |
| `GET, POST devices/` | Own paginated device metadata or register/rotate an installation |
| `POST devices/{id}/` | Unregister an owned installation using its current version |
| `GET, PATCH preferences/` | Own explicit push opt-in and category preferences |
| `GET inbox/` | Paginated notifications whose sources remain visible |
| `GET inbox/{id}/` | Own authorized notification and authenticated destination |
| `POST inbox/{id}/read/` | Monotonic read receipt, independent of delivery state |
| `GET unread-count/` | Count only currently visible, unread notifications |

All mutations require `Idempotency-Key`; device and preference mutations also require `expected_version`. Register with `installation_id` (UUID), `platform` (`ios` or `android`), and the FCM registration `token`. A new installation uses version0. Tokens are write-only, bounded, encrypted, and fingerprinted with a keyed digest. Responses, audit metadata, queue commands, and error messages never disclose them. Devices are bound to the current real authentication session; arbitrary recipient IDs, sessions, or provider destinations cannot be supplied.

Push defaults to **disabled for each account**. Enable `push_enabled` explicitly after obtaining device notification permission. Categories are `messages`, `program` (including enrollment/announcements), `sessions`, `community`, and `care`. Disabling a category affects push attempts; authorized inbox records remain available. Permission denial/removal should unregister that installation. Opting in or registering a new device does not replay historical inbox records onto it.

There may be at most five current usable device bindings per account. Rotation uses the existing installation UUID and current version. Installation ownership is immutable. A shared-device account switch must unregister/log out the previous binding and create a **new installation UUID for the new account**; a new login by the same account must re-register its binding with the new session. A token already held by another current installation cannot be stolen through registration. Logout, account disablement, loss of verification, and role changes deactivate affected bindings and clear their ciphertext; session expiry is also checked before every push attempt. Authentication-session retention can delete a session without preserving a usable device binding.

## Inbox and source authorization

Only server-owned domain routing can create notifications. Permanent `(recipient, source_key)` uniqueness prevents duplicate inbox records across retries and outbox cleanup. Every notification stores immutable source identifiers/version, category, expiry, and a monotonic read receipt. It contains no clinical text, message body, announcement body, or report evidence.

Authorized inbox responses include a server-generated relative `destination_url`. Message sources resolve to the parent conversation; reminder/registration sources resolve to the parent session. Related identifiers are projected in SQL, without per-row serializer queries. URLs use fixed application routes, cannot be supplied by a client, and are never included in push payloads. The notification's original `target_id` remains its immutable source identifier; use `destination_url` to retrieve the current authorized detail.

`routing.visible_notifications` filters ownership, expiry, and current source authorization in SQL before list/detail/count/read operations. Source authorization is checked again before cached read-response replay and immediately before provider dispatch. An old notification is never a permanent permission to read its destination; the destination API performs its own current authorization. Community suspension does not remove private care or program access. Staff assignment, moderation grants, source withdrawal, obsolete session-reminder generations, enrollment changes, and other source-specific permissions remain enforced by the routing layer.

## Push operations

Domain writes commit their durable outbox event first. The fanout worker then creates each inbox page and its per-device `PushDelivery` operations in one database transaction. Only devices present and opted in at materialization are selected. A unique `(notification, device)` constraint and the captured device version prevent duplicate dispatch operations or silently retargeting a queued notification after token rotation. Bulk fanout is bounded to100 notifications and uses joined device/session/preference queries; no per-recipient device query is required. A source checkpoint permanently records the broadcast cutoff/cursor/completion and survives delivered-outbox cleanup, so duplicate business events cannot rebroadcast historical updates to later accounts or devices.

The worker claims up to3 operations with `SELECT FOR UPDATE SKIP LOCKED`, a120-second fenced lease, finite attempts, and scheduled backoff. It reloads account/session/device/preferences and current source visibility immediately before each external call. Network I/O runs outside transactions. Stale worker acknowledgments cannot overwrite a replacement lease. A typed invalid-token rejection deactivates only the captured device version, so a delayed response cannot disable a replacement token. Retry-After guidance is scheduled up to86400 seconds, without sleeping worker processes. Hard crashes exhaust the same ten-attempt budget as ordinary failures.

FCM receives a generic title/body and only an opaque notification UUID plus schema version. Source titles, sensitive content, legal names, recipient IDs, and destination identifiers never enter push payloads. Delivery is **at least once**: a crash after FCM accepts a request but before the local acknowledgment may resend it. Clients must deduplicate by notification UUID and use the inbox as the source of truth. Provider collapse/tag settings reduce repeats but cannot prove exactly-once delivery or display. A generic notification already in provider transit may arrive after logout, opt-out, or source changes; protected detail still requires fresh authorization.

`accepted` means FCM accepted the request, not that APNs/Android delivered it, a device displayed it, or anyone read it. Transient provider errors remain pending with backoff. Invalid configuration, disabled provider transport, permanent rejections, and exhausted attempts are explicit failures. No failure is turned into a success or an urgent-response guarantee.

Configure the provider using its [setup documentation](providers/README.md). Run the regular Celery worker and beat; `notifications.tasks.dispatch_push` dispatches bounded batches. Operators can inspect aggregates and retry a corrected failure:

```bash
uv run python manage.py push_queue_status
uv run python manage.py retry_push_delivery DELIVERY_UUID
```

Retries retain the original destination/version and recheck eligibility; they do not resurrect a logged-out or rotated binding. PostgreSQL triggers protect immutable ownership, notification routing evidence, delivery destinations, monotonic read state, and version progression. A database owner can bypass those protections; notification/device history and key rotation need a reviewed retention procedure. Inactive token ciphertext is cleared, while other history is retained. Cursor responses, SQL fanout bounds, connection cleanup, provider response caps, finite leases, and existing worker recycling bound known resource growth; production load and memory monitoring remain necessary.

Tests use actual PostgreSQL for ownership, deduplication, session cleanup, evidence protection, device-limit/worker races, and query bounds. Provider tests use synthetic credentials and HTTP transports. Live FCM/APNs credentials, physical-device permissions, token rotation, background/foreground delivery, authenticated navigation, and display behavior require staging validation.
