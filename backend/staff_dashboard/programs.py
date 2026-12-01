from uuid import UUID, uuid4

from django.http import Http404, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_safe
from rest_framework.exceptions import APIException, ValidationError

from core.audit import record_event
from core.crypto import decrypt_json
from programs import services
from programs.models import Announcement, AnnouncementEvent, ProgramPublication, PublicationEvent
from programs.policy import require_editor

from .common import key_for_form, mutation, paginate, render_page, staff_required
from .forms_programs import AnnouncementForm, ContentActionForm, PublicationForm, ServiceFormSet

CONFIG = {
    "publication": {
        "model": ProgramPublication,
        "event": PublicationEvent,
        "plural": "publications",
        "label": "Program publication",
        "form": PublicationForm,
    },
    "announcement": {
        "model": Announcement,
        "event": AnnouncementEvent,
        "plural": "announcements",
        "label": "Announcement",
        "form": AnnouncementForm,
    },
}


def _url(kind, suffix="", pk=None):
    name = (
        f"staff_dashboard:program_{kind}_{suffix}"
        if suffix
        else f"staff_dashboard:program_{CONFIG[kind]['plural']}"
    )
    return reverse(name, args=[pk] if pk else None)


def _wire(values):
    if isinstance(values, dict):
        return {key: _wire(value) for key, value in values.items()}
    if isinstance(values, list):
        return [_wire(value) for value in values]
    if hasattr(values, "isoformat"):
        return values.isoformat()
    if isinstance(values, UUID):
        return str(values)
    return values


def _authorize(request, kind, pk=None):
    require_editor(request.user)
    if pk:
        return get_object_or_404(CONFIG[kind]["model"], pk=pk)


@staff_required(role="admin")
@require_http_methods(["GET", "HEAD", "POST"])
def content_list(request, kind):
    config = CONFIG[kind]
    selected = request.GET.get("status", "")
    queryset = config["model"].objects.defer("content_ciphertext", "payload_digest")
    if selected:
        if selected not in {"draft", "published", "withdrawn"}:
            raise ValidationError("Choose a valid publication status.")
        queryset = queryset.filter(status=selected)

    form, formset = _draft_forms(request, kind)
    response_status = 200
    if request.method == "POST":
        redirect, response_status = _save_draft(request, kind, form, formset=formset)
        if redirect is not None:
            return redirect
        _authorize(request, kind)

    page = paginate(request, queryset)
    record_event(request.user, "dashboard.program.listed", request.user, {"category": kind})
    return render_page(
        request,
        "staff_dashboard/programs/list.html",
        {
            **page,
            "form": form,
            "services_formset": formset,
            "form_url": request.get_full_path(),
            "reopen_draft_dialog": request.method == "POST",
            "kind": kind,
            "label": config["label"],
            "selected_status": selected,
            "create_url": _url(kind, "create"),
            "list_url": _url(kind),
            "rows": [{"record": row, "url": _url(kind, "detail", row.pk)} for row in page["items"]],
        },
        status=response_status,
    )


def _draft_forms(request, kind, row=None):
    content = decrypt_json(row.content_ciphertext) if row else {}
    initial = {"action_key": key_for_form(), "submission_id": uuid4(), **content}
    if row:
        initial.update(title=row.title, expected_version=row.version)
        if kind == "announcement":
            initial.update(
                visible_from=row.visible_from.isoformat(),
                expires_at=row.expires_at.isoformat() if row.expires_at else "",
            )
    elif kind == "announcement":
        initial["visible_from"] = timezone.now().isoformat(timespec="seconds")
    data = request.POST if request.method == "POST" else None
    form = CONFIG[kind]["form"](data, initial=initial, editing=row is not None)
    formset = (
        ServiceFormSet(data, initial=content.get("services", []), prefix="services")
        if kind == "publication"
        else None
    )
    return form, formset


