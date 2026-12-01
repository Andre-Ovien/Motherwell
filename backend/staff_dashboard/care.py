from uuid import UUID

from django.conf import settings
from django.http import HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect
from rest_framework.exceptions import APIException, ValidationError

from accounts.models import User
from core.audit import record_event
from core.crypto import decrypt_json
from crisis import services as concern_services
from crisis.models import Concern, ConcernEvent
from messaging import services as message_services
from messaging.models import Conversation, Message
from wellness import services as wellness_services
from wellness.models import CheckIn, ReviewEvent

from .common import (
    dashboard_member_ids,
    key_for_form,
    mutation,
    paginate,
    render_page,
    staff_required,
)
from .forms_care import (
    CheckInReviewForm,
    ConcernActionForm,
    ConversationActionForm,
    MemberFollowUpForm,
    ReplyForm,
)


def _methods(request):
    return request.method in {"GET", "POST"}


def _member_label(member):
    return member.get_full_name() or f"Member {str(member.pk)[:8]}"


def _filter(queryset, params, choices):
    for key, values in choices.items():
        value = params.get(key, "")
        if value:
            if value not in values:
                raise ValidationError({key: "Choose a supported filter."})
            queryset = queryset.filter(**{key: value})
    return queryset


def _write(request, form, operation, payload, action, authorize):
    payload = {
        key: str(value) if isinstance(value, UUID) else value for key, value in payload.items()
    }
    try:
        mutation(request, operation, payload, action, authorize=authorize)
    except APIException as error:
        if error.status_code in {401, 403, 404}:
            raise

        def messages(detail):
            if isinstance(detail, dict):
                return [message for value in detail.values() for message in messages(value)]
            if isinstance(detail, (tuple, list)):
                return [message for value in detail for message in messages(value)]
            return [str(detail)]

        form.add_error(None, messages(error.detail))
        return error.status_code
    return None


def _initial(row):
    return {"action_key": key_for_form(), "expected_version": row.version}


def _checkin_query(user):
    return (
        wellness_services.visible_check_ins(user)
        .filter(member__dashboard_hidden_at__isnull=True)
        .select_related("member", "template", "assigned_to", "reviewed_by")
        .defer(
            "member__password",
            "member__email",
            "assigned_to__password",
            "assigned_to__email",
            "reviewed_by__password",
            "reviewed_by__email",
        )
    )


def _concern_query(user):
    return (
        concern_services.visible_concerns(user)
        .filter(member__dashboard_hidden_at__isnull=True)
        .select_related("member", "assigned_to")
    )


def _conversation_query(user):
    return (
        message_services.visible_conversations(user)
        .filter(member__dashboard_hidden_at__isnull=True)
        .select_related("member", "assigned_to")
    )


@staff_required()
def checkins(request):
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])
    query = _filter(
        _checkin_query(request.user), request.GET, {"review_status": CheckIn.ReviewStatus.values}
    )
    for field in ["flagged_for_review", "is_urgent"]:
        value = request.GET.get(field, "")
        if value:
            if value not in {"true", "false"}:
                raise ValidationError({field: "Choose true or false."})
            query = query.filter(**{field: value == "true"})
    page = paginate(
        request,
        query.defer(
            "answers_ciphertext",
            "comment_ciphertext",
            "template__questions",
            "template__flag_rules",
        ),
    )
    record_event(request.user, "dashboard.care.checkins.listed", request.user)
    return render_page(
        request,
        "staff_dashboard/care/checkins.html",
        {**page, "review_states": CheckIn.ReviewStatus.choices, "filters": request.GET},
    )


