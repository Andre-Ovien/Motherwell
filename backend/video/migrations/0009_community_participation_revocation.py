from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("video", "0008_audio_roles"),
        ("community", "0003_communityparticipation"),
    ]

    operations = [
        migrations.RunSQL(
            """
            CREATE FUNCTION mw_video_community_participation_changed()
            RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                IF NOT NEW.is_active THEN
                    PERFORM mw_video_revoke_user_access(NEW.user_id,'community_left');
                END IF;
                RETURN NEW;
            END; $$;
            CREATE TRIGGER mw_video_community_participation_changed
            AFTER INSERT OR UPDATE OF is_active ON community_communityparticipation
            FOR EACH ROW EXECUTE FUNCTION mw_video_community_participation_changed();
            """,
            reverse_sql="""
            DROP TRIGGER mw_video_community_participation_changed ON community_communityparticipation;
            DROP FUNCTION mw_video_community_participation_changed();
            """,
        ),
    ]
