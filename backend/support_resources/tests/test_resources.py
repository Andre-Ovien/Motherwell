from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import timedelta
from threading import Barrier, Event
from time import monotonic, sleep
from unittest.mock import patch

import pytest
from django.db import DatabaseError, connections, transaction
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.exceptions import APIException
from rest_framework.test import APIClient

from accounts.models import User
from support_resources.models import ResourcePublication, SupportResource
from support_resources.services import publish_resources


def payload(version=1):
    base = {"verification_source_url": "https://source.example.test/verified"}
    return {
        "country": "US",
        "version": version,
        "title": "Synthetic resource bundle",
        "review_due_at": (timezone.now() + timedelta(days=30)).isoformat(),
        "policy": {
            key: "Synthetic approved fixture only."
            for key in (
                "monitoring_notice",
                "care_hours",
                "response_expectations",
                "after_hours_instructions",
                "emergency_instructions",
                "directory_notice",
            )
        },
        "resources": [
            {
                **base,
                "resource_key": "emergency",
                "kind": "emergency",
                "name": "Synthetic emergency action",
                "call_number": "+12025550101",
            },
            {
                **base,
                "resource_key": "crisis",
                "kind": "crisis",
                "name": "Synthetic support action",
                "call_number": "+12025550102",
                "sms_number": "+12025550102",
                "chat_url": "https://chat.example.test/",
            },
            {
                **base,
                "resource_key": "local",
                "kind": "crisis_service",
                "name": "Synthetic local service",
                "region": "CA",
                "locality": "Test Town",
                "website_url": "https://local.example.test/",
            },
        ],
    }


@pytest.fixture
def clinician():
    return User.objects.create_user(
        email="resources-clinical@example.test",
        password="Synthetic-tests-password-384!",
        role=User.Role.CLINICAL,
        email_verified_at=timezone.now(),
    )


@pytest.mark.django_db
def test_resources_are_public_even_with_invalid_credentials_or_limiter_outage(clinician):
    publish_resources(actor=clinician, data=payload())
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Bearer invalid-expired-token")
    with patch(
        "core.throttling.throttle_client",
        side_effect=AssertionError("Public resources must not use Redis"),
    ):
        response = client.get("/api/v1/crisis/resources/?country=US")
    assert response.status_code == 200
    assert len(response.data["results"]) == 2
    assert response.data["publication"]["continuously_monitored"] is False
    assert client.get("/api/v1/crisis/resources/policy/?country=US").status_code == 200


@pytest.mark.django_db
def test_local_filtering_is_explicit_and_never_silently_switches_country(clinician):
    publish_resources(actor=clinician, data=payload())
    client = APIClient()
    response = client.get(
        "/api/v1/crisis/resources/", {"country": "US", "region": "CA", "locality": "TEST TOWN"}
    )
    assert len(response.data["results"]) == 3
    assert client.get("/api/v1/crisis/resources/").status_code == 400
    assert client.get("/api/v1/crisis/resources/?country=CA").status_code == 400
    assert client.get("/api/v1/crisis/resources/?country=US&locality=town").status_code == 400


@pytest.mark.django_db
def test_unconfigured_and_expired_publications_are_not_served(clinician):
    client = APIClient()
    assert client.get("/api/v1/crisis/resources/?country=US").status_code == 503
    publication = publish_resources(actor=clinician, data=payload())
    with patch(
        "support_resources.services.timezone.now",
        return_value=publication.review_due_at + timedelta(seconds=1),
    ):
        assert client.get("/api/v1/crisis/resources/?country=US").status_code == 503


@pytest.mark.django_db
def test_old_resource_ids_and_older_revisions_are_not_reactivated(clinician):
    first = publish_resources(actor=clinician, data=payload())
    old_id = first.resources.first().pk
    publish_resources(actor=clinician, data=payload(2))
    assert APIClient().get(f"/api/v1/crisis/resources/{old_id}/?country=US").status_code == 404
    with pytest.raises(APIException) as error:
        publish_resources(actor=clinician, data=payload(1))
    assert error.value.status_code == 409


@pytest.mark.django_db
@pytest.mark.parametrize("kind", ["policy", "resource", "insert", "delete"])
def test_published_evidence_cannot_be_rewritten_through_bulk_orm(clinician, kind):
    publication = publish_resources(actor=clinician, data=payload())
    resource = publication.resources.first()
    with pytest.raises(DatabaseError), transaction.atomic():
        if kind == "policy":
            ResourcePublication.objects.filter(pk=publication.pk).update(policy={"changed": True})
        elif kind == "resource":
            SupportResource.objects.filter(pk=resource.pk).update(name="changed")
        elif kind == "insert":
            SupportResource.objects.create(
                publication=publication,
                resource_key="late",
                kind="crisis",
                name="Late",
                call_number="+12025550103",
                verification_source_url="https://source.example.test/",
            )
        else:
            SupportResource.objects.filter(pk=resource.pk).delete()


