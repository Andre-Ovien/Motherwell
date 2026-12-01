# FCM delivery adapter

This adapter uses Firebase Cloud Messaging HTTP v1 for Android and for APNs-backed Apple delivery through Firebase. It does not send directly to APNs, use Firebase topics, accept arbitrary recipient destinations, or enable analytics exports. Automated tests use synthetic service-account keys and mocked HTTP; no real device notification or provider account was used.

## Configuration

Set these through the deployment secret/configuration system:

```text
PUSH_ENABLED=true
FCM_PROJECT_ID=your-firebase-project-id
FCM_SERVICE_ACCOUNT_FILE=/mounted/secrets/firebase-service-account.json
FCM_PUSH_TTL_SECONDS=3600
```

The service-account file must be an absolute path to a regular JSON file of at most 64 KiB. Mount it read-only with access limited to the worker identity. Its `project_id` and IAM service-account email must belong to the configured Firebase project, its type must be `service_account`, and `token_uri` must be exactly `https://oauth2.googleapis.com/token`. The adapter intentionally does not load ADC metadata URLs, external-account credentials, delegated user credentials, cross-project credentials, or alternate token endpoints. Provider endpoints are fixed HTTPS destinations. Grant the sending account only the required Cloud Messaging permissions and keep the key out of Git, database payloads, and logs.

Enable the Firebase Cloud Messaging API and configure the actual Android/Apple application projects. Apple delivery also needs the appropriate APNs credentials uploaded to Firebase and correct app identifiers, entitlements, notification permissions, and foreground/background handling. Provider configuration alone does not prove physical-device delivery. Rotate the secret file through the deployment system; the next send reads its bounded content and invalidates the single cached OAuth token when the content changes.

`FCM_PUSH_TTL_SECONDS` accepts 60-86400 seconds. This is provider retention time for the generic notification after acceptance. Source eligibility and expiry are checked before sending; a notification already accepted by FCM cannot be recalled when the underlying announcement, session, permission, or login changes. Opening a notification always requires current authenticated application authorization.

## Privacy and semantics

Every push uses the same generic title/body. Its only custom data fields are `notification_id` and `schema_version`; there are no source titles, message text, health information, account identifiers, session details, or actionable authorization credentials. The opaque notification ID links to the authenticated inbox. Android requests private lock-screen visibility. OS/app notification settings still control the actual display.

The notification UUID is supplied as the Android notification tag and APNs collapse ID. Android uses the single `motherwell-updates` collapse key for generic inbox catch-up hints rather than consuming separate keys for each notification. Collapse/replacement is an optimization, not an exactly-once delivery guarantee: Firebase notification messages are always collapsible and may ignore the supplied key, Android retains at most four active collapse groups, and a crash after acceptance can cause a resend. The client must deduplicate the notification UUID and refresh the durable authenticated inbox. An FCM message name means **accepted for delivery**, not displayed, read, or acted on. Push is not an emergency-monitoring or guaranteed clinical-alert channel.

## Bounds and failure handling

The adapter rejects I/O inside a database transaction. It creates and closes a small HTTPX connection pool for each send, verifies TLS, refuses redirects, ignores ambient proxy configuration, requests identity encoding, refuses compressed responses, limits response bytes to 64 KiB, and uses two-second socket/connect/pool timeouts plus a four-second streaming budget per HTTP request. Expired OAuth state requires one token request followed by one send request. The worker must use a small bounded batch compatible with its task timeout.

Only one access token is cached per process, behind a timed lock; credential rotation replaces that single entry. The cache is reset after fork. No unbounded per-device or per-project cache, background thread, or provider HTTP client survives a send.

The adapter returns safe error codes without retaining provider response text in its public errors. HTTP 429 and server/transport failures are retryable; Retry-After seconds or dates are honored within a bounded one-day delay, with at least 60 seconds for quota errors. A 401 invalidates the cached OAuth token for the next worker attempt. APNs credential failures and other permanent permission/payload errors require operator correction. Only a typed FCM `UNREGISTERED` response with HTTP 404 / `NOT_FOUND` definitively disables the matching device token; ambiguous `INVALID_ARGUMENT`, generic 404, and project/credential errors do not disable devices.

Primary references: [FCM HTTP v1 authorization](https://firebase.google.com/docs/cloud-messaging/send/v1-api), [message schema](https://firebase.google.com/docs/reference/fcm/rest/v1/projects.messages), [error codes](https://firebase.google.com/docs/cloud-messaging/error-codes), [lifespan and acceptance semantics](https://firebase.google.com/docs/cloud-messaging/customize-messages/setting-message-lifespan), [collapse behavior](https://firebase.google.com/docs/cloud-messaging/customize-messages/collapsible-message-types), and [Google Auth signing APIs](https://google-auth.readthedocs.io/en/latest/reference/google.auth.jwt.html).
