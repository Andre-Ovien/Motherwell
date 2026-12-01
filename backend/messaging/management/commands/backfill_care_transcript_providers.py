import json
import os
from uuid import UUID

import psycopg
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, transaction

from messaging.models import CareTeamTranscriptEntry

ARCHIVE_FIELDS = ("event_id", "conversation_id", "member_id", "sender_id", "sent_at")

# Read only the IDs supported by an exact original send receipt. The
# conversation's current assignment is mutable and is never used as evidence.
RECEIPT_PROVIDERS = """
    WITH requested AS (
        SELECT * FROM unnest(%s::uuid[], %s::uuid[], %s::uuid[], %s::uuid[], %s::timestamptz[])
          AS keys(event_id, conversation_id, member_id, sender_id, sent_at)
    ), matched AS (
        SELECT e.id AS event_id, c.member_id, e.sender_id,
               lower(r.response #>> '{conversation,assigned_to_id}') AS provider_id
        FROM requested a
        JOIN messaging_e2ee.events e ON e.id = a.event_id
          AND e.conversation_id = a.conversation_id AND e.sender_id = a.sender_id
          AND e.created_at = a.sent_at
        JOIN messaging_e2ee.conversations c ON c.id = e.conversation_id AND c.member_id = a.member_id
        JOIN messaging_e2ee.receipts r ON r.conversation_id = e.conversation_id
          AND r.actor_id = e.sender_id AND r.device_id = e.sender_device
          AND r.response #>> '{event,event_id}' = ('$' || e.id::text)
        WHERE r.response->'created' = 'true'::jsonb AND r.response->'event' = e.event
          AND r.response #>> '{conversation,id}' = c.id::text
          AND r.response #>> '{conversation,member_id}' = c.member_id::text
          AND r.response #>> '{conversation,room_id}' = ('!' || c.id::text || ':motherwell.local')
          AND r.response #>> '{conversation,roster_generation}' = e.roster_generation::text
          AND e.event->>'room_id' = ('!' || c.id::text || ':motherwell.local')
          AND e.event->>'sender' = ('@' || e.sender_id::text || ':motherwell.local')
          AND e.event->>'type' = 'm.room.encrypted'
    )
    SELECT event_id, min(provider_id)
    FROM matched
    WHERE provider_id ~ '^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$'
      AND provider_id <> member_id::text
      AND (sender_id = member_id OR provider_id = sender_id::text)
    GROUP BY event_id
    HAVING count(*) = 1
"""


class Command(BaseCommand):
    help = "Preview historical care transcript provider attribution using immutable relay receipts."

    def add_arguments(self, parser):
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument(
            "--dry-run", action="store_true", help="Report counts only (the default)."
        )
        mode.add_argument("--apply", action="store_true", help="Write verified missing providers.")
        parser.add_argument("--batch-size", type=int, default=250, help="Rows per page (1–1000).")

    def handle(self, *args, **options):
        batch_size = options["batch_size"]
        if not 1 <= batch_size <= 1000:
            raise CommandError("Choose a batch size between 1 and 1000.")

        counts = {"scanned": 0, "verified": 0, "unverifiable": 0, "updated": 0}
        pending = CareTeamTranscriptEntry.objects.filter(care_provider_id__isnull=True)
        try:
            ceiling = pending.order_by("-event_id").values_list("event_id", flat=True).first()
            if ceiling is not None:
                self.backfill(
                    pending.filter(event_id__lte=ceiling), batch_size, options["apply"], counts
                )
        except (psycopg.Error, DatabaseError):
            raise CommandError(
                "The backfill stopped because a database operation failed."
            ) from None
        self.stdout.write(json.dumps(counts, sort_keys=True))

    def backfill(self, pending, batch_size, apply, counts):
        dsn = os.environ.get("MESSAGING_DATABASE_URL")
        if not dsn:
            raise CommandError("Set MESSAGING_DATABASE_URL to the relay database.")
        with psycopg.connect(
            dsn,
            autocommit=True,
            connect_timeout=5,
            options="-c default_transaction_read_only=on -c statement_timeout=10000",
        ) as relay:
            ordered = pending.order_by("event_id").values_list(*ARCHIVE_FIELDS)
            page = ordered
            while rows := list(page[:batch_size]):
                parameters = [list(column) for column in zip(*rows, strict=True)]
                receipt_rows = relay.execute(RECEIPT_PROVIDERS, parameters).fetchall()
                providers = {event_id: UUID(provider_id) for event_id, provider_id in receipt_rows}
                counts["scanned"] += len(rows)
                counts["verified"] += len(providers)
                counts["unverifiable"] += len(rows) - len(providers)
                if apply:
                    with transaction.atomic():
                        for row in rows:
                            if provider := providers.get(row[0]):
                                filters = dict(zip(ARCHIVE_FIELDS, row, strict=True))
                                counts["updated"] += pending.filter(**filters).update(
                                    care_provider_id=provider
                                )
                page = ordered.filter(event_id__gt=rows[-1][0])
