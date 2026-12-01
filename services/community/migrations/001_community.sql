CREATE SCHEMA IF NOT EXISTS community_content;
CREATE TABLE IF NOT EXISTS community_content.posts(
 id uuid PRIMARY KEY,author_id uuid NOT NULL,submission_id uuid NOT NULL,payload_digest text NOT NULL,body_ciphertext text NOT NULL,
 status text NOT NULL DEFAULT 'visible' CHECK(status IN('visible','removed')),version integer NOT NULL DEFAULT 1 CHECK(version>=1),
 created_at timestamptz NOT NULL,updated_at timestamptz NOT NULL,UNIQUE(author_id,submission_id)
);
CREATE INDEX IF NOT EXISTS community_feed ON community_content.posts(status,created_at DESC,id DESC);
CREATE TABLE IF NOT EXISTS community_content.comments(
 id uuid PRIMARY KEY,post_id uuid NOT NULL REFERENCES community_content.posts(id),author_id uuid NOT NULL,submission_id uuid NOT NULL,payload_digest text NOT NULL,body_ciphertext text NOT NULL,
 status text NOT NULL DEFAULT 'visible' CHECK(status IN('visible','removed')),version integer NOT NULL DEFAULT 1 CHECK(version>=1),
 created_at timestamptz NOT NULL,updated_at timestamptz NOT NULL,UNIQUE(author_id,submission_id)
);
CREATE INDEX IF NOT EXISTS community_comments ON community_content.comments(post_id,status,created_at DESC,id DESC);
CREATE TABLE IF NOT EXISTS community_content.likes(
 id uuid PRIMARY KEY,post_id uuid NOT NULL REFERENCES community_content.posts(id),member_id uuid NOT NULL,is_active boolean NOT NULL,version integer NOT NULL DEFAULT 1 CHECK(version>=1),
 created_at timestamptz NOT NULL,updated_at timestamptz NOT NULL,UNIQUE(post_id,member_id)
);
CREATE INDEX IF NOT EXISTS community_like_totals ON community_content.likes(post_id,member_id) WHERE is_active;
CREATE TABLE IF NOT EXISTS community_content.reports(
 id uuid PRIMARY KEY,reporter_id uuid NOT NULL,submission_id uuid NOT NULL,payload_digest text NOT NULL,target_type text NOT NULL CHECK(target_type IN('post','comment','member','session')),
 target_id uuid NOT NULL,reason_code text NOT NULL CHECK(reason_code IN('harassment','inappropriate_content','privacy','safety','other')),
 statement_ciphertext text NOT NULL,snapshot_ciphertext text NOT NULL,status text NOT NULL DEFAULT 'open' CHECK(status IN('open','in_review','resolved')),
 version integer NOT NULL DEFAULT 1 CHECK(version>=1),resolved_at timestamptz,created_at timestamptz NOT NULL,updated_at timestamptz NOT NULL,
 UNIQUE(reporter_id,submission_id),CHECK((status='resolved')=(resolved_at IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS community_report_queue ON community_content.reports(status,created_at DESC,id DESC);
CREATE INDEX IF NOT EXISTS community_report_owner ON community_content.reports(reporter_id,created_at DESC,id DESC);
CREATE TABLE IF NOT EXISTS community_content.events(
 id uuid PRIMARY KEY,actor_id uuid NOT NULL,action text NOT NULL,target_type text NOT NULL CHECK(target_type IN('communitypost','communitycomment','communityreport','communityrestriction')),
 target_id uuid NOT NULL,version integer NOT NULL,note_ciphertext text NOT NULL,created_at timestamptz NOT NULL,UNIQUE(target_type,target_id,version)
);
CREATE INDEX IF NOT EXISTS community_event_history ON community_content.events(target_type,target_id,created_at DESC,id DESC);
CREATE TABLE IF NOT EXISTS community_content.receipts(
 actor_id uuid NOT NULL,operation text NOT NULL,request_key text NOT NULL,payload_digest text NOT NULL,response_ciphertext text NOT NULL,response_status integer NOT NULL CHECK(response_status BETWEEN 200 AND 299),created_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(actor_id,operation,request_key)
);
CREATE TABLE IF NOT EXISTS community_content.outbox(
 id bigserial PRIMARY KEY,kind text NOT NULL,target_type text NOT NULL,target_id uuid NOT NULL,version integer NOT NULL,created_at timestamptz NOT NULL DEFAULT now(),published_at timestamptz
);
CREATE INDEX IF NOT EXISTS community_outbox_pending ON community_content.outbox(id) WHERE published_at IS NULL;
CREATE OR REPLACE FUNCTION community_content.reject_evidence_change() RETURNS trigger LANGUAGE plpgsql AS $$BEGIN RAISE EXCEPTION 'Community evidence is immutable' USING ERRCODE='23514';END;$$;
DROP TRIGGER IF EXISTS community_event_immutable ON community_content.events;
CREATE TRIGGER community_event_immutable BEFORE UPDATE OR DELETE ON community_content.events FOR EACH ROW EXECUTE FUNCTION community_content.reject_evidence_change();
DROP TRIGGER IF EXISTS community_receipt_immutable ON community_content.receipts;
CREATE TRIGGER community_receipt_immutable BEFORE UPDATE OR DELETE ON community_content.receipts FOR EACH ROW EXECUTE FUNCTION community_content.reject_evidence_change();
CREATE OR REPLACE FUNCTION community_content.protect_content() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='DELETE' THEN RAISE EXCEPTION 'Community content is retained' USING ERRCODE='23514';END IF;
 IF (to_jsonb(OLD)-ARRAY['status','version','updated_at','resolved_at']) IS DISTINCT FROM (to_jsonb(NEW)-ARRAY['status','version','updated_at','resolved_at']) OR NEW.version<>OLD.version+1 OR NEW.status=OLD.status THEN RAISE EXCEPTION 'Moderation changes state and advances one version' USING ERRCODE='23514';END IF;
 RETURN NEW;
END;$$;
DROP TRIGGER IF EXISTS community_post_guard ON community_content.posts;
CREATE TRIGGER community_post_guard BEFORE UPDATE OR DELETE ON community_content.posts FOR EACH ROW EXECUTE FUNCTION community_content.protect_content();
DROP TRIGGER IF EXISTS community_comment_guard ON community_content.comments;
CREATE TRIGGER community_comment_guard BEFORE UPDATE OR DELETE ON community_content.comments FOR EACH ROW EXECUTE FUNCTION community_content.protect_content();
DROP TRIGGER IF EXISTS community_report_guard ON community_content.reports;
CREATE TRIGGER community_report_guard BEFORE UPDATE OR DELETE ON community_content.reports FOR EACH ROW EXECUTE FUNCTION community_content.protect_content();
CREATE OR REPLACE FUNCTION community_content.protect_like() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='DELETE' THEN RAISE EXCEPTION 'Like state is retained' USING ERRCODE='23514';END IF;
 IF ROW(OLD.id,OLD.post_id,OLD.member_id,OLD.created_at) IS DISTINCT FROM ROW(NEW.id,NEW.post_id,NEW.member_id,NEW.created_at) OR NEW.version<>OLD.version+1 OR NEW.is_active=OLD.is_active THEN RAISE EXCEPTION 'Like changes advance state and version' USING ERRCODE='23514';END IF;
 RETURN NEW;
END;$$;
DROP TRIGGER IF EXISTS community_like_guard ON community_content.likes;
CREATE TRIGGER community_like_guard BEFORE UPDATE OR DELETE ON community_content.likes FOR EACH ROW EXECUTE FUNCTION community_content.protect_like();
