from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("community_sessions", "0003_alter_registrationevent_action")]

    operations = [
        # Existing sessions and their permanent admission identities keep video
        # semantics. Only newly created sessions default to audio.
        migrations.AddField(
            model_name="communitysession",
            name="media_mode",
            field=models.CharField(
                choices=[("audio", "Audio Space"), ("video", "Video session")],
                default="video",
                max_length=5,
            ),
            preserve_default=False,
        ),
        migrations.AlterField(
            model_name="communitysession",
            name="media_mode",
            field=models.CharField(
                choices=[("audio", "Audio Space"), ("video", "Video session")],
                default="audio",
                max_length=5,
            ),
        ),
        migrations.AddConstraint(
            model_name="communitysession",
            constraint=models.CheckConstraint(
                condition=models.Q(media_mode__in=["audio", "video"]), name="cs_valid_media_mode"
            ),
        ),
        migrations.RunSQL(
            sql="""
            CREATE FUNCTION mw_cs_media_mode_guard() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                IF NEW.media_mode IS DISTINCT FROM OLD.media_mode THEN
                    RAISE EXCEPTION 'Session media mode is immutable' USING ERRCODE='55000';
                END IF;
                RETURN NEW;
            END; $$;
            CREATE TRIGGER mw_cs_media_mode_guard BEFORE UPDATE ON community_sessions_communitysession
            FOR EACH ROW EXECUTE FUNCTION mw_cs_media_mode_guard();
            """,
            reverse_sql="""
            DROP TRIGGER mw_cs_media_mode_guard ON community_sessions_communitysession;
            DROP FUNCTION mw_cs_media_mode_guard();
            """,
        ),
    ]
