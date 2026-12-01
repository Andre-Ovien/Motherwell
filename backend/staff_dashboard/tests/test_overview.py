"""Real dashboard overview selection and confidentiality, using synthetic records."""

from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from django.utils.html import escape

from accounts.models import CareAssignment, User
from community.models import CommunityModerator
from core.crypto import encrypt_json
from crisis.models import Concern
from enrollment.models import Enrollment, EnrollmentQuestionnaire
from staff_dashboard.tests.helpers import staff_client
from wellness.models import CheckIn, CheckInTemplate

pytestmark = pytest.mark.django_db(transaction=True)


def _user(role="member", name="Synthetic member"):
    return User.objects.create_user(
        email=f"overview-{uuid4()}@example.test",
        role=role,
        email_verified_at=timezone.now(),
        first_name=name,
    )


@pytest.fixture
def definitions():
    clinical = _user("clinical", "Synthetic clinician")
    return {
        "clinical": clinical,
        "questionnaire": EnrollmentQuestionnaire.objects.create(
            version=1,
            title="Synthetic overview enrollment",
            questions=[{"key": "support", "label": "Support", "type": "text"}],
            published_at=timezone.now(),
        ),
        "template": CheckInTemplate.objects.create(
            version=1,
            title="Synthetic overview check-in",
            questions=[{"key": "status", "label": "Status", "type": "text"}],
            flag_rules=[],
            published_at=timezone.now(),
            approved_by=clinical,
        ),
    }


def _enrollment(member, definitions):
    return Enrollment.objects.create(
        member=member,
        questionnaire=definitions["questionnaire"],
        status="submitted",
        submitted_at=timezone.now(),
        answers_ciphertext=encrypt_json({"support": "Protected synthetic enrollment answer"}),
    )


def _checkin(member, definitions, *, urgent=False, flagged=False):
    return CheckIn.objects.create(
        member=member,
        template=definitions["template"],
        submission_id=uuid4(),
        payload_digest="synthetic-overview",
        answers_ciphertext=encrypt_json({"status": "Protected synthetic wellness answer"}),
        is_urgent=urgent,
        flagged_for_review=urgent or flagged,
    )


def _concern(member, *, urgent=False):
    return Concern.objects.create(
        member=member,
        origin="member",
        submission_id=uuid4(),
        payload_digest="synthetic-overview",
        report_ciphertext=encrypt_json({"details": "Protected synthetic concern report"}),
        priority="urgent" if urgent else "routine",
    )


def _created(factory, value):
    # Immutable source timestamps must be correct at insertion, not rewritten.
    with patch("django.utils.timezone.now", return_value=value):
        return factory()


def _url(name, record):
    return reverse(f"staff_dashboard:{name}", args=[record.pk])


def _overview(client):
    response = client.get(reverse("staff_dashboard:home"))
    assert response.status_code == 200
    return response


def test_overview_worklist_is_assignment_scoped_escapes_labels_and_uses_real_actions(definitions):
    actor = _user("care", "Synthetic care staff")
    member = _user(name="<script>syntheticOverview()</script>")
    other = _user(name="Unassigned private synthetic person")
    former = _user(name="Former-assignment private synthetic person")
    CareAssignment.objects.create(staff=actor, member=member)
    CareAssignment.objects.create(staff=actor, member=former, is_active=False)
    enrollment = _enrollment(member, definitions)
    checkin = _checkin(member, definitions)
    concern = _concern(member, urgent=True)
    excluded = []
    for hidden in (other, former):
        excluded.extend(
            [
                _url("enrollment_detail", _enrollment(hidden, definitions)),
                _url("care_checkin", _checkin(hidden, definitions, urgent=True)),
                _url("care_concern", _concern(hidden, urgent=True)),
            ]
        )
    completed_checkin = _checkin(member, definitions, urgent=True)
    CheckIn.objects.filter(pk=completed_checkin.pk).update(
        review_status="reviewed", reviewed_at=timezone.now(), reviewed_by=definitions["clinical"]
    )
    closed_concern = _concern(member, urgent=True)
    Concern.objects.filter(pk=closed_concern.pk).update(
        status="closed", closed_at=timezone.now(), version=closed_concern.version + 1
    )

    response = _overview(staff_client(actor))
    tasks = {task["url"]: task for task in response.context["overview_tasks"]}
    expected = {
        _url("enrollment_detail", enrollment): ("Enrollment review", "Submitted", False),
        _url("care_checkin", checkin): ("Wellness review", "Pending", False),
        _url("care_concern", concern): ("Concern follow-up", "New", True),
    }
    assert set(tasks) == set(expected)
    for target, (label, status, urgent) in expected.items():
        assert (tasks[target]["label"], tasks[target]["status"], tasks[target]["urgent"]) == (
            label,
            status,
            urgent,
        )
        if target == _url("enrollment_detail", enrollment):
            assert f'href="{target}"'.encode() not in response.content
        else:
            assert f'href="{target}"'.encode() in response.content
    assert response.context["enrollment_pending"] == 1
    assert response.context["checkins_pending"] == 1
    assert response.context["concerns_open"] == 1
    assert str(escape(member.first_name)).encode() in response.content
    assert member.first_name.encode() not in response.content
    assert other.first_name.encode() not in response.content
    assert former.first_name.encode() not in response.content
    assert all(target.encode() not in response.content for target in excluded)
    assert b"Protected synthetic" not in response.content
    # Completed records may appear in the selected member's recent history,
    # but must not be represented as outstanding merged work.
    assert _url("care_checkin", completed_checkin) not in tasks
    assert _url("care_concern", closed_concern) not in tasks


