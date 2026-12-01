from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import StringIO
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import DatabaseError, connection, connections, transaction
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.exceptions import APIException
from rest_framework.test import APIClient

from accounts.models import User
from community import services
from community.models import (
    CommunityBlock,
    CommunityComment,
    CommunityEvent,
    CommunityModerator,
    CommunityPost,
    CommunityReport,
    CommunityRestriction,
    GuidelineAcceptance,
    Guidelines,
)
from community.policy import require_member
from enrollment.models import Enrollment, EnrollmentQuestionnaire

pytestmark = pytest.mark.django_db


def make_user(role=User.Role.MEMBER, approved=True):
    user = User.objects.create_user(
        email=f"{uuid4().hex}@example.test",
        password="Synthetic-community-password-384!",
        role=role,
        email_verified_at=timezone.now(),
        first_name="PRIVATE LEGAL NAME",
        last_name="PRIVATE FAMILY NAME",
    )
    if role == User.Role.MEMBER:
        questionnaire, _ = EnrollmentQuestionnaire.objects.get_or_create(
            version=1,
            defaults={
                "title": "Synthetic fixture",
                "questions": [{"key": "test", "label": "Synthetic test", "type": "boolean"}],
            },
        )
        Enrollment.objects.create(
            member=user,
            status="approved" if approved else "submitted",
            version=1,
            questionnaire=questionnaire,
            submitted_at=timezone.now(),
            approved_at=timezone.now() if approved else None,
        )
    return user


