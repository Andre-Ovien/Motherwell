from django.db import migrations

FORWARD = """
CREATE FUNCTION wellness_protect_template() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE approver_role text; approver_active boolean; approver_verified timestamptz;
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.published_at IS NOT NULL THEN
            RAISE EXCEPTION 'Published check-in templates cannot be deleted' USING ERRCODE = '23514';
        END IF;
        RETURN OLD;
    END IF;
    IF TG_OP = 'UPDATE' AND OLD.published_at IS NOT NULL THEN
        IF ROW(OLD.version, OLD.title, OLD.questions, OLD.flag_rules, OLD.published_at, OLD.approved_by_id)
           IS DISTINCT FROM
           ROW(NEW.version, NEW.title, NEW.questions, NEW.flag_rules, NEW.published_at, NEW.approved_by_id) THEN
            RAISE EXCEPTION 'Published check-in templates are immutable' USING ERRCODE = '23514';
        END IF;
    END IF;
    IF NEW.published_at IS NOT NULL AND (TG_OP = 'INSERT' OR OLD.published_at IS NULL) THEN
        SELECT role, is_active, email_verified_at INTO approver_role, approver_active, approver_verified
          FROM accounts_user WHERE id = NEW.approved_by_id;
        IF approver_role IS DISTINCT FROM 'clinical' OR approver_active IS DISTINCT FROM true OR approver_verified IS NULL THEN
            RAISE EXCEPTION 'Publication requires an active verified clinical approver' USING ERRCODE = '23514';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER wellness_protect_template
BEFORE INSERT OR UPDATE OR DELETE ON wellness_checkintemplate
FOR EACH ROW EXECUTE FUNCTION wellness_protect_template();

CREATE FUNCTION wellness_protect_checkin() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE reviewer_role text; reviewer_active boolean;
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'Check-in evidence cannot be deleted' USING ERRCODE = '23514';
    END IF;
    IF TG_OP = 'UPDATE' AND
       ROW(OLD.id, OLD.member_id, OLD.template_id, OLD.submission_id, OLD.payload_digest,
           OLD.answers_ciphertext, OLD.comment_ciphertext, OLD.support_requested,
           OLD.flagged_for_review, OLD.is_urgent, OLD.created_at)
       IS DISTINCT FROM
       ROW(NEW.id, NEW.member_id, NEW.template_id, NEW.submission_id, NEW.payload_digest,
           NEW.answers_ciphertext, NEW.comment_ciphertext, NEW.support_requested,
           NEW.flagged_for_review, NEW.is_urgent, NEW.created_at) THEN
        RAISE EXCEPTION 'Check-in evidence is immutable' USING ERRCODE = '23514';
    END IF;
    IF NEW.review_status = 'reviewed' AND NEW.is_urgent
       AND (TG_OP = 'INSERT' OR OLD.review_status IS DISTINCT FROM NEW.review_status OR OLD.reviewed_by_id IS DISTINCT FROM NEW.reviewed_by_id) THEN
        SELECT role, is_active INTO reviewer_role, reviewer_active FROM accounts_user WHERE id = NEW.reviewed_by_id;
        IF reviewer_role IS DISTINCT FROM 'clinical' OR reviewer_active IS DISTINCT FROM true THEN
            RAISE EXCEPTION 'Urgent check-ins require clinical review' USING ERRCODE = '23514';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER wellness_protect_checkin
BEFORE INSERT OR UPDATE OR DELETE ON wellness_checkin
FOR EACH ROW EXECUTE FUNCTION wellness_protect_checkin();

CREATE FUNCTION wellness_protect_review_event() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Review history is append-only' USING ERRCODE = '23514';
END;
$$;
CREATE TRIGGER wellness_protect_review_event
BEFORE UPDATE OR DELETE ON wellness_reviewevent
FOR EACH ROW EXECUTE FUNCTION wellness_protect_review_event();
"""

REVERSE = """
DROP TRIGGER wellness_protect_review_event ON wellness_reviewevent;
DROP FUNCTION wellness_protect_review_event();
DROP TRIGGER wellness_protect_checkin ON wellness_checkin;
DROP FUNCTION wellness_protect_checkin();
DROP TRIGGER wellness_protect_template ON wellness_checkintemplate;
DROP FUNCTION wellness_protect_template();
"""


class Migration(migrations.Migration):
    dependencies = [("wellness", "0001_initial")]
    operations = [migrations.RunSQL(FORWARD, REVERSE)]
