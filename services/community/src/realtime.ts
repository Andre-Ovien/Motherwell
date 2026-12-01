import { setTimeout } from "node:timers/promises";
import { createClient } from "redis";
import type { Pool, PoolClient } from "pg";

async function redisResult<T>(command: Promise<T>): Promise<T> {
  const deadline = new AbortController();
  try {
    return await Promise.race([
      command,
      setTimeout(3000, undefined, { signal: deadline.signal, ref: false }).then(() => {
        throw new Error("Community invalidations timeout");
      }),
    ]);
  } finally {
    deadline.abort();
  }
}

/** Only opaque invalidation metadata enters Redis; bodies stay in encrypted PG. */
export class Realtime {
  private readonly client;
  private timer: NodeJS.Timeout | undefined;
  private flushing = false;
  constructor(
    url: string,
    private readonly pool: Pool,
    private readonly namespace: string,
  ) {
    this.client = createClient({
      url,
      disableOfflineQueue: true,
      commandsQueueMaxLength: 128,
      commandOptions: { timeout: 3000 },
      socket: {
        connectTimeout: 3000,
        reconnectStrategy: (retries) => Math.min(retries * 100, 2000),
      },
    });
    this.client.on("error", () => undefined);
  }
  async start() {
    await this.client.connect();
    this.timer = setInterval(() => void this.flush(), 300);
    this.timer.unref();
  }
  async ready() {
    if (!this.client.isReady)
      throw new Error("Community invalidations unavailable");
    await redisResult(this.client.ping());
  }
  async flush() {
    if (this.flushing || !this.client.isReady) return;
    this.flushing = true;
    let db: PoolClient | undefined;
    try {
      db = await this.pool.connect();
      await db.query("BEGIN");
      const rows = (
        await db.query(
          "SELECT id,kind,target_type,target_id,version FROM community_content.outbox WHERE published_at IS NULL ORDER BY id LIMIT 50 FOR UPDATE SKIP LOCKED",
        )
      ).rows;
      await redisResult(Promise.all(rows.map((row) =>
        this.client.publish(
          `${this.namespace}:invalidations`,
          JSON.stringify({
            type: row.kind,
            target_type: row.target_type,
            id: row.target_id,
            version: row.version,
          }),
        ),
      )));
      if (rows.length)
        await db.query(
          "UPDATE community_content.outbox SET published_at=now() WHERE id=ANY($1::bigint[])",
          [rows.map((row) => row.id)],
        );
      await db.query("COMMIT");
    } catch {
      await db?.query("ROLLBACK").catch(() => undefined);
    } finally {
      db?.release();
      this.flushing = false;
    }
  }
  async close() {
    if (this.timer) clearInterval(this.timer);
    // End pending publishes so the flush can release its PostgreSQL client.
    if (this.client.isOpen) this.client.destroy();
  }
}
