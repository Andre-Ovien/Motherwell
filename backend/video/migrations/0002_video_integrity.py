from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("video", "0001_initial")]
    operations = [
        migrations.RunSQL(
            sql="""
        CREATE FUNCTION mw_video_admission_identity() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF ROW(NEW.session_id,NEW.user_id,NEW.room_name,NEW.identity,NEW.is_host,NEW.created_at)
               IS DISTINCT FROM ROW(OLD.session_id,OLD.user_id,OLD.room_name,OLD.identity,OLD.is_host,OLD.created_at) THEN
                RAISE EXCEPTION 'Video admission identity is immutable' USING ERRCODE='55000';
            END IF;
            IF OLD.status='revoked' AND NEW.status<>'revoked' THEN
                RAISE EXCEPTION 'Revoked video access cannot be revived' USING ERRCODE='55000';
            END IF;
            IF NEW.version < OLD.version OR NEW.version>OLD.version+1 THEN
                RAISE EXCEPTION 'Invalid video admission version progression' USING ERRCODE='55000';
            END IF;
            RETURN NEW;
        END; $$;
        CREATE TRIGGER mw_video_admission_identity BEFORE UPDATE ON video_videoadmission
        FOR EACH ROW EXECUTE FUNCTION mw_video_admission_identity();

        CREATE FUNCTION mw_video_webhook_identity() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF ROW(NEW.provider_event_id,NEW.body_digest,NEW.event_type,NEW.event_at,NEW.created_at)
               IS DISTINCT FROM ROW(OLD.provider_event_id,OLD.body_digest,OLD.event_type,OLD.event_at,OLD.created_at) THEN
                RAISE EXCEPTION 'Provider event evidence is immutable' USING ERRCODE='55000';
            END IF;
            RETURN NEW;
        END; $$;
        CREATE TRIGGER mw_video_webhook_identity BEFORE UPDATE ON video_videowebhookevent
        FOR EACH ROW EXECUTE FUNCTION mw_video_webhook_identity();
        """,
            reverse_sql="""
        DROP TRIGGER mw_video_webhook_identity ON video_videowebhookevent;
        DROP FUNCTION mw_video_webhook_identity();
        DROP TRIGGER mw_video_admission_identity ON video_videoadmission;
        DROP FUNCTION mw_video_admission_identity();
        """,
        )
    ]
