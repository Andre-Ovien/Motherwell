from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("accounts", "0014_member_profile_photo")]

    operations = [
        migrations.AddField(
            model_name="user",
            name="dashboard_hidden_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
