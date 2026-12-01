from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("support_resources", "0001_initial")]
    operations = [
        migrations.RunSQL(
            sql="""
        CREATE FUNCTION mw_support_publication_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'DELETE' THEN
                IF OLD.published_at IS NOT NULL THEN
                    RAISE EXCEPTION 'Published resource versions are immutable' USING ERRCODE='55000';
                END IF;
                RETURN OLD;
            END IF;
            IF OLD.published_at IS NOT NULL AND
               (to_jsonb(OLD) - ARRAY['is_current','updated_at']) IS DISTINCT FROM
               (to_jsonb(NEW) - ARRAY['is_current','updated_at']) THEN
                RAISE EXCEPTION 'Published resource versions are immutable' USING ERRCODE='55000';
            END IF;
            IF NEW.is_current AND EXISTS (
                SELECT 1 FROM support_resources_resourcepublication p
                 WHERE p.country=NEW.country AND p.published_at IS NOT NULL AND p.version>NEW.version
            ) THEN
                RAISE EXCEPTION 'Older resource versions cannot be reactivated' USING ERRCODE='55000';
            END IF;
            RETURN NEW;
        END; $$;
        CREATE TRIGGER mw_support_publication_immutable BEFORE UPDATE OR DELETE
        ON support_resources_resourcepublication FOR EACH ROW EXECUTE FUNCTION mw_support_publication_immutable();

        CREATE FUNCTION mw_support_resource_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE parent_uuid uuid;
                new_parent_uuid uuid;
                parent_record record;
        BEGIN
            IF TG_OP = 'INSERT' THEN parent_uuid=NEW.publication_id;
            ELSE parent_uuid=OLD.publication_id; END IF;
            IF TG_OP='UPDATE' THEN new_parent_uuid=NEW.publication_id; END IF;
            FOR parent_record IN
                SELECT id, published_at FROM support_resources_resourcepublication
                 WHERE id IN (parent_uuid,new_parent_uuid) ORDER BY id FOR SHARE
            LOOP
                IF parent_record.published_at IS NOT NULL THEN
                    RAISE EXCEPTION 'Published resource entries are immutable' USING ERRCODE='55000';
                END IF;
            END LOOP;
            IF TG_OP='DELETE' THEN RETURN OLD; END IF;
            RETURN NEW;
        END; $$;
        CREATE TRIGGER mw_support_resource_immutable BEFORE INSERT OR UPDATE OR DELETE
        ON support_resources_supportresource FOR EACH ROW EXECUTE FUNCTION mw_support_resource_immutable();
        """,
            reverse_sql="""
        DROP TRIGGER mw_support_resource_immutable ON support_resources_supportresource;
        DROP FUNCTION mw_support_resource_immutable();
        DROP TRIGGER mw_support_publication_immutable ON support_resources_resourcepublication;
        DROP FUNCTION mw_support_publication_immutable();
        """,
        )
    ]