@staff_required()
def checkin(request, pk):
    if not _methods(request):
        return HttpResponseNotAllowed(["GET", "POST"])
    row = get_object_or_404(_checkin_query(request.user), pk=pk)
    form = CheckInReviewForm(
        request.POST if request.method == "POST" else None,
        check_in=row,
        actor=request.user,
        initial=_initial(row),
    )
    status = 200
    if request.method == "POST":
        status = 400
        if form.is_valid():
            values = {key: value for key, value in form.cleaned_data.items() if key != "action_key"}
            if values["action"] != "assign":
                values.pop("assigned_to", None)

            def action():
                updated = wellness_services.review_check_in(
                    actor=request.user, check_in_id=pk, **values
                )
                return {"id": str(updated.pk)}

            status = _write(
                request,
                form,
                "dashboard.care.checkin",
                {"id": str(pk), **values},
                action,
                lambda: get_object_or_404(wellness_services.visible_check_ins(request.user), pk=pk),
            )
            if status is None:
                return redirect("staff_dashboard:care_checkin", pk=pk)
        row = get_object_or_404(_checkin_query(request.user), pk=pk)
    history = paginate(
        request, ReviewEvent.objects.filter(check_in=row).select_related("actor", "assigned_to")
    )
    for event in history["items"]:
        event.note = (
            decrypt_json(event.note_ciphertext).get("note", "") if event.note_ciphertext else ""
        )
    answers = decrypt_json(row.answers_ciphertext)
    questions = [
        {"label": question["label"], "answer": answers.get(question["key"], "Not answered")}
        for question in row.template.questions
    ]
    record_event(request.user, "dashboard.care.checkin.read", row)
    return render_page(
        request,
        "staff_dashboard/care/checkin.html",
        {
            "check_in": row,
            "member_label": _member_label(row.member),
            "questions": questions,
            "comment": decrypt_json(row.comment_ciphertext).get("comment", "")
            if row.comment_ciphertext
            else "",
            "form": form,
            "history": history,
            "clinical_required": row.is_urgent and request.user.role != "clinical",
        },
        status=status,
    )


@staff_required()
def concerns(request):
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])
    query = _filter(
        _concern_query(request.user),
        request.GET,
        {
            "status": Concern.Status.values,
            "priority": Concern.Priority.values,
            "origin": Concern.Origin.values,
        },
    )
    page = paginate(request, query.defer("report_ciphertext", "payload_digest"))
    record_event(request.user, "dashboard.care.concerns.listed", request.user)
    return render_page(
        request,
        "staff_dashboard/care/concerns.html",
        {
            **page,
            "states": Concern.Status.choices,
            "priorities": Concern.Priority.choices,
            "origins": Concern.Origin.choices,
            "filters": request.GET,
        },
    )


@staff_required()
def concern(request, pk):
    if not _methods(request):
        return HttpResponseNotAllowed(["GET", "POST"])
    row = get_object_or_404(_concern_query(request.user), pk=pk)
    form = ConcernActionForm(
        request.POST if request.method == "POST" else None,
        concern=row,
        actor=request.user,
        initial=_initial(row),
    )
    status = 200
    if request.method == "POST":
        status = 400
        if form.is_valid():
            values = {key: value for key, value in form.cleaned_data.items() if key != "action_key"}
            if (
                values["action"] not in {"assign", "escalate", "reopen"}
                or values.get("assigned_to") is None
            ):
                values.pop("assigned_to", None)
            if values["action"] != "follow_up":
                values.pop("follow_up_kind", None)
            if values["action"] != "close":
                values.pop("resolution_code", None)

            def action():
                updated = concern_services.act_on_concern(
                    actor=request.user, concern_id=pk, **values
                )
                return {"id": str(updated.pk)}

            status = _write(
                request,
                form,
                "dashboard.care.concern",
                {"id": str(pk), **values},
                action,
                lambda: concern_services.lock_staff_access(request.user, pk),
            )
            if status is None:
                return redirect("staff_dashboard:care_concern", pk=pk)
        row = get_object_or_404(_concern_query(request.user), pk=pk)
    history = paginate(
        request, ConcernEvent.objects.filter(concern=row).select_related("actor", "assigned_to")
    )
    for event in history["items"]:
        event.evidence = decrypt_json(event.note_ciphertext) if event.note_ciphertext else {}
    record_event(request.user, "dashboard.care.concern.read", row)
    return render_page(
        request,
        "staff_dashboard/care/concern.html",
        {
            "concern": row,
            "member_label": _member_label(row.member),
            "report": decrypt_json(row.report_ciphertext),
            "form": form,
            "history": history,
            "clinical_required": (row.priority == "urgent" or row.escalated_at)
            and request.user.role != "clinical",
        },
        status=status,
    )


@staff_required()
def conversations(request):
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])
    query = _filter(
        _conversation_query(request.user),
        request.GET,
        {"status": Conversation.Status.values, "category": Conversation.Category.values},
    )
    page = paginate(request, query)
    record_event(request.user, "dashboard.care.conversations.listed", request.user)
    return render_page(
        request,
        "staff_dashboard/care/conversations.html",
        {
            **page,
            "states": Conversation.Status.choices,
            "categories": Conversation.Category.choices,
            "filters": request.GET,
        },
    )


