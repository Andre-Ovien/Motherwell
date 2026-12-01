import uuid
from datetime import timedelta
from unittest.mock import patch

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import CareAssignment, User
from core.crypto import encrypt_json, fingerprint_json
from wellness.models import CheckIn, CheckInTemplate
from wellness.services import publish_template, submit_check_in

from .test_wellness import api, make_user

pytestmark = pytest.mark.django_db


def make_template(actor, *, version=1, label="Synthetic choice"):
    template = CheckInTemplate.objects.create(
        version=version,
        title="Synthetic trend fixture",
        questions=[
            {
                "key": "choice",
                "label": label,
                "type": "choice",
                "options": ["a", "b"],
                "required": True,
            },
            {"key": "optional", "label": "Synthetic optional flag", "type": "boolean"},
            {
                "key": "count",
                "label": "Synthetic count",
                "type": "integer",
                "minimum": 0,
                "maximum": 10,
            },
            {"key": "text", "label": "Synthetic text", "type": "text"},
        ],
        flag_rules=[],
    )
    return publish_template(template.pk, actor=actor)


@pytest.fixture
def context():
    member = make_user()
    clinician = make_user(User.Role.CLINICAL)
    care = make_user(User.Role.CARE)
    CareAssignment.objects.create(member=member, staff=care)
    return member, clinician, care, make_template(clinician)


def params(template, **changes):
    now = timezone.now()
    return {
        "template_id": str(template.pk),
        "question_key": "choice",
        "since": (now - timedelta(days=1)).isoformat(),
        "until": (now + timedelta(days=1)).isoformat(),
        **changes,
    }


def point(member, template, answers=None, at=None):
    arguments = {
        "actor": member,
        "template_id": template.pk,
        "submission_id": uuid.uuid4(),
        "answers": answers or {"choice": "a"},
    }
    if at is not None:
        with patch("django.utils.timezone.now", return_value=at):
            return submit_check_in(**arguments)[0]
    return submit_check_in(**arguments)[0]


def test_member_projection_is_paginated_descriptive_and_excludes_comments(context):
    member, _, _, template = context
    created = point(member, template)
    response = api(member).get(reverse("wellness:trends"), params(template))
    assert response.status_code == 200
    assert response.data["results"] == [
        {
            "id": str(created.pk),
            "created_at": created.created_at.isoformat().replace("+00:00", "Z"),
            "value": "a",
        }
    ]
    assert response.data["metric"] == {
        "template_id": str(template.pk),
        "template_version": 1,
        "question_key": "choice",
        "label": "Synthetic choice",
        "type": "choice",
        "options": ["a", "b"],
    }
    assert response.data["window"]["interval"] == "[since,until)"
    assert "score" not in str(response.data) and "comment" not in str(response.data)
    assert APIClient().get(reverse("wellness:trends"), params(template)).status_code == 401


def test_missing_optional_is_null_and_false_or_zero_is_preserved(context):
    member, _, _, template = context
    missing = point(member, template)
    supplied = point(member, template, {"choice": "a", "optional": False, "count": 0})
    response = api(member).get(
        reverse("wellness:trends"), params(template, question_key="optional")
    )
    values = {item["id"]: item["value"] for item in response.data["results"]}
    assert values[str(missing.pk)] is None and values[str(supplied.pk)] is False
    response = api(member).get(reverse("wellness:trends"), params(template, question_key="count"))
    values = {item["id"]: item["value"] for item in response.data["results"]}
    assert values[str(missing.pk)] is None and values[str(supplied.pk)] == 0
    assert response.data["metric"]["options"] is None


