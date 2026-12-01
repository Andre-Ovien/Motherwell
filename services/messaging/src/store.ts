import { Pool, type PoolClient } from "pg";
import { Vault } from "./crypto.js";
import {
  fail,
  type Conversation,
  type Event,
  type Mutation,
  type Page,
  uuidPattern,
} from "./types.js";
export interface Receipt {
  hash: string;
  conversation_id: string;
  response: Mutation;
}
export interface Tx {
  get(id: string): Promise<Conversation | null>;
  receipt(actor: string, id: string): Promise<Receipt | null>;
  insert(c: Conversation): Promise<void>;
  save(c: Conversation): Promise<void>;
  event(e: Event): Promise<void>;
  record(
    actor: string,
    id: string,
    hash: string,
    response: Mutation,
  ): Promise<void>;
  invalidate(c: Conversation): Promise<void>;
}
export interface Store {
  get(id: string): Promise<Conversation | null>;
  inbox(
    members: string[],
    limit: number,
    cursor?: string,
  ): Promise<Page<Conversation>>;
  history(id: string, limit: number, cursor?: string): Promise<Page<Event>>;
  transaction<T>(
    actor: string,
    submission: string,
    work: (tx: Tx) => Promise<T>,
  ): Promise<T>;
  ready(): Promise<void>;
}
export function decodeCursor(value?: string): [string, string] | null {
  if (!value) return null;
  try {
    if (value.length > 1024 || !/^[A-Za-z0-9_-]+$/.test(value))
      throw new Error();
    const a: unknown = JSON.parse(Buffer.from(value, "base64url").toString());
    if (
      !Array.isArray(a) ||
      a.length !== 2 ||
      typeof a[0] !== "string" ||
      typeof a[1] !== "string" ||
      !Number.isFinite(Date.parse(a[0])) ||
      new Date(a[0]).toISOString() !== a[0] ||
      !new RegExp(uuidPattern).test(a[1])
    )
      throw new Error();
    return [new Date(a[0]).toISOString(), a[1]];
  } catch {
    return fail(400, "invalid_cursor", "The page cursor is invalid.");
  }
}
export const cursorFor = (date: string, id: string): string =>
  Buffer.from(JSON.stringify([date, id])).toString("base64url");
