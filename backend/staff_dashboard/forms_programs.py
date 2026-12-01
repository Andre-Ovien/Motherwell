from django import forms
from django.forms import BaseFormSet, formset_factory
from django.utils import timezone
from django.utils.dateparse import parse_datetime


class ActionKeyForm(forms.Form):
    action_key = forms.UUIDField(widget=forms.HiddenInput)


class ContentActionForm(ActionKeyForm):
    expected_version = forms.IntegerField(
        min_value=1, max_value=2**31 - 2, widget=forms.HiddenInput
    )
    action = forms.ChoiceField(choices=[("publish", "Publish"), ("withdraw", "Withdraw")])
    note = forms.CharField(
        max_length=2000,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
        help_text="A reason is required for withdrawal and retained in editorial history.",
    )

    def clean(self):
        data = super().clean()
        if data.get("action") == "withdraw" and not data.get("note", "").strip():
            self.add_error("note", "Document the reason for withdrawal.")
        return data


class PublicationForm(ActionKeyForm):
    submission_id = forms.UUIDField(widget=forms.HiddenInput, required=False)
    expected_version = forms.IntegerField(
        min_value=1, max_value=2**31 - 2, widget=forms.HiddenInput, required=False
    )
    revision = forms.IntegerField(min_value=1, max_value=2**31 - 2)
    title = forms.CharField(max_length=200)
    overview = forms.CharField(max_length=4000, widget=forms.Textarea(attrs={"rows": 6}))

    def __init__(self, *args, editing=False, **kwargs):
        super().__init__(*args, **kwargs)
        if editing:
            self.fields.pop("submission_id")
            self.fields.pop("revision")
            self.fields["expected_version"].required = True
        else:
            self.fields.pop("expected_version")
            self.fields["submission_id"].required = True


class OffsetDateTimeField(forms.CharField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("max_length", 64)
        kwargs.setdefault(
            "help_text",
            "Use an ISO timestamp with UTC offset, for example 2026-11-09T09:00:00-05:00.",
        )
        super().__init__(*args, **kwargs)

    def clean(self, value):
        raw = super().clean(value)
        if not raw:
            return None
        try:
            parsed = parse_datetime(raw)
        except (ValueError, TypeError):
            parsed = None
        if parsed is None or timezone.is_naive(parsed):
            raise forms.ValidationError("Include a valid date, time, and explicit UTC offset.")
        return parsed


class AnnouncementForm(ActionKeyForm):
    submission_id = forms.UUIDField(widget=forms.HiddenInput, required=False)
    expected_version = forms.IntegerField(
        min_value=1, max_value=2**31 - 2, widget=forms.HiddenInput, required=False
    )
    title = forms.CharField(max_length=200)
    body = forms.CharField(max_length=8000, widget=forms.Textarea(attrs={"rows": 10}))
    visible_from = OffsetDateTimeField(label="Visible from")
    expires_at = OffsetDateTimeField(label="Expires at", required=False)

    def __init__(self, *args, editing=False, **kwargs):
        super().__init__(*args, **kwargs)
        if editing:
            self.fields.pop("submission_id")
            self.fields["expected_version"].required = True
        else:
            self.fields.pop("expected_version")
            self.fields["submission_id"].required = True

    def clean(self):
        values = super().clean()
        start, end = values.get("visible_from"), values.get("expires_at")
        if start and end and end <= start:
            self.add_error("expires_at", "Expiry must follow visibility.")
        return values


class ServiceForm(forms.Form):
    key = forms.SlugField(max_length=64, required=False, label="Service key")
    title = forms.CharField(max_length=200, required=False, label="Service name")
    description = forms.CharField(
        max_length=1500, required=False, widget=forms.Textarea(attrs={"rows": 3})
    )
    url = forms.URLField(
        max_length=500, required=False, label="Service link (optional)", assume_scheme="https"
    )

    def clean_url(self):
        value = self.cleaned_data["url"]
        if value and not value.startswith("https://"):
            raise forms.ValidationError("Use an HTTPS service link.")
        return value

    def clean(self):
        values = super().clean()
        if not any(values.values()):
            return {}
        for key in ("key", "title", "description"):
            if not values.get(key):
                self.add_error(key, "Complete this field or clear the entire service row.")
        return values


class BaseServiceFormSet(BaseFormSet):
    def clean(self):
        super().clean()
        if any(self.errors):
            return
        keys = [form.cleaned_data["key"] for form in self.forms if form.cleaned_data]
        if len(keys) != len(set(keys)):
            raise forms.ValidationError("Give each service a distinct key.")


ServiceFormSet = formset_factory(
    ServiceForm,
    formset=BaseServiceFormSet,
    extra=20,
    max_num=20,
    validate_max=True,
    absolute_max=20,
)
