CREATE SCHEMA IF NOT EXISTS messaging_e2ee;
CREATE TABLE IF NOT EXISTS messaging_e2ee.devices (
 account_id uuid NOT NULL,device_id text NOT NULL,user_id text NOT NULL,device_keys jsonb NOT NULL,identity_hash text NOT NULL,created_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(account_id,device_id)
);
CREATE TABLE IF NOT EXISTS messaging_e2ee.device_changes(id bigserial PRIMARY KEY,account_id uuid NOT NULL,created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE IF NOT EXISTS messaging_e2ee.public_keys (
 account_id uuid NOT NULL,device_id text NOT NULL,key_id text NOT NULL,kind text NOT NULL CHECK(kind IN('one_time','fallback')),key_object jsonb NOT NULL,used boolean NOT NULL DEFAULT false,created_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(account_id,device_id,kind,key_id),FOREIGN KEY(account_id,device_id) REFERENCES messaging_e2ee.devices(account_id,device_id)
);
ALTER TABLE messaging_e2ee.public_keys DROP CONSTRAINT IF EXISTS public_keys_pkey;
ALTER TABLE messaging_e2ee.public_keys ADD CONSTRAINT public_keys_pkey PRIMARY KEY(account_id,device_id,kind,key_id);
CREATE TABLE IF NOT EXISTS messaging_e2ee.conversations (
 id uuid PRIMARY KEY,member_id uuid NOT NULL,state text NOT NULL CHECK(state IN('bot_intake','awaiting_assignment','awaiting_staff','staff_active','resolved')),priority text NOT NULL CHECK(priority IN('routine','urgent_requested')),callback_requested boolean NOT NULL DEFAULT false,version integer NOT NULL DEFAULT 1,assigned_to_id uuid,roster_generation integer NOT NULL DEFAULT 1,roster_fingerprint text NOT NULL DEFAULT '',created_at timestamptz NOT NULL,updated_at timestamptz NOT NULL,last_event_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS e2ee_conversation_member ON messaging_e2ee.conversations(member_id,last_event_at DESC,id DESC);
-- One outstanding request per conversation. Keep routing independent of encrypted bodies.
CREATE TABLE IF NOT EXISTS messaging_e2ee.care_requests (
 conversation_id uuid PRIMARY KEY REFERENCES messaging_e2ee.conversations(id),
 requested_at timestamptz(3) NOT NULL,
 urgent boolean NOT NULL
);
INSERT INTO messaging_e2ee.care_requests (conversation_id,requested_at,urgent)
 SELECT id,updated_at,priority='urgent_requested' FROM messaging_e2ee.conversations
 WHERE state IN ('awaiting_assignment','awaiting_staff')
 ON CONFLICT (conversation_id) DO NOTHING;
CREATE TABLE IF NOT EXISTS messaging_e2ee.events (
 id uuid PRIMARY KEY,conversation_id uuid NOT NULL REFERENCES messaging_e2ee.conversations(id),sender_id uuid NOT NULL,sender_device text NOT NULL,roster_generation integer NOT NULL,event jsonb NOT NULL,created_at timestamptz NOT NULL DEFAULT now(),FOREIGN KEY(sender_id,sender_device) REFERENCES messaging_e2ee.devices(account_id,device_id)
);
CREATE INDEX IF NOT EXISTS e2ee_events_order ON messaging_e2ee.events(conversation_id,created_at,id);
CREATE TABLE IF NOT EXISTS messaging_e2ee.receipts (
 actor_id uuid NOT NULL,device_id text NOT NULL,request_id text NOT NULL,request_hash text NOT NULL,conversation_id uuid REFERENCES messaging_e2ee.conversations(id),response jsonb NOT NULL,created_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(actor_id,device_id,request_id)
);
CREATE INDEX IF NOT EXISTS e2ee_receipts_event ON messaging_e2ee.receipts(conversation_id,(response #>> '{event,event_id}'))
 WHERE response->'created'='true'::jsonb;
CREATE TABLE IF NOT EXISTS messaging_e2ee.to_device (
 id bigserial PRIMARY KEY,sender_id uuid NOT NULL,sender_device text NOT NULL,recipient_id uuid NOT NULL,recipient_device text NOT NULL,conversation_id uuid REFERENCES messaging_e2ee.conversations(id),roster_generation integer,event_type text NOT NULL,content jsonb NOT NULL,created_at timestamptz NOT NULL DEFAULT now(),FOREIGN KEY(recipient_id,recipient_device) REFERENCES messaging_e2ee.devices(account_id,device_id)
);
CREATE INDEX IF NOT EXISTS e2ee_to_device_mailbox ON messaging_e2ee.to_device(recipient_id,recipient_device,id);
CREATE TABLE IF NOT EXISTS messaging_e2ee.outbox(id bigserial PRIMARY KEY,conversation_id uuid NOT NULL REFERENCES messaging_e2ee.conversations(id),member_id uuid NOT NULL,version integer NOT NULL,created_at timestamptz NOT NULL DEFAULT now(),published_at timestamptz);
CREATE INDEX IF NOT EXISTS e2ee_outbox_pending ON messaging_e2ee.outbox(id) WHERE published_at IS NULL;
CREATE OR REPLACE FUNCTION messaging_e2ee.reject_evidence_change() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'Encrypted evidence is append only'; END $$;
DROP TRIGGER IF EXISTS e2ee_events_append_only ON messaging_e2ee.events;
CREATE TRIGGER e2ee_events_append_only BEFORE UPDATE OR DELETE ON messaging_e2ee.events FOR EACH ROW EXECUTE FUNCTION messaging_e2ee.reject_evidence_change();
DROP TRIGGER IF EXISTS e2ee_receipts_append_only ON messaging_e2ee.receipts;
CREATE TRIGGER e2ee_receipts_append_only BEFORE UPDATE OR DELETE ON messaging_e2ee.receipts FOR EACH ROW EXECUTE FUNCTION messaging_e2ee.reject_evidence_change();
DROP TRIGGER IF EXISTS e2ee_devices_immutable ON messaging_e2ee.devices;
CREATE TRIGGER e2ee_devices_immutable BEFORE UPDATE OR DELETE ON messaging_e2ee.devices FOR EACH ROW EXECUTE FUNCTION messaging_e2ee.reject_evidence_change();
DROP TRIGGER IF EXISTS e2ee_to_device_append_only ON messaging_e2ee.to_device;
CREATE TRIGGER e2ee_to_device_append_only BEFORE UPDATE OR DELETE ON messaging_e2ee.to_device FOR EACH ROW EXECUTE FUNCTION messaging_e2ee.reject_evidence_change();
CREATE TABLE IF NOT EXISTS messaging_e2ee.device_revocations(account_id uuid NOT NULL,device_id text NOT NULL,revoked_by_device text NOT NULL,created_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(account_id,device_id),FOREIGN KEY(account_id,device_id) REFERENCES messaging_e2ee.devices(account_id,device_id));
DROP TRIGGER IF EXISTS e2ee_revocations_append_only ON messaging_e2ee.device_revocations;
CREATE TRIGGER e2ee_revocations_append_only BEFORE UPDATE OR DELETE ON messaging_e2ee.device_revocations FOR EACH ROW EXECUTE FUNCTION messaging_e2ee.reject_evidence_change();
