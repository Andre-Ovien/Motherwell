# In-app audio Spaces and group video backend

The backend integrates **LiveKit Cloud**, with provider access disabled until configured. Isolated backend tests use an explicit fake adapter and signed synthetic events. Separate Cloud tests have verified synthetic audio transfer and the real control adapter's removal/token-cutoff and room-deletion behavior; those do not establish Cloud-to-Django webhook admission or a working phone flow. Cloud-specific token revocation is part of the access-control design. Self-hosted LiveKit is not supported by this adapter.

## Access and admission

Audio Spaces require an active verified member account, no community suspension or explicit participation opt-out, and no session removal or mutual-block conflict. Audio discovery uses `GET /api/v1/community/sessions/?media_mode=audio`; audio detail and reservations infer the immutable session mode. Audio Spaces do not require an enrollment, profile or guideline approval. Explicit audio Join atomically creates or reuses its session registration, so a separate reservation step is unnecessary. Discussion posts and legacy video retain their existing enrollment/guideline requirements. Hosts still need an explicit current community moderator grant and a session host/cohost assignment. Administrator status alone grants neither membership nor host access. Only explicit moderators can create sessions; members cannot create Spaces or grant themselves host/speaker roles.

Video access is allowed only while the session is live and within its UTC start/end window. Reservations are serialized with the session and shared community policy gate. Members blocked in either direction cannot acquire overlapping reservations in the same room. Reservations are counted until provider revocation is confirmed; token expiration alone does not release capacity, because LiveKit may refresh connected tokens.

All initial client JWTs grant only room joining with publishing, subscribing, data publication, own-metadata updates, recording, room administration/creation, ingress, and agent capabilities disabled. Their lifetime is at most 120 seconds and never extends beyond the session end. Room names and participant identities are opaque identifiers without names, emails, health information, or clinical metadata.

A valid signed `participant_joined` webhook binds the connection SID to the waiting admission. For audio members whose explicit Join reserved their place, that callback automatically queues listener admission; hosts and legacy video still require host admission. The worker rechecks current eligibility and asks the provider for the session's exact permissions. An audio member starts as a listener (subscribe only); an audio host can publish only microphone audio. Video sessions retain camera/microphone publication. Camera, screen sharing, data publishing and recording are never granted to audio participants. The admission becomes `admitted` only after the matching SID and exact permission acknowledgment. No webhook alone enables media, and listener admission never grants microphone publication.

A signed `participant_connection_aborted` event queues removal of the matching waiting identity without granting media or releasing its reservation before Cloud acknowledgment. A stale event for a different bound SID cannot revoke the current connection. A waiting admission with no verified SID has at most 120 seconds from reservation to establish its connection; an issued credential can shorten, but never extend, that deadline. Both polling and periodic reconciliation queue removal when it expires, and new credential issuance cannot renew it indefinitely. Once a valid signed connection has bound the SID, token expiry alone does not remove a member who is still waiting for host approval.

Credentials are encrypted in short-lived idempotency snapshots, never stored in admission rows or logs. Replay rechecks current eligibility, admission state/version, immutable media mode, and the snapshot's exact expiration; expired or superseded credentials return 409. Clients should request a new logical action key when appropriate and poll admission state rather than interpreting a queued action as completed provider work.

## Audio roles and deployment readiness

Spaces live inside MotherWell; there is no X/Twitter integration. `CommunitySession.media_mode` is permanently `audio` or `video`. The migration preserves existing sessions as video and defaults new sessions to audio. A session cannot change mode, even before publication, so old admissions or cached credentials cannot upgrade an audio room into video.

An admitted audio listener may set or cancel `speaker_requested` with `expected_version`. Only an assigned host can `promote` or `demote` a member. Both queue a version-fenced provider permission update; `role` remains the last confirmed `host`, `speaker` or `listener` while `permissions_pending=true`. Previously admitted participants remain visible during that pending permission update. A camera, screen-sharing, unrestricted, or malformed acknowledgment revokes the admission. A transport failure during demotion also queues removal, rather than leaving a microphone grant indefinitely active. Local microphone mute remains a client SDK operation within the confirmed server grant; it does not authorize promotion. Existing removal, blocking, eligibility and revocation rules apply to speakers and listeners alike.

Polling an own admission also rechecks current provider configuration, session window and participation eligibility. If that access has expired or been withdrawn, the read returns `revoke_pending` and queues the existing removal operation without provider IO; repeated reads do not create new logical revocations. The client must stop local media immediately, while `enforcement_pending` remains true until remote confirmation. Historical revoked own-admission records stay readable. The peer participant list requires an enabled/configured provider and a currently live session, so it cannot expose a stale live roster after the window ends.

