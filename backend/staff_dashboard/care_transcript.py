import json
import re
from copy import copy
from datetime import UTC, datetime
from secrets import compare_digest
from urllib.parse import urlencode
from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import Case, F, Max, Q, UUIDField, Value, When
from django.http import JsonResponse
from django.views.decorators.debug import sensitive_variables

from accounts.models import User
from core.audit import record_event, record_events
from messaging.models import CareTeamTranscriptEntry

from .common import STAFF_ROLES
from .messages_delegation import (
    browser_binding,
    issue_browser_delegation,
    verify_browser_delegation,
)
from .messaging import _error, _protected, proxy

PAGE_SIZE = 50


@_protected
@sensitive_variables()
def history(request, member_id):
    binding = request.headers.get("X-MotherWell-Browser-Binding", "")
    if not re.fullmatch("[a-f0-9]{64}", binding) or not compare_digest(
        binding, browser_binding(request.staff_auth)
    ):
        return _error(401, "authentication_required")
    if request.method == "GET":
        view = request.GET.get("view")
        if view == "providers" and "provider" not in request.GET:
            return _read_providers(request, member_id)
        if view is not None:
            return _error(400, "invalid_request")
        return _read_history(request, member_id)
    if request.method == "POST":
        return _save_history(request, member_id)
    return _error(405, "method_not_allowed")


@sensitive_variables()
def _history_response(payload):
    response = JsonResponse(payload)
    response["Cache-Control"] = "private, no-store"
    return response


def _read_providers(request, member_id):
    providers = (
        CareTeamTranscriptEntry.objects.filter(member_id=member_id, care_provider_id__isnull=False)
        .values("care_provider_id")
        .annotate(last_at=Max("sent_at"))
    )
    cursor = request.GET.get("before")
    if cursor:
        try:
            after = providers.get(care_provider_id=UUID(cursor))
        except (ValueError, CareTeamTranscriptEntry.DoesNotExist):
            return _error(400, "invalid_cursor")
        providers = providers.filter(
            Q(last_at__lt=after["last_at"])
            | Q(last_at=after["last_at"], care_provider_id__lt=after["care_provider_id"])
        )
    rows = list(providers.order_by("-last_at", "-care_provider_id")[: PAGE_SIZE + 1])
    page = rows[:PAGE_SIZE]
    accounts = User.objects.only("first_name", "last_name").in_bulk(
        row["care_provider_id"] for row in page
    )
    verify_browser_delegation(issue_browser_delegation(request.staff_auth, member_id))
    record_event(
        request.user,
        "care_transcript.providers_read",
        User(pk=member_id),
        {"member_id": str(member_id)},
    )
    results = []
    for row in page:
        provider_id = row["care_provider_id"]
        account = accounts.get(provider_id)
        results.append(
            {
                "id": str(provider_id),
                "name": (account.get_full_name() if account else "") or "Care provider",
                "last_at": row["last_at"].isoformat(),
            }
        )
    return _history_response(
        {
            "providers": results,
            "before": results[-1]["id"] if len(rows) > PAGE_SIZE else None,
        }
    )


@sensitive_variables()
def _read_history(request, member_id):
    entries = CareTeamTranscriptEntry.objects.filter(member_id=member_id)
    provider = request.GET.get("provider")
    if provider is not None:
        try:
            entries = entries.filter(care_provider_id=UUID(provider))
        except ValueError:
            return _error(400, "invalid_request")
    cursor = request.GET.get("before")
    if cursor:
        try:
            after = entries.only("sent_at").get(pk=UUID(cursor))
        except (ValueError, CareTeamTranscriptEntry.DoesNotExist):
            return _error(400, "invalid_cursor")
        entries = entries.filter(
            Q(sent_at__lt=after.sent_at) | Q(sent_at=after.sent_at, pk__lt=after.pk)
        )
    rows = list(
        entries.only("sent_at", "sender_id", "body").order_by("-sent_at", "-pk")[: PAGE_SIZE + 1]
    )
    page = rows[:PAGE_SIZE]
    verify_browser_delegation(issue_browser_delegation(request.staff_auth, member_id))
    if page:
        record_event(request.user, "care_transcript.read", page[0], {"member_id": str(member_id)})
    return _history_response(
        {
            "entries": [
                {
                    "id": str(row.pk),
                    "member": row.sender_id == member_id,
                    "at": row.sent_at.isoformat(),
                    "body": row.body,
                }
                for row in page
            ],
            "before": str(page[-1].pk) if len(rows) > PAGE_SIZE else None,
        }
    )


