from asgiref.sync import async_to_sync
from celery import shared_task
from django.conf import settings
from django.db.models import FloatField, Q
from django.db.models.fields.json import KeyTextTransform
from django.db.models.functions import Cast, Coalesce
from django.utils import timezone
from livekit import api

from . import outreach, runtime
from .models import Offer, RecordingState, SpaceReplay
from .site import MotherWellSite


async def sync_private(pk, authorized):
    async with runtime.client() as lk:
        service = runtime.wire(lk)
        if not authorized:
            await service.hang_up(pk)
        return await service.refresh(pk)


@shared_task
def reconcile():
    from community_sessions.models import CommunitySession
    from video.models import CareCall

    from .apns import AppleVoip, deliver_one
    from .space_worker import reconcile_space

    now = timezone.now()
    outreach._expire(now, Q())
    if settings.MOTHERWELL_VOIP_APNS:
        push = AppleVoip(**settings.MOTHERWELL_VOIP_APNS)
        try:
            for _ in range(20):
                if not deliver_one(push, unseal=MotherWellSite().unseal_token):
                    break
        finally:
            push.close()
    recordings = (
        RecordingState.objects.filter(snapshot__recording_ready=False)
        .alias(
            last_activity=Coalesce(
                Cast(KeyTextTransform("last_active", "snapshot"), FloatField()),
                Cast(KeyTextTransform("created", "snapshot"), FloatField()),
            )
        )
        .filter(Q(snapshot__ended="") | Q(last_activity__gte=now.timestamp() - 180))
        .values_list("pk", "snapshot__ended")
    )
    for call_id, ended in recordings.iterator(chunk_size=25):
        # Provider calls can take seconds. Refresh authorization for each call
        # immediately before acting, rather than reusing a batch-level snapshot.
        answered = Offer.objects.filter(
            pk=call_id,
            status="answered",
            ended__isnull=True,
            assignment__is_active=True,
            member__is_active=True,
            provider__is_active=True,
        ).order_by()
        open_calls = CareCall.objects.filter(
            pk=call_id,
            ended_at__isnull=True,
            ends_at__gt=timezone.now(),
            assignment__is_active=True,
            assignment__member__is_active=True,
            assignment__staff__is_active=True,
        ).order_by()
        authorized = (
            not ended and answered.values("pk").union(open_calls.values("pk"), all=True).exists()
        )
        try:
            async_to_sync(sync_private)(call_id, authorized)
        except (OSError, api.TwirpError):
            continue
    for session in (
        CommunitySession.objects.filter(
            pk__in=SpaceReplay.objects.exclude(phase__in=["ready", "failed"]).values("session_id")
        )
        .exclude(
            ~Q(status="live"),
            pk__in=SpaceReplay.objects.filter(phase="enabled").values("session_id"),
        )
        .iterator(chunk_size=25)
    ):

        async def refresh_space(session=session):
            async with runtime.client() as lk:
                return await reconcile_space(
                    session, lk.egress, runtime.storage_output(), MotherWellSite().replay_storage()
                )

        try:
            async_to_sync(refresh_space)()
        except (OSError, api.TwirpError):
            continue
