from django.db import migrations


FORWARD = """
CREATE FUNCTION crisis_protect_concern() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    source_member uuid;
    source_conversation uuid;
    source_sender uuid;
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'Concern evidence cannot be deleted' USING ERRCODE = '23514';
    END IF;
    IF TG_OP = 'UPDATE' THEN
        IF ROW(OLD.id, OLD.member_id, OLD.origin, OLD.source_checkin_id,
               OLD.source_message_id, OLD.source_conversation_id, OLD.submission_id,
               OLD.payload_digest, OLD.report_ciphertext, OLD.priority, OLD.created_at)
           IS DISTINCT FROM
           ROW(NEW.id, NEW.member_id, NEW.origin, NEW.source_checkin_id,
               NEW.source_message_id, NEW.source_conversation_id, NEW.submission_id,
               NEW.payload_digest, NEW.report_ciphertext, NEW.priority, NEW.created_at) THEN
            RAISE EXCEPTION 'Concern source evidence is immutable' USING ERRCODE = '23514';
        END IF;
        IF OLD.escalated_at IS NOT NULL AND OLD.escalated_at IS DISTINCT FROM NEW.escalated_at THEN
            RAISE EXCEPTION 'Escalation history cannot be cleared' USING ERRCODE = '23514';
        END IF;
        IF NEW.version <> OLD.version + 1 THEN
            RAISE EXCEPTION 'Concern updates must advance the version' USING ERRCODE = '23514';
        END IF;
    ELSE
        IF NEW.version <> 1 OR NEW.status <> 'new' THEN
            RAISE EXCEPTION 'Concerns start in the new state' USING ERRCODE = '23514';
        END IF;
        IF NEW.origin = 'check_in' THEN
            SELECT member_id INTO source_member FROM wellness_checkin WHERE id = NEW.source_checkin_id;
            IF source_member IS DISTINCT FROM NEW.member_id THEN
                RAISE EXCEPTION 'Check-in source owner must match the concern' USING ERRCODE = '23514';
            END IF;
        ELSIF NEW.origin = 'message' THEN
            SELECT m.conversation_id, m.sender_id, c.member_id
              INTO source_conversation, source_sender, source_member
              FROM messaging_message m JOIN messaging_conversation c ON c.id = m.conversation_id
             WHERE m.id = NEW.source_message_id;
            IF source_conversation IS DISTINCT FROM NEW.source_conversation_id
               OR source_member IS DISTINCT FROM NEW.member_id
               OR source_sender IS DISTINCT FROM NEW.member_id THEN
                RAISE EXCEPTION 'Message source owner must match the concern' USING ERRCODE = '23514';
            END IF;
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER crisis_protect_concern
BEFORE INSERT OR UPDATE OR DELETE ON crisis_concern
FOR EACH ROW EXECUTE FUNCTION crisis_protect_concern();

CREATE FUNCTION crisis_protect_event() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Concern history is append-only' USING ERRCODE = '23514';
END;
$$;

CREATE TRIGGER crisis_protect_event
BEFORE UPDATE OR DELETE ON crisis_concernevent
FOR EACH ROW EXECUTE FUNCTION crisis_protect_event();

CREATE FUNCTION crisis_validate_event() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    current_concern crisis_concern%ROWTYPE;
    actor_role text;
    message_member uuid;
    message_conversation uuid;
BEGIN
    SELECT * INTO current_concern FROM crisis_concern WHERE id = NEW.concern_id;
    SELECT role INTO actor_role FROM accounts_user WHERE id = NEW.actor_id;
    IF NEW.version IS DISTINCT FROM current_concern.version
       OR NEW.to_status IS DISTINCT FROM current_concern.status
       OR NEW.assigned_to_id IS DISTINCT FROM current_concern.assigned_to_id THEN
        RAISE EXCEPTION 'History must match the concern version' USING ERRCODE = '23514';
    END IF;
    IF NEW.action = 'close'
       AND (current_concern.priority = 'urgent' OR current_concern.escalated_at IS NOT NULL)
       AND actor_role IS DISTINCT FROM 'clinical' THEN
        RAISE EXCEPTION 'Clinical personnel must close urgent or escalated concerns'
            USING ERRCODE = '23514';
    END IF;
    IF NEW.action IN ('escalate', 'follow_up', 'close', 'reopen') AND NEW.note_ciphertext = '' THEN
        RAISE EXCEPTION 'Evidence is required for this action' USING ERRCODE = '23514';
    END IF;
    IF NEW.follow_up_kind = 'intervention' AND actor_role IS DISTINCT FROM 'clinical' THEN
        RAISE EXCEPTION 'Clinical personnel must record interventions' USING ERRCODE = '23514';
    END IF;
    IF NEW.related_message_id IS NOT NULL THEN
        SELECT conversation_id, sender_id INTO message_conversation, message_member
          FROM messaging_message WHERE id = NEW.related_message_id;
        IF NEW.action NOT IN ('created', 'source_update')
           OR message_conversation IS DISTINCT FROM current_concern.source_conversation_id
           OR message_member IS DISTINCT FROM current_concern.member_id THEN
            RAISE EXCEPTION 'Concern source event must reference the member conversation'
                USING ERRCODE = '23514';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER crisis_validate_event
BEFORE INSERT ON crisis_concernevent
FOR EACH ROW EXECUTE FUNCTION crisis_validate_event();
"""

REVERSE = """
DROP TRIGGER crisis_validate_event ON crisis_concernevent;
DROP FUNCTION crisis_validate_event();
DROP TRIGGER crisis_protect_event ON crisis_concernevent;
DROP FUNCTION crisis_protect_event();
DROP TRIGGER crisis_protect_concern ON crisis_concern;
DROP FUNCTION crisis_protect_concern();
"""


class Migration(migrations.Migration):
    dependencies = [("crisis", "0001_initial")]
    operations = [migrations.RunSQL(FORWARD, REVERSE)]