@sensitive_variables()
def _save_history(request, member_id):
    if request.content_type != "application/json" or len(request.body) > 96 * 1024:
        return _error(400, "invalid_request")
    try:
        body = json.loads(request.body)
        conversation = UUID(body["conversation"])
        cursor = body.get("cursor")
        if cursor is not None and (
            not isinstance(cursor, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,1024}", cursor)
        ):
            raise ValueError
        items = body["entries"]
        if not isinstance(items, list) or not 1 <= len(items) <= 16:
            raise ValueError
        values = {}
        for item in items:
            event_id, text = item["id"], item["body"]
            if (
                not isinstance(event_id, str)
                or event_id[0:1] != "$"
                or len(event_id) != 37
                or not isinstance(text, str)
                or not text.strip()
                or len(text) > 4000
            ):
                raise ValueError
            values[str(UUID(event_id[1:]))] = text
    except (ValueError, KeyError, TypeError, AttributeError):
        return _error(400, "invalid_request")
    # Canonical event IDs, dates and authors come from the claimed relay conversation.
    # Each insert is a transcript witnessed by the authenticated receiving browser.
    evidence_request = copy(request)
    evidence_request.method = "GET"
    query = {"limit": 100, "order": "newest", "care_providers": 1}
    if cursor:
        query["cursor"] = cursor
    evidence_request.META = {**request.META, "QUERY_STRING": urlencode(query)}
    evidence = proxy(evidence_request, member_id, f"conversations/{conversation}/events")
    if evidence.status_code != 200:
        return evidence
    try:
        result = json.loads(evidence.content)
        events = {event["event_id"]: event for event in result["results"]}
        providers = result.get("care_providers", {})
        if not isinstance(providers, dict):
            raise ValueError
    except (KeyError, TypeError, ValueError):
        return _error(503, "upstream_unavailable")
    if not all(f"${key}" in events for key in values):
        return _error(409, "refresh_history")

    event_metadata = {}
    try:
        for key in values:
            event_id = f"${key}"
            event = events[event_id]
            if event["room_id"] != f"!{conversation}:motherwell.local":
                return _error(403, "access_denied")
            sender = UUID(event["sender"].removeprefix("@").removesuffix(":motherwell.local"))
            if event["sender"] != f"@{sender}:motherwell.local":
                raise ValueError
            provider = None
            if event_id in providers:
                provider = UUID(providers[event_id])
                if (
                    providers[event_id] != str(provider)
                    or provider == member_id
                    or (sender != member_id and provider != sender)
                ):
                    raise ValueError
            sent_at = datetime.fromtimestamp(event["origin_server_ts"] / 1000, UTC)
            event_metadata[key] = (sender, provider, sent_at)
    except (AttributeError, KeyError, OSError, OverflowError, TypeError, ValueError):
        return _error(503, "upstream_unavailable")

    unconfirmed_senders = {
        sender
        for sender, provider, _ in event_metadata.values()
        if provider is None and sender != member_id
    }
    known_staff = set(
        User.objects.filter(pk__in=unconfirmed_senders, role__in=STAFF_ROLES).values_list(
            "pk", flat=True
        )
    )
    with transaction.atomic():
        verify_browser_delegation(issue_browser_delegation(request.staff_auth, member_id))
        entries = []
        confirmed_providers = {}
        for key in sorted(values):
            event_id = UUID(key)
            sender, provider, sent_at = event_metadata[key]
            if provider is not None:
                confirmed_providers[event_id] = provider
            entries.append(
                CareTeamTranscriptEntry(
                    event_id=event_id,
                    member_id=member_id,
                    conversation_id=conversation,
                    sender_id=sender,
                    care_provider_id=provider or (sender if sender in known_staff else None),
                    received_by=request.user,
                    body=values[key],
                    sent_at=sent_at,
                )
            )
        _store_entries(request.user, member_id, conversation, entries, confirmed_providers)
    return _history_response({"saved": list(values)})


@sensitive_variables()
def _store_entries(actor, member_id, conversation, entries, confirmed_providers):
    # A transcript retains the first accepted body and receiving browser. Use a
    # savepoint so a concurrent insert can be resolved without losing the whole batch.
    existing = CareTeamTranscriptEntry.objects.filter(pk__in=[row.pk for row in entries])
    saved = dict(existing.values_list("pk", "care_provider_id"))
    pending = [row for row in entries if row.pk not in saved]
    while pending:
        try:
            with transaction.atomic():
                CareTeamTranscriptEntry.objects.bulk_create(pending)
        except IntegrityError as error:
            if getattr(error.__cause__, "sqlstate", None) != "23505":
                raise
            collisions = dict(
                existing.filter(pk__in=[row.pk for row in pending]).values_list(
                    "pk", "care_provider_id"
                )
            )
            if not collisions:
                raise
            saved.update(collisions)
            pending = [row for row in pending if row.pk not in collisions]
        else:
            record_events(actor, "care_transcript.add", pending, {"member_id": str(member_id)})
            break

    # Only canonical evidence can enrich earlier receipts that lack a provider.
    enrichment = {
        row.pk: (row.sender_id, confirmed_providers[row.pk])
        for row in entries
        if row.pk in confirmed_providers and row.pk in saved and saved[row.pk] is None
    }
    if enrichment:
        existing.filter(
            pk__in=enrichment,
            member_id=member_id,
            conversation_id=conversation,
            care_provider_id__isnull=True,
        ).update(
            care_provider_id=Case(
                *[
                    When(pk=pk, sender_id=sender, then=Value(provider))
                    for pk, (sender, provider) in enrichment.items()
                ],
                default=F("care_provider_id"),
                output_field=UUIDField(),
            )
        )