def api(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def write(client, path, data, key=None):
    return client.post(path, data, format="json", HTTP_IDEMPOTENCY_KEY=key or str(uuid4()))


@pytest.fixture
def moderator():
    actor = make_user(User.Role.CARE)
    CommunityModerator.objects.create(user=actor)
    return actor


@pytest.fixture
def guidelines(moderator):
    return services.publish_guidelines(
        actor=moderator,
        version=1,
        title="Synthetic approved fixture",
        content="Synthetic guideline fixture; not a production policy.",
    )


def member(guidelines):
    actor = make_user()
    services.accept_guidelines(actor=actor, guidelines_id=guidelines.pk)
    return actor


def post(actor, body="Synthetic post"):
    return services.create_post(actor=actor, submission_id=uuid4(), body=body)[0]


def test_verified_members_can_read_and_post_without_accepting_guidelines(guidelines, moderator):
    assert APIClient().get("/api/v1/community/posts/").status_code == 401
    actor = make_user(approved=False)
    assert api(actor).get("/api/v1/community/guidelines/").status_code == 200
    assert api(actor).get("/api/v1/community/posts/").status_code == 200
    assert post(actor).author_id == actor.pk
    services.publish_guidelines(
        actor=moderator, version=2, title="Synthetic update", content="New synthetic policy."
    )
    assert api(actor).get("/api/v1/community/posts/").status_code == 200
    assert not actor.community_acceptances.exists()


def test_profile_is_pseudonymous_and_rejects_private_or_readonly_fields(guidelines):
    actor = make_user()
    client = api(actor)
    response = client.patch(
        "/api/v1/community/profile/",
        {"expected_version": 0, "display_name": "Quiet Garden"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    assert response.status_code == 200, response.data
    assert response.data["display_name"] == "Quiet Garden"
    assert "PRIVATE" not in str(response.data) and "email" not in response.data
    response = client.patch(
        "/api/v1/community/profile/",
        {"expected_version": 1, "display_name": "x", "user_id": str(uuid4())},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    assert response.status_code == 400


def test_feed_comments_directory_hide_legal_identity_and_have_no_nested_history(guidelines):
    first, second = member(guidelines), member(guidelines)
    parent = post(first)
    services.create_comment(
        actor=second, post_id=parent.pk, submission_id=uuid4(), body="Synthetic reply"
    )
    response = api(second).get("/api/v1/community/posts/")
    assert response.status_code == 200
    entry = response.data["results"][0]
    assert entry["body"] == "Synthetic post" and "comments" not in entry
    assert "PRIVATE" not in str(response.data) and "@example.test" not in str(response.data)
    comments = api(first).get(f"/api/v1/community/posts/{parent.pk}/comments/")
    assert len(comments.data["results"]) == 1
    directory = api(first).get("/api/v1/community/members/")
    assert len(directory.data["results"]) == 2
    assert "PRIVATE" not in str(directory.data)


def test_post_permanent_submission_dedupe_and_changed_payload_conflict(guidelines):
    actor = member(guidelines)
    client = api(actor)
    data = {"submission_id": str(uuid4()), "body": "One original"}
    first = write(client, "/api/v1/community/posts/", data)
    second = write(client, "/api/v1/community/posts/", data)
    assert first.status_code == 201 and second.status_code == 200
    assert first.data["id"] == second.data["id"]
    assert CommunityPost.objects.count() == 1
    assert write(client, "/api/v1/community/posts/", {**data, "body": "Changed"}).status_code == 409


@pytest.mark.parametrize("body", ["", " " * 2, "x" * 8001])
def test_invalid_post_content_is_rejected(guidelines, body):
    actor = member(guidelines)
    assert (
        write(
            api(actor), "/api/v1/community/posts/", {"submission_id": str(uuid4()), "body": body}
        ).status_code
        == 400
    )


def test_unknown_owner_and_edit_delete_are_not_exposed(guidelines):
    actor = member(guidelines)
    response = write(
        api(actor),
        "/api/v1/community/posts/",
        {"submission_id": str(uuid4()), "body": "Text", "author_id": str(uuid4())},
    )
    assert response.status_code == 400
    row = post(actor)
    assert (
        api(actor)
        .patch(f"/api/v1/community/posts/{row.pk}/", {"body": "Change"}, format="json")
        .status_code
        == 405
    )
    assert api(actor).delete(f"/api/v1/community/posts/{row.pk}/").status_code == 405


def test_directional_block_hides_both_sides_and_comments_and_unblock_never_auto_admits(guidelines):
    first, second = member(guidelines), member(guidelines)
    first_post, second_post = post(first), post(second)
    services.create_comment(
        actor=second, post_id=first_post.pk, submission_id=uuid4(), body="Reply"
    )
    response = write(
        api(first),
        "/api/v1/community/blocks/",
        {"blocked_id": str(second.pk), "expected_version": 0},
    )
    assert response.status_code == 200, response.data
    assert len(api(first).get("/api/v1/community/posts/").data["results"]) == 1
    assert len(api(second).get("/api/v1/community/posts/").data["results"]) == 1
    assert api(first).get(f"/api/v1/community/posts/{second_post.pk}/").status_code == 404
    assert (
        len(api(first).get(f"/api/v1/community/posts/{first_post.pk}/comments/").data["results"])
        == 0
    )
    assert len(api(first).get("/api/v1/community/members/").data["results"]) == 1
    with patch("video.services.invalidate_block_pair", return_value=2):
        retry = write(
            api(first),
            "/api/v1/community/blocks/",
            {"blocked_id": str(second.pk), "expected_version": 0},
        )
    assert retry.status_code == 200 and retry.data["video_enforcement_pending"] is True
    assert CommunityBlock.objects.count() == 1
    assert CommunityEvent.objects.filter(action="block_changed").count() == 1
    response = write(
        api(first),
        "/api/v1/community/blocks/",
        {"blocked_id": str(second.pk), "expected_version": 1, "is_active": False},
    )
    assert response.status_code == 200 and response.data["is_active"] is False
    assert api(first).get(f"/api/v1/community/posts/{second_post.pk}/").status_code == 200


def test_self_block_and_nonmember_block_are_rejected(guidelines, moderator):
    actor = member(guidelines)
    for target in (actor.pk, moderator.pk):
        response = write(
            api(actor),
            "/api/v1/community/blocks/",
            {"blocked_id": str(target), "expected_version": 0},
        )
        assert response.status_code == 400


def test_comment_retry_is_denied_after_parent_author_blocks_commenter(guidelines):
    first, second = member(guidelines), member(guidelines)
    parent = post(first)
    data = {"submission_id": str(uuid4()), "body": "Original reply"}
    key = str(uuid4())
    response = write(api(second), f"/api/v1/community/posts/{parent.pk}/comments/", data, key)
    assert response.status_code == 201
    services.change_block(actor=first, blocked_id=second.pk, expected_version=0, is_active=True)
    assert (
        write(api(second), f"/api/v1/community/posts/{parent.pk}/comments/", data, key).status_code
        == 404
    )
    assert CommunityComment.objects.count() == 1


def test_reports_preserve_evidence_but_never_return_it_to_members(guidelines, moderator):
    first, second = member(guidelines), member(guidelines)
    parent = post(first, "Original evidence")
    data = {
        "submission_id": str(uuid4()),
        "target_type": "post",
        "target_id": str(parent.pk),
        "reason_code": "privacy",
        "statement": "Synthetic complaint",
    }
    response = write(api(second), "/api/v1/community/reports/", data)
    report_id = response.data["id"]
    assert response.status_code == 201 and "snapshot" not in response.data
    assert "Original evidence" not in str(response.data)
    assert write(api(second), "/api/v1/community/reports/", data).status_code == 200
    assert CommunityReport.objects.count() == 1
    assert (
        write(
            api(second), "/api/v1/community/reports/", {**data, "statement": "Different"}
        ).status_code
        == 409
    )
    assert api(first).get(f"/api/v1/community/reports/{report_id}/").status_code == 404
    services.moderate_content(
        actor=moderator,
        target_type="post",
        target_id=parent.pk,
        expected_version=1,
        action="remove",
        note="Private moderator evidence",
    )
    private = api(moderator).get(f"/api/v1/community/moderation/reports/{report_id}/")
    assert private.status_code == 200 and private.data["snapshot"]["body"] == "Original evidence"
    queue = api(moderator).get("/api/v1/community/moderation/reports/")
    assert (
        "snapshot" not in queue.data["results"][0] and "statement" not in queue.data["results"][0]
    )


def test_member_report_and_session_report_scope(guidelines):
    first, second = member(guidelines), member(guidelines)
    result = write(
        api(first),
        "/api/v1/community/reports/",
        {
            "submission_id": str(uuid4()),
            "target_type": "member",
            "target_id": str(second.pk),
            "reason_code": "harassment",
            "statement": "Synthetic in-room complaint",
        },
    )
    assert result.status_code == 201, result.data
    result = write(
        api(first),
        "/api/v1/community/reports/",
        {
            "submission_id": str(uuid4()),
            "target_type": "session",
            "target_id": str(uuid4()),
            "reason_code": "other",
            "statement": "Unknown session",
        },
    )
    assert result.status_code == 404


def test_admin_without_explicit_grant_cannot_moderate(guidelines):
    admin = make_user(User.Role.ADMIN)
    assert api(admin).get("/api/v1/community/moderation/reports/").status_code == 403
    assert api(member(guidelines)).get("/api/v1/community/moderation/reports/").status_code == 403


def test_moderator_can_review_remove_restore_and_revoked_grant_cannot_replay(guidelines, moderator):
    actor = member(guidelines)
    parent = post(actor)
    key = str(uuid4())
    path = f"/api/v1/community/moderation/content/post/{parent.pk}/"
    data = {"expected_version": 1, "action": "remove", "note": "Private moderation reason"}
    response = write(api(moderator), path, data, key)
    assert response.status_code == 200, response.data
    assert api(actor).get(f"/api/v1/community/posts/{parent.pk}/").status_code == 404
    assert api(moderator).get(f"/api/v1/community/moderation/posts/{parent.pk}/").status_code == 200
    assert write(api(moderator), path, {**data, "action": "restore"}).status_code == 409
    assert (
        write(
            api(moderator),
            path,
            {"expected_version": 2, "action": "restore", "note": "Restored after review"},
        ).status_code
        == 200
    )
    CommunityModerator.objects.filter(user=moderator).update(is_active=False, version=2)
    assert write(api(moderator), path, data, key).status_code == 403


def test_removed_post_cannot_be_returned_from_create_replay(guidelines, moderator):
    actor = member(guidelines)
    key = str(uuid4())
    data = {"submission_id": str(uuid4()), "body": "Original"}
    created = write(api(actor), "/api/v1/community/posts/", data, key)
    services.moderate_content(
        actor=moderator,
        target_type="post",
        target_id=created.data["id"],
        expected_version=1,
        action="remove",
        note="Hidden",
    )
    assert write(api(actor), "/api/v1/community/posts/", data, key).status_code == 404


def test_report_review_state_versions_and_private_notes(guidelines, moderator):
    actor = member(guidelines)
    parent = post(actor)
    report, _ = services.create_report(
        actor=actor,
        submission_id=uuid4(),
        target_type="post",
        target_id=parent.pk,
        reason_code="other",
        statement="Member statement",
    )
    path = f"/api/v1/community/moderation/reports/{report.pk}/actions/"
    result = write(
        api(moderator), path, {"expected_version": 1, "action": "start", "note": "Private triage"}
    )
    assert result.status_code == 200 and result.data["status"] == "in_review"
    assert (
        write(
            api(moderator),
            path,
            {
                "expected_version": 1,
                "action": "resolve",
                "note": "Private decision",
                "resolution_code": "dismissed",
            },
        ).status_code
        == 409
    )
    assert (
        write(
            api(moderator),
            path,
            {
                "expected_version": 2,
                "action": "resolve",
                "note": "Private decision",
                "resolution_code": "dismissed",
            },
        ).status_code
        == 200
    )
    own = api(actor).get(f"/api/v1/community/reports/{report.pk}/")
    assert "Private" not in str(own.data)


def test_suspension_blocks_community_and_replay_but_not_care_account(guidelines, moderator):
    actor = member(guidelines)
    data = {"submission_id": str(uuid4()), "body": "Original"}
    key = str(uuid4())
    assert write(api(actor), "/api/v1/community/posts/", data, key).status_code == 201
    response = write(
        api(moderator),
        f"/api/v1/community/moderation/members/{actor.pk}/",
        {"expected_version": 0, "is_suspended": True, "note": "Private safety reason"},
    )
    assert response.status_code == 200, response.data
    assert api(actor).get("/api/v1/community/posts/").status_code == 403
    assert write(api(actor), "/api/v1/community/posts/", data, key).status_code == 403
    assert api(actor).get("/api/v1/auth/me/").status_code == 200
    assert api(actor).get("/api/v1/crisis/concerns/").status_code == 200
    assert (
        write(
            api(moderator),
            f"/api/v1/community/moderation/members/{actor.pk}/",
            {"expected_version": 1, "is_suspended": False, "note": "Private reinstatement reason"},
        ).status_code
        == 200
    )
    assert api(actor).get("/api/v1/community/posts/").status_code == 200


def test_expired_temporary_suspension_does_not_permanently_lock_member_out(guidelines):
    actor = member(guidelines)
    CommunityRestriction.objects.create(
        user=actor, is_suspended=True, suspended_until=timezone.now() - timedelta(seconds=1)
    )
    assert require_member(actor).pk == actor.pk


@pytest.mark.parametrize("target", ["post", "comment", "report", "event", "guidelines", "receipt"])
def test_original_evidence_and_history_are_database_immutable(guidelines, moderator, target):
    actor = member(guidelines)
    parent = post(actor)
    comment, _ = services.create_comment(
        actor=actor, post_id=parent.pk, submission_id=uuid4(), body="Original reply"
    )
    report, _ = services.create_report(
        actor=actor,
        submission_id=uuid4(),
        target_type="post",
        target_id=parent.pk,
        reason_code="other",
        statement="Original complaint",
    )
    with pytest.raises(DatabaseError), transaction.atomic():
        if target == "post":
            CommunityPost.objects.filter(pk=parent.pk).update(body_ciphertext="rewrite")
        elif target == "comment":
            CommunityComment.objects.filter(pk=comment.pk)._raw_delete("default")
        elif target == "report":
            CommunityReport.objects.filter(pk=report.pk).update(snapshot_ciphertext="rewrite")
        elif target == "event":
            CommunityEvent.objects.filter(target_id=report.pk).update(note_ciphertext="rewrite")
        elif target == "guidelines":
            Guidelines.objects.filter(pk=guidelines.pk).update(content="rewrite")
        else:
            GuidelineAcceptance.objects.filter(member=actor)._raw_delete("default")


def test_feed_and_comment_query_counts_do_not_grow_per_row(guidelines):
    actor, other = member(guidelines), member(guidelines)
    parent = post(actor)
    for number in range(22):
        post(other, f"Post {number}")
        services.create_comment(
            actor=other, post_id=parent.pk, submission_id=uuid4(), body=f"Reply {number}"
        )
    for route in ("/api/v1/community/posts/", f"/api/v1/community/posts/{parent.pk}/comments/"):
        client = api(actor)
        with CaptureQueriesContext(connection) as small:
            response = client.get(route, {"page_size": 1})
        assert response.status_code == 200
        with CaptureQueriesContext(connection) as large:
            response = client.get(route, {"page_size": 20})
        assert len(response.data["results"]) == 20
        assert len(small) == len(large) <= 10


def test_trusted_grant_cli_is_idempotent_and_guideline_publisher_needs_grant(moderator, tmp_path):
    admin = make_user(User.Role.ADMIN)
    command = {"actor": admin.email, "user": moderator.pk, "stdout": StringIO()}
    call_command("set_community_moderator", **command)
    assert CommunityEvent.objects.filter(action="moderator_changed").count() == 0
    source = tmp_path / "guidelines.txt"
    source.write_text("Synthetic policy fixture.")
    with pytest.raises(CommandError):
        call_command(
            "publish_community_guidelines",
            actor=admin.email,
            revision=1,
            title="Fixture",
            file=source,
            stdout=StringIO(),
        )
    call_command(
        "publish_community_guidelines",
        actor=moderator.email,
        revision=1,
        title="Fixture",
        file=source,
        stdout=StringIO(),
    )
    assert Guidelines.objects.count() == 1


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_concurrent_same_submission_posts_and_reports_commit_once():
    moderator = make_user(User.Role.CARE)
    CommunityModerator.objects.create(user=moderator)
    guidelines = services.publish_guidelines(
        actor=moderator, version=1, title="Fixture", content="Synthetic policy."
    )
    actor = member(guidelines)
    submission = uuid4()

    def race(callback):
        barrier = Barrier(2)

        def worker():
            try:
                local = User.objects.get(pk=actor.pk)
                barrier.wait(timeout=5)
                return callback(local)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            return list(executor.map(lambda _: worker(), range(2)))

    results = race(
        lambda local: services.create_post(actor=local, submission_id=submission, body="One")[0].pk
    )
    assert results[0] == results[1] and CommunityPost.objects.count() == 1
    parent = CommunityPost.objects.get()
    submission = uuid4()
    results = race(
        lambda local: (
            services.create_report(
                actor=local,
                submission_id=submission,
                target_type="post",
                target_id=parent.pk,
                reason_code="other",
                statement="One complaint",
            )[0].pk
        )
    )
    assert results[0] == results[1] and CommunityReport.objects.count() == 1


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_same_version_content_moderation_has_one_winner():
    moderators = [make_user(User.Role.CARE) for _ in range(2)]
    for actor in moderators:
        CommunityModerator.objects.create(user=actor)
    guidelines = services.publish_guidelines(
        actor=moderators[0], version=1, title="Fixture", content="Synthetic policy."
    )
    parent = post(member(guidelines))
    barrier = Barrier(2)

    def worker(actor):
        try:
            barrier.wait(timeout=5)
            try:
                services.moderate_content(
                    actor=actor,
                    target_type="post",
                    target_id=parent.pk,
                    expected_version=1,
                    action="remove",
                    note="Private decision",
                )
                return 200
            except APIException as error:
                return error.status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(worker, moderators))
    assert sorted(results) == [200, 409]
    assert CommunityEvent.objects.filter(target_id=parent.pk, action="content_remove").count() == 1


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_api_cross_actor_block_and_comment_never_deadlock_or_leak_after_block():
    from community.views import MemberMutationMixin

    moderator = make_user(User.Role.CARE)
    CommunityModerator.objects.create(user=moderator)
    guidelines = services.publish_guidelines(
        actor=moderator, version=1, title="Fixture", content="Synthetic policy."
    )
    first, second = member(guidelines), member(guidelines)
    parent = post(first)
    barrier = Barrier(2)
    original = MemberMutationMixin.check_idempotency_access

    def synchronized(view, request, *args, **kwargs):
        barrier.wait(timeout=5)
        return original(view, request, *args, **kwargs)

    block_payload = {"blocked_id": str(second.pk), "expected_version": 0}
    comment_payload = {"submission_id": str(uuid4()), "body": "Concurrent reply"}

    def request(which):
        try:
            if which == "block":
                return write(
                    api(User.objects.get(pk=first.pk)), "/api/v1/community/blocks/", block_payload
                ).status_code
            return write(
                api(User.objects.get(pk=second.pk)),
                f"/api/v1/community/posts/{parent.pk}/comments/",
                comment_payload,
            ).status_code
        finally:
            connections.close_all()

    with (
        patch.object(MemberMutationMixin, "check_idempotency_access", synchronized),
        ThreadPoolExecutor(max_workers=2) as executor,
    ):
        results = dict(
            zip(("block", "comment"), executor.map(request, ("block", "comment")), strict=True)
        )
    assert results["block"] in {200, 409}
    assert results["comment"] in {201, 404}
    if results["block"] == 409:
        assert write(api(first), "/api/v1/community/blocks/", block_payload).status_code == 200
    assert CommunityBlock.objects.filter(blocker=first, blocked=second, is_active=True).count() == 1
    assert api(first).get(f"/api/v1/community/posts/{parent.pk}/comments/").data["results"] == []


@pytest.mark.django_db(transaction=True)
@pytest.mark.concurrency
def test_suspension_and_post_race_stays_controlled_and_revokes_create_replay():
    from community.views import MemberMutationMixin, ModeratorMutationMixin

    moderator = make_user(User.Role.CARE)
    CommunityModerator.objects.create(user=moderator)
    guidelines = services.publish_guidelines(
        actor=moderator, version=1, title="Fixture", content="Synthetic policy."
    )
    actor = member(guidelines)
    barrier = Barrier(2)
    member_original = MemberMutationMixin.check_idempotency_access
    moderator_original = ModeratorMutationMixin.check_idempotency_access

    def sync_member(view, request, *args, **kwargs):
        barrier.wait(timeout=5)
        return member_original(view, request, *args, **kwargs)

    def sync_moderator(view, request, *args, **kwargs):
        barrier.wait(timeout=5)
        return moderator_original(view, request, *args, **kwargs)

    post_payload = {"submission_id": str(uuid4()), "body": "Concurrent post"}
    post_key = str(uuid4())
    suspension_payload = {
        "expected_version": 0,
        "is_suspended": True,
        "note": "Private safety reason",
    }

    def request(which):
        try:
            if which == "suspend":
                return write(
                    api(User.objects.get(pk=moderator.pk)),
                    f"/api/v1/community/moderation/members/{actor.pk}/",
                    suspension_payload,
                ).status_code
            return write(
                api(User.objects.get(pk=actor.pk)),
                "/api/v1/community/posts/",
                post_payload,
                post_key,
            ).status_code
        finally:
            connections.close_all()

    with (
        patch.object(MemberMutationMixin, "check_idempotency_access", sync_member),
        patch.object(ModeratorMutationMixin, "check_idempotency_access", sync_moderator),
        ThreadPoolExecutor(max_workers=2) as executor,
    ):
        results = dict(
            zip(("suspend", "post"), executor.map(request, ("suspend", "post")), strict=True)
        )
    assert results["suspend"] in {200, 409}
    assert results["post"] in {201, 403}
    if results["suspend"] == 409:
        assert (
            write(
                api(moderator),
                f"/api/v1/community/moderation/members/{actor.pk}/",
                suspension_payload,
            ).status_code
            == 200
        )
    assert api(actor).get("/api/v1/community/posts/").status_code == 403
    assert write(api(actor), "/api/v1/community/posts/", post_payload, post_key).status_code == 403


def test_owner_can_read_inactive_block_version_without_exposing_other_relations(guidelines):
    owner, target, third = member(guidelines), member(guidelines), member(guidelines)
    row = services.change_block(
        actor=owner, blocked_id=target.pk, expected_version=0, is_active=True
    )
    services.change_block(
        actor=owner, blocked_id=target.pk, expected_version=row.version, is_active=False
    )
    path = f"/api/v1/community/blocks/{target.pk}/"
    response = api(owner).get(path)
    assert response.status_code == 200
    assert str(response.data["blocked_id"]) == str(target.pk)
    assert response.data["is_active"] is False and response.data["version"] == 2
    assert response.data["blocked_display_name"] is None
    assert set(response.data) == {
        "id",
        "blocked_id",
        "blocked_display_name",
        "is_active",
        "version",
        "created_at",
    }
    assert api(third).get(path).status_code == 404
    assert api(target).get(f"/api/v1/community/blocks/{owner.pk}/").status_code == 404
    assert api(make_user()).get(path).status_code == 404
