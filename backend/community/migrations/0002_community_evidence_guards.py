from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("community", "0001_initial")]
    operations = [
        migrations.RunSQL(
            sql="""
        CREATE FUNCTION mw_community_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN RAISE EXCEPTION 'Community evidence is append only' USING ERRCODE='55000'; END; $$;
        CREATE TRIGGER mw_community_event_immutable BEFORE UPDATE OR DELETE ON community_communityevent
        FOR EACH ROW EXECUTE FUNCTION mw_community_append_only();
        CREATE TRIGGER mw_community_acceptance_immutable BEFORE UPDATE OR DELETE ON community_guidelineacceptance
        FOR EACH ROW EXECUTE FUNCTION mw_community_append_only();

        CREATE FUNCTION mw_community_content_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP='DELETE' THEN
                RAISE EXCEPTION 'Community evidence cannot be deleted' USING ERRCODE='55000';
            END IF;
            IF (to_jsonb(OLD)-ARRAY['status','version','updated_at']) IS DISTINCT FROM
               (to_jsonb(NEW)-ARRAY['status','version','updated_at']) THEN
                RAISE EXCEPTION 'Original community content is immutable' USING ERRCODE='55000';
            END IF;
            IF NEW.version<>OLD.version+1 OR NEW.status=OLD.status THEN
                RAISE EXCEPTION 'Content moderation must advance state and version' USING ERRCODE='55000';
            END IF;
            RETURN NEW;
        END; $$;
        CREATE TRIGGER mw_community_post_immutable BEFORE UPDATE OR DELETE ON community_communitypost
        FOR EACH ROW EXECUTE FUNCTION mw_community_content_immutable();
        CREATE TRIGGER mw_community_comment_immutable BEFORE UPDATE OR DELETE ON community_communitycomment
        FOR EACH ROW EXECUTE FUNCTION mw_community_content_immutable();

        CREATE FUNCTION mw_community_report_evidence() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP='DELETE' THEN RAISE EXCEPTION 'Report evidence cannot be deleted' USING ERRCODE='55000'; END IF;
            IF (to_jsonb(OLD)-ARRAY['status','version','resolved_at','updated_at']) IS DISTINCT FROM
               (to_jsonb(NEW)-ARRAY['status','version','resolved_at','updated_at']) THEN
                RAISE EXCEPTION 'Report source evidence is immutable' USING ERRCODE='55000';
            END IF;
            IF NEW.version<>OLD.version+1 OR NEW.status=OLD.status THEN
                RAISE EXCEPTION 'Report review must advance state and version' USING ERRCODE='55000';
            END IF;
            RETURN NEW;
        END; $$;
        CREATE TRIGGER mw_community_report_evidence BEFORE UPDATE OR DELETE ON community_communityreport
        FOR EACH ROW EXECUTE FUNCTION mw_community_report_evidence();

        CREATE FUNCTION mw_community_guidelines_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP='DELETE' THEN RAISE EXCEPTION 'Published guidelines cannot be deleted' USING ERRCODE='55000'; END IF;
            IF (to_jsonb(OLD)-ARRAY['is_current','updated_at']) IS DISTINCT FROM
               (to_jsonb(NEW)-ARRAY['is_current','updated_at']) THEN
                RAISE EXCEPTION 'Published guidelines are immutable' USING ERRCODE='55000';
            END IF;
            IF NEW.is_current AND EXISTS(SELECT 1 FROM community_guidelines WHERE version>NEW.version) THEN
                RAISE EXCEPTION 'An older guideline version cannot be reactivated' USING ERRCODE='55000';
            END IF;
            RETURN NEW;
        END; $$;
        CREATE TRIGGER mw_community_guidelines_immutable BEFORE UPDATE OR DELETE ON community_guidelines
        FOR EACH ROW EXECUTE FUNCTION mw_community_guidelines_immutable();

        CREATE FUNCTION mw_community_acceptance_source() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NOT EXISTS(SELECT 1 FROM community_guidelines WHERE id=NEW.guidelines_id AND content_sha256=NEW.content_sha256 AND is_current) THEN
                RAISE EXCEPTION 'Acceptance must reference current exact guidelines' USING ERRCODE='55000';
            END IF;
            RETURN NEW;
        END; $$;
        CREATE TRIGGER mw_community_acceptance_source BEFORE INSERT ON community_guidelineacceptance
        FOR EACH ROW EXECUTE FUNCTION mw_community_acceptance_source();

        CREATE FUNCTION mw_community_versioned_state() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP='DELETE' THEN RAISE EXCEPTION 'Community state uses history-preserving updates' USING ERRCODE='55000'; END IF;
            IF (to_jsonb(OLD)-ARRAY['display_name','is_active','is_suspended','suspended_until','version','updated_at']) IS DISTINCT FROM
               (to_jsonb(NEW)-ARRAY['display_name','is_active','is_suspended','suspended_until','version','updated_at'])
               OR NEW.version<>OLD.version+1 THEN
                RAISE EXCEPTION 'Community state updates must advance version' USING ERRCODE='55000';
            END IF;
            RETURN NEW;
        END; $$;
        CREATE TRIGGER mw_community_profile_version BEFORE UPDATE OR DELETE ON community_communityprofile
        FOR EACH ROW EXECUTE FUNCTION mw_community_versioned_state();
        CREATE TRIGGER mw_community_block_version BEFORE UPDATE OR DELETE ON community_communityblock
        FOR EACH ROW EXECUTE FUNCTION mw_community_versioned_state();
        CREATE TRIGGER mw_community_restriction_version BEFORE UPDATE OR DELETE ON community_communityrestriction
        FOR EACH ROW EXECUTE FUNCTION mw_community_versioned_state();
        CREATE TRIGGER mw_community_moderator_version BEFORE UPDATE OR DELETE ON community_communitymoderator
        FOR EACH ROW EXECUTE FUNCTION mw_community_versioned_state();
        """,
            reverse_sql="""
        DROP TRIGGER mw_community_moderator_version ON community_communitymoderator;
        DROP TRIGGER mw_community_restriction_version ON community_communityrestriction;
        DROP TRIGGER mw_community_block_version ON community_communityblock;
        DROP TRIGGER mw_community_profile_version ON community_communityprofile;
        DROP FUNCTION mw_community_versioned_state();
        DROP TRIGGER mw_community_acceptance_source ON community_guidelineacceptance;
        DROP FUNCTION mw_community_acceptance_source();
        DROP TRIGGER mw_community_guidelines_immutable ON community_guidelines;
        DROP FUNCTION mw_community_guidelines_immutable();
        DROP TRIGGER mw_community_report_evidence ON community_communityreport;
        DROP FUNCTION mw_community_report_evidence();
        DROP TRIGGER mw_community_comment_immutable ON community_communitycomment;
        DROP TRIGGER mw_community_post_immutable ON community_communitypost;
        DROP FUNCTION mw_community_content_immutable();
        DROP TRIGGER mw_community_acceptance_immutable ON community_guidelineacceptance;
        DROP TRIGGER mw_community_event_immutable ON community_communityevent;
        DROP FUNCTION mw_community_append_only();
        """,
        )
    ]
