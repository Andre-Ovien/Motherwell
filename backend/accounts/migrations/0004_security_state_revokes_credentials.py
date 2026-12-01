from django.db import migrations


FORWARD_SQL = """
CREATE FUNCTION mw_accounts_revoke_credentials(account_uuid uuid)
RETURNS void LANGUAGE sql AS $$
    UPDATE accounts_authsession
       SET revoked_at = statement_timestamp(), updated_at = statement_timestamp()
     WHERE user_id = account_uuid AND revoked_at IS NULL;
    UPDATE accounts_mfachallenge
       SET consumed_at = statement_timestamp(), updated_at = statement_timestamp()
     WHERE user_id = account_uuid AND consumed_at IS NULL;
$$;

CREATE FUNCTION mw_accounts_user_security_changed()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF ROW(OLD.password, OLD.role, OLD.is_active, OLD.email,
           OLD.email_verified_at, OLD.is_staff, OLD.is_superuser)
       IS DISTINCT FROM
       ROW(NEW.password, NEW.role, NEW.is_active, NEW.email,
           NEW.email_verified_at, NEW.is_staff, NEW.is_superuser) THEN
        PERFORM mw_accounts_revoke_credentials(NEW.id);
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER mw_accounts_user_security_changed
AFTER UPDATE OF password, role, is_active, email, email_verified_at, is_staff, is_superuser
ON accounts_user
FOR EACH ROW EXECUTE FUNCTION mw_accounts_user_security_changed();

CREATE FUNCTION mw_accounts_mfa_security_changed()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        PERFORM mw_accounts_revoke_credentials(NEW.user_id);
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        PERFORM mw_accounts_revoke_credentials(OLD.user_id);
        RETURN OLD;
    ELSIF OLD.secret_ciphertext IS DISTINCT FROM NEW.secret_ciphertext
          OR OLD.user_id IS DISTINCT FROM NEW.user_id THEN
        PERFORM mw_accounts_revoke_credentials(OLD.user_id);
        IF OLD.user_id IS DISTINCT FROM NEW.user_id THEN
            PERFORM mw_accounts_revoke_credentials(NEW.user_id);
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER mw_accounts_mfa_security_changed
AFTER INSERT OR DELETE OR UPDATE OF secret_ciphertext, user_id
ON accounts_mfadevice
FOR EACH ROW EXECUTE FUNCTION mw_accounts_mfa_security_changed();
"""

REVERSE_SQL = """
DROP TRIGGER IF EXISTS mw_accounts_mfa_security_changed ON accounts_mfadevice;
DROP TRIGGER IF EXISTS mw_accounts_user_security_changed ON accounts_user;
DROP FUNCTION IF EXISTS mw_accounts_mfa_security_changed();
DROP FUNCTION IF EXISTS mw_accounts_user_security_changed();
DROP FUNCTION IF EXISTS mw_accounts_revoke_credentials(uuid);
"""


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0003_alter_authsession_user_alter_careassignment_member_and_more"),
    ]

    operations = [migrations.RunSQL(FORWARD_SQL, REVERSE_SQL)]
