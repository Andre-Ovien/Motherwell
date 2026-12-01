from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("video", "0003_upstream_eligibility_revocation")]
    operations = [
        migrations.RunSQL(
            sql="""
        CREATE FUNCTION mw_video_registration_changed() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF OLD.status='registered' AND NEW.status<>'registered' THEN
                UPDATE video_videoadmission
                   SET status='revoke_pending',version=version+1,
                       revocation_reason='registration_changed',
                       revocation_requested_at=statement_timestamp(),updated_at=statement_timestamp()
                 WHERE session_id=NEW.session_id AND user_id=NEW.member_id
                   AND status IN ('waiting','admit_pending','admitted');
            END IF;
            RETURN NEW;
        END; $$;
        CREATE TRIGGER mw_video_registration_changed AFTER UPDATE OF status
        ON community_sessions_sessionregistration FOR EACH ROW EXECUTE FUNCTION mw_video_registration_changed();
        """,
            reverse_sql="""
        DROP TRIGGER mw_video_registration_changed ON community_sessions_sessionregistration;
        DROP FUNCTION mw_video_registration_changed();
        """,
        )
    ]
