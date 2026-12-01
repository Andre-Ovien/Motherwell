"""Content-free staff launcher keeps cookie-host selection within configuration."""

from uuid import uuid4

import pytest
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from community.models import CommunityModerator, CommunityPost
from staff_dashboard.tests.helpers import staff_client

pytestmark = pytest.mark.django_db


@pytest.fixture
def launcher(settings):
    settings.COMMUNITY_ALLOW_LEGACY_CONTENT_API = False
    settings.LOCAL_DEVELOPMENT = True
    settings.COMMUNITY_STAFF_ORIGIN = "http://127.0.0.1:8020"
    settings.COMMUNITY_STAFF_ALLOWED_ORIGINS = []
    settings.ALLOWED_HOSTS = ["testserver", "127.0.0.1", "localhost", "staff.example.test"]
    settings.USE_X_FORWARDED_HOST = False
    actor = User.objects.create_user(
        email=f"community-launcher-{uuid4()}@synthetic.example.test",
        role="care",
        email_verified_at=timezone.now(),
    )
    CommunityModerator.objects.create(user=actor)
    return staff_client(actor)


@pytest.mark.parametrize(
    ("host", "allowed", "expected"),
    [
        (
            "localhost:8090",
            ["http://localhost:8020", "http://127.0.0.1:8020"],
            "http://localhost:8020/staff/",
        ),
        (
            "127.0.0.1:8090",
            ["http://localhost:8020", "http://127.0.0.1:8020"],
            "http://127.0.0.1:8020/staff/",
        ),
        (
            "staff.example.test",
            ["https://staff.example.test:8443"],
            "https://staff.example.test:8443/staff/",
        ),
    ],
)
def test_matching_configured_origin_preserves_the_existing_browser_cookie_host(
    launcher, settings, host, allowed, expected
):
    settings.COMMUNITY_STAFF_ALLOWED_ORIGINS = allowed
    response = launcher.get(reverse("staff_dashboard:moderation_posts"), HTTP_HOST=host)
    assert response.status_code == 302 and response.url == expected


def test_unmatched_and_forwarded_hosts_cannot_choose_an_unconfigured_destination(
    launcher, settings
):
    settings.COMMUNITY_STAFF_ALLOWED_ORIGINS = ["http://localhost:8020"]
    response = launcher.get(
        reverse("staff_dashboard:moderation_reports"),
        HTTP_HOST="127.0.0.1:8090",
        HTTP_X_FORWARDED_HOST="localhost:8090",
        HTTP_ORIGIN="https://untrusted.example.test",
    )
    assert (
        response.status_code == 302 and response.url == "http://127.0.0.1:8020/staff/?queue=reports"
    )


@pytest.mark.parametrize(
    "candidate",
    [
        "http://name:password@localhost:8020",
        "http://localhost:8020/unreviewed",
        "http://localhost:8020/?redirect=elsewhere",
    ],
)
def test_matching_but_invalid_configured_origin_fails_closed_without_fallback(
    launcher, settings, candidate
):
    settings.COMMUNITY_STAFF_ALLOWED_ORIGINS = [candidate]
    response = launcher.get(reverse("staff_dashboard:moderation_posts"), HTTP_HOST="localhost:8090")
    assert response.status_code == 503
    assert "Location" not in response


def test_http_origin_is_not_permitted_outside_local_development(launcher, settings):
    settings.LOCAL_DEVELOPMENT = False
    settings.COMMUNITY_STAFF_ALLOWED_ORIGINS = ["http://localhost:8020"]
    response = launcher.get(reverse("staff_dashboard:moderation_posts"), HTTP_HOST="localhost:8090")
    assert response.status_code == 503 and "Location" not in response


def test_cutover_post_never_processes_a_legacy_body_or_redirects_a_mutation(launcher):
    response = launcher.post(
        reverse("staff_dashboard:moderation_posts"),
        {"body": "Synthetic content must not enter Django"},
    )
    assert response.status_code == 409 and "Location" not in response
    assert not CommunityPost.objects.exists()
