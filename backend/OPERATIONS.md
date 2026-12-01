# Backend operating and recovery procedure

This runbook covers the implemented Django/PostgreSQL/Celery backend. The client must supply the actual environment, service ownership, approved content, alert recipients, retention decisions, recovery objectives, and provider credentials. Use synthetic data during rehearsal. A successful local test is not production acceptance.

## Deploy and verify

1. Use the pinned Python/uv dependencies and a controlled migration identity. The runtime database identity must not own tables or have permission to disable triggers. Keep migrations and backups out of the web request path.
2. Mount secrets outside the repository; configure the validated production settings, verified database/Redis/SMTP transport, the fixed allowed-host `PUBLIC_STAFF_URL`, exact trusted proxies, worker/scheduler processes, and edge request/connection/time limits described in README.
3. Back up the database and the corresponding encryption/signing key versions before a schema or key migration. Test the migration against an isolated restored copy first.
4. Run `manage.py check --deploy --fail-level WARNING`, `manage.py migrate`, and `manage.py collectstatic --noinput` using production settings. Start the web processes, workers, and a single beat scheduler.
5. Check `/health/live/`, `/health/ready/`, staff password/MFA access, an assigned-member synthetic journey, generic email delivery, inbox routing, and configured provider control paths. Readiness does not establish worker or provider health.

The message-encryption migration (`messaging/0003`) converts all existing message bodies in batches of 500 while holding a database DDL lock. Schedule a maintenance window proportional to the existing message volume. It deliberately has no automatic reverse-to-plaintext operation. Keep the approved data key available and use a tested backup/application rollback plan. Later receipt/history guards preserve original evidence.

## Back up privately

Managed automated encrypted backups plus point-in-time recovery should be configured by the deployment owner against the approved recovery objectives. Monitor backup age, failure, retention, and restore permissions. Application encryption keys must be backed up separately with equivalent recovery controls; restoring ciphertext without its matching key does not restore usable records.

For an additional logical recovery rehearsal, use PostgreSQL service entries in a protected operator configuration. They must identify the intended database and verified TLS parameters; keep passwords in a protected password file or secret mount. The following commands use service names rather than putting database credentials in shell arguments. `MOTHERWELL_BACKUP_FILE` must point to an operator-approved encrypted private volume, outside the repository and public/static paths.

```bash
umask 077
PGSERVICE=motherwell_backup pg_dump --format=custom --no-owner --no-privileges --file="$MOTHERWELL_BACKUP_FILE"
pg_restore --list "$MOTHERWELL_BACKUP_FILE"
```

The logical archive still contains sensitive records and must be protected as such. Do not print its contents, attach it to issues, or put it in CI artifacts. Check the command exit status and record a checksum, source schema version, key version, completion time, backup size, and protected storage reference. Role grants and infrastructure/secrets require their own separately controlled recovery records.

## Restore into an isolated environment

1. Provision a new empty database under an explicitly designated restore service entry. Never use a production service entry as the restore target. Block outbound SMTP, FCM, and video transport in the rehearsal environment before starting any restored application or worker.
2. Restore with a controlled schema owner; the following omits the original ownership/grants. Apply the documented least-privilege runtime grants separately. Do not add `--clean` against an existing database.

```bash
PGSERVICE=motherwell_restore pg_restore --exit-on-error --single-transaction --no-owner --no-privileges --dbname='service=motherwell_restore' "$MOTHERWELL_BACKUP_FILE"
```

3. Check migration history/schema, row counts for retained evidence, constraints/triggers, and representative authorized decryption using the matching data key. Verify that cross-member access fails and that consent/message/check-in/history evidence cannot be overwritten through the runtime role.
4. Keep workers stopped initially. A restored outbox contains pending operations, expired leases, and work that might already have reached an external provider. Review source currency and delivery state before enabling workers. External email/push are at least once; do not blindly replay them. Video requires provider-state reconciliation and pending revocation acknowledgment.
5. Verify authentication/session invalidation strategy, expired credentials, private storage if later introduced, and every external data dependency. Record elapsed restore time, recovery point, verification evidence, failures, and responsible operator. Compare the result with the client's approved objectives before accepting a release.
6. Dispose of the isolated copy/archive under the approved retention process, including mounted key copies. Production disaster recovery requires an explicit incident decision and a verified target, rather than copying these rehearsal commands unreviewed.

## Observe and recover work

Monitor web error rates/latency, database saturation and lock waits, total connection budget, worker restarts/memory, oldest runnable work, oldest failed work, SMTP errors, provider errors, scheduler freshness, and overdue content review dates. Use generic identifiers/codes; exclude request bodies, URL queries, credentials, clinical text, and notification tokens from logs/APM.

```bash
uv run python manage.py outbox_status
uv run python manage.py push_queue_status
uv run python manage.py video_queue_status
```

Correct the cause before retrying a specific `requeue_outbox`, `retry_push_delivery`, or `retry_video_operation` identifier. The services recheck current source permissions/eligibility; a stale action can be suppressed instead of delivered. Never report an outbox acknowledgment as device delivery or confirmed video removal. Pending provider revocations remain pending until acknowledged; retain valid provider cleanup credentials when disabling new video access.

## Privacy, assignments, and clinical operations

- Administrators use the account directory to provision staff and assign eligible care relationships. Staff must finish email/password setup and trusted MFA provisioning before access. Admin access alone does not grant clinical records or moderation rights. Keep a separately controlled administrator recovery process.
- Review new unassigned members in account administration and assign responsible care staff. Unassigned care work remains durable; push is not a substitute for assigning ownership and checking care queues. Rehearse after-hours and escalation responsibilities against the approved staffing policy.
- Review closure requests in the privacy queue. `closed_retained` disables access; it does not erase clinical/audit/consent records. Follow the record inventory, holds, review, decision-delivery, and privileged deletion procedure in `accounts/PRIVACY.md`. Do not disable evidence guards to satisfy an unreviewed request.
- Publish only approved immutable consent/questionnaire/check-in/guideline/crisis/program revisions through the implemented commands/editor. Track publication review dates and designated owners. Missing or overdue crisis content deliberately returns unavailable rather than silently serving unreviewed contacts.
- Rehearse permission revocation, lost MFA devices, compromised credentials, failed provider cleanup, database restore, failed migrations, and incident escalation before real member use.
