from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("video", "0007_participation_evidence"),
        ("community_sessions", "0004_session_media_mode"),
    ]

    operations = [
        migrations.AlterField(
            model_name="videooperation",
            name="action",
            field=models.CharField(
                max_length=12,
                choices=[
                    ("provision", "Provision room"),
                    ("enable", "Enable media"),
                    ("audio_enable", "Apply audio permissions"),
                    ("revoke", "Revoke participant"),
                    ("delete", "Delete room"),
                ],
            ),
        ),
        migrations.AddField(
            model_name="videoadmission", name="is_speaker", field=models.BooleanField(default=False)
        ),
        migrations.AddField(
            model_name="videoadmission",
            name="desired_speaker",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="videoadmission",
            name="speaker_requested",
            field=models.BooleanField(default=False),
        ),
        # Existing video admissions already allow camera + microphone. Snapshot
        # their confirmed permission without touching versions or identities.
        migrations.RunSQL(
            "UPDATE video_videoadmission SET is_speaker=(status='admitted'), desired_speaker=TRUE",
            reverse_sql=migrations.RunSQL.noop,
        ),
        migrations.RunSQL(
            sql="""
            CREATE FUNCTION mw_video_audio_role_guard() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                IF ROW(NEW.is_speaker,NEW.desired_speaker,NEW.speaker_requested)
                   IS DISTINCT FROM ROW(OLD.is_speaker,OLD.desired_speaker,OLD.speaker_requested)
                   AND NEW.version<>OLD.version+1 THEN
                    RAISE EXCEPTION 'Audio role change requires a version advance' USING ERRCODE='55000';
                END IF;
                IF NEW.is_speaker IS DISTINCT FROM OLD.is_speaker AND NOT (
                    OLD.status='admit_pending' AND NEW.status='admitted'
                    AND NEW.is_speaker=OLD.desired_speaker
                ) THEN
                    RAISE EXCEPTION 'Speaker permission requires provider acknowledgment' USING ERRCODE='55000';
                END IF;
                IF NEW.desired_speaker IS DISTINCT FROM OLD.desired_speaker AND NOT (
                    OLD.status IN ('waiting','admitted') AND NEW.status='admit_pending'
                ) THEN
                    RAISE EXCEPTION 'Speaker decision requires queued enforcement' USING ERRCODE='55000';
                END IF;
                IF NEW.speaker_requested AND NOT OLD.speaker_requested AND NOT (
                    NEW.status='admitted' AND NOT NEW.is_host AND NOT NEW.is_speaker
                    AND EXISTS (SELECT 1 FROM community_sessions_communitysession s
                        WHERE s.id=NEW.session_id AND s.media_mode='audio')
                ) THEN
                    RAISE EXCEPTION 'Only admitted audio listeners may request to speak' USING ERRCODE='55000';
                END IF;
                RETURN NEW;
            END; $$;
            CREATE TRIGGER mw_video_audio_role_guard BEFORE UPDATE ON video_videoadmission
            FOR EACH ROW EXECUTE FUNCTION mw_video_audio_role_guard();
            """,
            reverse_sql="""
            DROP TRIGGER mw_video_audio_role_guard ON video_videoadmission;
            DROP FUNCTION mw_video_audio_role_guard();
            """,
        ),
    ]
