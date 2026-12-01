from django.db import migrations


SQL = """
CREATE FUNCTION mw_program_content_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP='DELETE' THEN
        RAISE EXCEPTION 'Program content is retained' USING ERRCODE='55000';
    END IF;
    IF NEW.version<>OLD.version+1 OR ROW(NEW.creator_id,NEW.submission_id,NEW.payload_digest,NEW.created_at)
       IS DISTINCT FROM ROW(OLD.creator_id,OLD.submission_id,OLD.payload_digest,OLD.created_at) THEN
        RAISE EXCEPTION 'Invalid program content identity or version' USING ERRCODE='55000';
    END IF;
    IF OLD.status='withdrawn' THEN
        RAISE EXCEPTION 'Withdrawn program content is immutable' USING ERRCODE='55000';
    END IF;
    IF OLD.status='published' THEN
        IF NEW.status<>'withdrawn' OR ROW(NEW.title,NEW.content_ciphertext,NEW.published_at)
           IS DISTINCT FROM ROW(OLD.title,OLD.content_ciphertext,OLD.published_at) THEN
            RAISE EXCEPTION 'Published program content cannot change' USING ERRCODE='55000';
        END IF;
        IF TG_TABLE_NAME='programs_announcement' THEN
            IF ROW(NEW.visible_from,NEW.expires_at) IS DISTINCT FROM ROW(OLD.visible_from,OLD.expires_at) THEN
                RAISE EXCEPTION 'Published announcement window cannot change' USING ERRCODE='55000';
            END IF;
        END IF;
    ELSIF OLD.status='draft' AND NEW.status NOT IN ('draft','published') THEN
        RAISE EXCEPTION 'Invalid program content transition' USING ERRCODE='55000';
    END IF;
    IF TG_TABLE_NAME='programs_programpublication' THEN
        IF NEW.revision<>OLD.revision THEN
            RAISE EXCEPTION 'Program revision identity is immutable' USING ERRCODE='55000';
        END IF;
    END IF;
    RETURN NEW;
END; $$;
CREATE TRIGGER mw_program_publication_guard BEFORE UPDATE OR DELETE ON programs_programpublication
FOR EACH ROW EXECUTE FUNCTION mw_program_content_guard();
CREATE TRIGGER mw_program_announcement_guard BEFORE UPDATE OR DELETE ON programs_announcement
FOR EACH ROW EXECUTE FUNCTION mw_program_content_guard();

CREATE FUNCTION mw_program_history_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Program content history is append only' USING ERRCODE='55000';
END; $$;
CREATE TRIGGER mw_program_publication_history_guard BEFORE UPDATE OR DELETE ON programs_publicationevent
FOR EACH ROW EXECUTE FUNCTION mw_program_history_immutable();
CREATE TRIGGER mw_program_announcement_history_guard BEFORE UPDATE OR DELETE ON programs_announcementevent
FOR EACH ROW EXECUTE FUNCTION mw_program_history_immutable();

CREATE FUNCTION mw_program_history_consistent() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE current_version integer; current_status varchar;
BEGIN
    IF TG_TABLE_NAME='programs_publicationevent' THEN
        SELECT version,status INTO current_version,current_status FROM programs_programpublication WHERE id=NEW.publication_id;
    ELSE
        SELECT version,status INTO current_version,current_status FROM programs_announcement WHERE id=NEW.announcement_id;
    END IF;
    IF NEW.version<>current_version OR NEW.to_status<>current_status THEN
        RAISE EXCEPTION 'Program history must match current content version and state' USING ERRCODE='55000';
    END IF;
    RETURN NEW;
END; $$;
CREATE TRIGGER mw_program_publication_history_consistent BEFORE INSERT ON programs_publicationevent
FOR EACH ROW EXECUTE FUNCTION mw_program_history_consistent();
CREATE TRIGGER mw_program_announcement_history_consistent BEFORE INSERT ON programs_announcementevent
FOR EACH ROW EXECUTE FUNCTION mw_program_history_consistent();
"""

REVERSE = """
DROP TRIGGER mw_program_announcement_history_consistent ON programs_announcementevent;
DROP TRIGGER mw_program_publication_history_consistent ON programs_publicationevent;
DROP FUNCTION mw_program_history_consistent();
DROP TRIGGER mw_program_announcement_history_guard ON programs_announcementevent;
DROP TRIGGER mw_program_publication_history_guard ON programs_publicationevent;
DROP FUNCTION mw_program_history_immutable();
DROP TRIGGER mw_program_announcement_guard ON programs_announcement;
DROP TRIGGER mw_program_publication_guard ON programs_programpublication;
DROP FUNCTION mw_program_content_guard();
"""


class Migration(migrations.Migration):
    dependencies = [("programs", "0001_initial")]
    operations = [migrations.RunSQL(SQL, REVERSE)]
