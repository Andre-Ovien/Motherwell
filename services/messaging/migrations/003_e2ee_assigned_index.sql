CREATE INDEX IF NOT EXISTS e2ee_conversation_assigned
  ON messaging_e2ee.conversations (assigned_to_id, id)
  WHERE assigned_to_id IS NOT NULL;
