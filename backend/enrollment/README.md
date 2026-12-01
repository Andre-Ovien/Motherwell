# Enrollment backend

The enrollment API uses the member authenticated by the server. Members cannot submit owner IDs, approval status, staff assignments, consent hashes, or historical timestamps. Care staff can see and mutate only explicitly assigned members; administrator status does not grant global access to protected records.

All enrollment API writes require an `Idempotency-Key` of 8 to 200 printable ASCII characters. Reusing a key for a different operation payload returns a conflict. Replays still check current authorization. Profile updates require `expected_version` (0 to create, otherwise the version returned by GET); staff enrollment transitions also require `expected_version`. Stale clients receive a conflict instead of silently overwriting newer data.

The initial profile form stores either a pregnancy due date or a postpartum birth date, consistent with the selected status. This is a proposed data-entry contract, not a pregnancy eligibility or clinical rule. Confirm it with the client before the final member UI is built.

## Configuration before enrollment opens

No placeholder forms are seeded. Submission remains unavailable until an administrator publishes a questionnaire and at least one required consent document. The client must approve the document wording, questionnaire, and signature-evidence method before production use. Typed-name capture is implemented as evidence storage, not a claim about the legal sufficiency of that signature method.

Trusted operators with deployment access can publish approved files through management commands. The named actor must be an active administrator:

```bash
uv run python manage.py publish_consent --actor admin@example.test --key program-participation --revision 1 --title 'Program participation' --file /path/to/approved-consent.txt
uv run python manage.py publish_questionnaire --actor admin@example.test --revision 1 --title 'Enrollment questionnaire' --file /path/to/approved-questions.json
```

Questionnaire input is a JSON list of bounded question definitions. Each definition has a unique lower-case `key`, a `label`, a `type` (`text`, `boolean`, `choice`, or `integer`), and an optional boolean `required`. Text questions may specify `max_length` up to 4000; choice questions require 1 to 30 unique string `options`; integer questions may specify `minimum` and `maximum`. Unknown fields, nested answer objects, unknown answer keys, and type coercion are rejected. Questions are supplied by the client rather than inferred from health information.

Published document/questionnaire versions are immutable. New content must have a higher version. Publishing a replacement and accepting a member submission use exclusive/shared PostgreSQL advisory transaction locks, so publication cannot change requirements halfway through a submission. Shared locks allow different members to submit concurrently.

Receipt evidence references the exact immutable document version and its content hash. Typed names and questionnaire answers are encrypted using the deployment data-encryption key. PostgreSQL triggers prohibit changes or deletion of receipts and transition history, even through bulk ORM updates. Retention and erasure procedures must account for these deliberately protected records; no unrestricted deletion endpoint is exposed.

## Endpoints

All routes below are relative to `/api/v1/enrollment/` and require authentication:

| Route | Methods | Access |
| --- | --- | --- |
| `profile/` | GET, PATCH | Own member profile |
| `consent-documents/` | GET | Current published document metadata |
| `consent-documents/<id>/` | GET | Published document content, including historical versions |
| `questionnaire/` | GET | Current published questionnaire for members |
| `consent-receipts/` | GET, POST | Own member receipts and signing |
| `me/` | GET | Own enrollment, profile, and decrypted answers |
| `submit/` | POST | Member submission with questionnaire ID, answers, expected version |
| `history/` | GET | Own enrollment transitions |
| `staff/` | GET | Assigned-member enrollment list |
| `staff/<id>/` | GET | Assigned enrollment detail |
| `staff/<id>/transition/` | POST | Assigned enrollment state transition with expected version |
| `staff/<id>/consent-receipts/` | GET | Assigned member's signing evidence metadata |
| `staff/<id>/history/` | GET | Assigned enrollment transition history |

Lists use bounded cursor pagination. Related member/document records are selected in the same query to prevent per-row lookups. Submission and status-change events are durably enqueued; external notification integration must be configured separately before notification delivery is claimed.
