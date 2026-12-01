from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("video", "0010_care_call")]

    operations = [
        migrations.RunSQL(
            sql="DROP TRIGGER mw_video_guidelines_changed ON community_guidelines;",
            reverse_sql="""
                CREATE TRIGGER mw_video_guidelines_changed
                AFTER INSERT OR UPDATE OF is_current ON community_guidelines
                FOR EACH ROW EXECUTE FUNCTION mw_video_guidelines_changed();
            """,
        )
    ]