def _save_draft(request, kind, form, *, row=None, formset=None):
    if not form.is_valid() or (formset is not None and not formset.is_valid()):
        return None, 400

    values = {
        key: value
        for key, value in form.cleaned_data.items()
        if key not in {"action_key", "expected_version"}
    }
    if formset is not None:
        values["services"] = [service.cleaned_data for service in formset if service.cleaned_data]
    payload = _wire(values)
    if row:
        payload = {"expected_version": form.cleaned_data["expected_version"], "changes": payload}

    def action():
        if row:
            saved = services.act_on_content(
                actor=request.user, kind=kind, content_id=row.pk, action="update", **payload
            )
        else:
            saved, _ = services.create_content(actor=request.user, kind=kind, **payload)
        return {"id": str(saved.pk)}

    try:
        result = mutation(
            request,
            f"dashboard.program.{kind}.{'update' if row else 'create'}",
            payload,
            action,
            authorize=lambda: _authorize(request, kind, row.pk if row else None),
        )
    except APIException as error:
        if error.status_code in {401, 403, 404}:
            raise
        form.add_error(None, str(error.detail))
        return None, error.status_code
    return HttpResponseRedirect(_url(kind, "detail", result["id"])), 302


@staff_required(role="admin")
@require_http_methods(["GET", "POST"])
def content_form(request, kind, pk=None):
    row = _authorize(request, kind, pk) if pk else None
    if row and row.status != "draft" and request.method == "GET":
        raise Http404("Only draft content can be edited.")
    form, formset = _draft_forms(request, kind, row)
    response_status = 200
    if request.method == "POST":
        redirect, response_status = _save_draft(request, kind, form, row=row, formset=formset)
        if redirect is not None:
            return redirect
        _authorize(request, kind, pk)
    return render_page(
        request,
        "staff_dashboard/programs/form.html",
        {
            "form": form,
            "services_formset": formset,
            "kind": kind,
            "label": CONFIG[kind]["label"],
            "record": row,
            "cancel_url": _url(kind, "detail", row.pk) if row else _url(kind),
        },
        status=response_status,
    )


@staff_required(role="admin")
@require_http_methods(["GET", "POST"])
def content_detail(request, kind, pk):
    row = _authorize(request, kind, pk)
    form = ContentActionForm(
        request.POST if request.method == "POST" else None,
        initial={"action_key": key_for_form(), "expected_version": row.version},
    )
    if request.method == "GET":
        form.fields["action"].choices = [
            ("publish", "Publish") if row.status == "draft" else ("withdraw", "Withdraw")
        ]
    response_status = 200
    if request.method == "POST":
        response_status = 400
        if form.is_valid():
            payload = {
                key: value for key, value in form.cleaned_data.items() if key != "action_key"
            }

            def action():
                saved = services.act_on_content(
                    actor=request.user, kind=kind, content_id=pk, **payload
                )
                return {"id": str(saved.pk)}

            try:
                result = mutation(
                    request,
                    f"dashboard.program.{kind}.action",
                    payload,
                    action,
                    authorize=lambda: _authorize(request, kind, pk),
                )
            except APIException as error:
                if error.status_code in {401, 403, 404}:
                    raise
                form.add_error(None, str(error.detail))
                response_status = error.status_code
            else:
                return HttpResponseRedirect(_url(kind, "detail", result["id"]))
    if request.method == "POST":
        row = _authorize(request, kind, pk)
    content = decrypt_json(row.content_ciphertext)
    record_event(request.user, "dashboard.program.detail_read", row)
    return render_page(
        request,
        "staff_dashboard/programs/detail.html",
        {
            "record": row,
            "content": content,
            "form": form,
            "kind": kind,
            "label": CONFIG[kind]["label"],
            "list_url": _url(kind),
            "edit_url": _url(kind, "edit", pk),
            "history_url": _url(kind, "history", pk),
        },
        status=response_status,
    )


@staff_required(role="admin")
@require_safe
def content_history(request, kind, pk):
    row = _authorize(request, kind, pk)
    queryset = CONFIG[kind]["event"].objects.filter(**{kind: row})
    page = paginate(request, queryset)
    events = [
        {"row": event, "evidence": decrypt_json(event.evidence_ciphertext)}
        for event in page["items"]
    ]
    record_event(request.user, "dashboard.program.history_read", row)
    return render_page(
        request,
        "staff_dashboard/programs/history.html",
        {
            **page,
            "events": events,
            "record": row,
            "detail_url": _url(kind, "detail", pk),
        },
    )