Audio permission work uses the distinct `audio_enable` operation action; legacy video retains `enable`. An old worker therefore fails on unknown audio work instead of granting its legacy camera/microphone permissions. Current workers also verify action against immutable session mode before sending or acknowledging grants. Deploy migrations and restart the API, workers and scheduler together before enabling Spaces; an unknown-action failure during a mixed-version rollout is unavailable service, never permission to fall back to video.

`GET capabilities/` returns only `enabled`, `provider_configured`, and `supported_media_modes` (`audio`, `video`). Both flags must be true before attempting media. They report configuration validity, not provider reachability or a working mobile SDK connection. Disabled/unconfigured deployments stay unavailable, waiting credentials remain media-disabled, and queued admission is not a connected state. Do not fabricate participants, counts or a live room. Live media still requires the configured provider, worker, signed webhooks, actual SDK connection, and host acknowledgment.

## Endpoints

Routes are relative to `/api/v1/video/`:

| Method and path | Purpose |
| --- | --- |
| `GET capabilities/` | Authenticated deployment flags and supported modes; no provider secrets or URLs |
| `GET sessions/{id}/room/` | Eligible participant's room state |
| `POST sessions/{id}/provision/` | Assigned host requests bounded provider room creation |
| `POST sessions/{id}/admissions/` | Eligible member/host reserves one admission |
| `GET admissions/{id}/` | Owner reads admission/enforcement state |
| `POST admissions/{id}/credentials/` | Owner receives a short-lived media-disabled token |
| `POST admissions/{id}/leave/` | Owner requests provider revocation |
| `POST admissions/{id}/actions/` | Assigned host requests `admit`, member `remove`, or audio-member `promote`/`demote`, with `expected_version` |
| `POST admissions/{id}/speaker-request/` | Own audio listener sets `requested` boolean with `expected_version` |
| `GET sessions/{id}/roster/` | Host-only paginated video admission roster |
| `GET sessions/{id}/participants/` | Eligible audio members may preview confirmed participants before Join; video still requires own admission. Safe aliases/roles only. |
| `POST webhooks/livekit/` | Raw-body signed provider events; independent of user bearer authentication |

Application mutations require `Idempotency-Key`. Admission requests return 201 on first reservation or 200 for the existing live reservation. Provision/admit/remove/leave return queued states, usually 202; `enforcement_pending` is explicit. Member removal also updates the session registration to `removed` through its audited service and prevents rejoining until an authorized reinstatement. To revoke host access, change its host/moderator assignment; member removal cannot silently leave privileged host capability active.

Room, admission and credential responses include `media_mode`. Admissions also expose confirmed `role`, `speaker_requested`, and `permissions_pending`. Active participant mapping contains only admission ID, opaque provider identity, the public community member identifier, community display alias (generic `Host` for staff), confirmed `role`, and `permissions_pending`. It excludes waiting registrations, legal account names, email, health information, blocked peers, suspended members, and revoked admissions. Full waiting/admission history remains host-only.

The audio participant preview is read-only: it creates no registration or admission, issues no credentials and grants no media. It requires a live enabled/configured audio session and the same current audio-member eligibility, including opt-out/removal/block filtering. Never count waiting or unacknowledged admissions as listeners. The page has no fabricated total or photo URLs; a count is complete only when its cursor is exhausted.

### Client control sequence

1. Check capabilities and the real audio session/registration. An eligible assigned host may provision the room and poll until `ready`; a queued provision response does not establish a room connection.
2. Reserve an admission, request credentials and connect the SDK with microphone, camera, screen capture and data publication disabled. A successful SDK connection is still waiting for backend admission.
3. The signed `participant_joined` webhook binds the exact SID and automatically queues subscribe-only admission for eligible audio members. The host-only roster includes `participant_sid`, `connected_at` and the fresh version, including the host's own admission. This lets a sole host observe its own verified connection and request `admit` for itself without a host-permission bypass.
4. Poll the own admission. Media is usable only after `status=admitted`, `permissions_pending=false` and the SDK's effective permission matches the role. `role=host` alone is insufficient because an unadmitted host is already identified as a host.
5. A listener can request/cancel speaking with a fresh version. Host promotion is queued; only the confirmed speaker grant permits microphone publication. A host cannot force a member's local microphone on. Camera and screen capture stay off for the whole audio flow.
6. On leave, first stop/disconnect local media, then request the existing backend removal with the same immutable action key on retry. The direct-Join registration is released only after the Cloud operation confirms removal/token cutoff, including genuine disconnects or unverified-connection expiry. A registration-version binding in existing append-only operational audit prevents an old admission or replay from cancelling a newer reservation; moderator-removed registrations stay removed. Admission and booking both reserve capacity while enforcement is pending. A full fresh join after release gets a new opaque identity and a new signed callback/worker admission; an old token is not a rejoin shortcut.