def test_overview_uses_actual_urgent_flags_before_age_without_promoting_review_flags(definitions):
    actor, member = _user("care"), _user()
    CareAssignment.objects.create(staff=actor, member=member)
    now = timezone.now()
    routine = _created(lambda: _concern(member), now - timedelta(days=3))
    flagged = _created(lambda: _checkin(member, definitions, flagged=True), now - timedelta(days=2))
    urgent_checkin = _created(
        lambda: _checkin(member, definitions, urgent=True), now - timedelta(minutes=20)
    )
    urgent_concern = _created(lambda: _concern(member, urgent=True), now - timedelta(minutes=10))

    tasks = _overview(staff_client(actor)).context["overview_tasks"]
    assert [task["url"] for task in tasks] == [
        _url("care_checkin", urgent_checkin),
        _url("care_concern", urgent_concern),
        _url("care_concern", routine),
        _url("care_checkin", flagged),
    ]
    assert [task["urgent"] for task in tasks] == [True, True, False, False]


def test_overview_keeps_six_urgent_concerns_ahead_of_routine_enrollments(definitions):
    actor = _user("care")
    urgent_urls = set()
    for index in range(6):
        member = _user(name=f"Synthetic assigned person {index}")
        CareAssignment.objects.create(staff=actor, member=member)
        _enrollment(member, definitions)
        urgent_urls.add(_url("care_concern", _concern(member, urgent=True)))

    response = _overview(staff_client(actor))
    tasks = response.context["overview_tasks"]
    assert len(tasks) == 10
    assert {task["url"] for task in tasks[:6]} == urgent_urls
    assert all(task["urgent"] for task in tasks[:6])
    assert all(not task["urgent"] for task in tasks[6:])
    assert response.context["concerns_open"] == 6
    assert response.context["enrollment_pending"] == 6


def test_overview_display_is_bounded_and_queries_do_not_grow_per_task(definitions):
    actor = _user("care")

    def add_members(count, offset=0):
        for index in range(offset, offset + count):
            member = _user(name=f"Synthetic queue member {index}")
            CareAssignment.objects.create(staff=actor, member=member)
            _enrollment(member, definitions)
            _checkin(member, definitions, urgent=True)
            _concern(member, urgent=True)

    add_members(7)
    client = staff_client(actor)
    _overview(client)
    with CaptureQueriesContext(connection) as first_queries:
        first = _overview(client)
    assert len(first.context["overview_tasks"]) == 10
    assert all(task["urgent"] for task in first.context["overview_tasks"])
    assert first.context["enrollment_pending"] == 7
    assert first.context["checkins_pending"] == 7
    assert first.context["concerns_open"] == 7

    add_members(3, offset=7)
    with CaptureQueriesContext(connection) as larger_queries:
        larger = _overview(client)
    assert len(larger.context["overview_tasks"]) == 10
    assert all(task["urgent"] for task in larger.context["overview_tasks"])
    assert larger.context["enrollment_pending"] == 10
    assert larger.context["checkins_pending"] == 10
    assert larger.context["concerns_open"] == 10
    assert len(larger_queries) == len(first_queries)


def test_overview_admin_without_assignment_has_no_care_record_data_or_navigation(definitions):
    administrator = _user("admin", "Synthetic administrator")
    member = _user(name="Protected unassigned member identity")
    enrollment = _enrollment(member, definitions)
    checkin = _checkin(member, definitions, urgent=True)
    concern = _concern(member, urgent=True)

    response = _overview(staff_client(administrator))
    assert response.context["can_admin"] is True
    assert response.context["can_care"] is False
    assert "overview_tasks" not in response.context
    assert "enrollment_pending" not in response.context
    assert member.first_name.encode() not in response.content
    for target in (
        _url("enrollment_detail", enrollment),
        _url("care_checkin", checkin),
        _url("care_concern", concern),
        reverse("staff_dashboard:enrollment_list"),
        reverse("staff_dashboard:care_checkins"),
        reverse("staff_dashboard:care_concerns"),
    ):
        assert target.encode() not in response.content
    assert reverse("staff_dashboard:admin_accounts").encode() in response.content
    assert reverse("staff_dashboard:program_publications").encode() in response.content
    assert b"sidebar-metrics" not in response.content


