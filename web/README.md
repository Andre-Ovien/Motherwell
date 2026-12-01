# Matercove website

The Matercove website uses the Next.js App Router and retains the Sites Vinext starter for local preview. The homepage includes an expanding portrait hero, four support cards, an illustrated chapter carousel, a FAQ, and the branded footer. Start the local preview at `http://127.0.0.1:5173/` using the commands below.

## Run locally later

Requires Node.js **22.13 or newer**. The dependency lockfile is included with the source structure.

```sh
npm run install:ci
npm run typecheck
npm run dev
```

The development server uses loopback by default. Stop it with Ctrl-C. This scaffold disables the starter's mock authentication: visiting a staff layout does not fabricate a user or grant any permission.

```sh
npm run build
npm start
```

`build` creates the Vinext/Worker output in ignored `dist/`; `start` serves that build locally using the retained portable starter scripts. Neither command publishes a website. When authoring through the Sites plugin, use its `install-dependencies.mjs` and `build-site.mjs` helpers instead of changing the maintained build integration.

## Source structure

```text
app/                         App Router pages and layouts
  page.tsx                   Public home
  program/page.tsx           Program overview
  about/page.tsx             About Matercove
  contact/page.tsx           Support
  privacy/page.tsx           Public Privacy Policy
  account-deletion/page.tsx  Account Deletion information and request link
  staff/layout.tsx           Responsive staff shell
  staff/page.tsx             Staff overview layout
  staff/[section]/page.tsx   Members/check-ins/concerns/moderation/programs
components/
  layout/                    Brand, public header/footer, page shell
  sections/                  Reusable public page sections
  staff/                     Staff navigation and honest empty states
lib/navigation/              Typed route/module definitions
types/                       Shared TypeScript contracts
styles/                      Brand tokens, public and staff styles
public/brand/                Selected Matercove illustration/emblem
worker/, scripts/            Retained Vinext/Sites runtime and build tools
```

## Design foundation

The home page uses white and strong plum with coral, pink and lilac accents. Three fresh editorial portraits and five separate illustrations are saved under `public/brand/website/`; optimized JPEGs are delivered and PNG masters retained. A separate transparent ribbon ornament and the locally bundled Outfit font complete the visual system. Full generation prompts and provenance are in `../docs/website-image-prompts.md`. Generated people are illustrative, not actual members, staff or testimonials. The page contains no invented usage statistics or partner affiliations. Working controls include keyboard/touch portrait selection, native FAQ accordions, section anchors and a mobile navigation disclosure. CSS is scoped to `.mw-site` so secondary public pages and the staff shell retain their styles. The public website links to Support, Privacy Policy, and Account Deletion from both footers.

The public pages are an editable content foundation. Exact program availability, eligibility, contacts, consent/privacy language and support guidance need the client's approved content before release. Search indexing is disabled while this remains a scaffold.

## Vercel and App Store pages

Use `web` as the Vercel Root Directory. [`vercel.json`](vercel.json) selects the native Next.js build, while `npm run dev` still starts the local Vinext preview. The production domain is `matercove.health`. The staff layout is a development preview. Staff sign in through the separate Django dashboard.

| Page | Path | App Store Connect field |
| --- | --- | --- |
| Privacy Policy | `/privacy` | Privacy Policy URL |
| Support | `/contact` | Support URL |
| Account Deletion | `/account-deletion` | User Privacy Choices URL, optional |

Set `MATERCOVE_LEGAL_NAME` to the approved operator name. The site uses `support@matercove.health` by default. Set `MATERCOVE_SUPPORT_EMAIL` to override that address or `MATERCOVE_PRIVACY_EMAIL` to direct privacy requests to a separate inbox. These are public contact details. Set `MATERCOVE_ACCOUNT_DELETION_URL` to the HTTPS Django `/account-deletion/request/` endpoint after enabling it there. The website links to that form so account credentials stay with the Django service.

To preview a local Django form with the same Next.js runtime used on Vercel, start the Django preview first and set its loopback URL for the Next.js dev server:

```sh
MATERCOVE_ACCOUNT_DELETION_URL=http://127.0.0.1:8092/account-deletion/request/ \
  ./node_modules/.bin/next dev --hostname 127.0.0.1 --port 5173
```

Before public launch, have the owner approve the policy text and retention schedule, confirm the support inbox works, and validate the deletion procedure and completion communications. The current backend accepts requests for review and can close access with records retained. Actual deletion of records the operator does not need to retain requires the separate operator procedure. The mobile app also needs an accessible privacy link and a way to initiate account deletion.

## Staff and backend boundary

`/staff` and its module routes are **layout-only**, with no real records, fake users, counts, clinical queues or session. They are not an access-control implementation. Before fetching any protected data:

- Connect to the existing Django staff authentication/MFA and authorization contracts.
- Enforce role and scope on the server for each request; client navigation is never authorization.
- Add real loading, empty, denied, expired-session, conflict and error states.
- Keep tokens and backend secrets out of browser storage, public environment variables, URLs and logs; settle the staff session/CSRF architecture with the existing Django dashboard before implementing it.
- Preserve version/idempotency contracts and scoped requests rather than duplicating business logic in this project.

The Django backend and its existing staff dashboard remain unchanged. There is no second database, API client or authentication provider seeded here. Optional D1/R2 starter bindings remain unused (`null`); the default mock-auth option is explicitly off. The old optional ChatGPT sign-in helper was removed because it is not Matercove staff authentication.

Local `.env*`, `.dev.vars*`, secrets, dependency folders, generated builds and tool runtime state are ignored. No deployment identity is configured. Desktop Safari visual and interaction QA has been performed for the home, portrait selection, section navigation, FAQ mouse/keyboard operation and footer. Mobile breakpoints are implemented and source-reviewed; no physical mobile browser rendering is claimed. Publication remains separate from this local review.
