from datetime import UTC, datetime
from uuid import UUID
from zoneinfo import ZoneInfo, available_timezones

from django import forms
from django.utils import timezone

from accounts.models import User
from community.policy import STAFF_ROLES
from community_sessions.models import SESSION_TITLE_LENGTH_MESSAGE, SESSION_TITLE_LIMIT


class ActionForm(forms.Form):
    action_key = forms.UUIDField(widget=forms.HiddenInput)
    expected_version = forms.IntegerField(
        min_value=1, max_value=2**31 - 2, widget=forms.HiddenInput
    )


class ReportActionForm(ActionForm):
    action = forms.ChoiceField(
        choices=[("start", "Start review"), ("resolve", "Resolve"), ("reopen", "Reopen")]
    )
    resolution_code = forms.ChoiceField(
        required=False,
        choices=[
            ("", "Choose for resolution"),
            ("action_taken", "Action taken"),
            ("dismissed", "Dismissed"),
            ("escalated", "Escalated"),
        ],
    )
    note = forms.CharField(
        max_length=4000, widget=forms.Textarea(attrs={"rows": 3}), label="Private moderation note"
    )

    def clean(self):
        data = super().clean()
        if data.get("action") == "resolve" and not data.get("resolution_code"):
            self.add_error("resolution_code", "Choose a resolution.")
        if data.get("action") != "resolve" and data.get("resolution_code"):
            self.add_error("resolution_code", "Only resolution accepts this field.")
        return data


class ContentActionForm(ActionForm):
    action = forms.ChoiceField(
        choices=[("remove", "Remove content"), ("restore", "Restore content")]
    )
    note = forms.CharField(
        max_length=4000, widget=forms.Textarea(attrs={"rows": 3}), label="Private reason"
    )


class AwareDateTimeField(forms.DateTimeField):
    def to_python(self, value):
        if value in self.empty_values:
            return None
        try:
            parsed = (
                value
                if isinstance(value, datetime)
                else datetime.fromisoformat(value.replace("Z", "+00:00"))
            )
        except (ValueError, TypeError, AttributeError) as error:
            raise forms.ValidationError(
                "Use an ISO timestamp with an explicit UTC offset."
            ) from error
        if timezone.is_naive(parsed):
            raise forms.ValidationError("An explicit UTC offset is required.")
        return parsed


class RestrictionForm(ActionForm):
    expected_version = forms.IntegerField(
        min_value=0, max_value=2**31 - 2, widget=forms.HiddenInput
    )
    action = forms.ChoiceField(
        choices=[
            ("suspend", "Suspend community access"),
            ("reinstate", "Reinstate community access"),
        ]
    )
    suspended_until = AwareDateTimeField(
        required=False,
        help_text="Optional future ISO timestamp with UTC offset, for example 2026-12-01T18:00:00-05:00. Blank means indefinite.",
    )
    note = forms.CharField(
        max_length=4000, widget=forms.Textarea(attrs={"rows": 3}), label="Private reason"
    )

    def clean(self):
        data = super().clean()
        until = data.get("suspended_until")
        if until and (data.get("action") != "suspend" or until <= timezone.now()):
            self.add_error("suspended_until", "Use a future deadline only for suspension.")
        return data


class SessionTimeField(forms.CharField):
    widget = forms.DateTimeInput(attrs={"type": "datetime-local", "step": "any"})

    def to_python(self, value):
        if value in self.empty_values:
            return None
        if isinstance(value, datetime):
            return value
        try:
            if "T" not in value and " " not in value:
                raise ValueError
            return datetime.fromisoformat(value)
        except (TypeError, ValueError) as exc:
            raise forms.ValidationError("Choose a date and time.") from exc


