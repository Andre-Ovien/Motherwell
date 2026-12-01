import { randomUUID } from "node:crypto";
import { type PoolClient } from "pg";
import { Store, type Database } from "./store.js";
import { equal, fingerprint } from "./crypto.js";
import { cleanPostImage } from "./post-image.js";
import {
  boolean,
  canonical,
  fail,
  fields,
  fresh,
  object,
  text,
  uuid,
  version,
  type Authority,
  type Context,
  type Credentials,
  type Json,
  type Row,
  type Snapshot,
} from "./types.js";

type Mode = "member" | "moderator";
interface Outcome {
  data: Json;
  status: number;
}
const iso = (value: unknown) => new Date(value as string).toISOString();
const count = (value: unknown) => {
  const n = Number(value);
  if (!Number.isSafeInteger(n) || n < 0 || n > 2147483647)
    return fail(503, "count_unavailable", "Community totals are unavailable.");
  return n;
};
const table = (type: string) =>
  (
    ({ post: "posts", comment: "comments", report: "reports" }) as Record<
      string,
      string
    >
  )[type] ?? fail(400, "invalid_target", "Use a supported moderation target.");

export class CommunityService {
  constructor(
    readonly store: Store,
    readonly authority: Authority,
    readonly publicOrigin: string,
  ) {}
  async context(credentials: Credentials): Promise<Context> {
    const actor = await this.authority.request(credentials, "authorize");
    fresh(actor);
    this.blocked(actor);
    return { credentials, actor };
  }
  private blocked(actor: Snapshot): string[] {
    const ids = actor.data.blocked_member_ids;
    if (
      !Array.isArray(ids) ||
      ids.length > 1000 ||
      ids.some((id) => typeof id !== "string")
    )
      return fail(
        503,
        "authorization_unavailable",
        "Community policy could not be verified.",
      );
    return ids.map(uuid);
  }
  private gate(ctx: Context, mode: Mode) {
    fresh(ctx.actor);
    if (
      mode === "member" &&
      (ctx.actor.actor_role !== "member" ||
        ctx.actor.data.can_participate !== true)
    )
      return fail(
        403,
        "access_denied",
        "Community access is unavailable for this account.",
      );
    if (
      mode === "moderator" &&
      (ctx.actor.actor_role !== "staff" || ctx.actor.data.is_moderator !== true)
    )
      return fail(
        403,
        "access_denied",
        "An active moderator grant is required.",
      );
  }
  private same(ctx: Context, next: Snapshot) {
    fresh(next);
    if (
      next.actor_id !== ctx.actor.actor_id ||
      next.session_id !== ctx.actor.session_id ||
      next.actor_role !== ctx.actor.actor_role ||
      (ctx.credentials.binding &&
        next.browser_binding !== ctx.credentials.binding)
    )
      return fail(401, "session_changed", "Reload after signing in again.");
  }
  async finish(ctx: Context, mode: Mode) {
    const next = await this.authority.request(ctx.credentials, "authorize");
    this.same(ctx, next);
    if (canonical(next.data) !== canonical(ctx.actor.data))
      return fail(
        409,
        "policy_changed",
        "Community access changed. Refresh before trying again.",
      );
    ctx.actor = next;
    this.gate(ctx, mode);
  }
  async policy(
    ctx: Context,
    operation: string,
    payload: Json = {},
    key?: string,
  ): Promise<Json> {
    const result = await this.authority.request(
      ctx.credentials,
      operation,
      payload,
      key,
    );
    this.same(ctx, result);
    return result.data;
  }
  private async aliases(
    ctx: Context,
    rows: Row[],
  ): Promise<Map<string, string>> {
    const ids = [...new Set(rows.map((row) => String(row.author_id)))];
    if (!ids.length) return new Map();
    if (ids.length > 100)
      return fail(
        503,
        "scope_unavailable",
        "This alias page exceeds its supported scope.",
      );
    const data = await this.policy(ctx, "profiles.resolve", { user_ids: ids });
    if (!Array.isArray(data.results))
      return fail(
        503,
        "authorization_unavailable",
        "Community aliases are unavailable.",
      );
    const names = new Map<string, string>();
    for (const raw of data.results) {
      const value = object(raw);
      const id = uuid(value.user_id);
      if (!ids.includes(id))
        return fail(
          503,
          "authorization_unavailable",
          "Community aliases are unavailable.",
        );
      names.set(id, text(value.display_name, 60));
    }
    return names;
  }
  private selectPost(bookmarks = false) {
    return `SELECT p.*,${bookmarks ? "b.saved_at" : "p.created_at"}::text AS created_cursor,
    (SELECT count(*) FROM community_content.likes l WHERE l.post_id=p.id AND l.is_active AND NOT(l.member_id=ANY($2::uuid[]))) AS like_count,
    (SELECT count(*) FROM community_content.comments c WHERE c.post_id=p.id AND c.status='visible' AND NOT(c.author_id=ANY($2::uuid[]))) AS comment_count,
    EXISTS(SELECT 1 FROM community_content.likes l WHERE l.post_id=p.id AND l.member_id=$1 AND l.is_active) AS viewer_has_liked,
    ${bookmarks ? "TRUE" : "EXISTS(SELECT 1 FROM community_content.post_bookmarks b WHERE b.post_id=p.id AND b.member_id=$1)"} AS viewer_has_bookmarked,
    EXISTS(SELECT 1 FROM community_content.post_images i WHERE i.post_id=p.id) AS has_image FROM community_content.posts p${bookmarks ? " JOIN community_content.post_bookmarks b ON b.post_id=p.id AND b.member_id=$1" : ""}`;
  }
  private async postRow(
    ctx: Context,
    id: string,
    db: Database = this.store.pool,
    moderator = false,
  ): Promise<Row> {
    const result = await db.query(
      this.selectPost() +
        ` WHERE p.id=$3${moderator ? "" : " AND p.status='visible' AND NOT(p.author_id=ANY($2::uuid[]))"}`,
      [ctx.actor.actor_id, this.blocked(ctx.actor), id],
    );
    const row = result.rows[0] as Row | undefined;
    if (!row) return fail(404, "not_found", "This post is unavailable.");
    return row;
  }
  private async requirePost(
    ctx: Context,
    id: string,
    db: Database,
    moderator = false,
    lock = false,
  ): Promise<void> {
    const where = moderator ? "" : " AND status='visible' AND NOT(author_id=ANY($2::uuid[]))";
    const result = await db.query(
      `SELECT 1 FROM community_content.posts WHERE id=$1${where}${lock ? " FOR UPDATE" : ""}`,
      moderator ? [id] : [id, this.blocked(ctx.actor)],
    );
    if (!result.rowCount) return fail(404, "not_found", "This post is unavailable.");
  }
  private postDto(row: Row, names: Map<string, string>): Json {
    return {
      id: row.id,
      author_id: row.author_id,
      author_display_name: names.get(String(row.author_id)) ?? "Member",
      body: object(
        this.store.cipher.open(row.body_ciphertext, `post:${row.id}:body`),
      ).body,
      status: row.status,
      version: row.version,
      created_at: iso(row.created_at),
      like_count: count(row.like_count),
      comment_count: count(row.comment_count),
      viewer_has_liked: row.viewer_has_liked === true,
      viewer_has_bookmarked: row.viewer_has_bookmarked === true,
      has_image: row.has_image === true,
    };
  }
  private commentDto(row: Row, names: Map<string, string>): Json {
    return {
      id: row.id,
      post_id: row.post_id,
      author_id: row.author_id,
      author_display_name: names.get(String(row.author_id)) ?? "Member",
      body: object(
        this.store.cipher.open(row.body_ciphertext, `comment:${row.id}:body`),
      ).body,
      status: row.status,
      version: row.version,
      created_at: iso(row.created_at),
    };
  }
  private reportDto(row: Row, moderator = false, summary = false): Json {
    const result: Json = {
      id: row.id,
      ...(moderator
        ? { reporter_id: row.reporter_id }
        : { submission_id: row.submission_id }),
      target_type: row.target_type,
      target_id: row.target_id,
      status: row.status,
      version: row.version,
      created_at: iso(row.created_at),
      resolved_at: row.resolved_at ? iso(row.resolved_at) : null,
    };
    if (!summary)
      result.statement = this.store.cipher.open(
        row.statement_ciphertext,
        `report:${row.id}:statement`,
      );
    if (moderator && !summary)
      result.snapshot = this.store.cipher.open(
        row.snapshot_ciphertext,
        `report:${row.id}:snapshot`,
      );
    return result;
  }
  private page(
    ctx: Context,
    scope: string,
    route: string,
    rows: Row[],
    limit: number,
    extra: Json = {},
  ): Json {
    const more = rows.length > limit,
      selected = rows.slice(0, limit),
      last = selected.at(-1);
    let next: string | null = null;
    if (more && last) {
      const url = new URL(`/api/v1/community/${route}`, this.publicOrigin);
      url.searchParams.set(
        "cursor",
        this.store.cursor(ctx.actor.actor_id, scope, last),
      );
      url.searchParams.set("page_size", String(limit));
      for (const [key, value] of Object.entries(extra))
        if (value !== undefined) url.searchParams.set(key, String(value));
      next = url.href;
    }
    return { next, previous: null, results: selected };
  }
  async listPosts(
    ctx: Context,
    limit: number,
    cursor?: string,
    status?: string,
    moderator = false,
  ): Promise<Json> {
    const mode = moderator ? "moderator" : "member";
    this.gate(ctx, mode);
    if (status !== undefined && !["visible", "removed"].includes(status))
      return fail(400, "invalid_status", "Use visible or removed.");
    const scope = `posts:${moderator}:${status ?? "all"}`,
      after = this.store.readCursor(ctx.actor.actor_id, scope, cursor),
      values: unknown[] = [ctx.actor.actor_id, this.blocked(ctx.actor)];
    let where = moderator
      ? "TRUE"
      : "p.status='visible' AND NOT(p.author_id=ANY($2::uuid[]))";
    if (status) {
      values.push(status);
      where += ` AND p.status=$${values.length}`;
    }
    if (after) {
      values.push(...after);
      where += ` AND (p.created_at,p.id)<($${values.length - 1}::timestamptz,$${values.length}::uuid)`;
    }
    values.push(limit + 1);
    const rows = (
      await this.store.pool.query(
        this.selectPost() +
          ` WHERE ${where} ORDER BY p.created_at DESC,p.id DESC LIMIT $${values.length}`,
        values,
      )
    ).rows as Row[];
    const page = this.page(
      ctx,
      scope,
      moderator ? "moderation/posts/" : "posts/",
      rows,
      limit,
      status ? { status } : {},
    );
    const selected = page.results as Row[],
      names = await this.aliases(ctx, selected);
    page.results = selected.map((row) => this.postDto(row, names));
    await this.finish(ctx, mode);
    return page;
  }
  async detailPost(ctx: Context, id: string, moderator = false): Promise<Json> {
    const mode = moderator ? "moderator" : "member";
    this.gate(ctx, mode);
    const row = await this.postRow(ctx, id, this.store.pool, moderator);
    const names = await this.aliases(ctx, [row]);
    await this.finish(ctx, mode);
    return this.postDto(row, names);
  }
  async deletePost(ctx: Context, key: string, id: string): Promise<Outcome> {
    this.gate(ctx, "member");
    const member = ctx.actor.actor_id;
    const operation = "http:post.delete";
    const data = { id, status: "removed" };
    return this.store.transaction(member, async (db) => {
      const row = (await db.query(
        "SELECT status,version FROM community_content.posts WHERE id=$1 AND author_id=$2 FOR UPDATE",
        [id, member],
      )).rows[0];
      if (!row) return fail(404, "not_found", "This post is unavailable.");
      const old = await this.store.receipt(db, member, operation, key, data);
      if (!old) {
        if (row.status === "visible") {
          await db.query(
            "UPDATE community_content.posts SET status='removed',version=version+1,updated_at=now() WHERE id=$1",
            [id],
          );
          await this.store.event(db, member, "post_deleted_by_author", "communitypost", id, row.version + 1, "");
        } else if (!(await this.authorDeleted(db, id, row.version))) {
          return fail(404, "not_found", "This post is unavailable.");
        }
        await this.store.record(db, member, operation, key, data, data, 200);
      }
      await this.finish(ctx, "member");
      return old ?? { data, status: 200 };
    });
  }
  private async authorDeleted(db: Database, id: string, version: number): Promise<boolean> {
    const event = await db.query(
      "SELECT 1 FROM community_content.events WHERE target_type='communitypost' AND target_id=$1 AND version=$2 AND action='post_deleted_by_author'",
      [id, version],
    );
    return event.rowCount === 1;
  }
  async bookmarks(ctx: Context, limit: number, cursor?: string): Promise<Json> {
    this.gate(ctx, "member");
    const scope = "bookmarks",
      after = this.store.readCursor(ctx.actor.actor_id, scope, cursor),
      values: unknown[] = [ctx.actor.actor_id, this.blocked(ctx.actor)];
    let where = "p.status='visible' AND NOT(p.author_id=ANY($2::uuid[]))";
    if (after) {
      values.push(...after);
      where += " AND (b.saved_at,b.post_id)<($3::timestamptz,$4::uuid)";
    }
    values.push(limit + 1);
    const rows = (await this.store.pool.query(
      this.selectPost(true) +
        ` WHERE ${where} ORDER BY b.saved_at DESC,b.post_id DESC LIMIT $${values.length}`,
      values,
    )).rows as Row[];
    const page = this.page(ctx, scope, "bookmarks/", rows, limit);
    const selected = page.results as Row[],
      names = await this.aliases(ctx, selected);
    page.results = selected.map((row) => this.postDto(row, names));
    await this.finish(ctx, "member");
    return page;
  }

