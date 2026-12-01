from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("video", "0004_registration_revocation")]
    operations = [
        migrations.RunSQL(
            sql="""
        CREATE FUNCTION mw_video_guidelines_changed() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.is_current THEN
                UPDATE video_videoadmission admission
                   SET status='revoke_pending',version=version+1,
                       revocation_reason='guidelines_changed',
                       revocation_requested_at=statement_timestamp(),updated_at=statement_timestamp()
                 WHERE admission.status IN ('waiting','admit_pending','admitted')
                   AND NOT admission.is_host
                   AND NOT EXISTS (
                       SELECT 1 FROM community_guidelineacceptance receipt
                        WHERE receipt.member_id=admission.user_id AND receipt.guidelines_id=NEW.id
                          AND receipt.content_sha256=NEW.content_sha256
                   );
            END IF;
            RETURN NEW;
        END; $$;
        CREATE TRIGGER mw_video_guidelines_changed AFTER INSERT OR UPDATE OF is_current
        ON community_guidelines FOR EACH ROW EXECUTE FUNCTION mw_video_guidelines_changed();
        """,
            reverse_sql="""
        DROP TRIGGER mw_video_guidelines_changed ON community_guidelines;
        DROP FUNCTION mw_video_guidelines_changed();
        """,
        )
    ]
