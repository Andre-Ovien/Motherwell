from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("community_sessions", "0001_initial")]
    operations = [
        migrations.RunSQL(
            sql="""
        CREATE FUNCTION mw_cs_state_guard() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP='DELETE' THEN
                RAISE EXCEPTION 'Session records are retained' USING ERRCODE='55000';
            END IF;
            IF NEW.version <> OLD.version+1 OR ROW(NEW.creator_id,NEW.submission_id,NEW.payload_digest,NEW.created_at)
               IS DISTINCT FROM ROW(OLD.creator_id,OLD.submission_id,OLD.payload_digest,OLD.created_at) THEN
                RAISE EXCEPTION 'Invalid session version or original identity' USING ERRCODE='55000';
            END IF;
            IF OLD.status IN ('completed','cancelled') THEN
                RAISE EXCEPTION 'Ended sessions are retained unchanged' USING ERRCODE='55000';
            END IF;
            IF OLD.status='live' AND ROW(NEW.title,NEW.description_ciphertext,NEW.starts_at,NEW.ends_at,NEW.display_timezone,NEW.max_members)
               IS DISTINCT FROM ROW(OLD.title,OLD.description_ciphertext,OLD.starts_at,OLD.ends_at,OLD.display_timezone,OLD.max_members) THEN
                RAISE EXCEPTION 'Live schedule fields cannot change' USING ERRCODE='55000';
            END IF;
            IF (OLD.status='draft' AND NEW.status NOT IN ('draft','scheduled','cancelled'))
               OR (OLD.status='scheduled' AND NEW.status NOT IN ('scheduled','live','completed','cancelled'))
               OR (OLD.status='live' AND NEW.status NOT IN ('live','completed','cancelled')) THEN
                RAISE EXCEPTION 'Invalid session transition' USING ERRCODE='55000';
            END IF;
            RETURN NEW;
        END; $$;
        CREATE TRIGGER mw_cs_state_guard BEFORE UPDATE OR DELETE ON community_sessions_communitysession
        FOR EACH ROW EXECUTE FUNCTION mw_cs_state_guard();

        CREATE FUNCTION mw_cs_registration_guard() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP='DELETE' THEN
                RAISE EXCEPTION 'Session registration records are retained' USING ERRCODE='55000';
            END IF;
            IF NEW.version<>OLD.version+1 OR ROW(NEW.session_id,NEW.member_id,NEW.created_at)
               IS DISTINCT FROM ROW(OLD.session_id,OLD.member_id,OLD.created_at) THEN
                RAISE EXCEPTION 'Invalid registration version or original owner' USING ERRCODE='55000';
            END IF;
            IF OLD.status='removed' AND NEW.status<>'cancelled' THEN
                RAISE EXCEPTION 'Removed members need explicit reinstatement' USING ERRCODE='55000';
            END IF;
            RETURN NEW;
        END; $$;
        CREATE TRIGGER mw_cs_registration_guard BEFORE UPDATE OR DELETE ON community_sessions_sessionregistration
        FOR EACH ROW EXECUTE FUNCTION mw_cs_registration_guard();

        CREATE FUNCTION mw_cs_history_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'Session history is append only' USING ERRCODE='55000';
        END; $$;
        CREATE TRIGGER mw_cs_session_history_immutable BEFORE UPDATE OR DELETE ON community_sessions_sessionevent
        FOR EACH ROW EXECUTE FUNCTION mw_cs_history_immutable();
        CREATE TRIGGER mw_cs_registration_history_immutable BEFORE UPDATE OR DELETE ON community_sessions_registrationevent
        FOR EACH ROW EXECUTE FUNCTION mw_cs_history_immutable();

        CREATE FUNCTION mw_cs_event_consistent() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE current_version integer; current_status varchar;
        BEGIN
            IF TG_TABLE_NAME='community_sessions_sessionevent' THEN
                SELECT version,status INTO current_version,current_status FROM community_sessions_communitysession WHERE id=NEW.session_id;
            ELSE
                SELECT version,status INTO current_version,current_status FROM community_sessions_sessionregistration WHERE id=NEW.registration_id;
            END IF;
            IF NEW.version<>current_version OR NEW.to_status<>current_status THEN
                RAISE EXCEPTION 'Session history must match current version and state' USING ERRCODE='55000';
            END IF;
            RETURN NEW;
        END; $$;
        CREATE TRIGGER mw_cs_session_event_consistent BEFORE INSERT ON community_sessions_sessionevent
        FOR EACH ROW EXECUTE FUNCTION mw_cs_event_consistent();
        CREATE TRIGGER mw_cs_registration_event_consistent BEFORE INSERT ON community_sessions_registrationevent
        FOR EACH ROW EXECUTE FUNCTION mw_cs_event_consistent();
        """,
            reverse_sql="""
        DROP TRIGGER mw_cs_registration_event_consistent ON community_sessions_registrationevent;
        DROP TRIGGER mw_cs_session_event_consistent ON community_sessions_sessionevent;
        DROP FUNCTION mw_cs_event_consistent();
        DROP TRIGGER mw_cs_registration_history_immutable ON community_sessions_registrationevent;
        DROP TRIGGER mw_cs_session_history_immutable ON community_sessions_sessionevent;
        DROP FUNCTION mw_cs_history_immutable();
        DROP TRIGGER mw_cs_registration_guard ON community_sessions_sessionregistration;
        DROP FUNCTION mw_cs_registration_guard();
        DROP TRIGGER mw_cs_state_guard ON community_sessions_communitysession;
        DROP FUNCTION mw_cs_state_guard();
        """,
        )
    ]