Version conflicts require refreshed state. Network ambiguity retains the exact action/body; it does not justify silently issuing a new action or treating a queued grant as completed. The active-participant API is metadata, not proof that a remote audio track was received or played.

## Blocking and moderation enforcement

The first reserved participant keeps the place when a blocked peer attempts to enter. A member who blocks someone while both are present leaves the shared live room; blocking is never a way to kick the target out. Feed visibility changes immediately, and video access is marked `revoke_pending`. The response does not claim that the remote participant has been disconnected before the provider confirms it.

The worker calls Cloud `RemoveParticipant` with an explicit `revoke_token_ts`. A token TTL below the provider revocation window and opaque per-admission identities prevent removed participants from reusing old grants. Pending revocations block new credentials/admissions in that room. Provider failures keep reservations and enforcement pending, with finite retry budgets and operator-visible failures. No failure is converted into a successful removal.

Session cancellation/completion/rescheduling invalidates prior media access. Local hooks and upstream database defenses mark pending work without network calls in transactions. Bounded repair materializes missing provider operations, including trigger-created invalidations. Account, enrollment, registration, guideline, moderator, and community restrictions are checked again before media enablement and during periodic reconciliation.

## Provider configuration and workers

Configure `VIDEO_ENABLED=true`, `LIVEKIT_URL=wss://PROJECT.livekit.cloud`, `LIVEKIT_API_KEY`, and a strong `LIVEKIT_API_SECRET` through secret management. `VIDEO_TOKEN_TTL_SECONDS` is bounded to 120. Configure the Cloud webhook signing key and HTTPS endpoint URL. Client/provider aliases must not contain legal names or medical information. The backend does not request automatic egress or grant recording capability; verify that the Cloud project's own recording defaults are also disabled.

The API, worker and scheduler must use the same private settings environment, database and broker (`CELERY_BROKER_URL`, defaulting to `REDIS_URL`). From the backend directory, a local development worker can run with `DJANGO_SETTINGS_MODULE=config.settings.local uv run celery -A config worker --pool=solo --concurrency=1 --loglevel=WARNING`; run one scheduler with `DJANGO_SETTINGS_MODULE=config.settings.local uv run celery -A config beat --loglevel=WARNING --schedule=PRIVATE_STATE_PATH`. The normal beat schedule also dispatches unrelated outbox, push and maintenance tasks. For an isolated Spaces test, use a dedicated queue and scheduler containing only the video operations, video reconciliation and session-expiry tasks instead of consuming unrelated development work. The outbox-only delivery loop does not process media operations.

The webhook URL is exactly `POST /api/v1/video/webhooks/livekit/`. It does not use a member token. The `Authorization` value is the provider's signed JWT (raw or Bearer); the configured API key is the issuer and its secret verifies HS256. The official receiver verifies the SHA-256 of the untouched raw UTF-8 body, with required issuer/not-before/expiration claims and five seconds of clock leeway. The endpoint accepts at most 64 KiB and an 8192-character authorization header. It permanently deduplicates event IDs, rejects changed-content replay, and never grants media solely because a webhook arrived.

For local Cloud delivery, expose a loopback-only narrow proxy through HTTPS rather than exposing the Django API directly. Allow only the exact webhook POST path, with no query; deny other routes and methods, bound the body/header sizes, and forward unchanged bytes plus `Authorization` and `Content-Type` to the fixed loopback Django endpoint. Strip cookies and forwarded host headers, use a fixed local Host, disallow redirects and ambient HTTP proxies, and do not log authorization or bodies. Configure this callback at the Cloud project level with the matching signing API key; the current room-creation protocol has no per-room webhook field. A signed test event for an unknown room returning 200 proves signature/transport only, not real participant admission.

Two tasks run periodically:

- `video.tasks.process_video_operations`: repairs bounded missing work, then handles at most 5 control operations.
- `video.tasks.reconcile_video_eligibility`: checks at most 50 active admissions with a rotating indexed scan.