@staff_required()
def member_follow_up(request, member_id):
    if not _methods(request):
        return HttpResponseNotAllowed(["GET", "POST"])

    def member():
        return get_object_or_404(
            User.objects.filter(pk__in=dashboard_member_ids(request.user), role="member").only(
                "id", "first_name", "last_name"
            ),
            pk=member_id,
        )

    row = member()
    if request.method == "POST":
        message_services.require_legacy_message_writes()
    form = MemberFollowUpForm(
        request.POST if request.method == "POST" else None,
        initial={
            "action_key": key_for_form(),
            "submission_id": key_for_form(),
            "category": "general",
        },
    )
    status = 200
    if request.method == "POST":
        status = 400
        if form.is_valid():
            values = {key: value for key, value in form.cleaned_data.items() if key != "action_key"}

            def action():
                conversation, _ = message_services.request_member_follow_up(
                    actor=request.user, member_id=member_id, **values
                )
                return {"id": str(conversation.pk)}

            try:
                result = mutation(
                    request,
                    "dashboard.care.member_follow_up",
                    {"member_id": str(member_id), **{k: str(v) for k, v in values.items()}},
                    action,
                    authorize=lambda: message_services.lock_member_follow_up_access(
                        request.user, member_id
                    ),
                )
            except APIException as error:
                if error.status_code in {401, 403, 404}:
                    raise
                form.add_error(None, "The request could not be saved. Review access and retry.")
                status = error.status_code
            else:
                return redirect("staff_dashboard:care_conversation", pk=result["id"])
        row = member()
    return render_page(
        request,
        "staff_dashboard/care/member_follow_up.html",
        {
            "member_label": _member_label(row),
            "form": form,
            "legacy_message_writes_enabled": settings.MESSAGING_ALLOW_SERVER_READABLE_LEGACY,
        },
        status=status,
    )


@staff_required()
def conversation(request, pk):
    if not _methods(request):
        return HttpResponseNotAllowed(["GET", "POST"])
    row = get_object_or_404(_conversation_query(request.user), pk=pk)
    replying = request.method == "POST" and request.POST.get("mode") == "reply"
    if replying:
        message_services.require_legacy_message_writes()
    action_form = ConversationActionForm(
        request.POST if request.method == "POST" and not replying else None,
        conversation=row,
        initial={**_initial(row), "flagged": "true" if row.flagged else "false"},
    )
    reply_form = ReplyForm(
        request.POST if replying else None,
        initial={"action_key": key_for_form(), "submission_id": key_for_form()},
    )
    status = 200
    if request.method == "POST":
        status = 400
        form = reply_form if replying else action_form
        if form.is_valid():
            values = {key: value for key, value in form.cleaned_data.items() if key != "action_key"}
            if replying:

                def action():
                    message = message_services.create_message(
                        actor=request.user,
                        conversation_id=pk,
                        body=values["body"],
                        submission_id=values.get("submission_id"),
                    )
                    return {"id": str(message.pk)}
            else:
                values["version"] = values.pop("expected_version")
                if values["action"] != "assign":
                    values.pop("assigned_to", None)
                if values["action"] != "flag":
                    values.pop("flagged", None)

                def action():
                    updated = message_services.transition_conversation(
                        actor=request.user, conversation_id=pk, **values
                    )
                    return {"id": str(updated.pk)}

            status = _write(
                request,
                form,
                "dashboard.care.reply" if replying else "dashboard.care.conversation",
                {"id": str(pk), **values},
                action,
                lambda: message_services.lock_conversation_access(request.user, pk),
            )
            if status is None:
                return redirect("staff_dashboard:care_conversation", pk=pk)
        row = get_object_or_404(_conversation_query(request.user), pk=pk)
    history = paginate(request, Message.objects.filter(conversation=row).select_related("sender"))
    record_event(request.user, "dashboard.care.conversation.read", row)
    return render_page(
        request,
        "staff_dashboard/care/conversation.html",
        {
            "conversation": row,
            "member_label": _member_label(row.member),
            "action_form": action_form,
            "reply_form": reply_form,
            "history": history,
            "legacy_message_writes_enabled": settings.MESSAGING_ALLOW_SERVER_READABLE_LEGACY,
        },
        status=status,
    )
