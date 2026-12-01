from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from rest_framework.exceptions import PermissionDenied

from community.policy import require_audio_member, require_member
from community_sessions.models import CommunitySession
from community_sessions.services import is_session_host
from core.crypto import decrypt_json, encrypt_json

from .replays import PrivateReplayStorage


class MotherWellSite:
    def seal_token(self, token):
        return encrypt_json(token.hex()).encode()

    def unseal_token(self, sealed):
        return bytes.fromhex(decrypt_json(sealed.decode()))

    def eligible_completed_sessions(self, member):
        require_audio_member(member)
        from community_sessions.models import SessionRegistration

        removed = SessionRegistration.objects.filter(member=member, status="removed").values(
            "session_id"
        )
        sessions = CommunitySession.objects.filter(status="completed").exclude(pk__in=removed)
        try:
            require_member(member)
        except PermissionDenied:
            return sessions.filter(media_mode="audio")
        return sessions

    def can_host(self, host, session):
        return is_session_host(host, session.pk)

    def replay_storage(self):
        if settings.MOTHERWELL_LOCAL_RECORDING:
            from .local_media import LocalStorage

            return LocalStorage()
        options = settings.MOTHERWELL_RECORDING_S3
        if not options.get("bucket"):
            raise ImproperlyConfigured("Configure private recording storage.")
        from boto3 import client
        from botocore.config import Config

        s3 = client(
            "s3",
            region_name=options.get("region") or None,
            endpoint_url=options.get("endpoint") or None,
            aws_access_key_id=options.get("access_key") or None,
            aws_secret_access_key=options.get("secret") or None,
            aws_session_token=options.get("session_token") or None,
            config=Config(signature_version="s3v4"),
        )
        return PrivateReplayStorage(s3, options["bucket"])