  async bookmark(ctx: Context, key: string, postId: string, raw: unknown): Promise<Outcome> {
    this.gate(ctx, "member");
    const bookmarked = boolean(fields(raw, ["bookmarked"]).bookmarked);
    const member = ctx.actor.actor_id,
      operation = "http:post.bookmark",
      data = { post_id: postId, bookmarked };
    return this.store.transaction(member, async (db) => {
      await this.requirePost(ctx, postId, db, false, true);
      const old = await this.store.receipt(db, member, operation, key, data);
      if (!old) {
        if (bookmarked) {
          await db.query(
            "INSERT INTO community_content.post_bookmarks(member_id,post_id) VALUES($1,$2) ON CONFLICT DO NOTHING",
            [member, postId],
          );
        } else {
          await db.query(
            "DELETE FROM community_content.post_bookmarks WHERE member_id=$1 AND post_id=$2",
            [member, postId],
          );
        }
        await this.store.record(db, member, operation, key, data, data, 200);
      }
      await this.finish(ctx, "member");
      return old ?? { data, status: 200 };
    });
  }

  async postImage(ctx: Context, id: string, moderator = false): Promise<Json> {
    const mode = moderator ? "moderator" : "member";
    this.gate(ctx, mode);
    const row = (
      await this.store.pool.query(
        `SELECT i.id,i.owner_id,i.image_ciphertext
          FROM community_content.posts p
          LEFT JOIN community_content.post_images i ON i.post_id=p.id
          WHERE p.id=$1${moderator ? "" : " AND p.status='visible' AND NOT(p.author_id=ANY($2::uuid[]))"}`,
        moderator ? [id] : [id, this.blocked(ctx.actor)],
      )
    ).rows[0] as Row | undefined;
    if (!row) return fail(404, "not_found", "This post is unavailable.");
    if (!row.id) return fail(404, "image_unavailable", "This post photo is unavailable.");
    const result = object(this.store.cipher.open(
      row.image_ciphertext,
      `post-image:${row.owner_id}:${row.id}`,
    ));
    await this.finish(ctx, mode);
    return result;
  }
  async listComments(
    ctx: Context,
    postId: string,
    limit: number,
    cursor?: string,
    moderator = false,
  ): Promise<Json> {
    const mode = moderator ? "moderator" : "member";
    this.gate(ctx, mode);
    await this.requirePost(ctx, postId, this.store.pool, moderator);
    const scope = `comments:${postId}:${moderator}`,
      after = this.store.readCursor(ctx.actor.actor_id, scope, cursor),
      values: unknown[] = [postId, this.blocked(ctx.actor)];
    let where =
      "post_id=$1 AND NOT(author_id=ANY($2::uuid[]))" +
      (moderator ? "" : " AND status='visible'");
    if (after) {
      values.push(...after);
      where += ` AND (created_at,id)<($${values.length - 1}::timestamptz,$${values.length}::uuid)`;
    }
    values.push(limit + 1);
    const rows = (
      await this.store.pool.query(
        `SELECT *,created_at::text AS created_cursor FROM community_content.comments WHERE ${where} ORDER BY created_at DESC,id DESC LIMIT $${values.length}`,
        values,
      )
    ).rows as Row[];
    const page = this.page(
        ctx,
        scope,
        `${moderator ? "moderation/" : ""}posts/${postId}/comments/`,
        rows,
        limit,
      ),
      selected = page.results as Row[],
      names = await this.aliases(ctx, selected);
    page.results = selected.map((row) => this.commentDto(row, names));
    await this.finish(ctx, mode);
    return page;
  }
  private async mutate(
    ctx: Context,
    mode: Mode,
    key: string,
    operation: string,
    submission: string,
    input: Json,
    access: (db: PoolClient) => Promise<void>,
    effect: (db: PoolClient) => Promise<Outcome>,
  ): Promise<Outcome> {
    this.gate(ctx, mode);
    return this.store.transaction(ctx.actor.actor_id, async (db) => {
      await access(db);
      const headerInput = { operation, submission, input },
        header = await this.store.receipt(
          db,
          ctx.actor.actor_id,
          `http:${operation}`,
          key,
          headerInput,
        ),
        old =
          header ??
          (await this.store.receipt(
            db,
            ctx.actor.actor_id,
            operation,
            submission,
            input,
          ));
      if (old) {
        if (!header)
          await this.store.record(
            db,
            ctx.actor.actor_id,
            `http:${operation}`,
            key,
            headerInput,
            old.data,
            old.status,
          );
        await this.finish(ctx, mode);
        return old;
      }
      const result = await effect(db);
      await this.finish(ctx, mode);
      await this.store.record(
        db,
        ctx.actor.actor_id,
        operation,
        submission,
        input,
        result.data,
        result.status,
      );
      await this.store.record(
        db,
        ctx.actor.actor_id,
        `http:${operation}`,
        key,
        headerInput,
        result.data,
        result.status,
      );
      return result;
    });
  }
  async uploadPostImage(ctx: Context, key: string, raw: unknown): Promise<Outcome> {
    this.gate(ctx, "member");
    const owner = ctx.actor.actor_id;
    const image = cleanPostImage(fields(raw, ["image"]).image);
    const uploadKey = fingerprint(this.store.receiptKey, { operation: "post.image", key });
    const digest = fingerprint(this.store.receiptKey, { image });
    return this.store.transaction(owner, async (db) => {
      const old = (
        await db.query(
          "SELECT id,payload_digest,post_id,expires_at>statement_timestamp() AS current FROM community_content.post_images WHERE owner_id=$1 AND upload_key_digest=$2",
          [owner, uploadKey],
        )
      ).rows[0];
      if (old) {
        if (!equal(old.payload_digest, digest))
          return fail(409, "submission_conflict", "This upload was used for a different photo.");
        if (!old.current && old.post_id === null)
          return fail(404, "image_unavailable", "Choose the photo again before posting.");
        await this.finish(ctx, "member");
        return { status: 201, data: { id: old.id } };
      }
      const full = (
        await db.query(
          "SELECT 1 FROM community_content.post_images WHERE owner_id=$1 AND post_id IS NULL AND expires_at>statement_timestamp() LIMIT 1 OFFSET 7",
          [owner],
        )
      ).rowCount;
      if (full)
        return fail(429, "pending_image_limit", "You have too many photos waiting to be posted.");
      const id = randomUUID();
      await db.query(
        "INSERT INTO community_content.post_images(id,owner_id,upload_key_digest,payload_digest,image_ciphertext) VALUES($1,$2,$3,$4,$5)",
        [id, owner, uploadKey, digest, this.store.cipher.seal({ image }, `post-image:${owner}:${id}`)],
      );
      await this.finish(ctx, "member");
      return { status: 201, data: { id } };
    });
  }
  async createPost(ctx: Context, key: string, raw: unknown): Promise<Outcome> {
    const input = fields(raw, ["submission_id", "body", "image_id"], ["submission_id", "body"]),
      submission = uuid(input.submission_id),
      imageId = input.image_id === undefined ? undefined : uuid(input.image_id),
      body = imageId && input.body === "" ? "" : text(input.body, 8000),
      payload = imageId ? { body, image_id: imageId } : { body };
    const result = await this.mutate(
      ctx,
      "member",
      key,
      "post.create",
      submission,
      payload,
      async (db) => {
        const old = (
          await db.query(
            "SELECT id FROM community_content.posts WHERE author_id=$1 AND submission_id=$2",
            [ctx.actor.actor_id, submission],
          )
        ).rows[0];
        if (old) await this.requirePost(ctx, String(old.id), db, false, true);
      },
      async (db) => {
        await this.policy(ctx, "profile.ensure", {}, key);
        const id = randomUUID(),
          now = new Date().toISOString();
        await db.query(
          "INSERT INTO community_content.posts(id,author_id,submission_id,payload_digest,body_ciphertext,created_at,updated_at) VALUES($1,$2,$3,$4,$5,$6,$6)",
          [
            id,
            ctx.actor.actor_id,
            submission,
            fingerprint(this.store.receiptKey, payload),
            this.store.cipher.seal({ body }, `post:${id}:body`),
            now,
          ],
        );
        if (imageId) {
          const updated = await db.query(
            "UPDATE community_content.post_images SET post_id=$1 WHERE id=$2 AND owner_id=$3 AND post_id IS NULL AND expires_at>statement_timestamp()",
            [id, imageId, ctx.actor.actor_id],
          );
          if (updated.rowCount !== 1)
            return fail(404, "image_unavailable", "Choose the photo again before posting.");
        }
        await this.store.event(
          db,
          ctx.actor.actor_id,
          "post_created",
          "communitypost",
          id,
          1,
          "",
        );
        const row = await this.postRow(ctx, id, db);
        return {
          data: this.postDto(row, await this.aliases(ctx, [row])),
          status: 201,
        };
      },
    );
    return {
      status: result.status,
      data: {
        ...result.data,
        has_image: result.data.has_image === true,
        viewer_has_bookmarked: result.data.viewer_has_bookmarked === true,
      },
    };
  }
  async createComment(
    ctx: Context,
    key: string,
    postId: string,
    raw: unknown,
  ): Promise<Outcome> {
    const input = fields(raw, ["submission_id", "body"]),
      submission = uuid(input.submission_id),
      body = text(input.body, 4000);
    return this.mutate(
      ctx,
      "member",
      key,
      "comment.create",
      submission,
      { post_id: postId, body },
      async (db) => {
        await this.requirePost(ctx, postId, db, false, true);
        const old = (
          await db.query(
            "SELECT status FROM community_content.comments WHERE author_id=$1 AND submission_id=$2",
            [ctx.actor.actor_id, submission],
          )
        ).rows[0];
        if (old && old.status !== "visible")
          return fail(404, "not_found", "This comment is unavailable.");
      },
      async (db) => {
        await this.policy(ctx, "profile.ensure", {}, key);
        const id = randomUUID(),
          now = new Date().toISOString();
        const row = (
          await db.query(
            "INSERT INTO community_content.comments(id,post_id,author_id,submission_id,payload_digest,body_ciphertext,created_at,updated_at) VALUES($1,$2,$3,$4,$5,$6,$7,$7) RETURNING *",
            [
              id,
              postId,
              ctx.actor.actor_id,
              submission,
              fingerprint(this.store.receiptKey, { post_id: postId, body }),
              this.store.cipher.seal({ body }, `comment:${id}:body`),
              now,
            ],
          )
        ).rows[0] as Row;
        await this.store.event(
          db,
          ctx.actor.actor_id,
          "comment_created",
          "communitycomment",
          id,
          1,
          "",
        );
        return {
          data: this.commentDto(row, await this.aliases(ctx, [row])),
          status: 201,
        };
      },
    );
  }
  async like(
    ctx: Context,
    key: string,
    postId: string,
    raw: unknown,
  ): Promise<Outcome> {
    const input = fields(raw, ["submission_id", "liked"]),
      submission = uuid(input.submission_id),
      liked = boolean(input.liked);
    return this.mutate(
      ctx,
      "member",
      key,
      "post.like",
      submission,
      { post_id: postId, liked },
      async (db) => {
        await this.requirePost(ctx, postId, db, false, true);
      },
      async (db) => {
        const changed = await db.query(
          `INSERT INTO community_content.likes AS likes(id,post_id,member_id,is_active,created_at,updated_at)
           VALUES($1,$2,$3,$4,now(),now())
           ON CONFLICT (post_id,member_id) DO UPDATE
           SET is_active=EXCLUDED.is_active,version=likes.version+1,updated_at=now()
           WHERE likes.is_active IS DISTINCT FROM EXCLUDED.is_active`,
          [randomUUID(), postId, ctx.actor.actor_id, liked],
        );
        const row = await this.postRow(ctx, postId, db);
        if (changed.rowCount) await db.query(
          "INSERT INTO community_content.outbox(kind,target_type,target_id,version) VALUES('engagement_changed','communitypost',$1,$2)",
          [postId, row.version],
        );
        return {
          data: {
            post_id: postId,
            liked,
            like_count: count(row.like_count),
            comment_count: count(row.comment_count),
          },
          status: 200,
        };
      },
    );
  }
  async createReport(
    ctx: Context,
    key: string,
    raw: unknown,
  ): Promise<Outcome> {
    const input = fields(raw, [
        "submission_id",
        "target_type",
        "target_id",
        "reason_code",
        "statement",
      ]),
      submission = uuid(input.submission_id),
      target = String(input.target_type),
      targetId = uuid(input.target_id),
      reason = String(input.reason_code),
      statement = text(input.statement, 4000);
    if (
      !["post", "comment", "member", "session"].includes(target) ||
      ![
        "harassment",
        "inappropriate_content",
        "privacy",
        "safety",
        "other",
      ].includes(reason)
    )
      return fail(
        400,
        "invalid_target",
        "Use a supported report target and reason.",
      );
    return this.mutate(
      ctx,
      "member",
      key,
      "report.create",
      submission,
      {
        target_type: target,
        target_id: targetId,
        reason_code: reason,
        statement,
      },
      async () => {},
      async (db) => {
        let snapshot: Json;
        if (target === "post" || target === "comment") {
          const source = (
            await db.query(
              `SELECT * FROM community_content.${table(target)} WHERE id=$1`,
              [targetId],
            )
          ).rows[0] as Row | undefined;
          if (!source)
            return fail(404, "not_found", "The report target is unavailable.");
          snapshot = {
            target_type: target,
            author_id: source.author_id,
            body: object(
              this.store.cipher.open(
                source.body_ciphertext,
                `${target}:${targetId}:body`,
              ),
            ).body,
            status: source.status,
            ...(target === "comment" ? { post_id: source.post_id } : {}),
          };
        } else {
          const policy = await this.policy(
            ctx,
            target === "member"
              ? "members.report_target"
              : "session.report_target",
            { [target === "member" ? "member_id" : "session_id"]: targetId },
          );
          if (policy.allowed !== true)
            return fail(404, "not_found", "The report target is unavailable.");
          snapshot = {
            target_type: target,
            [target === "member" ? "member_id" : "session_id"]: targetId,
          };
        }
        const id = randomUUID(),
          now = new Date().toISOString(),
          row = (
            await db.query(
              "INSERT INTO community_content.reports(id,reporter_id,submission_id,payload_digest,target_type,target_id,reason_code,statement_ciphertext,snapshot_ciphertext,created_at,updated_at) VALUES($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$10) RETURNING *",
              [
                id,
                ctx.actor.actor_id,
                submission,
                fingerprint(this.store.receiptKey, {
                  target,
                  targetId,
                  reason,
                  statement,
                }),
                target,
                targetId,
                reason,
                this.store.cipher.seal(
                  { reason_code: reason, statement },
                  `report:${id}:statement`,
                ),
                this.store.cipher.seal(snapshot, `report:${id}:snapshot`),
                now,
              ],
            )
          ).rows[0] as Row;
        await this.store.event(
          db,
          ctx.actor.actor_id,
          "report_created",
          "communityreport",
          id,
          1,
          "",
        );
        return { data: this.reportDto(row), status: 201 };
      },
    );
  }
  async reports(
    ctx: Context,
    limit: number,
    cursor?: string,
    status?: string,
    moderator = false,
  ): Promise<Json> {
    const mode = moderator ? "moderator" : "member";
    this.gate(ctx, mode);
    if (
      status !== undefined &&
      !["open", "in_review", "resolved"].includes(status)
    )
      return fail(400, "invalid_status", "Use a supported report state.");
    const scope = `reports:${moderator}:${status ?? "all"}`,
      after = this.store.readCursor(ctx.actor.actor_id, scope, cursor),
      values: unknown[] = [];
    let where = "TRUE";
    if (!moderator) {
      values.push(ctx.actor.actor_id);
      where += ` AND reporter_id=$${values.length}`;
    }
    if (status) {
      values.push(status);
      where += ` AND status=$${values.length}`;
    }
    if (after) {
      values.push(...after);
      where += ` AND (created_at,id)<($${values.length - 1}::timestamptz,$${values.length}::uuid)`;
    }
    values.push(limit + 1);
    const rows = (
        await this.store.pool.query(
          `SELECT *,created_at::text AS created_cursor FROM community_content.reports WHERE ${where} ORDER BY created_at DESC,id DESC LIMIT $${values.length}`,
          values,
        )
      ).rows as Row[],
      page = this.page(
        ctx,
        scope,
        moderator ? "moderation/reports/" : "reports/",
        rows,
        limit,
        status ? { status } : {},
      );
    page.results = (page.results as Row[]).map((row) =>
      this.reportDto(row, moderator, moderator),
    );
    await this.finish(ctx, mode);
    return page;
  }
  async report(ctx: Context, id: string, moderator = false): Promise<Json> {
    const mode = moderator ? "moderator" : "member";
    this.gate(ctx, mode);
    const values: unknown[] = [id];
    let where = "id=$1";
    if (!moderator) {
      values.push(ctx.actor.actor_id);
      where += " AND reporter_id=$2";
    }
    const row = (
      await this.store.pool.query(
        `SELECT * FROM community_content.reports WHERE ${where}`,
        values,
      )
    ).rows[0] as Row | undefined;
    if (!row) return fail(404, "not_found", "This report is unavailable.");
    await this.finish(ctx, mode);
    return this.reportDto(row, moderator);
  }
  async moderateContent(
    ctx: Context,
    key: string,
    target: string,
    id: string,
    raw: unknown,
  ): Promise<Outcome> {
    if (!["post", "comment"].includes(target))
      return fail(400, "invalid_target", "Use post or comment.");
    const input = fields(raw, ["expected_version", "action", "note"]),
      expected = version(input.expected_version),
      action = String(input.action),
      note = text(input.note, 4000);
    if (!["remove", "restore"].includes(action))
      return fail(400, "invalid_action", "Use remove or restore.");
    return this.mutate(
      ctx,
      "moderator",
      key,
      `moderate.${target}`,
      key,
      { target, id, expected_version: expected, action, note },
      async () => {},
      async (db) => {
        const row = (
          await db.query(
            `SELECT * FROM community_content.${table(target)} WHERE id=$1 FOR UPDATE`,
            [id],
          )
        ).rows[0] as Row | undefined;
        if (!row) return fail(404, "not_found", "This content is unavailable.");
        const status = action === "remove" ? "removed" : "visible";
        if (row.version !== expected || row.status === status)
          return fail(
            409,
            "version_conflict",
            "Refresh the content before moderating.",
          );
        if (target === "post" && action === "restore" && await this.authorDeleted(db, id, expected))
          return fail(409, "post_deleted", "The author deleted this post.");
        await db.query(
          `UPDATE community_content.${table(target)} SET status=$2,version=version+1,updated_at=$3 WHERE id=$1`,
          [id, status, new Date().toISOString()],
        );
        await this.store.event(
          db,
          ctx.actor.actor_id,
          action === "remove" ? "content_removed" : "content_restored",
          target === "post" ? "communitypost" : "communitycomment",
          id,
          expected + 1,
          note,
        );
        return { data: { id, status, version: expected + 1 }, status: 200 };
      },
    );
  }
  async moderateReport(
    ctx: Context,
    key: string,
    id: string,
    raw: unknown,
  ): Promise<Outcome> {
    const input = fields(
        raw,
        ["expected_version", "action", "note", "resolution_code"],
        ["expected_version", "action", "note"],
      ),
      expected = version(input.expected_version),
      action = String(input.action),
      note = text(input.note, 4000);
    if (
      !["start", "resolve", "reopen"].includes(action) ||
      (action === "resolve" &&
        !["action_taken", "dismissed", "escalated"].includes(
          String(input.resolution_code),
        )) ||
      (action !== "resolve" && input.resolution_code !== undefined)
    )
      return fail(
        400,
        "invalid_action",
        "Use a supported report transition and resolution.",
      );
    return this.mutate(
      ctx,
      "moderator",
      key,
      "moderate.report",
      key,
      { id, ...input },
      async () => {},
      async (db) => {
        const row = (
          await db.query(
            "SELECT * FROM community_content.reports WHERE id=$1 FOR UPDATE",
            [id],
          )
        ).rows[0] as Row | undefined;
        if (!row) return fail(404, "not_found", "This report is unavailable.");
        const status =
          action === "start"
            ? "in_review"
            : action === "resolve"
              ? "resolved"
              : "open";
        if (
          row.version !== expected ||
          row.status === status ||
          (action === "reopen" && row.status !== "resolved") ||
          (action === "start" && row.status !== "open")
        )
          return fail(
            409,
            "version_conflict",
            "Refresh the report before moderating.",
          );
        const changed = (
          await db.query(
            "UPDATE community_content.reports SET status=$2,version=version+1,resolved_at=$3,updated_at=$4 WHERE id=$1 RETURNING *",
            [
              id,
              status,
              status === "resolved" ? new Date().toISOString() : null,
              new Date().toISOString(),
            ],
          )
        ).rows[0] as Row;
        await this.store.event(
          db,
          ctx.actor.actor_id,
          `report_${action}`,
          "communityreport",
          id,
          expected + 1,
          canonical({
            note,
            ...(input.resolution_code
              ? { resolution_code: input.resolution_code }
              : {}),
          }),
        );
        return { data: this.reportDto(changed, true), status: 200 };
      },
    );
  }
  async history(
    ctx: Context,
    target: string,
    id: string,
    limit: number,
    cursor?: string,
  ): Promise<Json> {
    this.gate(ctx, "moderator");
    if (
      ![
        "communitypost",
        "communitycomment",
        "communityreport",
        "communityrestriction",
      ].includes(target)
    )
      return fail(400, "invalid_target", "Use a supported history target.");
    const scope = `history:${target}:${id}`,
      after = this.store.readCursor(ctx.actor.actor_id, scope, cursor),
      values: unknown[] = [target, id];
    let where = "target_type=$1 AND target_id=$2";
    if (after) {
      values.push(...after);
      where += ` AND (created_at,id)<($${values.length - 1}::timestamptz,$${values.length}::uuid)`;
    }
    values.push(limit + 1);
    const rows = (
        await this.store.pool.query(
          `SELECT *,created_at::text AS created_cursor FROM community_content.events WHERE ${where} ORDER BY created_at DESC,id DESC LIMIT $${values.length}`,
          values,
        )
      ).rows as Row[],
      page = this.page(
        ctx,
        scope,
        `moderation/history/${target}/${id}/`,
        rows,
        limit,
      );
    page.results = (page.results as Row[]).map((row) => ({
      id: row.id,
      actor_id: row.actor_id,
      action: row.action,
      target_type: row.target_type,
      target_id: row.target_id,
      version: row.version,
      created_at: iso(row.created_at),
      note: object(
        this.store.cipher.open(row.note_ciphertext, `event:${row.id}:note`),
      ).note,
    }));
    await this.finish(ctx, "moderator");
    return page;
  }
  async restrict(
    ctx: Context,
    key: string,
    memberId: string,
    raw: unknown,
  ): Promise<Outcome> {
    const input = fields(
        raw,
        ["expected_version", "is_suspended", "suspended_until", "note"],
        ["expected_version", "is_suspended", "note"],
      ),
      expected = version(input.expected_version, 0),
      suspended = boolean(input.is_suspended),
      note = text(input.note, 4000);
    const eventId = fingerprint(this.store.receiptKey, {
      actor: ctx.actor.actor_id,
      key,
      memberId,
    });
    const effectId = `${eventId.slice(0, 8)}-${eventId.slice(8, 12)}-4${eventId.slice(13, 16)}-8${eventId.slice(17, 20)}-${eventId.slice(20, 32)}`;
    return this.mutate(
      ctx,
      "moderator",
      key,
      "member.restrict",
      key,
      { member_id: memberId, ...input },
      async () => {},
      async (db) => {
        const result = await this.policy(
          ctx,
          "members.restrict",
          {
            member_id: memberId,
            expected_version: expected,
            is_suspended: suspended,
            event_id: effectId,
            ...(input.suspended_until !== undefined
              ? { suspended_until: input.suspended_until }
              : {}),
          },
          key,
        );
        await this.store.event(
          db,
          ctx.actor.actor_id,
          "member_restricted",
          "communityrestriction",
          uuid(result.id),
          Number(result.version),
          note,
          effectId,
        );
        return { data: result, status: 200 };
      },
    );
  }
}
