import json
from datetime import timedelta
from io import StringIO
from uuid import uuid4

import pytest
from django.core.management import call_command
from django.db import connection
from django.utils import timezone
from psycopg.conninfo import make_conninfo

from accounts.models import User
from messaging.models import CareTeamTranscriptEntry

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def relay_tables(monkeypatch):
    # These synthetic relay tables live only in Django's disposable test database.
    config = connection.settings_dict
    monkeypatch.setenv(
        "MESSAGING_DATABASE_URL",
        make_conninfo(
            dbname=config["NAME"],
            host=config["HOST"] or None,
            port=config["PORT"] or None,
            user=config["USER"] or None,
            password=config["PASSWORD"] or None,
        ),
    )
    with connection.cursor() as cursor:
        cursor.execute("CREATE SCHEMA messaging_e2ee")
        cursor.execute("""
            CREATE TABLE messaging_e2ee.conversations (
                id uuid PRIMARY KEY, member_id uuid NOT NULL, assigned_to_id uuid NOT NULL
            );
            CREATE TABLE messaging_e2ee.events (
                id uuid PRIMARY KEY, conversation_id uuid, sender_id uuid, sender_device text,
                roster_generation integer, event jsonb, created_at timestamptz
            );
            CREATE TABLE messaging_e2ee.receipts (
                conversation_id uuid, actor_id uuid, device_id text, response jsonb
            );
        """)
    try:
        yield
    finally:
        with connection.cursor() as cursor:
            cursor.execute("DROP SCHEMA messaging_e2ee CASCADE")


def archive_entry(member, provider, receiver, *, staff_sent=False, evidence="confirmed"):
    conversation, event_id = uuid4(), uuid4()
    sent_at = timezone.now().replace(microsecond=0)
    sender = provider if staff_sent else member
    room_id = f"!{conversation}:motherwell.local"
    event = {
        "event_id": f"${event_id}",
        "room_id": room_id,
        "sender": f"@{sender.pk}:motherwell.local",
        "type": "m.room.encrypted",
        "origin_server_ts": int(sent_at.timestamp() * 1_000),
        "content": {"ciphertext": "synthetic relay payload"},
    }
    receipt = {
        "created": True,
        "conversation": {
            "id": str(conversation),
            "member_id": str(member.pk),
            "room_id": room_id,
            "roster_generation": 2,
            "assigned_to_id": str(provider.pk),
        },
        "event": event,
    }
    if evidence == "different_event":
        receipt["event"] = {**event, "content": {"ciphertext": "different synthetic relay payload"}}
    elif evidence == "wrong_staff":
        receipt["conversation"]["assigned_to_id"] = str(receiver.pk)

    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO messaging_e2ee.conversations VALUES (%s, %s, %s)",
            [conversation, member.pk, receiver.pk],
        )
        cursor.execute(
            "INSERT INTO messaging_e2ee.events VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s)",
            [event_id, conversation, sender.pk, "synthetic-device", 2, json.dumps(event), sent_at],
        )
        if evidence != "missing":
            copies = 2 if evidence == "ambiguous" else 1
            cursor.executemany(
                "INSERT INTO messaging_e2ee.receipts VALUES (%s, %s, %s, %s::jsonb)",
                [[conversation, sender.pk, "synthetic-device", json.dumps(receipt)]] * copies,
            )

    return CareTeamTranscriptEntry.objects.create(
        event_id=event_id,
        member=member,
        conversation_id=conversation,
        sender_id=sender.pk,
        received_by=receiver,
        sent_at=sent_at + timedelta(seconds=int(evidence == "wrong_timestamp")),
        body="Synthetic transcript body",
        care_provider_id=receiver.pk if evidence == "already_attributed" else None,
    )


def test_backfill_uses_original_verified_receipts_in_batches_and_keeps_existing_owners(
    relay_tables,
):
    member = User.objects.create_user("backfill-member@example.test")
    provider = User.objects.create_user("backfill-provider@example.test", role=User.Role.CARE)
    receiver = User.objects.create_user("backfill-receiver@example.test", role=User.Role.CARE)
    member_entry = archive_entry(member, provider, receiver)
    staff_entry = archive_entry(member, provider, receiver, staff_sent=True)
    saved_entry = archive_entry(member, provider, receiver, evidence="already_attributed")
    rejected = [
        archive_entry(member, provider, receiver, evidence=evidence)
        for evidence in ("missing", "ambiguous", "different_event", "wrong_timestamp")
    ]
    rejected.append(
        archive_entry(member, provider, receiver, staff_sent=True, evidence="wrong_staff")
    )

    def run(*, apply=False):
        output = StringIO()
        call_command("backfill_care_transcript_providers", batch_size=2, apply=apply, stdout=output)
        return json.loads(output.getvalue())

    counts = {"scanned": 7, "unverifiable": 5, "verified": 2, "updated": 0}
    assert run() == counts
    assert CareTeamTranscriptEntry.objects.filter(care_provider_id__isnull=False).count() == 1
    assert run(apply=True) == {**counts, "updated": 2}
    for entry in (member_entry, staff_entry, saved_entry, *rejected):
        entry.refresh_from_db()
    assert member_entry.care_provider_id == staff_entry.care_provider_id == provider.pk
    assert saved_entry.care_provider_id == receiver.pk
    assert all(entry.care_provider_id is None for entry in rejected)
    assert run(apply=True) == {"scanned": 5, "unverifiable": 5, "verified": 0, "updated": 0}
