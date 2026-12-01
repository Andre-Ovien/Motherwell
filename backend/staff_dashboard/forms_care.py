from uuid import UUID

from django import forms

from accounts.models import User
from crisis.models import Concern, ConcernEvent
from crisis.serializers import RESOLUTIONS
from wellness.models import CheckIn


def team_choices(member_id):
    users = list(
        User.objects.filter(
            role__in=["care", "clinical", "admin"],
            is_active=True,
            email_verified_at__isnull=False,
            care_assignments__member_id=member_id,
            care_assignments__is_active=True,
        )
        .only("id", "first_name", "last_name", "role")
        .order_by("first_name", "last_name", "id")[:100]
    )
    return [
        (
            str(user.pk),
            f"{user.get_full_name() or user.get_role_display()} · {user.get_role_display()} ({str(user.pk)[:8]})",
        )
        for user in users
    ]


class ActionForm(forms.Form):
    action_key = forms.UUIDField(widget=forms.HiddenInput)
    expected_version = forms.IntegerField(
        min_value=1, max_value=2**31 - 2, widget=forms.HiddenInput
    )


class CheckInReviewForm(ActionForm):
    action = forms.ChoiceField(choices=[])
    assigned_to = forms.TypedChoiceField(coerce=UUID, empty_value=None, required=False, choices=[])
    note = forms.CharField(
        required=False, max_length=4000, widget=forms.Textarea(attrs={"rows": 4})
    )

    def __init__(self, *args, check_in, actor, **kwargs):
        super().__init__(*args, **kwargs)
        actions = []
        if check_in.review_status == CheckIn.ReviewStatus.REVIEWED:
            actions.append(("reopen", "Reopen review"))
        else:
            actions.append(("assign", "Assign or clear assignee"))
            if check_in.review_status == CheckIn.ReviewStatus.PENDING:
                actions.append(("start", "Start review"))
            if not check_in.is_urgent or actor.role == "clinical":
                actions.append(("complete", "Complete review"))
        self.fields["action"].choices = [
            ("assign", "Assign"),
            ("start", "Start"),
            ("complete", "Complete"),
            ("reopen", "Reopen"),
        ]
        self.fields["action"].widget.choices = actions
        self.fields["assigned_to"].choices = [
            ("", "No assignee"),
            *team_choices(check_in.member_id),
        ]

    def clean(self):
        data = super().clean()
        if data.get("action") in {"complete", "reopen"} and not data.get("note"):
            self.add_error("note", "Document the review outcome or reason for reopening.")
        return data


class ConcernActionForm(ActionForm):
    action = forms.ChoiceField(choices=[])
    assigned_to = forms.TypedChoiceField(coerce=UUID, empty_value=None, required=False, choices=[])
    follow_up_kind = forms.ChoiceField(required=False, choices=[])
    resolution_code = forms.ChoiceField(
        required=False,
        choices=[
            ("", "Choose when closing"),
            *[(code, code.replace("_", " ").capitalize()) for code in RESOLUTIONS],
        ],
    )
    note = forms.CharField(
        required=False, max_length=4000, widget=forms.Textarea(attrs={"rows": 4})
    )

    def __init__(self, *args, concern, actor, **kwargs):
        super().__init__(*args, **kwargs)
        if concern.status == Concern.Status.CLOSED:
            actions = [("reopen", "Reopen concern")]
        else:
            actions = [
                ("assign", "Assign follow-up"),
                ("escalate", "Escalate to clinical personnel"),
                ("follow_up", "Record follow-up"),
            ]
            if (
                concern.priority != Concern.Priority.URGENT and concern.escalated_at is None
            ) or actor.role == "clinical":
                actions.append(("close", "Close concern"))
        self.fields["action"].choices = [
            ("assign", "Assign"),
            ("escalate", "Escalate"),
            ("follow_up", "Follow up"),
            ("close", "Close"),
            ("reopen", "Reopen"),
        ]
        self.fields["action"].widget.choices = actions
        self.fields["assigned_to"].choices = [
            ("", "Choose when assigning or escalating"),
            *team_choices(concern.member_id),
        ]
        follow_up_options = [
            ("", "Choose for follow-up"),
            *[
                (value, label)
                for value, label in ConcernEvent.FollowUpKind.choices
                if value != "intervention" or actor.role == "clinical"
            ],
        ]
        self.fields["follow_up_kind"].choices = [
            ("", "Choose for follow-up"),
            *ConcernEvent.FollowUpKind.choices,
        ]
        self.fields["follow_up_kind"].widget.choices = follow_up_options

    def clean(self):
        data = super().clean()
        action = data.get("action")
        if action in {"assign", "escalate"} and not data.get("assigned_to"):
            self.add_error("assigned_to", "Choose a currently assigned recipient.")
        if action in {"escalate", "follow_up", "close", "reopen"} and not data.get("note"):
            self.add_error("note", "Document this action.")
        if action == "follow_up" and not data.get("follow_up_kind"):
            self.add_error("follow_up_kind", "Choose a follow-up type.")
        if action == "close" and not data.get("resolution_code"):
            self.add_error("resolution_code", "Choose a resolution.")
        return data


class ConversationActionForm(ActionForm):
    action = forms.ChoiceField(choices=[])
    assigned_to = forms.TypedChoiceField(coerce=UUID, empty_value=None, required=False, choices=[])
    flagged = forms.TypedChoiceField(
        coerce=lambda value: value == "true",
        choices=[("true", "Flagged"), ("false", "Not flagged")],
    )

    def __init__(self, *args, conversation, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["action"].choices = [
            ("assign", "Assign"),
            ("flag", "Flag"),
            ("resolve", "Resolve"),
            ("reopen", "Reopen"),
        ]
        self.fields["action"].widget.choices = [
            ("assign", "Assign or clear assignee"),
            ("flag", "Change flag"),
            ("resolve", "Resolve conversation")
            if conversation.status == "open"
            else ("reopen", "Reopen conversation"),
        ]
        self.fields["assigned_to"].choices = [
            ("", "No assignee"),
            *team_choices(conversation.member_id),
        ]


class ReplyForm(forms.Form):
    action_key = forms.UUIDField(widget=forms.HiddenInput)
    submission_id = forms.UUIDField(required=False, widget=forms.HiddenInput)
    body = forms.CharField(
        label="Reply", min_length=1, max_length=8000, widget=forms.Textarea(attrs={"rows": 5})
    )


class MemberFollowUpForm(ReplyForm):
    submission_id = forms.UUIDField(widget=forms.HiddenInput)
    category = forms.ChoiceField(
        choices=[
            ("general", "General Questions"),
            ("mental_health", "Mental Health Support"),
            ("therapist", "Therapist Requests"),
            ("program", "Program Assistance"),
        ]
    )