def test_member_and_staff_projection_scope_is_enforced(context):
    member, _, care, template = context
    created = point(member, template)
    other = make_user()
    point(other, template, {"choice": "b"})
    response = api(member).get(reverse("wellness:trends"), params(template))
    assert [item["id"] for item in response.data["results"]] == [str(created.pk)]
    staff_route = reverse("wellness:staff-member-trends", kwargs={"member_id": member.pk})
    assert api(care).get(staff_route, params(template)).status_code == 200
    assert api(other).get(staff_route, params(template)).status_code == 403
    assert api(make_user(User.Role.ADMIN)).get(staff_route, params(template)).status_code == 404
    assert (
        api(care)
        .get(
            reverse("wellness:staff-member-trends", kwargs={"member_id": other.pk}),
            params(template),
        )
        .status_code
        == 404
    )
    CareAssignment.objects.filter(member=member, staff=care).update(is_active=False)
    assert api(care).get(staff_route, params(template)).status_code == 404
    assert (
        api(member)
        .get(reverse("wellness:trends"), params(template, member_id=str(other.pk)))
        .status_code
        == 400
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"template_id": "invalid"},
        {"template_id": str(uuid.uuid4())},
        {"question_key": "unknown"},
        {"question_key": "text"},
        {"since": "2026-01-01T00:00:00"},
        {"until": "2026-01-02"},
        {"since": "invalid"},
        {"page_size": 101},
        {"page_size": 0},
        {"page_size": "many"},
        {"unknown_filter": "bad"},
        {"since": "2026-01-01T00:00:00Z", "until": "2026-05-01T00:00:00Z"},
        {"since": "2026-01-01T00:00:00Z", "until": "2026-01-01T00:00:00Z"},
        {"since": "2026-01-02T00:00:00Z", "until": "2026-01-01T00:00:00Z"},
    ],
)
def test_invalid_metric_window_and_pagination_inputs_are_rejected(context, changes):
    member, _, _, template = context
    response = api(member).get(reverse("wellness:trends"), params(template, **changes))
    assert response.status_code == (
        404 if changes.get("template_id") and changes["template_id"] != "invalid" else 400
    )


def test_required_query_fields_and_duplicate_parameters_are_rejected(context):
    member, _, _, template = context
    for missing in ("template_id", "question_key", "since", "until"):
        query = params(template)
        query.pop(missing)
        assert api(member).get(reverse("wellness:trends"), query).status_code == 400
    query = params(template)
    query["question_key"] = ["choice", "count"]
    assert api(member).get(reverse("wellness:trends"), query).status_code == 400


def test_published_template_versions_are_never_merged(context):
    member, clinician, _, first_template = context
    first = point(member, first_template, {"choice": "a"})
    second_template = make_template(clinician, version=2, label="Synthetic replacement meaning")
    second = point(member, second_template, {"choice": "b"})
    for template, expected in ((first_template, first), (second_template, second)):
        response = api(member).get(reverse("wellness:trends"), params(template))
        assert response.status_code == 200
        assert response.data["metric"]["template_version"] == template.version
        assert [item["id"] for item in response.data["results"]] == [str(expected.pk)]


def test_window_uses_inclusive_start_exclusive_end_and_accepts_exact_90_days(context):
    member, _, _, template = context
    start = timezone.now().replace(microsecond=0)
    before = point(member, template, at=start - timedelta(seconds=1))
    included = point(member, template, at=start)
    excluded = point(member, template, at=start + timedelta(days=90))
    response = api(member).get(
        reverse("wellness:trends"),
        params(template, since=start.isoformat(), until=(start + timedelta(days=90)).isoformat()),
    )
    assert response.status_code == 200
    assert [item["id"] for item in response.data["results"]] == [str(included.pk)]
    assert str(before.pk) not in str(response.data) and str(excluded.pk) not in str(response.data)


def test_projection_query_count_does_not_grow_and_fetches_no_comments(context):
    member, _, care, template = context
    point(member, template)
    route = reverse("wellness:staff-member-trends", kwargs={"member_id": member.pk})
    client = api(care)
    query = params(template)
    with CaptureQueriesContext(connection) as small:
        assert client.get(route, query).status_code == 200
    for _ in range(10):
        point(member, template)
    with CaptureQueriesContext(connection) as larger:
        response = client.get(route, query)
    assert len(small) == len(larger)
    assert len(response.data["results"]) == 11
    assert all("comment_ciphertext" not in entry["sql"] for entry in larger.captured_queries)


def test_projection_page_is_capped_at_100_and_next_cursor_keeps_scope(context):
    member, _, _, template = context
    CheckIn.objects.bulk_create(
        [
            CheckIn(
                member=member,
                template=template,
                submission_id=uuid.uuid4(),
                payload_digest=fingerprint_json({"synthetic": number}),
                answers_ciphertext=encrypt_json({"choice": "a"}),
            )
            for number in range(105)
        ]
    )
    client = api(member)
    response = client.get(reverse("wellness:trends"), params(template, page_size=100))
    assert response.status_code == 200 and len(response.data["results"]) == 100
    assert response.data["next"]
    second = client.get(response.data["next"])
    assert second.status_code == 200 and len(second.data["results"]) == 5
    assert response.data["metric"] == second.data["metric"]
    assert response.data["window"] == second.data["window"]
    assert {item["id"] for item in response.data["results"]}.isdisjoint(
        {item["id"] for item in second.data["results"]}
    )