def test_overview_community_navigation_requires_a_current_moderator_grant():
    actor = _user("care", "Synthetic facilitator")
    client = staff_client(actor)
    moderator_links = (
        reverse("staff_dashboard:moderation_reports"),
        reverse("staff_dashboard:moderation_posts"),
        reverse("staff_dashboard:moderation_sessions"),
    )
    before = _overview(client)
    assert before.context["can_moderate"] is False
    assert all(target.encode() not in before.content for target in moderator_links)

    grant = CommunityModerator.objects.create(user=actor)
    allowed = _overview(client)
    assert allowed.context["can_moderate"] is True
    assert all(target.encode() in allowed.content for target in moderator_links)
    assert reverse("staff_dashboard:admin_accounts").encode() not in allowed.content

    CommunityModerator.objects.filter(pk=grant.pk).update(
        is_active=False, version=grant.version + 1
    )
    after = _overview(client)
    assert after.context["can_moderate"] is False
    assert all(target.encode() not in after.content for target in moderator_links)


def test_overview_removes_work_after_care_assignment_is_revoked(definitions):
    actor, member = _user("care"), _user(name="Synthetic revoked care member")
    assignment = CareAssignment.objects.create(staff=actor, member=member)
    record = _concern(member, urgent=True)
    client = staff_client(actor)
    assert _url("care_concern", record).encode() in _overview(client).content

    CareAssignment.objects.filter(pk=assignment.pk).update(is_active=False)
    response = _overview(client)
    assert response.context["overview_tasks"] == []
    assert response.context["concerns_open"] == 0
    assert member.first_name.encode() not in response.content
    assert _url("care_concern", record).encode() not in response.content


def test_overview_selected_member_context_contains_only_that_assigned_members_records(definitions):
    actor = _user("care")
    first = _user(name="Assigned first person")
    selected = _user(name="Assigned selected person")
    for member in (first, selected):
        CareAssignment.objects.create(staff=actor, member=member)
    other_checkin = _checkin(first, definitions)
    other_concern = _concern(first)
    enrollment = _enrollment(selected, definitions)
    checkin = _checkin(selected, definitions, urgent=True)
    concern = _concern(selected, urgent=True)

    client = staff_client(actor)
    with CaptureQueriesContext(connection) as default_selection:
        _overview(client)
    with CaptureQueriesContext(connection) as explicit_selection:
        response = client.get(reverse("staff_dashboard:home"), {"member": str(selected.pk)})
    assert response.status_code == 200
    assert len(explicit_selection) == len(default_selection)
    assert response.context["selected_member"].pk == selected.pk
    assert response.context["selected_enrollment"].pk == enrollment.pk
    assert [row.pk for row in response.context["selected_checkins"]] == [checkin.pk]
    assert [row.pk for row in response.context["selected_concerns"]] == [concern.pk]
    assert response.context["selected_checkins_pending"] == 1
    assert response.context["selected_concerns_open"] == 1
    assert _url("care_checkin", checkin).encode() in response.content
    assert _url("care_concern", concern).encode() in response.content
    assert _url("care_checkin", other_checkin).encode() not in response.content
    assert _url("care_concern", other_concern).encode() not in response.content


def test_overview_foreign_or_malformed_member_selection_does_not_fall_back_or_disclose(definitions):
    actor, assigned = _user("care"), _user(name="Allowed assigned person")
    CareAssignment.objects.create(staff=actor, member=assigned)
    foreign = _user(name="Protected foreign member identity")
    foreign_record = _concern(foreign, urgent=True)
    _enrollment(foreign, definitions)
    client = staff_client(actor)

    for selected in (str(foreign.pk), str(uuid4()), "not-a-member-uuid"):
        response = client.get(reverse("staff_dashboard:home"), {"member": selected})
        assert response.status_code == 404
        assert foreign.first_name.encode() not in response.content
        assert assigned.first_name.encode() not in response.content
        assert _url("care_concern", foreign_record).encode() not in response.content
        assert b"Protected synthetic" not in response.content


def test_overview_member_sidebar_is_bounded_and_includes_an_authorized_offpage_selection():
    actor = _user("care")
    members = []
    for index in range(23):
        member = _user(name=f"Assigned synthetic person {index:02d}")
        CareAssignment.objects.create(staff=actor, member=member)
        members.append(member)
    client = staff_client(actor)
    first = _overview(client)
    assert len(first.context["workspace_members"]) == 20
    assert first.context["selected_member"].pk == members[0].pk
    assert members[-1].pk not in {row.pk for row in first.context["workspace_members"]}

    selected = client.get(reverse("staff_dashboard:home"), {"member": str(members[-1].pk)})
    assert selected.status_code == 200
    rows = selected.context["workspace_members"]
    assert len(rows) == 20
    assert len({row.pk for row in rows}) == 20
    assert members[-1].pk in {row.pk for row in rows}
    assert selected.context["selected_member"].pk == members[-1].pk