class SessionFieldsForm(forms.Form):
    title = forms.CharField(max_length=200, help_text=SESSION_TITLE_LENGTH_MESSAGE)
    description = forms.CharField(
        required=False, max_length=4000, widget=forms.Textarea(attrs={"rows": 4})
    )
    starts_at = SessionTimeField(label="Starts")
    ends_at = SessionTimeField(label="Ends")
    display_timezone = forms.ChoiceField(
        label="Time zone",
        initial="America/New_York",
        choices=[(zone, zone.replace("_", " ")) for zone in sorted(available_timezones())],
    )
    max_members = forms.IntegerField(min_value=1, max_value=100, initial=12)
    primary_host = forms.TypedChoiceField(coerce=UUID, label="Primary host")
    cohost_ids = forms.TypedMultipleChoiceField(
        coerce=UUID,
        required=False,
        label="Cohosts",
        help_text="Optional; choose up to four other active moderators.",
    )

    def __init__(self, *args, current_hosts=(), **kwargs):
        super().__init__(*args, **kwargs)
        if len(self.initial.get("title", "")) <= SESSION_TITLE_LIMIT:
            self.fields["title"].widget.attrs["maxlength"] = SESSION_TITLE_LIMIT
        self.time_choices = {}
        zone_name = (
            self.data.get(self.add_prefix("display_timezone"))
            if self.is_bound
            else self.initial.get("display_timezone")
        )
        zone_names = dict(self.fields["display_timezone"].choices)
        if zone_name in zone_names:
            zone = ZoneInfo(zone_name)
            for name in ("starts_at", "ends_at"):
                initial = self.initial.get(name)
                if isinstance(initial, datetime):
                    self.initial[name] = initial.astimezone(zone).replace(tzinfo=None).isoformat()
                if not self.is_bound:
                    continue
                try:
                    wall = self.fields[name].to_python(self.data.get(self.add_prefix(name)))
                except forms.ValidationError:
                    continue
                if wall is None or timezone.is_aware(wall):
                    continue
                # Round-trip through UTC to distinguish repeated and skipped local times.
                instants = sorted(
                    {
                        instant
                        for fold in (0, 1)
                        if (instant := wall.replace(tzinfo=zone, fold=fold).astimezone(UTC))
                        .astimezone(zone)
                        .replace(tzinfo=None)
                        == wall
                    }
                )
                self.time_choices[name] = instants
                if len(instants) == 2:
                    if initial in instants and not self.data.get(
                        self.add_prefix(name + "_occurrence")
                    ):
                        self.time_choices[name] = [initial]
                    else:
                        self.fields[name + "_occurrence"] = forms.ChoiceField(
                            label=f"{self.fields[name].label} during clock change",
                            choices=[("", "Choose occurrence")]
                            + [
                                (
                                    str(index),
                                    f"{order} occurrence (UTC{instant.astimezone(zone):%z})",
                                )
                                for index, (order, instant) in enumerate(
                                    zip(("First", "Second"), instants, strict=True)
                                )
                            ],
                        )
        eligible = (
            User.objects.filter(
                is_active=True,
                email_verified_at__isnull=False,
                role__in=STAFF_ROLES,
                community_moderator__is_active=True,
            )
            .only("id", "first_name", "last_name")
            .order_by("first_name", "id")
        )
        users = list(eligible[:100])
        known = {row.pk for row in users}
        users.extend(eligible.filter(pk__in=set(current_hosts) - known))
        choices = [
            (str(row.pk), f"{row.get_full_name() or 'Moderator'} · {row.pk}") for row in users
        ]
        self.fields["primary_host"].choices = choices
        self.fields["cohost_ids"].choices = choices

    def clean_title(self):
        title = self.cleaned_data["title"]
        if title != self.initial.get("title") and len(title) > SESSION_TITLE_LIMIT:
            raise forms.ValidationError(SESSION_TITLE_LENGTH_MESSAGE)
        return title

    def clean(self):
        data = super().clean()
        for name, instants in self.time_choices.items():
            if not instants:
                self.add_error(name, "The clocks skip this time. Choose another time.")
            elif len(instants) == 1:
                data[name] = instants[0]
            elif (choice := data.get(name + "_occurrence")) is not None:
                data[name] = instants[int(choice)]
        primary, cohosts = data.get("primary_host"), data.get("cohost_ids", [])
        if primary and (primary in cohosts or len(cohosts) > 4):
            self.add_error("cohost_ids", "Choose up to four other distinct moderators.")
        if primary:
            data["host_ids"] = [primary, *cohosts]
        return data


class CreateSessionForm(SessionFieldsForm):
    media_mode = forms.ChoiceField(
        choices=[("audio", "Audio Space"), ("video", "Video session")],
        initial="audio",
        required=False,
        label="Session format",
    )
    action_key = forms.UUIDField(widget=forms.HiddenInput)
    submission_id = forms.UUIDField(widget=forms.HiddenInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["description"].widget.attrs["rows"] = 2
        if not self.is_bound:
            self.fields["display_timezone"].widget.attrs["data-browser-time-zone"] = "true"
        self.fields["cohost_ids"].widget.attrs["size"] = 2


class UpdateSessionForm(SessionFieldsForm, ActionForm):
    pass


class SessionActionForm(ActionForm):
    action = forms.ChoiceField(
        choices=[
            ("schedule", "Publish schedule"),
            ("start", "Start session"),
            ("complete", "Complete session"),
            ("cancel", "Cancel session"),
        ]
    )
    note = forms.CharField(
        required=False,
        max_length=4000,
        widget=forms.Textarea(attrs={"rows": 3}),
        label="Private note / cancellation reason",
    )

    def clean(self):
        data = super().clean()
        if data.get("action") == "cancel" and not data.get("note", "").strip():
            self.add_error("note", "Document the cancellation.")
        return data


class RegistrationActionForm(ActionForm):
    action = forms.ChoiceField(
        choices=[("remove", "Remove registration"), ("reinstate", "Reinstate to cancelled")]
    )
    note = forms.CharField(
        max_length=4000, widget=forms.Textarea(attrs={"rows": 3}), label="Private reason"
    )


class VideoActionForm(ActionForm):
    action = forms.ChoiceField(
        choices=[("admit", "Request media admission"), ("remove", "Request removal")]
    )


class ProvisionForm(forms.Form):
    action_key = forms.UUIDField(widget=forms.HiddenInput)