function conversation(row: Record<string, unknown>): Conversation {
  const r = { ...row };
  for (const key of ["created_at", "updated_at", "last_event_at"])
    r[key] = new Date(r[key] as string | Date).toISOString();
  return r as unknown as Conversation;
}
export class PgStore implements Store {
  constructor(
    readonly pool: Pool,
    private readonly vault: Vault,
  ) {}
  async ready(): Promise<void> {
    await this.pool.query(
      "SELECT 1 FROM messaging_service.conversations LIMIT 0",
    );
  }
  async get(id: string): Promise<Conversation | null> {
    const r = await this.pool.query(
      "SELECT * FROM messaging_service.conversations WHERE id=$1",
      [id],
    );
    return r.rows[0] ? conversation(r.rows[0]) : null;
  }
  async inbox(
    members: string[],
    limit: number,
    cursor?: string,
  ): Promise<Page<Conversation>> {
    const key = decodeCursor(cursor);
    const r = await this.pool.query(
      "SELECT * FROM messaging_service.conversations WHERE member_id=ANY($1::uuid[]) AND ($2::timestamptz IS NULL OR (last_event_at,id)<($2::timestamptz,$3::uuid)) ORDER BY last_event_at DESC,id DESC LIMIT $4",
      [members, key?.[0] ?? null, key?.[1] ?? null, limit + 1],
    );
    const rows = r.rows.slice(0, limit).map(conversation),
      last = rows.at(-1);
    return {
      results: rows,
      next_cursor:
        r.rows.length > limit && last
          ? cursorFor(last.last_event_at, last.id)
          : null,
    };
  }
  async history(
    id: string,
    limit: number,
    cursor?: string,
  ): Promise<Page<Event>> {
    const key = decodeCursor(cursor);
    const r = await this.pool.query(
      "SELECT * FROM messaging_service.events WHERE conversation_id=$1 AND ($2::timestamptz IS NULL OR (created_at,id)>($2::timestamptz,$3::uuid)) ORDER BY created_at,id LIMIT $4",
      [id, key?.[0] ?? null, key?.[1] ?? null, limit + 1],
    );
    const rows = r.rows
        .slice(0, limit)
        .map((row) =>
          this.vault.open<Event>(row.encrypted_payload, `event:${row.id}`),
        ),
      last = rows.at(-1);
    return {
      results: rows,
      next_cursor:
        r.rows.length > limit && last
          ? cursorFor(last.created_at, last.id)
          : null,
    };
  }
  async transaction<T>(
    actor: string,
    submission: string,
    work: (tx: Tx) => Promise<T>,
  ): Promise<T> {
    const client = await this.pool.connect();
    try {
      await client.query("BEGIN");
      await client.query("SET LOCAL lock_timeout='3s'");
      await client.query("SET LOCAL statement_timeout='5s'");
      await client.query(
        "SELECT pg_advisory_xact_lock(hashtextextended($1,0))",
        [`${actor}:${submission}`],
      );
      const tx = this.tx(client);
      const result = await work(tx);
      await client.query("COMMIT");
      return result;
    } catch (error) {
      await client.query("ROLLBACK").catch(() => undefined);
      throw error;
    } finally {
      client.release();
    }
  }
  private tx(client: PoolClient): Tx {
    return {
      get: async (id) => {
        const r = await client.query(
          "SELECT * FROM messaging_service.conversations WHERE id=$1 FOR UPDATE",
          [id],
        );
        return r.rows[0] ? conversation(r.rows[0]) : null;
      },
      receipt: async (actor, id) => {
        const r = await client.query(
          "SELECT * FROM messaging_service.receipts WHERE actor_id=$1 AND submission_id=$2",
          [actor, id],
        );
        const row = r.rows[0];
        return row
          ? {
              hash: row.request_hash,
              conversation_id: row.conversation_id,
              response: this.vault.open<Mutation>(
                row.encrypted_response,
                `receipt:${actor}:${id}`,
              ),
            }
          : null;
      },
      insert: async (c) => {
        await client.query(
          "INSERT INTO messaging_service.conversations (id,member_id,state,topic,priority,callback_requested,automation_active,version,assigned_to_id,created_at,updated_at,last_event_at) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12)",
          [
            c.id,
            c.member_id,
            c.state,
            c.topic,
            c.priority,
            c.callback_requested,
            c.automation_active,
            c.version,
            c.assigned_to_id,
            c.created_at,
            c.updated_at,
            c.last_event_at,
          ],
        );
      },
      save: async (c) => {
        await client.query(
          "UPDATE messaging_service.conversations SET state=$2,topic=$3,priority=$4,callback_requested=$5,automation_active=$6,version=$7,assigned_to_id=$8,updated_at=$9,last_event_at=$10 WHERE id=$1",
          [
            c.id,
            c.state,
            c.topic,
            c.priority,
            c.callback_requested,
            c.automation_active,
            c.version,
            c.assigned_to_id,
            c.updated_at,
            c.last_event_at,
          ],
        );
      },
      event: async (e) => {
        await client.query(
          "INSERT INTO messaging_service.events (id,conversation_id,origin,sender_id,kind,encrypted_payload,created_at) VALUES ($1,$2,$3,$4,$5,$6,$7)",
          [
            e.id,
            e.conversation_id,
            e.origin,
            e.sender_id,
            e.kind,
            this.vault.seal(e, `event:${e.id}`),
            e.created_at,
          ],
        );
      },
      record: async (actor, id, hash, response) => {
        await client.query(
          "INSERT INTO messaging_service.receipts(actor_id,submission_id,request_hash,conversation_id,encrypted_response) VALUES ($1,$2,$3,$4,$5)",
          [
            actor,
            id,
            hash,
            response.conversation.id,
            this.vault.seal(response, `receipt:${actor}:${id}`),
          ],
        );
      },
      invalidate: async (c) => {
        await client.query(
          "INSERT INTO messaging_service.outbox(conversation_id,member_id,version) VALUES ($1,$2,$3)",
          [c.id, c.member_id, c.version],
        );
      },
    };
  }
}
