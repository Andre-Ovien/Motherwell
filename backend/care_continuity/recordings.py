"""Private playback for a member's currently assigned staff."""

import re
from datetime import UTC, datetime
from hmac import compare_digest

from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404, HttpResponse, StreamingHttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils.cache import patch_cache_control
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_safe

from staff_dashboard.messages_delegation import browser_binding
from staff_dashboard.messaging import _protected
from video.models import CareCall

from .models import Offer, RecordingState
from .recorded_call import Call
from .site import MotherWellSite


def finished_calls(member_id):
    outreach = Offer.objects.filter(member_id=member_id).values("pk")
    conversation = CareCall.objects.filter(assignment__member_id=member_id).values("pk")
    return RecordingState.objects.filter(
        Q(pk__in=outreach) | Q(pk__in=conversation), snapshot__recording_ready=True
    ).order_by("-snapshot__created", "-pk")


@never_cache
@require_GET
@_protected
def library(request, member_id):
    request.staff_recording_player = True
    page = Paginator(finished_calls(member_id), 20).get_page(request.GET.get("page"))
    entries = []
    binding = browser_binding(request.staff_auth)
    for row in page:
        call = Call(**row.snapshot)
        url = reverse("staff_dashboard:private_call_audio", args=[member_id, row.pk])
        entries.append(
            {
                "mode": call.mode,
                "date": datetime.fromtimestamp(call.created, UTC),
                "url": f"{url}?session={binding}",
            }
        )
    return render(
        request,
        "staff_dashboard/call_recordings.html",
        {
            "member_id": member_id,
            "entries": entries,
            "page": page,
        },
    )


def byte_range(value, size):
    if value is None:
        return 0, size - 1
    match = re.fullmatch(r"bytes=(\d{0,18})-(\d{0,18})", value)
    if not match or not any(match.groups()):
        raise ValueError
    left, right = match.groups()
    start = int(left) if left else max(0, size - int(right))
    end = min(size - 1, int(right)) if left and right else size - 1
    if not 0 <= start <= end < size:
        raise ValueError
    return start, end


@never_cache
@require_safe
@_protected
def audio(request, member_id, call_id):
    binding = request.GET.get("session", "")
    if not binding.isascii() or not compare_digest(binding, browser_binding(request.staff_auth)):
        return HttpResponse(status=403)
    row = finished_calls(member_id).filter(pk=call_id).first()
    if row is None:
        raise Http404
    key = Call(**row.snapshot).object_key
    storage = MotherWellSite().replay_storage()
    size = storage.size(key)
    if not size:
        raise Http404
    requested_range = request.headers.get("Range")
    try:
        start, end = byte_range(requested_range, size)
    except ValueError:
        return HttpResponse(status=416, headers={"Content-Range": f"bytes */{size}"})
    headers = {
        "Accept-Ranges": "bytes",
        "Content-Length": str(end - start + 1),
        "Content-Disposition": 'inline; filename="care-call.ogg"',
        "Referrer-Policy": "no-referrer",
        "Cross-Origin-Resource-Policy": "same-origin",
    }
    if requested_range:
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    response = StreamingHttpResponse(
        () if request.method == "HEAD" else storage.read_range(key, size, start, end),
        status=206 if requested_range else 200,
        headers=headers,
        content_type="audio/ogg",
    )
    patch_cache_control(response, private=True, no_store=True)
    return response
