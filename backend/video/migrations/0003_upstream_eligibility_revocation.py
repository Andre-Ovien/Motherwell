from django.db import migrations


FORWARD = """
CREATE FUNCTION mw_video_revoke_user_access(account_uuid uuid, reason_text text)
RETURNS void LANGUAGE sql AS $$
    UPDATE video_videoadmission
       SET status='revoke_pending', version=version+1,
           revocation_reason=reason_text, revocation_requested_at=statement_timestamp(),
           updated_at=statement_timestamp()
     WHERE user_id=account_uuid AND status IN ('waiting','admit_pending','admitted');
$$;

CREATE FUNCTION mw_video_revoke_session_access(session_uuid uuid, reason_text text)
RETURNS void LANGUAGE sql AS $$
    UPDATE video_videoadmission
       SET status='revoke_pending', version=version+1,
           revocation_reason=reason_text, revocation_requested_at=statement_timestamp(),
           updated_at=statement_timestamp()
     WHERE session_id=session_uuid AND status IN ('waiting','admit_pending','admitted');
    UPDATE video_videoroom
       SET status='closing', version=version+1, updated_at=statement_timestamp()
     WHERE session_id=session_uuid AND status IN ('pending','ready');
$$;

CREATE FUNCTION mw_video_account_changed() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF ROW(OLD.password,OLD.role,OLD.is_active,OLD.email,OLD.email_verified_at,OLD.is_staff,OLD.is_superuser)
       IS DISTINCT FROM
       ROW(NEW.password,NEW.role,NEW.is_active,NEW.email,NEW.email_verified_at,NEW.is_staff,NEW.is_superuser) THEN
        PERFORM mw_video_revoke_user_access(NEW.id,'account_security_changed');
    END IF;
    RETURN NEW;
END; $$;
CREATE TRIGGER mw_video_account_changed AFTER UPDATE OF password,role,is_active,email,email_verified_at,is_staff,is_superuser
ON accounts_user FOR EACH ROW EXECUTE FUNCTION mw_video_account_changed();

CREATE FUNCTION mw_video_mfa_changed() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP='DELETE' THEN
        PERFORM mw_video_revoke_user_access(OLD.user_id,'mfa_changed');
        RETURN OLD;
    ELSIF TG_OP='INSERT' THEN
        PERFORM mw_video_revoke_user_access(NEW.user_id,'mfa_changed');
    ELSIF ROW(OLD.secret_ciphertext,OLD.user_id) IS DISTINCT FROM ROW(NEW.secret_ciphertext,NEW.user_id) THEN
        PERFORM mw_video_revoke_user_access(OLD.user_id,'mfa_changed');
        IF NEW.user_id IS DISTINCT FROM OLD.user_id THEN
            PERFORM mw_video_revoke_user_access(NEW.user_id,'mfa_changed');
        END IF;
    END IF;
    RETURN NEW;
END; $$;
CREATE TRIGGER mw_video_mfa_changed AFTER INSERT OR DELETE OR UPDATE OF secret_ciphertext,user_id
ON accounts_mfadevice FOR EACH ROW EXECUTE FUNCTION mw_video_mfa_changed();

CREATE FUNCTION mw_video_enrollment_changed() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.status='approved' AND NEW.status<>'approved' THEN
        PERFORM mw_video_revoke_user_access(NEW.member_id,'enrollment_changed');
    END IF;
    RETURN NEW;
END; $$;
CREATE TRIGGER mw_video_enrollment_changed AFTER UPDATE OF status
ON enrollment_enrollment FOR EACH ROW EXECUTE FUNCTION mw_video_enrollment_changed();

CREATE FUNCTION mw_video_moderator_changed() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP='DELETE' THEN
        PERFORM mw_video_revoke_user_access(OLD.user_id,'moderator_grant_revoked');
        RETURN OLD;
    END IF;
    IF OLD.is_active AND NOT NEW.is_active THEN
        PERFORM mw_video_revoke_user_access(OLD.user_id,'moderator_grant_revoked');
    END IF;
    RETURN NEW;
END; $$;
CREATE TRIGGER mw_video_moderator_changed AFTER UPDATE OF is_active OR DELETE
ON community_communitymoderator FOR EACH ROW EXECUTE FUNCTION mw_video_moderator_changed();

CREATE FUNCTION mw_video_restriction_changed() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.is_suspended AND (NEW.suspended_until IS NULL OR NEW.suspended_until>statement_timestamp()) THEN
        PERFORM mw_video_revoke_user_access(NEW.user_id,'community_suspension');
    END IF;
    RETURN NEW;
END; $$;
CREATE TRIGGER mw_video_restriction_changed AFTER INSERT OR UPDATE OF is_suspended,suspended_until
ON community_communityrestriction FOR EACH ROW EXECUTE FUNCTION mw_video_restriction_changed();

CREATE FUNCTION mw_video_block_changed() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.is_active THEN
        UPDATE video_videoadmission blocker
           SET status='revoke_pending',version=version+1,
               revocation_reason='member_block',revocation_requested_at=statement_timestamp(),
               updated_at=statement_timestamp()
         WHERE blocker.user_id=NEW.blocker_id AND blocker.status IN ('waiting','admit_pending','admitted')
           AND EXISTS (SELECT 1 FROM video_videoadmission peer
                        WHERE peer.session_id=blocker.session_id AND peer.user_id=NEW.blocked_id
                          AND peer.status IN ('waiting','admit_pending','admitted','revoke_pending'));
    END IF;
    RETURN NEW;
END; $$;
CREATE TRIGGER mw_video_block_changed AFTER INSERT OR UPDATE OF is_active
ON community_communityblock FOR EACH ROW EXECUTE FUNCTION mw_video_block_changed();

CREATE FUNCTION mw_video_session_changed() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.status IN ('completed','cancelled') OR
       ROW(OLD.title,OLD.description_ciphertext,OLD.starts_at,OLD.ends_at,OLD.display_timezone,OLD.max_members)
       IS DISTINCT FROM
       ROW(NEW.title,NEW.description_ciphertext,NEW.starts_at,NEW.ends_at,NEW.display_timezone,NEW.max_members) THEN
        PERFORM mw_video_revoke_session_access(NEW.id,'session_changed');
    END IF;
    RETURN NEW;
END; $$;
CREATE TRIGGER mw_video_session_changed AFTER UPDATE
ON community_sessions_communitysession FOR EACH ROW EXECUTE FUNCTION mw_video_session_changed();

CREATE FUNCTION mw_video_host_removed() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    UPDATE video_videoadmission
       SET status='revoke_pending', version=version+1, revocation_reason='host_removed',
           revocation_requested_at=statement_timestamp(),updated_at=statement_timestamp()
     WHERE session_id=OLD.session_id AND user_id=OLD.user_id AND is_host
       AND status IN ('waiting','admit_pending','admitted');
    RETURN OLD;
END; $$;
CREATE TRIGGER mw_video_host_removed AFTER DELETE
ON community_sessions_sessionhost FOR EACH ROW EXECUTE FUNCTION mw_video_host_removed();
"""

