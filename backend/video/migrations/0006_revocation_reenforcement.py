from django.db import migrations


SQL = """
CREATE OR REPLACE FUNCTION mw_video_admission_identity() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF ROW(NEW.session_id,NEW.user_id,NEW.room_name,NEW.identity,NEW.is_host,NEW.created_at)
       IS DISTINCT FROM ROW(OLD.session_id,OLD.user_id,OLD.room_name,OLD.identity,OLD.is_host,OLD.created_at) THEN
        RAISE EXCEPTION 'Video admission identity is immutable' USING ERRCODE='55000';
    END IF;
    IF OLD.status='revoked' AND NEW.status<>'revoked' AND NOT (
        NEW.status='revoke_pending' AND NEW.revocation_reason='provider_revoked_rejoin'
        AND NEW.version=OLD.version+1 AND NEW.revocation_requested_at IS NOT NULL
    ) THEN
        RAISE EXCEPTION 'Revoked video access cannot be revived' USING ERRCODE='55000';
    END IF;
    IF OLD.status='revoke_pending' AND NEW.status NOT IN ('revoke_pending','revoked') THEN
        RAISE EXCEPTION 'Pending revocation cannot authorize access' USING ERRCODE='55000';
    END IF;
    IF NEW.version < OLD.version OR NEW.version>OLD.version+1 THEN
        RAISE EXCEPTION 'Invalid video admission version progression' USING ERRCODE='55000';
    END IF;
    RETURN NEW;
END; $$;
"""

REVERSE = """
CREATE OR REPLACE FUNCTION mw_video_admission_identity() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF ROW(NEW.session_id,NEW.user_id,NEW.room_name,NEW.identity,NEW.is_host,NEW.created_at)
       IS DISTINCT FROM ROW(OLD.session_id,OLD.user_id,OLD.room_name,OLD.identity,OLD.is_host,OLD.created_at) THEN
        RAISE EXCEPTION 'Video admission identity is immutable' USING ERRCODE='55000';
    END IF;
    IF OLD.status='revoked' AND NEW.status<>'revoked' THEN
        RAISE EXCEPTION 'Revoked video access cannot be revived' USING ERRCODE='55000';
    END IF;
    IF NEW.version < OLD.version OR NEW.version>OLD.version+1 THEN
        RAISE EXCEPTION 'Invalid video admission version progression' USING ERRCODE='55000';
    END IF;
    RETURN NEW;
END; $$;
"""


class Migration(migrations.Migration):
    dependencies = [("video", "0005_current_guidelines_revocation")]
    operations = [migrations.RunSQL(SQL, REVERSE)]
