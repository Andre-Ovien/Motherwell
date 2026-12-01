from django import forms

from enrollment.models import Enrollment


class EnrollmentTransitionForm(forms.Form):
    action_key = forms.UUIDField(widget=forms.HiddenInput)
    expected_version = forms.IntegerField(
        min_value=1, max_value=2**31 - 1, widget=forms.HiddenInput
    )
    status = forms.ChoiceField(
        label="Next enrollment status",
        choices=[
            (Enrollment.Status.APPROVED, "Approve enrollment"),
            (Enrollment.Status.SUSPENDED, "Suspend enrollment"),
            (Enrollment.Status.COMPLETED, "Complete enrollment"),
        ],
    )
    reason = forms.CharField(
        max_length=2000,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
        help_text="Record the reason for the enrollment change. This is retained in the assigned-team history.",
    )
