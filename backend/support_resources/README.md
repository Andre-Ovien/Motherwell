# Public crisis support resources

These endpoints serve clinically reviewed resource publications independently of member accounts and care-team messaging. They do not initiate calls, contact emergency services, infer a member's location, or imply continuous emergency monitoring.

| Endpoint | Behavior |
| --- | --- |
| `GET /api/v1/crisis/resources/?country=US` | Cursor-paginated national resources and publication/policy metadata |
| `GET /api/v1/crisis/resources/?country=US&region=REGION&locality=PLACE` | National and matching regional/local entries |
| `GET /api/v1/crisis/resources/policy/?country=US` | Current notices, care hours, response expectations, after-hours instructions, and review dates |
| `GET /api/v1/crisis/resources/{id}/?country=US` | One resource from the current reviewed publication |

All endpoints explicitly ignore bearer/session authentication and do not depend on the Redis rate limiter. Expired credentials, account suspension, or a limiter outage cannot block this public catalog. Apply independent edge traffic limits. PostgreSQL and a current publication are still required; the mobile app must also have a reviewed offline fallback.

`country` is required and the initial implementation supports only `US`. An unsupported country is rejected rather than silently returning another country's contacts. `region`, optional `locality`, and optional `postal_code` filter an operator-curated directory; locality/postal filters require a region. This is not a geospatial nearest-hospital search and does not request GPS. National entries remain visible alongside matching local entries. Responses never echo member identity or health information.

## Publishing approved content

No real contact numbers, clinical instructions, or placeholder approved content is seeded. Before use, a designated clinical owner must verify the source contacts and approve the bundle. Publish it from a trusted terminal:

```bash
uv run python manage.py publish_support_resources --actor clinician@example.test --file /path/to/approved-resources.json
```

The actor must be active, verified, and have the clinical role. The input is a bounded JSON object with these fields:

- `country`: `US`; `version`: increasing positive integer; `title`: up to 200 characters.
- `review_due_at`: future timestamp; publishing records the approval actor and publication timestamp.
- `policy`: required bounded strings `monitoring_notice`, `care_hours`, `response_expectations`, `after_hours_instructions`, `emergency_instructions`, and `directory_notice`.
- `resources`: 1-100 entries, each with a unique `resource_key`, `kind`, `name`, and HTTPS `verification_source_url`. Optional fields are `description`, `call_number`, `sms_number`, HTTPS `chat_url`, HTTPS `website_url`, `region`, `locality`, and `postal_code`.

Kinds are `emergency`, `crisis`, `emergency_department`, and `crisis_service`. Department/regional-service entries require a region. Each entry needs a contact action. A publication must include an emergency call action and crisis call, text, and chat actions; incomplete bundles cannot activate the catalog. URLs cannot embed credentials. The server stores reviewed URLs without fetching them.

The approved publication records exact content and source links, not proof that the backend independently verified a provider. Verification and ongoing review belong to the clinical/content owner. The current backend always returns `continuously_monitored: false`; publishing notices does not activate emergency staffing or alert delivery.

An absent or overdue publication returns a controlled 503. Retired resource IDs are not served as current content. Publish a new revision to renew or change contacts; the existing published content cannot be edited. Clients receive publication/version/review metadata for deliberate offline fallback handling and should not treat an expired cached directory as current.

## Integrity and performance

Publication is atomic, version-unique, and serialized with a transaction-scoped policy lock. PostgreSQL triggers protect published content and its entries from ordinary bulk updates/deletes/inserts. Entry changes lock their parent publication, preventing a draft edit from slipping through while publication commits. Future retention/withdrawal procedures need controlled operations; database owners remain privileged.

Location filters are indexed, publications contain at most 100 entries, and pages are capped at 100. List responses include policy metadata in the same response, with constant query counts. Tests cover anonymous/invalid-token access with Redis unavailable, wrong-country/failure behavior, complete-package validation, URI validation, publication races, parent-lock immutability, and query-count bounds.
