# Local encrypted care-client utility

A compact browser endpoint for authorized care-team staff. This is a local development utility, not a production staff portal. The independent native-member ↔ official browser-WASM cryptography gate must pass before anyone represents the application as complete end-to-end messaging. No real member accounts, care assignments or clinical messages are created by this UI task.

## What is included

- Existing Django email/password sign-in, authenticator MFA, API access/refresh sessions and explicit session logout. No Django browser-cookie authorization bypass.
- Assigned request inbox and current authorized staff claim, with honest empty/error states.
- Stable public device descriptor, local unlock code and encrypted IndexedDB endpoint storage. Tokens, refresh tokens, passwords and unlock codes are never put in localStorage. No endpoint private keys are uploaded.
- The standalone utility displays its fingerprint and supports explicit comparison of each participant device. A fingerprint returned by the relay is never automatically approved or prefilled as a trusted comparison.
- Verified encrypted replies, saved exact encrypted pending packets, retry and explicit stop-retrying. Changing recipients blocks the old pending packet; stopping local retries does not claim to unsend an accepted message.
- Decrypted text rendered only through `textContent`. No HTML message rendering, external fonts/CDNs, attachments or microphone/camera permissions.

The page serializes crypto work and fences transport/results by authenticated account and a local session epoch. An old client cannot borrow a replacement account's token or render old plaintext after a switch. Access and refresh tokens remain in RAM only. Authentication failures may refresh the existing account session; network/service errors do not automatically sign the user out. Signing out closes the SDK, clears plaintext DOM/caches/drafts and drops tokens from memory. Hiding the standalone utility locks the crypto endpoint and clears displayed plaintext. Returning to the utility requires its local unlock code. Unstaged typed drafts are cleared; staged encrypted retries remain encrypted locally.

Known public identity plus missing/incompatible local storage blocks recovery. The UI does not reset old device IDs or silently replace private keys. A new device needs a separately reviewed recovery/new-device flow and fresh participant verification. A password reset or administrator cannot recover encrypted message history. The browser client still relies on trusting the delivered client code; public production hosting and stronger signed staff endpoints are separate work.

## Build and run locally

```sh
npm ci
npm run typecheck
npm run build
npm run serve
```

The static/proxy server binds **only `127.0.0.1:8013`**, or a different valid `CARE_CLIENT_PORT`. It refuses a public/LAN binding. By default it talks only to existing local services:

- `CARE_CLIENT_DJANGO_ORIGIN=http://127.0.0.1:8000`
- `CARE_CLIENT_RELAY_ORIGIN=http://127.0.0.1:8010`

Both upstream settings accept fixed loopback HTTP origins only. No arbitrary proxy destination, internal authorization bridge, generic Django API, cookies, or service shared-secret header is exposed. Only fixed login/MFA/refresh/logout/me routes and the bounded E2EE transport paths are proxied. Redirects are rejected. Host/Origin checks, a same-origin browser policy, bounded request/response sizes and generic errors protect the local utility. Proxy code does not log request bodies, tokens, SDK exceptions or decrypted content. The client and WASM assets carry their required upstream notices.

The page needs a preexisting eligible staff account, authenticator and current care assignment. It does not seed them or invent a care relationship. Accepting a request fixes routing ownership but does not grant message-decryption keys; an independent manual, out-of-band participant fingerprint comparison is still required. The utility does not implement a SAS or QR verification interface; accepting bounded standard verification control packets in the relay does not provide that interface. No response-time or continuous monitoring promise is shown.

For isolated evaluation the reviewer may point the utility at separate loopback test ports. Keep test accounts and synthetic content in isolated databases. Do not point it at real clinical data during these development gates. Production HTTPS, deployment trust, staff UX review, recovery, retention and a larger paginated staff inbox remain separate work.

## Checks

`npm run typecheck`, `npm run build` and `npm run test:proxy` verify the browser source, real WASM packaging and fixed local proxy boundaries. The independent `test/cross-client-e2ee.ts` harness owned by the encryption lead exercises the actual native and official WASM SDKs. Proxy tests use controlled loopback responses and synthetic credentials only; they do not sign in to the live account server.

## Embedded Django staff endpoint

`node scripts/build-dashboard.mjs` builds `src/dashboard.ts` and copies the official WASM binary/license into Django's local messaging static directory, preserving the separately owned CSS. This panel uses the existing browser password/TOTP session and a bounded same-origin CSRF adapter; no API access token or server delegation is exposed to browser code. The standard utility above remains separate.

Staff sign in with password and TOTP. An assigned member’s pane automatically opens its encrypted endpoint using a browser-held, non-exportable key and an account-service share. The service releases that share only to the currently bound MFA session for an eligible care assignment. Hiding the tab or leaving the page clears its displayed conversation. Returning to the same browser opens it again while that staff session is valid. A browser upgraded from the older local-code flow asks for the existing code once, then stores it wrapped for future access.

A care request appears under Notifications and links to the exact conversation. Staff select **Accept request** before replying to a new request. The member’s phone registers its signed Ed25519 and Curve25519 public keys with the authenticated account service. The staff browser obtains that proof through its assigned, claimed conversation and checks both keys against the current roster and the Matrix SDK before enabling replies. Existing trusted device pins remain authoritative inside the encrypted browser store. Missing proofs are retried with backoff up to one minute. Older phones without proofs and additional staff devices can use independent manual fingerprint comparison. Conflicting keys, deleted or blocked devices, expired sessions and revoked assignments stop the operation. Missing private keys require recovery.

Dashboard member panes share one endpoint identity and retain independent encrypted sync cursors per member. Ambiguous pending SDK work for another member is retained until its original action can be retried.
