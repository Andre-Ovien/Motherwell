"""Private member portraits shared by the member app and assigned staff."""

import base64
import binascii
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from drf_spectacular.utils import extend_schema
from PIL import Image, ImageOps
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from core.crypto import decrypt_json, encrypt_json
from core.idempotency import idempotent
from core.permissions import IsMember
from core.serializers import StrictSerializer

from .models import MemberProfilePhoto

DEFAULTS = ("amara", "imani", "nora")
MAX_PHOTO_BYTES = 47 * 1024


@lru_cache(maxsize=len(DEFAULTS))
def default_picture(index):
    path = Path(__file__).with_name("default_portraits") / f"{DEFAULTS[index]}.webp"
    return base64.b64encode(path.read_bytes()).decode("ascii")


def member_portrait(member_id):
    stored = (
        MemberProfilePhoto.objects.filter(member_id=member_id)
        .values_list("ciphertext", flat=True)
        .first()
    )
    if stored is not None:
        return {"source": "upload", "image": decrypt_json(stored)}
    # Account IDs are random, stable UUIDs. Old and new accounts get the same
    # assignment on every read without provisioning a separate image per member.
    return {"source": "default", "image": default_picture(member_id.int % len(DEFAULTS))}


class PhotoUpload(StrictSerializer):
    image = serializers.CharField(
        max_length=4 * ((MAX_PHOTO_BYTES + 2) // 3), trim_whitespace=False
    )

    def validate_image(self, value):
        try:
            raw = base64.b64decode(value, validate=True)
            if len(raw) > MAX_PHOTO_BYTES:
                raise ValueError
            with Image.open(BytesIO(raw), formats=["JPEG"]) as source:
                if max(source.size) > 1024:
                    raise ValueError
                square = ImageOps.fit(
                    ImageOps.exif_transpose(source).convert("RGB"),
                    (256, 256),
                    Image.Resampling.LANCZOS,
                )
                square.info.clear()
                output = BytesIO()
                square.save(output, "JPEG", quality=84, optimize=True)
        except (
            ValueError,
            OSError,
            SyntaxError,
            binascii.Error,
            Image.DecompressionBombError,
        ) as exc:
            raise ValidationError("Choose a valid profile photo.") from exc
        return base64.b64encode(output.getvalue()).decode("ascii")


class PhotoResult(serializers.Serializer):
    source = serializers.ChoiceField(choices=("upload", "default"))
    image = serializers.CharField()


class PhotoSaved(serializers.Serializer):
    saved = serializers.BooleanField()


class MyProfilePhotoView(APIView):
    permission_classes = [IsMember]

    @extend_schema(responses=PhotoResult)
    def get(self, request):
        return Response(
            member_portrait(request.user.pk), headers={"Cache-Control": "private, no-store"}
        )

    @extend_schema(request=PhotoUpload, responses=PhotoSaved)
    @idempotent("accounts.photo.set")
    def put(self, request):
        photo = PhotoUpload(data=request.data)
        photo.is_valid(raise_exception=True)
        MemberProfilePhoto.objects.update_or_create(
            member=request.user,
            defaults={"ciphertext": encrypt_json(photo.validated_data["image"])},
        )
        return Response({"saved": True})

    @extend_schema(request=None, responses=PhotoSaved)
    @idempotent("accounts.photo.remove")
    def delete(self, request):
        MemberProfilePhoto.objects.filter(member=request.user).delete()
        return Response({"saved": True})
