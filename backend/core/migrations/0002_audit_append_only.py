from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("core", "0001_initial")]
    operations = [
        migrations.RunSQL(
            sql="""
            CREATE FUNCTION motherwell_audit_immutable() RETURNS trigger
            LANGUAGE plpgsql AS $$
            BEGIN
                RAISE EXCEPTION 'Audit records are append only' USING ERRCODE = '55000';
            END;
            $$;
            CREATE TRIGGER motherwell_audit_immutable
            BEFORE UPDATE OR DELETE ON core_auditevent
            FOR EACH ROW EXECUTE FUNCTION motherwell_audit_immutable();
            """,
            reverse_sql="""
            DROP TRIGGER motherwell_audit_immutable ON core_auditevent;
            DROP FUNCTION motherwell_audit_immutable();
            """,
        ),
    ]
