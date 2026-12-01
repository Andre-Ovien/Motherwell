# Render staging deployment

The [Blueprint](../render.yaml) defines the Django API, Celery worker, one Celery scheduler, Community service, and encrypted Messages relay. It uses paid Starter compute, one instance per service, and manual deploys. Confirm region, plan, and data residency in the client workspace before creating resources. Set up staging with synthetic data first.

## Datastores and configuration

- Provision separate PostgreSQL databases for Django, Community, and Messages. Use a schema-owner connection for migrations and distinct, restricted runtime logins. Confirm the deployment can reach PostgreSQL with `sslmode=verify-full`. Render Postgres supports hostname verification through its external TLS endpoint. Its internal endpoint uses a self-signed certificate and does not support this mode. Restrict network access to the deployment and operator egress, or use a provider with verified private TLS. See [Render's connection details](https://render.com/docs/postgresql-creating-connecting).
- Supply TLS-verified `rediss://` URLs with authentication for throttling, queues, and invalidations. Use a persistent Celery broker with `noeviction`. Render Key Value's default internal `redis://` URL does not meet the app's TLS requirement. If using a common Redis instance, budget its connections and keep namespaces isolated. See [Render Key Value](https://render.com/docs/key-value).
- Add `DATABASE_URL`, `DATA_ENCRYPTION_KEY`, `REDIS_URL`, optional `CELERY_BROKER_URL`, `DJANGO_ALLOWED_HOSTS`, `PUBLIC_APP_URL`, `PUBLIC_STAFF_URL`, and SMTP settings to the **motherwell-django** environment group. Use the assigned Render hostname and any approved custom hostnames in the allowed-host list. The API and workers must share the same encryption key and Django secret. Keep recording, push, and video credentials in the secret store and confirm provider access in staging. For PostgreSQL with a private CA, replace `DB_SSL_ROOT_CERT=system` with the installed CA path.
- Set the Community and Messages variables prompted by the Blueprint. Point the HTTPS bridge URLs at Django's `/api/v1/internal/community/` and `/api/v1/internal/messaging/authorize/` routes. Set matching keys on Django through `COMMUNITY_SERVICE_SHARED_SECRET` and `MESSAGING_SERVICE_SHARED_SECRET`. Generate separate Community encryption and receipt keys and retain the original keys for restores. See the [Community key format](../services/community/README.md).

### Verification and recovery email

Set `EMAIL_HOST=smtp.resend.com`, `EMAIL_PORT=587`, and `EMAIL_HOST_USER=resend` in the shared Django environment group. Store a Resend sending key as `EMAIL_HOST_PASSWORD` and set `DEFAULT_FROM_EMAIL` to an address on the verified `matercove.health` domain. Django uses STARTTLS. The worker sends verification and recovery messages, and the [Starter plan supports outbound port 587](https://render.com/articles/can-i-send-email-over-smtp-from-render). See [Resend's SMTP settings](https://resend.com/docs/send-with-smtp).

After starting the worker, register a synthetic member with a real test inbox. Use the delivered six-digit code to complete verification and check that no code appears in production logs. Test account recovery with the same inbox.

### Audio and video

Set `VIDEO_ENABLED=true` after configuring the LiveKit Cloud project URL, API key, and API secret as `LIVEKIT_URL`, `LIVEKIT_API_KEY`, and `LIVEKIT_API_SECRET`. Configure its signed webhook to point at the Render API's HTTPS `/api/v1/video/webhooks/livekit/` endpoint with the matching key. Confirm member and host admission, reconnection, and removal using a synthetic room. See the [LiveKit integration checks](../backend/video/README.md#operator-setup-still-required).

## Migrate and start

Run each schema migration using an operator or one-off environment with the appropriate migration credentials. Deploy the API after migration, then deploy Community, Messages, the worker, and one scheduler using the same revision. Keep any previous scheduler stopped during a cutover. The Django pre-deploy command checks for unapplied migrations and uses the runtime login.

| Service | Migration from its service root |
| --- | --- |
| Django | `uv run --no-sync python manage.py migrate --noinput` with the migration connection as `DATABASE_URL` |
| Community | `node dist/src/migrate.js` with `COMMUNITY_MIGRATION_DATABASE_URL`, `COMMUNITY_MIGRATION_OWNER`, and `COMMUNITY_MIGRATION_APP_ROLE` |
| Messages | `node dist/src/e2ee-migrate.js` with `MESSAGING_MIGRATION_DATABASE_URL` |

For first-time Community provisioning, create a dedicated database, a `NOLOGIN` owner with database schema-creation rights, and a separate `NOINHERIT` runtime login with database connect access. Revoke `TEMPORARY` on the Community database from `PUBLIC` and keep the runtime login outside the owner role. The migration grants that login the required schema, table, sequence, and column privileges. Grant the Django and Messages runtime logins their required privileges separately. Preserve append-only triggers. Disable any staging data import from member-facing environments. Apply the Messages assignment index before routing traffic, or during a controlled rollout, since PostgreSQL blocks writes to the table during this index build.

## Verify before connecting the app

- Check HTTP 200 from Django `/health/ready/` and both Node `/health/ready` endpoints. Check worker throughput and scheduler freshness separately. The health checks do not verify provider credentials or staff authorization.
- Run synthetic sign-in and recovery, Community, encrypted message send and reconnect, staff MFA and assignment, and call and push smoke tests. Apply traffic limits at the edge and verify that authenticated traffic and per-client throttles work from multiple devices through Render's proxy. Keep request bodies, credentials, query strings, and member records out of logs.
- The existing staff moderation cookie is host-scoped. Full staff Community access needs a shared hostname with routing to the Node console. The Django Messages browser adapter and signed pickup queue still use a loopback-only connection. The separate-service Blueprint stages the member APIs. Wire and validate these dashboard connections before switching staff traffic to Render.
- Exercise backups and restore using test records and the corresponding encryption keys. Review migration compatibility before rolling back an app revision. Read the [backend operations runbook](../backend/OPERATIONS.md) for recovery and provider replay.

## Connection budget

The Blueprint caps PostgreSQL at five connections per process. Budget 10 for two Gunicorn processes, 10 for two Celery child processes, and five each for the scheduler, Community, and Messages as a conservative ceiling of 35 across a colocated PostgreSQL account. Reserve additional connections for migrations, workers starting during a deploy, operator access, and provider limits. Multiply each service's share by its instance count before scaling. Node connections idle out after 30 seconds and rotate after 30 minutes. Short SQL and Redis command deadlines bound the time outbox workers can hold resources during common dependency failures.
