from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("messaging", "0001_initial")]
    operations = [
        migrations.RunSQL(
            sql="""
        CREATE FUNCTION mw_message_evidence_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Message evidence is append only' USING ERRCODE='55000';
        END; $$;
        CREATE TRIGGER mw_message_evidence_immutable BEFORE UPDATE OR DELETE
        ON messaging_message FOR EACH ROW EXECUTE FUNCTION mw_message_evidence_immutable();
        """,
            reverse_sql="""
        DROP TRIGGER mw_message_evidence_immutable ON messaging_message;
        DROP FUNCTION mw_message_evidence_immutable();
        """,
        )
    ]