REVERSE = """
DROP TRIGGER mw_video_host_removed ON community_sessions_sessionhost;
DROP FUNCTION mw_video_host_removed();
DROP TRIGGER mw_video_session_changed ON community_sessions_communitysession;
DROP FUNCTION mw_video_session_changed();
DROP TRIGGER mw_video_block_changed ON community_communityblock;
DROP FUNCTION mw_video_block_changed();
DROP TRIGGER mw_video_restriction_changed ON community_communityrestriction;
DROP FUNCTION mw_video_restriction_changed();
DROP TRIGGER mw_video_moderator_changed ON community_communitymoderator;
DROP FUNCTION mw_video_moderator_changed();
DROP TRIGGER mw_video_enrollment_changed ON enrollment_enrollment;
DROP FUNCTION mw_video_enrollment_changed();
DROP TRIGGER mw_video_mfa_changed ON accounts_mfadevice;
DROP FUNCTION mw_video_mfa_changed();
DROP TRIGGER mw_video_account_changed ON accounts_user;
DROP FUNCTION mw_video_account_changed();
DROP FUNCTION mw_video_revoke_session_access(uuid,text);
DROP FUNCTION mw_video_revoke_user_access(uuid,text);
"""


class Migration(migrations.Migration):
    dependencies = [
        ("video", "0002_video_integrity"),
        ("community", "0002_community_evidence_guards"),
        ("community_sessions", "0002_state_and_history_guards"),
        ("enrollment", "0003_memberprofile_version_and_more"),
        ("accounts", "0004_security_state_revokes_credentials"),
    ]
    operations = [migrations.RunSQL(FORWARD, REVERSE)]
