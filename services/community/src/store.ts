import { type Pool, type PoolClient } from "pg";
import { randomUUID } from "node:crypto";
import { ContentCipher, equal, fingerprint } from "./crypto.js";
import { fail, uuidPattern, type Json, type Row } from "./types.js";
export type Database = Pool | PoolClient;
export class Store {
  constructor(
    readonly pool: Pool,
    readonly cipher: ContentCipher,
    readonly receiptKey: Buffer,
  ) {}
  async ready() {
    await this.pool.query("SELECT 1 FROM community_content.posts, community_content.post_images LIMIT 0");
  }
  async prunePostImages() {
    await this.pool.query(`DELETE FROM community_content.post_images WHERE id IN (
      SELECT id FROM community_content.post_images
      WHERE post_id IS NULL AND expires_at<=statement_timestamp()
      ORDER BY expires_at,id LIMIT 100 FOR UPDATE SKIP LOCKED
    )`);
  }
  async transaction<T>(
    actor: string,
    work: (db: PoolClient) => Promise<T>,
  ): Promise<T> {
    const db = await this.pool.connect();
    try {
      await db.query("BEGIN");
      await db.query("SET LOCAL lock_timeout='3s'");
      await db.query("SET LOCAL statement_timeout='5s'");
      await db.query("SELECT pg_advisory_xact_lock(hashtextextended($1,0))", [
        `community:actor:${actor}`,
      ]);
      const result = await work(db);
      await db.query("COMMIT");
      return result;
    } catch (error) {
      await db.query("ROLLBACK").catch(() => undefined);
      throw error;
    } finally {
      db.release();
    }
  }
  async receipt(
    db: Database,
    actor: string,
    operation: string,
    id: string,
    input: unknown,
  ): Promise<{ data: Json; status: number } | null> {
    const requestKey = fingerprint(this.receiptKey, { operation, id }),
      digest = fingerprint(this.receiptKey, input);
    const row = (
      await db.query(
        "SELECT * FROM community_content.receipts WHERE actor_id=$1 AND operation=$2 AND request_key=$3",
        [actor, operation, requestKey],
      )
    ).rows[0] as Row | undefined;
    if (!row) return null;
    if (!equal(String(row.payload_digest), digest))
      return fail(
        409,
        "submission_conflict",
        "This submission was used for different content.",
      );
    return {
      data: this.cipher.open(
        row.response_ciphertext,
        `receipt:${actor}:${operation}:${requestKey}`,
      ) as Json,
      status: Number(row.response_status),
    };
  }
  async record(
    db: PoolClient,
    actor: string,
    operation: string,
    id: string,
    input: unknown,
    data: Json,
    status: number,
  ) {
    const requestKey = fingerprint(this.receiptKey, { operation, id });
    await db.query(
      "INSERT INTO community_content.receipts(actor_id,operation,request_key,payload_digest,response_ciphertext,response_status) VALUES($1,$2,$3,$4,$5,$6)",
      [
        actor,
        operation,
        requestKey,
        fingerprint(this.receiptKey, input),
        this.cipher.seal(data, `receipt:${actor}:${operation}:${requestKey}`),
        status,
      ],
    );
  }
  cursor(actor: string, scope: string, row: Row) {
    const body = Buffer.from(
      JSON.stringify({ actor, scope, time: row.created_cursor, id: row.id }),
    ).toString("base64url");
    return Buffer.from(
      `${body}.${fingerprint(this.receiptKey, { cursor: body })}`,
    ).toString("base64url");
  }
  readCursor(
    actor: string,
    scope: string,
    value?: string,
  ): [string, string] | null {
    if (!value) return null;
    try {
      if (value.length > 2048 || !/^[A-Za-z0-9_-]+$/.test(value))
        throw new Error();
      const decoded = Buffer.from(value, "base64url");
      if (decoded.toString("base64url") !== value) throw new Error();
      const signed = decoded.toString();
      if (!/^[A-Za-z0-9_-]+\.[a-f0-9]{64}$/.test(signed)) throw new Error();
      const [body, mac] = signed.split(".");
      if (!equal(fingerprint(this.receiptKey, { cursor: body }), mac!))
        throw new Error();
      const input = JSON.parse(Buffer.from(body!, "base64url").toString());
      if (
        input.actor !== actor ||
        input.scope !== scope ||
        typeof input.time !== "string" ||
        input.time.length > 100 ||
        !Number.isFinite(Date.parse(input.time)) ||
        typeof input.id !== "string" ||
        !uuidPattern.test(input.id)
      )
        throw new Error();
      return [input.time, input.id];
    } catch {
      return fail(
        400,
        "invalid_cursor",
        "Use the returned Community page cursor.",
      );
    }
  }
  async event(
    db: PoolClient,
    actor: string,
    action: string,
    type: string,
    id: string,
    version: number,
    note: string,
    eventId?: string,
  ) {
    const event = eventId ?? randomUUID(),
      now = new Date().toISOString();
    await db.query(
      "INSERT INTO community_content.events(id,actor_id,action,target_type,target_id,version,note_ciphertext,created_at) VALUES($1,$2,$3,$4,$5,$6,$7,$8)",
      [
        event,
        actor,
        action,
        type,
        id,
        version,
        this.cipher.seal({ note }, `event:${event}:note`),
        now,
      ],
    );
    await db.query(
      "INSERT INTO community_content.outbox(kind,target_type,target_id,version) VALUES($1,$2,$3,$4)",
      [action, type, id, version],
    );
  }
}