Control calls use verified HTTPS, no redirects or ambient proxy trust, bounded HTTP connections/response size, timeouts, and context-managed client cleanup. They execute outside database transactions. Each room has a fenced operation lease; stale worker acknowledgments cannot overwrite a newer claim. Late enable acknowledgments after policy changes create revocation work rather than restoring admission. A protocol-valid Twirp `not_found` response confirms an already-deleted room when replaying `DeleteRoom` after a crash; participant revocation still requires its own successful provider acknowledgment. Signed webhook IDs are permanently unique and changed-content replay is rejected. Stale SIDs/events cannot revive revoked state.

Disabling `VIDEO_ENABLED` stops new grants and media enablement and causes reconciliation to revoke current admissions. **Keep valid control credentials until cleanup is confirmed**: revoke/delete transport remains available while new access is disabled. Removing credentials first leaves remote enforcement pending rather than pretending participants were disconnected.

Trusted operators can inspect aggregates and retry a corrected failed operation:

```bash
uv run python manage.py video_queue_status
uv run python manage.py retry_video_operation OPERATION_UUID
```

Before a live pilot, verify actual Cloud credentials/webhook delivery, provider-confirmed revocation of connected and never-joined identities, Flutter permission/reconnection behavior, supported session load, and the client's vendor/privacy requirements. Database/fake-adapter tests cannot establish live media delivery or provider propagation behavior.

### Operator setup still required

No Cloud project is provisioned by the application or tests. Until an operator supplies the real project, keep `VIDEO_ENABLED=false`. The following dependencies belong to the actual deployment; none is satisfied by sample posts or a local SDK test room:

| Dependency | Required setup and observable confirmation |
| --- | --- |
| Cloud project | Privately supply the project's WSS URL and API key/secret. Configuration flags only validate shape; an authorized control operation must also succeed. Self-hosted/local SFU endpoints remain rejected by the production adapter because Cloud token revocation is part of the guarantee. |
| Signed webhooks | Configure the actual public HTTPS `/api/v1/video/webhooks/livekit/` endpoint with the matching signing API key. Confirm delivery of the real room/participant SID; the phone and Mac merely sharing Wi-Fi does not make a LAN webhook reachable from Cloud. |
| Worker and scheduler | Run the existing Celery worker and beat schedules: operations every 10 seconds, eligibility reconciliation every 30 seconds, and session expiry every 60 seconds. `video_queue_status` shows pending/failed control work; it does not certify audio delivery. |
| Roles and policies | Establish explicitly authorized moderator/session-host grants and a real scheduled/live audio session. Audio members need active verified accounts without suspension, explicit opt-out, session removal or block conflict; enrollment/guidelines remain required for Discussion/video. No setup path silently seeds live grants or modifies existing members. |
| Live audio evidence | With synthetic participants, verify listener hearing, request/approval, microphone-only speaking, demotion, leave and old-token rejection through the actual Cloud deployment. A separate localhost tone-transfer test can prove an SDK media path, but cannot prove Cloud webhook, authorization or revocation behavior. |

Cloud removal's `revoke_token_ts` and permission updates' token invalidation are documented in the [official RoomService API](https://docs.livekit.io/reference/other/roomservice-api/). Webhook signature/delivery requirements are documented in [Webhooks & events](https://docs.livekit.io/intro/basics/rooms-participants-tracks/webhooks-events/). The backend retains credentials for cleanup when access is disabled and never interprets a failed provider call as a confirmed disconnect.

Primary references: [tokens and revocation](https://docs.livekit.io/frontends/reference/tokens-grants/), [participant management](https://docs.livekit.io/intro/basics/rooms-participants-tracks/participants/), [webhook signatures](https://docs.livekit.io/intro/basics/rooms-participants-tracks/webhooks-events/), [RoomService API](https://docs.livekit.io/reference/other/roomservice-api/), [source-grant enforcement](https://github.com/livekit/protocol/blob/main/auth/grants.go), and [track-source enum and permission protocol](https://github.com/livekit/protocol/blob/main/protobufs/livekit_models.proto). `canPublish=false` denies publication even when a source list is present; when publication is enabled, an empty source list is unrestricted, so audio speakers always receive the explicit microphone-only allowlist.

A full reconnect after the initial credential window is deliberately controlled: revoke/release the old admission, reserve a fresh opaque identity, obtain new media-disabled credentials, receive its signed connection event, and request host readmission. Seamless full rejoin with an old refreshed token is not promised. A new signed join for an already revoked identity re-enters only revocation-pending enforcement, preserving the first revocation timestamp and never authorizing media; only a new provider removal acknowledgment clears that pending state.
