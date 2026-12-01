CREATE TABLE community_content.post_bookmarks (
  member_id uuid NOT NULL,
  post_id uuid NOT NULL REFERENCES community_content.posts(id),
  saved_at timestamptz NOT NULL DEFAULT statement_timestamp(),
  PRIMARY KEY (member_id, post_id)
);

CREATE INDEX community_post_bookmarks_recent ON community_content.post_bookmarks (member_id, saved_at DESC, post_id DESC);
