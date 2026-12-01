from django.db import migrations


FORWARD = """
CREATE FUNCTION enrollment_protect_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Evidence records are append-only' USING ERRCODE = '23514';
END;
$$;

CREATE TRIGGER protect_consent_receipt_changes
BEFORE UPDATE OR DELETE ON enrollment_consentreceipt
FOR EACH ROW EXECUTE FUNCTION enrollment_protect_append_only();

CREATE TRIGGER protect_enrollment_history_changes
BEFORE UPDATE OR DELETE ON enrollment_enrollmenttransition
FOR EACH ROW EXECUTE FUNCTION enrollment_protect_append_only();

CREATE FUNCTION enrollment_validate_receipt() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    expected_hash text;
    publication timestamptz;
BEGIN
    SELECT content_sha256, published_at INTO expected_hash, publication
      FROM enrollment_consentdocument WHERE id = NEW.document_id;
    IF publication IS NULL OR expected_hash IS DISTINCT FROM NEW.document_sha256
       OR NEW.signature_ciphertext = '' THEN
        RAISE EXCEPTION 'Consent evidence requires the exact published document'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER validate_consent_receipt_insert
BEFORE INSERT ON enrollment_consentreceipt
FOR EACH ROW EXECUTE FUNCTION enrollment_validate_receipt();

CREATE FUNCTION enrollment_protect_published_consent() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.published_at IS NOT NULL THEN
        IF TG_OP = 'DELETE' THEN
            RAISE EXCEPTION 'Published consent versions cannot be deleted'
                USING ERRCODE = '23514';
        END IF;
        IF ROW(OLD.document_key, OLD.version, OLD.title, OLD.content, OLD.content_sha256,
               OLD.is_required, OLD.published_at)
           IS DISTINCT FROM
           ROW(NEW.document_key, NEW.version, NEW.title, NEW.content, NEW.content_sha256,
               NEW.is_required, NEW.published_at) THEN
            RAISE EXCEPTION 'Published consent versions are immutable'
                USING ERRCODE = '23514';
        END IF;
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER protect_published_consent_changes
BEFORE UPDATE OR DELETE ON enrollment_consentdocument
FOR EACH ROW EXECUTE FUNCTION enrollment_protect_published_consent();

CREATE FUNCTION enrollment_protect_published_questionnaire() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.published_at IS NOT NULL THEN
        IF TG_OP = 'DELETE' THEN
            RAISE EXCEPTION 'Published questionnaires cannot be deleted'
                USING ERRCODE = '23514';
        END IF;
        IF ROW(OLD.version, OLD.title, OLD.questions, OLD.published_at)
           IS DISTINCT FROM ROW(NEW.version, NEW.title, NEW.questions, NEW.published_at) THEN
            RAISE EXCEPTION 'Published questionnaires are immutable'
                USING ERRCODE = '23514';
        END IF;
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER protect_published_questionnaire_changes
BEFORE UPDATE OR DELETE ON enrollment_enrollmentquestionnaire
FOR EACH ROW EXECUTE FUNCTION enrollment_protect_published_questionnaire();
"""

REVERSE = """
DROP TRIGGER protect_published_questionnaire_changes ON enrollment_enrollmentquestionnaire;
DROP FUNCTION enrollment_protect_published_questionnaire();
DROP TRIGGER protect_published_consent_changes ON enrollment_consentdocument;
DROP FUNCTION enrollment_protect_published_consent();
DROP TRIGGER validate_consent_receipt_insert ON enrollment_consentreceipt;
DROP FUNCTION enrollment_validate_receipt();
DROP TRIGGER protect_enrollment_history_changes ON enrollment_enrollmenttransition;
DROP TRIGGER protect_consent_receipt_changes ON enrollment_consentreceipt;
DROP FUNCTION enrollment_protect_append_only();
"""


class Migration(migrations.Migration):
    dependencies = [("enrollment", "0001_initial")]
    operations = [migrations.RunSQL(FORWARD, REVERSE)]
