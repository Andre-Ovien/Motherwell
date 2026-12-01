from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("messaging", "0005_assigned_care_team_transcript")]

    operations = [
        migrations.AddField(
            model_name="careteamtranscriptentry",
            name="care_provider_id",
            field=models.UUIDField(blank=True, null=True),
        ),
        migrations.AddIndex(
            model_name="careteamtranscriptentry",
            index=models.Index(
                fields=["member", "care_provider_id", "-sent_at", "-event_id"],
                name="care_history_by_provider",
                condition=models.Q(care_provider_id__isnull=False),
            ),
        ),
    ]
