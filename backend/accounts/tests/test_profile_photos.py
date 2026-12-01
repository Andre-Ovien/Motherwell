import base64
from io import BytesIO
from uuid import UUID, uuid4

import pytest
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from accounts.models import CareAssignment, MemberProfilePhoto, User
from accounts.profile_photos import member_portrait
from staff_dashboard.tests.helpers import staff_client

pytestmark = pytest.mark.django_db


def user(role="member"):
    return User.objects.create_user(
        email=f"portrait-{uuid4()}@example.test", role=role, email_verified_at=timezone.now()
    )


def test_three_distinct_animated_defaults_stable_for_existing_accounts():
    defaults = [member_portrait(UUID(int=i)) for i in range(3)]
    assert len({p["image"] for p in defaults}) == 3
    for i, portrait in enumerate(defaults):
        assert portrait == member_portrait(UUID(int=i + 3))
        assert portrait["source"] == "default"
        with Image.open(BytesIO(base64.b64decode(portrait["image"]))) as image:
            assert image.format == "WEBP" and image.n_frames > 1


def test_upload_and_restoration_match_assigned_staff_view():
    member, care = user(), user("care")
    assignment = CareAssignment.objects.create(member=member, staff=care)
    api, staff = APIClient(), staff_client(care)
    path = "/api/v1/auth/me/photo/"
    staff_url = reverse("staff_dashboard:messages_member_photo", args=[member.pk])
    assert api.get(path).status_code in (401, 403)
    api.force_authenticate(user=member)
    original = api.get(path).json()
    assert original["source"] == "default"
    response = staff.get(staff_url)
    assert response["Content-Type"] == "image/webp"
    assert response.content == base64.b64decode(original["image"])

    source = Image.new("RGB", (275, 350), (204, 120, 150))
    buf = BytesIO()
    exif = Image.Exif()
    exif[270] = "Private sample metadata"
    source.save(buf, "JPEG", exif=exif)
    data = {"image": base64.b64encode(buf.getvalue()).decode()}
    for _ in range(2):
        assert (
            api.put(path, data, format="json", HTTP_IDEMPOTENCY_KEY="add-portrait").status_code
            == 200
        )
    assert MemberProfilePhoto.objects.filter(member=member).count() == 1
    assert (
        api.put(
            path, {"image": "broken"}, format="json", HTTP_IDEMPOTENCY_KEY="invalid-image"
        ).status_code
        == 400
    )
    result = api.get(path).json()
    assert result["source"] == "upload"
    received = staff.get(staff_url)
    assert received["Content-Type"] == "image/jpeg"
    assert "no-store" in received["Cache-Control"]
    assert base64.b64decode(result["image"]) == received.content
    with Image.open(BytesIO(received.content)) as image:
        assert image.size == (256, 256) and not image.getexif()
    assignment.is_active = False
    assignment.save(update_fields=["is_active"])
    assert staff.get(staff_url).status_code == 403
    assert api.delete(path, HTTP_IDEMPOTENCY_KEY="remove-portrait").status_code == 200
    assert api.get(path).json() == original
