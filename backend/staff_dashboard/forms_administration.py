from django import forms

from accounts.models import User


class ActionForm(forms.Form):
    action_key = forms.UUIDField(widget=forms.HiddenInput)


class AccountForm(ActionForm):
    expected_version = forms.IntegerField(
        min_value=0, max_value=2**31 - 2, widget=forms.HiddenInput
    )
    first_name = forms.CharField(max_length=150, required=False)
    last_name = forms.CharField(max_length=150, required=False)
    role = forms.ChoiceField(choices=User.Role.choices)
    is_active = forms.BooleanField(required=False, label="Account enabled")


class StaffInvitationForm(ActionForm):
    email = forms.EmailField(max_length=254)
    first_name = forms.CharField(max_length=150, required=False)
    last_name = forms.CharField(max_length=150, required=False)
    role = forms.ChoiceField(
        choices=[choice for choice in User.Role.choices if choice[0] != "member"]
    )


class AssignmentForm(ActionForm):
    staff_id = forms.UUIDField(label="Staff account ID")
    expected_active = forms.BooleanField(required=False, widget=forms.HiddenInput)
    expected_updated_at = forms.DateTimeField(required=False, widget=forms.HiddenInput)
    is_active = forms.BooleanField(required=False, label="Grant assigned care access")


class ModeratorForm(ActionForm):
    expected_version = forms.IntegerField(
        min_value=0, max_value=2**31 - 2, widget=forms.HiddenInput
    )
    is_active = forms.BooleanField(required=False, label="Grant community moderation")


class SetupForm(ActionForm):
    expected_version = forms.IntegerField(
        min_value=0, max_value=2**31 - 2, widget=forms.HiddenInput
    )


class PrivacyReviewForm(ActionForm):
    expected_version = forms.IntegerField(
        min_value=0, max_value=2**31 - 2, widget=forms.HiddenInput
    )
    action = forms.ChoiceField(
        choices=[
            ("start_review", "Start review"),
            ("close_retained", "Close account; retain evidence under policy"),
            ("decline", "Decline request with reason"),
        ]
    )
    note = forms.CharField(
        max_length=2000,
        widget=forms.Textarea(attrs={"rows": 4}),
        help_text="For a final decision, this explanation is also member-facing. Do not include internal clinical notes.",
    )
