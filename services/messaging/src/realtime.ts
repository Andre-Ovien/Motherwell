import { EventEmitter } from "node:events";
import type { Pool } from "pg";
import { createClient } from "redis";
export interface Invalidation {
  conversation_id: string;
  member_id: string;
  version: number;
}
export interface Realtime {
  ready(): Promise<void>;
  onInvalidation(fn: (event: Invalidation) => void): () => void;
  onUnavailable(fn: () => void): () => void;
  close(): Promise<void>;
}
export class RedisRealtime implements Realtime {
  private readonly publisher;
  private readonly subscriber;
  private readonly events = new EventEmitter();
  private timer: NodeJS.Timeout | undefined;
  private publishing = false;
  private closing = false;
  private readonly channel: string;
  constructor(
    url: string,
    private readonly pool: Pool,
    namespace = "motherwell:messages:v1",
  ) {
    if (!/^[A-Za-z0-9:_-]{1,100}$/.test(namespace))
      throw new Error("Invalid Redis namespace");
    this.channel = `${namespace}:invalidations`;
    this.publisher = createClient({
      url,
      socket: {
        connectTimeout: 3000,
        reconnectStrategy: (retries) => Math.min(retries * 100, 2000),
      },
    });
    this.subscriber = this.publisher.duplicate();
    for (const client of [this.publisher, this.subscriber])
      client.on("error", () => this.events.emit("unavailable"));
    this.events.setMaxListeners(1000);
  }
  async start(): Promise<void> {
    await Promise.all([this.publisher.connect(), this.subscriber.connect()]);
    await this.subscriber.subscribe(this.channel, (raw) => {
      try {
        const e = JSON.parse(raw) as Invalidation;
        if (
          typeof e.conversation_id === "string" &&
          typeof e.member_id === "string" &&
          Number.isSafeInteger(e.version)
        )
          this.events.emit("invalidation", e);
      } catch {
        /* Ignore invalid metadata, never forward raw payload. */
      }
    });
    this.subscriber.on("ready", () => this.events.emit("unavailable")); // Existing sockets must resync after a pubsub gap.
    this.timer = setInterval(() => void this.flush(), 200);
    this.timer.unref();
  }
  async ready(): Promise<void> {
    if (!this.publisher.isReady || !this.subscriber.isReady)
      throw new Error("Realtime unavailable");
    let timer: NodeJS.Timeout | undefined;
    try {
      await Promise.race([
        this.publisher.ping(),
        new Promise<never>((_, reject) => {
          timer = setTimeout(() => reject(new Error("Realtime timeout")), 3000);
          timer.unref();
        }),
      ]);
    } finally {
      if (timer) clearTimeout(timer);
    }
  }
  onInvalidation(fn: (event: Invalidation) => void): () => void {
    this.events.on("invalidation", fn);
    return () => this.events.off("invalidation", fn);
  }
  onUnavailable(fn: () => void): () => void {
    this.events.on("unavailable", fn);
    return () => this.events.off("unavailable", fn);
  }
  private async flush(): Promise<void> {
    if (this.publishing || this.closing || !this.publisher.isReady) return;
    this.publishing = true;
    const client = await this.pool.connect().catch(() => null);
    if (!client) {
      this.publishing = false;
      this.events.emit("unavailable");
      return;
    }
    try {
      await client.query("BEGIN");
      const result = await client.query(
        "SELECT id,conversation_id,member_id,version FROM messaging_service.outbox WHERE published_at IS NULL ORDER BY id LIMIT 100 FOR UPDATE SKIP LOCKED",
      );
      for (const row of result.rows) {
        await this.publisher.publish(
          this.channel,
          JSON.stringify({
            conversation_id: row.conversation_id,
            member_id: row.member_id,
            version: row.version,
          }),
        );
        await client.query(
          "UPDATE messaging_service.outbox SET published_at=now() WHERE id=$1",
          [row.id],
        );
      }
      await client.query("COMMIT");
    } catch {
      await client.query("ROLLBACK").catch(() => undefined);
      this.events.emit("unavailable");
    } finally {
      client.release();
      this.publishing = false;
    }
  }
  async close(): Promise<void> {
    if (this.closing) return;
    this.closing = true;
    if (this.timer) clearInterval(this.timer);
    this.events.emit("unavailable");
    await Promise.all([
      this.publisher.close().catch(() => this.publisher.destroy()),
      this.subscriber.close().catch(() => this.subscriber.destroy()),
    ]);
  }
}
