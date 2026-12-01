from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("video", "0006_revocation_reenforcement")]
    operations = [
        migrations.AddField(
            model_name="videoadmission",
            name="admitted_at",
            field=models.DateTimeField(null=True),
        ),
        migrations.AddIndex(
            model_name="videoadmission",
            index=models.Index(
                fields=["user", "-created_at", "-id"],
                condition=models.Q(is_host=False),
                name="video_member_participation",
            ),
        ),
        migrations.RunSQL(
            """
            CREATE FUNCTION mw_video_participation_evidence() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                IF TG_OP='DELETE' THEN
                    RAISE EXCEPTION 'Video admission history is retained' USING ERRCODE='55000';
                END IF;
                IF (OLD.connected_at IS NOT NULL AND NEW.connected_at IS DISTINCT FROM OLD.connected_at)
                    OR (OLD.admitted_at IS NOT NULL AND NEW.admitted_at IS DISTINCT FROM OLD.admitted_at)
                    OR (OLD.revoked_at IS NOT NULL AND NEW.revoked_at IS DISTINCT FROM OLD.revoked_at) THEN
                    RAISE EXCEPTION 'Video participation evidence is immutable' USING ERRCODE='55000';
                END IF;
                IF OLD.admitted_at IS NULL AND NEW.admitted_at IS NOT NULL AND
                    (NEW.status<>'admitted' OR NEW.connected_at IS NULL) THEN
                    RAISE EXCEPTION 'Media admission requires connection evidence' USING ERRCODE='55000';
                END IF;
                RETURN NEW;
            END; $$;
            CREATE TRIGGER mw_video_participation_evidence BEFORE UPDATE OR DELETE ON video_videoadmission
            FOR EACH ROW EXECUTE FUNCTION mw_video_participation_evidence();
            """,
            """
            DROP TRIGGER mw_video_participation_evidence ON video_videoadmission;
            DROP FUNCTION mw_video_participation_evidence();
            """,
        ),
    ]
