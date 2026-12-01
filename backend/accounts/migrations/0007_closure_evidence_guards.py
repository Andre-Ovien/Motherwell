from django.db import migrations

FORWARD_SQL = """
CREATE FUNCTION mw_accounts_closure_guard()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'Closure requests are retained evidence';
    ELSIF TG_OP = 'INSERT' THEN
        IF NEW.status <> 'submitted' OR NEW.version <> 0
           OR NOT EXISTS (SELECT 1 FROM accounts_user WHERE id = NEW.member_id AND role = 'member') THEN
            RAISE EXCEPTION 'Invalid initial closure request';
        END IF;
    ELSE
        IF ROW(NEW.id, NEW.member_id, NEW.submission_id, NEW.payload_digest,
               NEW.reason_ciphertext, NEW.created_at)
           IS DISTINCT FROM
           ROW(OLD.id, OLD.member_id, OLD.submission_id, OLD.payload_digest,
               OLD.reason_ciphertext, OLD.created_at) THEN
            RAISE EXCEPTION 'Closure request evidence is immutable';
        END IF;
        IF NEW.version <> OLD.version + 1
           OR NOT ((OLD.status = 'submitted' AND NEW.status IN ('in_review', 'closed_retained', 'declined'))
                   OR (OLD.status = 'in_review' AND NEW.status IN ('closed_retained', 'declined'))) THEN
            RAISE EXCEPTION 'Invalid closure request transition';
        END IF;
        IF NEW.status = 'closed_retained'
           AND EXISTS (SELECT 1 FROM accounts_user WHERE id = NEW.member_id AND is_active) THEN
            RAISE EXCEPTION 'A closed account must be disabled';
        END IF;
        IF NEW.decided_by_id IS NOT NULL
           AND NOT EXISTS (SELECT 1 FROM accounts_user
                           WHERE id = NEW.decided_by_id AND role = 'admin'
                             AND is_active AND email_verified_at IS NOT NULL) THEN
            RAISE EXCEPTION 'Closure decisions require an eligible administrator';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER mw_accounts_closure_guard BEFORE INSERT OR UPDATE OR DELETE
ON accounts_accountclosurerequest FOR EACH ROW EXECUTE FUNCTION mw_accounts_closure_guard();

CREATE FUNCTION mw_accounts_closure_event_guard()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE r accounts_accountclosurerequest;
BEGIN
    IF TG_OP <> 'INSERT' THEN
        RAISE EXCEPTION 'Closure history is append only';
    END IF;
    SELECT * INTO r FROM accounts_accountclosurerequest WHERE id = NEW.request_id;
    IF r.id IS NULL OR r.version <> NEW.version OR r.status <> NEW.to_status THEN
        RAISE EXCEPTION 'Closure history must match the request version';
    END IF;
    IF NEW.action = 'submitted' THEN
        IF NEW.version <> 0 OR NEW.from_status <> '' OR NEW.to_status <> 'submitted'
           OR NEW.actor_id <> r.member_id THEN
            RAISE EXCEPTION 'Invalid closure submission event';
        END IF;
    ELSE
        IF NOT EXISTS (SELECT 1 FROM accounts_user WHERE id = NEW.actor_id
                       AND role = 'admin' AND is_active AND email_verified_at IS NOT NULL)
           OR NOT ((NEW.action = 'start_review' AND NEW.from_status = 'submitted'
                    AND NEW.to_status = 'in_review')
                   OR (NEW.action = 'close_retained' AND NEW.from_status IN ('submitted', 'in_review')
                       AND NEW.to_status = 'closed_retained' AND r.decided_by_id = NEW.actor_id)
                   OR (NEW.action = 'decline' AND NEW.from_status IN ('submitted', 'in_review')
                       AND NEW.to_status = 'declined' AND r.decided_by_id = NEW.actor_id)) THEN
            RAISE EXCEPTION 'Invalid closure review event';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER mw_accounts_closure_event_guard BEFORE INSERT OR UPDATE OR DELETE
ON accounts_accountclosureevent FOR EACH ROW EXECUTE FUNCTION mw_accounts_closure_event_guard();

CREATE FUNCTION mw_accounts_closed_reactivation_guard()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT OLD.is_active AND NEW.is_active
       AND EXISTS (SELECT 1 FROM accounts_accountclosurerequest
                   WHERE member_id = NEW.id AND status = 'closed_retained') THEN
        RAISE EXCEPTION 'Closed accounts require a separately reviewed reopening process';
    END IF;
    RETURN NEW;
END;
$$;
CREATE TRIGGER mw_accounts_closed_reactivation_guard BEFORE UPDATE OF is_active
ON accounts_user FOR EACH ROW EXECUTE FUNCTION mw_accounts_closed_reactivation_guard();
"""

REVERSE_SQL = """
DROP TRIGGER IF EXISTS mw_accounts_closed_reactivation_guard ON accounts_user;
DROP FUNCTION IF EXISTS mw_accounts_closed_reactivation_guard();
DROP TRIGGER IF EXISTS mw_accounts_closure_event_guard ON accounts_accountclosureevent;
DROP FUNCTION IF EXISTS mw_accounts_closure_event_guard();
DROP TRIGGER IF EXISTS mw_accounts_closure_guard ON accounts_accountclosurerequest;
DROP FUNCTION IF EXISTS mw_accounts_closure_guard();
"""


class Migration(migrations.Migration):
    dependencies = [("accounts", "0006_account_closure_requests")]
    operations = [migrations.RunSQL(FORWARD_SQL, REVERSE_SQL)]
