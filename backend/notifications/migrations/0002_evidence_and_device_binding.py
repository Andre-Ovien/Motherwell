from django.db import migrations


SQL = """
CREATE FUNCTION mw_notification_evidence() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP='DELETE' THEN
        RAISE EXCEPTION 'Notification history requires a reviewed retention procedure' USING ERRCODE='55000';
    END IF;
    IF (to_jsonb(NEW)-ARRAY['read_at','updated_at']) IS DISTINCT FROM
       (to_jsonb(OLD)-ARRAY['read_at','updated_at']) THEN
        RAISE EXCEPTION 'Notification routing evidence is immutable' USING ERRCODE='55000';
    END IF;
    IF OLD.read_at IS NOT NULL AND NEW.read_at IS DISTINCT FROM OLD.read_at THEN
        RAISE EXCEPTION 'Notification read receipt is monotonic' USING ERRCODE='55000';
    END IF;
    RETURN NEW;
END; $$;
CREATE TRIGGER mw_notification_evidence BEFORE UPDATE OR DELETE ON notifications_notification
FOR EACH ROW EXECUTE FUNCTION mw_notification_evidence();

CREATE FUNCTION mw_notification_device_binding() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP='DELETE' THEN
        RAISE EXCEPTION 'Push devices use history-preserving deactivation' USING ERRCODE='55000';
    END IF;
    IF TG_OP='UPDATE' THEN
        IF ROW(NEW.id,NEW.user_id,NEW.installation_id,NEW.created_at) IS DISTINCT FROM
           ROW(OLD.id,OLD.user_id,OLD.installation_id,OLD.created_at) THEN
            RAISE EXCEPTION 'Push device ownership is immutable' USING ERRCODE='55000';
        END IF;
        IF NEW.auth_session_id IS NULL AND OLD.auth_session_id IS NOT NULL AND NEW.version=OLD.version THEN
            NEW.is_active=FALSE;
            NEW.token_ciphertext='';
            NEW.version=OLD.version+1;
            NEW.updated_at=clock_timestamp();
        END IF;
        IF NEW.version<>OLD.version+1 THEN
            RAISE EXCEPTION 'Push device changes must advance version' USING ERRCODE='55000';
        END IF;
    END IF;
    IF NEW.auth_session_id IS NOT NULL AND NOT EXISTS(
        SELECT 1 FROM accounts_authsession WHERE id=NEW.auth_session_id AND user_id=NEW.user_id
    ) THEN
        RAISE EXCEPTION 'Push session must belong to its owner' USING ERRCODE='55000';
    END IF;
    RETURN NEW;
END; $$;
CREATE TRIGGER mw_notification_device_binding BEFORE INSERT OR UPDATE OR DELETE ON notifications_pushdevice
FOR EACH ROW EXECUTE FUNCTION mw_notification_device_binding();

CREATE FUNCTION mw_notification_preference_version() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP='DELETE' THEN
        RAISE EXCEPTION 'Notification preferences use history-preserving updates' USING ERRCODE='55000';
    END IF;
    IF ROW(NEW.id,NEW.user_id,NEW.created_at) IS DISTINCT FROM ROW(OLD.id,OLD.user_id,OLD.created_at)
       OR NEW.version<>OLD.version+1 THEN
        RAISE EXCEPTION 'Preferences require immutable owner and version advance' USING ERRCODE='55000';
    END IF;
    RETURN NEW;
END; $$;
CREATE TRIGGER mw_notification_preference_version BEFORE UPDATE OR DELETE ON notifications_notificationpreference
FOR EACH ROW EXECUTE FUNCTION mw_notification_preference_version();

CREATE FUNCTION mw_push_delivery_identity() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP='DELETE' THEN
        RAISE EXCEPTION 'Push delivery history requires reviewed retention' USING ERRCODE='55000';
    END IF;
    IF ROW(NEW.id,NEW.notification_id,NEW.device_id,NEW.device_version,NEW.created_at) IS DISTINCT FROM
       ROW(OLD.id,OLD.notification_id,OLD.device_id,OLD.device_version,OLD.created_at) THEN
        RAISE EXCEPTION 'Push delivery destination is immutable' USING ERRCODE='55000';
    END IF;
    IF OLD.status IN ('accepted','cancelled') AND to_jsonb(NEW) IS DISTINCT FROM to_jsonb(OLD) THEN
        RAISE EXCEPTION 'Finished push operations cannot be retried or rewritten' USING ERRCODE='55000';
    END IF;
    RETURN NEW;
END; $$;
CREATE TRIGGER mw_push_delivery_identity BEFORE UPDATE OR DELETE ON notifications_pushdelivery
FOR EACH ROW EXECUTE FUNCTION mw_push_delivery_identity();

CREATE FUNCTION mw_push_session_revoked() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.revoked_at IS NOT NULL AND OLD.revoked_at IS NULL THEN
        UPDATE notifications_pushdevice SET is_active=FALSE,token_ciphertext='',version=version+1,
            updated_at=clock_timestamp() WHERE auth_session_id=NEW.id AND is_active;
    END IF;
    RETURN NEW;
END; $$;
CREATE TRIGGER mw_push_session_revoked AFTER UPDATE OF revoked_at ON accounts_authsession
FOR EACH ROW EXECUTE FUNCTION mw_push_session_revoked();

CREATE FUNCTION mw_push_account_changed() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT NEW.is_active OR NEW.email_verified_at IS NULL OR NEW.role IS DISTINCT FROM OLD.role THEN
        UPDATE notifications_pushdevice SET is_active=FALSE,token_ciphertext='',version=version+1,
            updated_at=clock_timestamp() WHERE user_id=NEW.id AND is_active;
    END IF;
    RETURN NEW;
END; $$;
CREATE TRIGGER mw_push_account_changed AFTER UPDATE OF is_active,email_verified_at,role ON accounts_user
FOR EACH ROW EXECUTE FUNCTION mw_push_account_changed();
"""

REVERSE = """
DROP TRIGGER mw_push_account_changed ON accounts_user;
DROP FUNCTION mw_push_account_changed();
DROP TRIGGER mw_push_session_revoked ON accounts_authsession;
DROP FUNCTION mw_push_session_revoked();
DROP TRIGGER mw_push_delivery_identity ON notifications_pushdelivery;
DROP FUNCTION mw_push_delivery_identity();
DROP TRIGGER mw_notification_preference_version ON notifications_notificationpreference;
DROP FUNCTION mw_notification_preference_version();
DROP TRIGGER mw_notification_device_binding ON notifications_pushdevice;
DROP FUNCTION mw_notification_device_binding();
DROP TRIGGER mw_notification_evidence ON notifications_notification;
DROP FUNCTION mw_notification_evidence();
"""


class Migration(migrations.Migration):
    dependencies = [("notifications", "0001_initial")]
    operations = [migrations.RunSQL(SQL, REVERSE)]
