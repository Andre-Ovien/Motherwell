CREATE SCHEMA IF NOT EXISTS messaging_service;
CREATE TABLE IF NOT EXISTS messaging_service.conversations (
 id uuid PRIMARY KEY, member_id uuid NOT NULL,
 state text NOT NULL CHECK (state IN ('bot_intake','awaiting_assignment','awaiting_staff','staff_active','resolved')),
 topic text CHECK (topic IN ('general','mental_health','therapist','program','urgent')),
 priority text NOT NULL CHECK (priority IN ('routine','urgent_requested')),
 callback_requested boolean NOT NULL DEFAULT false, automation_active boolean NOT NULL DEFAULT true,
 version integer NOT NULL DEFAULT 1 CHECK (version > 0), assigned_to_id uuid,
 created_at timestamptz NOT NULL, updated_at timestamptz NOT NULL, last_event_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS conversations_member_recent ON messaging_service.conversations(member_id,last_event_at DESC,id DESC);
CREATE TABLE IF NOT EXISTS messaging_service.events (
 id uuid PRIMARY KEY, conversation_id uuid NOT NULL REFERENCES messaging_service.conversations(id),
 origin text NOT NULL CHECK (origin IN ('member','automated_assistant','system','staff')),
 sender_id uuid, kind text NOT NULL CHECK (kind IN ('text','welcome','handover','status')),
 encrypted_payload text NOT NULL, created_at timestamptz NOT NULL,
 CHECK ((origin IN ('member','staff') AND sender_id IS NOT NULL) OR (origin IN ('automated_assistant','system') AND sender_id IS NULL))
);
CREATE INDEX IF NOT EXISTS events_conversation_chronological ON messaging_service.events(conversation_id,created_at,id);
CREATE TABLE IF NOT EXISTS messaging_service.receipts (
 actor_id uuid NOT NULL, submission_id uuid NOT NULL, request_hash text NOT NULL,
 conversation_id uuid NOT NULL REFERENCES messaging_service.conversations(id), encrypted_response text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(actor_id,submission_id)
);
CREATE TABLE IF NOT EXISTS messaging_service.outbox (
 id bigserial PRIMARY KEY, conversation_id uuid NOT NULL REFERENCES messaging_service.conversations(id),
 member_id uuid NOT NULL, version integer NOT NULL, created_at timestamptz NOT NULL DEFAULT now(), published_at timestamptz
);
CREATE INDEX IF NOT EXISTS outbox_pending ON messaging_service.outbox(id) WHERE published_at IS NULL;
CREATE OR REPLACE FUNCTION messaging_service.reject_evidence_change() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'Message evidence is append only'; END $$;
DROP TRIGGER IF EXISTS events_append_only ON messaging_service.events;
CREATE TRIGGER events_append_only BEFORE UPDATE OR DELETE ON messaging_service.events FOR EACH ROW EXECUTE FUNCTION messaging_service.reject_evidence_change();
DROP TRIGGER IF EXISTS receipts_append_only ON messaging_service.receipts;
CREATE TRIGGER receipts_append_only BEFORE UPDATE OR DELETE ON messaging_service.receipts FOR EACH ROW EXECUTE FUNCTION messaging_service.reject_evidence_change();
