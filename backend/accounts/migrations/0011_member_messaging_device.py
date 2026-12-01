import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0010_emailverificationchallenge"),
    ]

    operations = [
        migrations.CreateModel(
            name="MemberMessagingDevice",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("device_id", models.CharField(max_length=128)),
                ("ed25519", models.CharField(max_length=43)),
                ("curve25519", models.CharField(max_length=43)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "member",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="messaging_devices",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(
                        fields=("member", "device_id"), name="member_chat_device_once"
                    )
                ],
            },
        ),
        migrations.RunSQL(
            """
            CREATE FUNCTION mw_immutable_member_messaging_device() RETURNS trigger
            LANGUAGE plpgsql AS $$
            BEGIN
                RAISE EXCEPTION 'Messaging device attestations are immutable'
                    USING ERRCODE = '23514';
            END;
            $$;
            CREATE TRIGGER member_messaging_device_immutable
                BEFORE UPDATE ON accounts_membermessagingdevice
                FOR EACH ROW EXECUTE FUNCTION mw_immutable_member_messaging_device();
            """,
            """
            DROP TRIGGER member_messaging_device_immutable ON accounts_membermessagingdevice;
            DROP FUNCTION mw_immutable_member_messaging_device();
            """,
        ),
    ]