@pytest.mark.django_db
def test_resource_publication_rejects_ineligible_actor_and_unsafe_or_incomplete_data(clinician):
    staff = User.objects.create_user(
        email="resource-admin@example.test",
        password="Synthetic-tests-password-384!",
        role=User.Role.ADMIN,
        email_verified_at=timezone.now(),
    )
    with pytest.raises(APIException) as error:
        publish_resources(actor=staff, data=payload())
    assert error.value.status_code == 403
    for change in ("unsafe_url", "duplicate_key", "incomplete"):
        data = deepcopy(payload())
        if change == "unsafe_url":
            data["resources"][0]["verification_source_url"] = "http://source.example.test/"
        elif change == "duplicate_key":
            data["resources"][1]["resource_key"] = "emergency"
        else:
            data["resources"] = data["resources"][1:]
        with pytest.raises(APIException):
            publish_resources(actor=clinician, data=data)
    assert not ResourcePublication.objects.exists()


@pytest.mark.django_db
def test_resource_page_queries_do_not_grow_per_result(clinician):
    data = payload()
    for number in range(25):
        data["resources"].append({**data["resources"][1], "resource_key": f"extra-{number}"})
    publish_resources(actor=clinician, data=data)
    client = APIClient()
    from django.db import connection

    with CaptureQueriesContext(connection) as small:
        response = client.get("/api/v1/crisis/resources/?country=US&page_size=1")
    assert response.status_code == 200
    with CaptureQueriesContext(connection) as large:
        response = client.get("/api/v1/crisis/resources/?country=US&page_size=20")
    assert len(response.data["results"]) == 20
    assert len(small) == len(large) <= 3


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_concurrent_publication_of_same_revision_has_one_winner():
    actor = User.objects.create_user(
        email="resource-race@example.test",
        password="Synthetic-tests-password-384!",
        role=User.Role.CLINICAL,
        email_verified_at=timezone.now(),
    )
    barrier = Barrier(2)
    data = payload()

    def worker():
        try:
            local_actor = User.objects.get(pk=actor.pk)
            barrier.wait(timeout=5)
            try:
                publish_resources(actor=local_actor, data=data)
                return 201
            except APIException as error:
                return error.status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        statuses = list(executor.map(lambda _: worker(), range(2)))
    assert sorted(statuses) == [201, 409]
    assert ResourcePublication.objects.count() == 1
    assert SupportResource.objects.count() == 3


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_entry_insert_waits_for_publication_and_then_rejects_published_parent():
    from django.db import connection

    actor = User.objects.create_user(
        email="resource-trigger-race@example.test",
        password="Synthetic-tests-password-384!",
        role=User.Role.CLINICAL,
        email_verified_at=timezone.now(),
    )
    draft = ResourcePublication.objects.create(
        country="US",
        version=1,
        title="Draft",
        policy={},
        approved_by=actor,
        review_due_at=timezone.now() + timedelta(days=30),
    )
    ready = Event()
    worker_pid = []

    def insert():
        try:
            with connections["default"].cursor() as cursor:
                cursor.execute("SELECT pg_backend_pid()")
                worker_pid.append(cursor.fetchone()[0])
            ready.set()
            try:
                SupportResource.objects.create(
                    publication_id=draft.pk,
                    resource_key="late",
                    kind="emergency",
                    name="Late insertion",
                    call_number="+12025550101",
                    verification_source_url="https://source.example.test/",
                )
                return "inserted"
            except DatabaseError:
                return "rejected"
        finally:
            connections.close_all()

    executor = ThreadPoolExecutor(max_workers=1)
    try:
        with transaction.atomic():
            ResourcePublication.objects.filter(pk=draft.pk).update(
                published_at=timezone.now(), is_current=True
            )
            future = executor.submit(insert)
            assert ready.wait(timeout=3)
            blocked = False
            deadline = monotonic() + 2
            while monotonic() < deadline:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT cardinality(pg_blocking_pids(%s))", [worker_pid[0]])
                    blocked = cursor.fetchone()[0] > 0
                if blocked or future.done():
                    break
                sleep(0.01)
            assert blocked, "Entry mutation must lock its parent before accepting draft state."
        assert future.result(timeout=5) == "rejected"
    finally:
        executor.shutdown(wait=True)
    assert not SupportResource.objects.exists()
