CREATE TABLE community_content.post_images (
  id uuid PRIMARY KEY,
  owner_id uuid NOT NULL,
  upload_key_digest text NOT NULL CHECK (upload_key_digest ~ '^[0-9a-f]{64}$'),
  payload_digest text NOT NULL CHECK (payload_digest ~ '^[0-9a-f]{64}$'),
  image_ciphertext text NOT NULL CHECK (octet_length(image_ciphertext) BETWEEN 1 AND 524288),
  post_id uuid UNIQUE REFERENCES community_content.posts(id),
  expires_at timestamptz NOT NULL DEFAULT (statement_timestamp() + interval '24 hours'),
  UNIQUE (owner_id, upload_key_digest)
);

CREATE INDEX community_pending_images ON community_content.post_images (expires_at, id) WHERE post_id IS NULL;
CREATE INDEX community_owner_pending_images ON community_content.post_images (owner_id, expires_at) WHERE post_id IS NULL;

CREATE FUNCTION community_content.protect_post_image() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    IF OLD.post_id IS NOT NULL OR OLD.expires_at > statement_timestamp() THEN
      RAISE EXCEPTION 'Only expired unattached Community images may be deleted' USING ERRCODE = '23514';
    END IF;
    RETURN OLD;
  END IF;
  IF OLD.post_id IS NOT NULL OR NEW.post_id IS NULL OR OLD.expires_at <= statement_timestamp()
    OR (to_jsonb(OLD) - 'post_id') IS DISTINCT FROM (to_jsonb(NEW) - 'post_id')
    OR NOT EXISTS (SELECT 1 FROM community_content.posts WHERE id = NEW.post_id AND author_id = OLD.owner_id) THEN
    RAISE EXCEPTION 'A Community image may be attached once to its owner''s post' USING ERRCODE = '23514';
  END IF;
  RETURN NEW;
END;
$$;

CREATE TRIGGER community_post_image_guard BEFORE UPDATE OR DELETE ON community_content.post_images
  FOR EACH ROW EXECUTE FUNCTION community_content.protect_post_image();
