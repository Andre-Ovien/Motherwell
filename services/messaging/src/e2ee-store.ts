import { Pool, type PoolClient } from "pg";
import { fail, uuidPattern, type Page } from "./types.js";
import { decodeCursor, cursorFor } from "./store.js";
import {
  fingerprint,
  roomId,
  publicConversation,
  type E2eeConversation,
  type DeviceKeys,
  type CipherEvent,
  type CipherHistoryPage,
} from "./e2ee-types.js";
export function conversation(row: Record<string, unknown>): E2eeConversation {
  return {
    ...row,
    topic: null,
    automation_active: false,
    room_id: roomId(row.id as string),
    created_at: new Date(row.created_at as string).toISOString(),
    updated_at: new Date(row.updated_at as string).toISOString(),
    last_event_at: new Date(row.last_event_at as string).toISOString(),
  } as E2eeConversation;
}
export class E2eeStore {
  constructor(
    readonly pool: Pool,
    readonly receiptKey: Buffer,
  ) {}
  async ready() {
    await this.pool.query("SELECT 1 FROM messaging_e2ee.conversations LIMIT 0");
  }
  async transaction<T>(
    lock: string,
    work: (db: PoolClient) => Promise<T>,
  ): Promise<T> {
    const db = await this.pool.connect();
    try {
      await db.query("BEGIN");
      await db.query("SET LOCAL lock_timeout='3s'");
      await db.query("SET LOCAL statement_timeout='5s'");
      const rosterWrite =
        lock.startsWith("publish-device:") || lock.startsWith("revoke-device:");
      await db.query(
        rosterWrite
          ? "SELECT pg_advisory_xact_lock(hashtextextended($1,0))"
          : "SELECT pg_advisory_xact_lock_shared(hashtextextended($1,0))",
        ["motherwell-e2ee-roster"],
      );
      await db.query("SELECT pg_advisory_xact_lock(hashtextextended($1,0))", [
        lock,
      ]);
      const value = await work(db);
      await db.query("COMMIT");
      return value;
    } catch (e) {
      await db.query("ROLLBACK").catch(() => undefined);
      throw e;
    } finally {
      db.release();
    }
  }
  async requestCare(id: string, urgent: boolean, db: PoolClient) {
    await db.query(
      `INSERT INTO messaging_e2ee.care_requests AS pending (conversation_id,requested_at,urgent)
       VALUES ($1,clock_timestamp(),$2)
       ON CONFLICT (conversation_id) DO UPDATE SET urgent=pending.urgent OR EXCLUDED.urgent`,
      [id, urgent],
    );
  }
  async clearCareRequest(id: string, db: PoolClient) {
    await db.query(
      "DELETE FROM messaging_e2ee.care_requests WHERE conversation_id=$1",
      [id],
    );
  }
  async careRequests(
    staff: string,
    members: string[],
    cursor?: [boolean, string, string],
  ) {
    const rows = await this.pool.query(
      `SELECT c.id,c.member_id,p.urgent,p.requested_at,count(*) OVER ()::int AS remaining
         FROM messaging_e2ee.care_requests p
         JOIN messaging_e2ee.conversations c ON c.id=p.conversation_id
        WHERE c.member_id=ANY($1::uuid[]) AND c.state IN ('awaiting_assignment','awaiting_staff','staff_active')
          AND (c.assigned_to_id IS NULL OR c.assigned_to_id=$2)
          AND ($3::boolean IS NULL OR (NOT p.urgent,p.requested_at,c.id)>(NOT $3,$4::timestamptz,$5::uuid))
        ORDER BY p.urgent DESC,p.requested_at,c.id LIMIT 20`,
      [members, staff, ...(cursor ?? [null, null, null])],
    );
    return {
      remaining: rows.rows[0]?.remaining ?? 0,
      requests: rows.rows.map(({ id, member_id, urgent, requested_at }) => ({
        id,
        member_id,
        urgent,
        requested_at,
      })),
    };
  }
  async device(
    account: string,
    id: string,
    db: PoolClient | Pool = this.pool,
  ): Promise<DeviceKeys | null> {
    const r = await db.query(
      "SELECT device_keys FROM messaging_e2ee.devices d WHERE account_id=$1 AND device_id=$2 AND NOT EXISTS(SELECT 1 FROM messaging_e2ee.device_revocations r WHERE r.account_id=d.account_id AND r.device_id=d.device_id)",
      [account, id],
    );
    return r.rows[0]?.device_keys ?? null;
  }
  async get(
    id: string,
    db: PoolClient | Pool = this.pool,
    lock = false,
  ): Promise<E2eeConversation> {
    const r = await db.query(
      `SELECT * FROM messaging_e2ee.conversations WHERE id=$1${lock ? " FOR UPDATE" : ""}`,
      [id],
    );
    if (!r.rows[0])
      return fail(404, "not_found", "This conversation is unavailable.");
    return conversation(r.rows[0]);
  }
  async save(c: E2eeConversation, db: PoolClient) {
    await db.query(
      "UPDATE messaging_e2ee.conversations SET state=$2,priority=$3,callback_requested=$4,version=$5,assigned_to_id=$6,roster_generation=$7,roster_fingerprint=$8,updated_at=$9,last_event_at=$10 WHERE id=$1",
      [
        c.id,
        c.state,
        c.priority,
        c.callback_requested,
        c.version,
        c.assigned_to_id,
        c.roster_generation,
        c.roster_fingerprint,
        c.updated_at,
        c.last_event_at,
      ],
    );
  }
  async lockConversations(
    ids: string[],
    db: PoolClient,
  ): Promise<E2eeConversation[]> {
    if (!ids.length) return [];
    const rows = await db.query(
      "SELECT * FROM messaging_e2ee.conversations WHERE id=ANY($1::uuid[]) ORDER BY id FOR UPDATE",
      [ids],
    );
    return rows.rows.map(conversation);
  }
  async participantConversationIds(
    actorId: string,
    db: PoolClient,
  ): Promise<string[]> {
    const rows = await db.query(
      "SELECT id FROM messaging_e2ee.conversations WHERE member_id=$1 OR assigned_to_id=$1 ORDER BY id LIMIT 101",
      [actorId],
    );
    return rows.rows.map((row) => row.id as string);
  }
  async devices(accounts: string[], db: PoolClient): Promise<DeviceKeys[]> {
    if (!accounts.length) return [];
    // Every caller holds the roster transaction lock while reading device keys.
    const r = await db.query(
      "SELECT device_keys FROM messaging_e2ee.devices d WHERE account_id=ANY($1::uuid[]) AND NOT EXISTS(SELECT 1 FROM messaging_e2ee.device_revocations r WHERE r.account_id=d.account_id AND r.device_id=d.device_id) ORDER BY account_id,device_id",
      [accounts],
    );
    return r.rows.map((r) => r.device_keys as DeviceKeys);
  }
  async inbox(
    accounts: string[],
    limit: number,
    cursor?: string,
  ): Promise<Page<E2eeConversation>> {
    const key = decodeCursor(cursor);
    const r = await this.pool.query(
      "SELECT * FROM messaging_e2ee.conversations WHERE member_id=ANY($1::uuid[]) AND ($2::timestamptz IS NULL OR (last_event_at,id)<($2::timestamptz,$3::uuid)) ORDER BY last_event_at DESC,id DESC LIMIT $4",
      [accounts, key?.[0] ?? null, key?.[1] ?? null, limit + 1],
    );
    const results = r.rows
        .slice(0, limit)
        .map((row) => publicConversation(conversation(row))),
      last = results.at(-1);
    return {
      results,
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
    db: PoolClient | Pool = this.pool,
    newestFirst = false,
    careProviderMemberId?: string,
  ): Promise<CipherHistoryPage> {
    const key = decodeCursor(cursor);
    const comparison = newestFirst ? "<" : ">";
    const sort = newestFirst ? "created_at DESC,id DESC" : "created_at,id";
    const r = await db.query(
      `SELECT id,event,created_at FROM messaging_e2ee.events WHERE conversation_id=$1 AND ($2::timestamptz IS NULL OR (created_at,id)${comparison}($2::timestamptz,$3::uuid)) ORDER BY ${sort} LIMIT $4`,
      [id, key?.[0] ?? null, key?.[1] ?? null, limit + 1],
    );
    const last = r.rows[Math.min(r.rows.length, limit) - 1];
    const events = r.rows.slice(0, limit);
    const page: CipherHistoryPage = {
      results: events.map((row) => row.event as CipherEvent),
      next_cursor:
        r.rows.length > limit && last
          ? cursorFor(new Date(last.created_at).toISOString(), last.id)
          : null,
    };
    if (careProviderMemberId) {
      page.care_providers = await this.eventCareProviders(
        id,
        careProviderMemberId,
        events.map((event) => event.id as string),
        db,
      );
    }
    return page;
  }
  private async eventCareProviders(
    id: string,
    memberId: string,
    eventIds: string[],
    db: PoolClient | Pool,
  ): Promise<Record<string, string>> {
    if (!eventIds.length) return {};
    // An immutable send receipt captures the assignment even after a transfer.
    const r = await db.query<{ event_id: string; provider_id: string }>(
      `SELECT '$' || e.id::text AS event_id,
              min(lower(r.response #>> '{conversation,assigned_to_id}')) AS provider_id
         FROM messaging_e2ee.events e
         JOIN messaging_e2ee.conversations c ON c.id=e.conversation_id
         JOIN messaging_e2ee.receipts r
           ON r.conversation_id=e.conversation_id
          AND r.actor_id=e.sender_id
          AND r.device_id=e.sender_device
          AND r.response #>> '{event,event_id}'='$' || e.id::text
        WHERE e.conversation_id=$1 AND c.member_id=$2 AND e.id=ANY($3::uuid[])
          AND r.response->'created'='true'::jsonb
          AND r.response->'event'=e.event
          AND e.event->>'event_id'='$' || e.id::text
          AND e.event->>'room_id'='!' || c.id::text || ':motherwell.local'
          AND e.event->>'sender'='@' || e.sender_id::text || ':motherwell.local'
          AND e.event->>'type'='m.room.encrypted'
          AND r.response #>> '{conversation,id}'=c.id::text
          AND r.response #>> '{conversation,member_id}'=c.member_id::text
          AND r.response #>> '{conversation,room_id}'='!' || c.id::text || ':motherwell.local'
          AND r.response #>> '{conversation,roster_generation}'=e.roster_generation::text
          AND (r.response #>> '{conversation,assigned_to_id}') ~ $4
          AND lower(r.response #>> '{conversation,assigned_to_id}')<>c.member_id::text
          AND (e.sender_id=c.member_id OR
               e.sender_id::text=lower(r.response #>> '{conversation,assigned_to_id}'))
        GROUP BY e.id
       HAVING count(*)=1`,
      [id, memberId, eventIds, uuidPattern],
    );
    return Object.fromEntries(
      r.rows.map(({ event_id, provider_id }) => [event_id, provider_id]),
    );
  }
  async receipt<T>(
    db: PoolClient,
    actor: string,
    device: string,
    request: string,
    input: unknown,
  ): Promise<T | null> {
    const r = await db.query(
      "SELECT request_hash,response FROM messaging_e2ee.receipts WHERE actor_id=$1 AND device_id=$2 AND request_id=$3",
      [actor, device, request],
    );
    const row = r.rows[0];
    if (!row) return null;
    if (row.request_hash !== fingerprint(this.receiptKey, input))
      return fail(
        409,
        "submission_conflict",
        "This submission identifier was already used.",
      );
    return row.response as T;
  }
  async record(
    db: PoolClient,
    actor: string,
    device: string,
    request: string,
    input: unknown,
    response: unknown,
    cid: string | null,
  ) {
    await db.query(
      "INSERT INTO messaging_e2ee.receipts(actor_id,device_id,request_id,request_hash,conversation_id,response) VALUES($1,$2,$3,$4,$5,$6)",
      [
        actor,
        device,
        request,
        fingerprint(this.receiptKey, input),
        cid,
        response,
      ],
    );
  }
  async invalidate(db: PoolClient, c: E2eeConversation) {
    await db.query(
      "INSERT INTO messaging_e2ee.outbox(conversation_id,member_id,version) VALUES($1,$2,$3)",
      [c.id, c.member_id, c.version],
    );
  }
}
