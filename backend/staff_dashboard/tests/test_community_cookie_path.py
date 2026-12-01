"""Real Django cookie attributes must cover the browser-only Node transport."""

from http.cookiejar import Cookie, CookieJar
from urllib.request import Request
from uuid import uuid4

import pytest
from django.utils import timezone

from accounts.models import User
from staff_dashboard.tests.helpers import staff_client

pytestmark = pytest.mark.django_db


def test_staff_cookie_name_and_browser_path_cover_node_transport_without_broadening_scope(settings):
    actor = User.objects.create_user(
        email=f"community-cookie-{uuid4()}@synthetic.example.test",
        role="care",
        email_verified_at=timezone.now(),
    )
    client = staff_client(actor)
    cookie = client.cookies[settings.SESSION_COOKIE_NAME]
    assert settings.SESSION_COOKIE_NAME == "motherwell_staff_session"
    assert cookie["path"] == "/staff/"
    jar = CookieJar()
    jar.set_cookie(
        Cookie(
            version=0,
            name=settings.SESSION_COOKIE_NAME,
            value="synthetic-cookie-path-proof",
            port=None,
            port_specified=False,
            domain="127.0.0.1",
            domain_specified=False,
            domain_initial_dot=False,
            path=cookie["path"],
            path_specified=True,
            secure=False,
            expires=None,
            discard=True,
            comment=None,
            comment_url=None,
            rest={"HttpOnly": None},
            rfc2109=False,
        )
    )
    for url, sent in (
        ("http://127.0.0.1:8000/staff/", True),
        ("http://127.0.0.1:8020/staff/", True),
        ("http://127.0.0.1:8020/staff/api/v1/community/staff/bootstrap/", True),
        ("http://127.0.0.1:8020/staff/api/v1/community/moderation/posts/", True),
        ("http://127.0.0.1:8020/api/v1/community/staff/bootstrap/", False),
        ("http://127.0.0.1:8020/api/v1/community/posts/", False),
        ("http://localhost:8020/staff/", False),
    ):
        request = Request(url)
        jar.add_cookie_header(request)
        assert request.has_header("Cookie") is sent
