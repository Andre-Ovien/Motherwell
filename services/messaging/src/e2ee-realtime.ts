import { EventEmitter } from "node:events";
import { setTimeout } from "node:timers/promises";
import type { Pool } from "pg";
import { createClient } from "redis";
export interface Invalidation {
  conversation_id: string;
  member_id: string;
  version: number;
}
export interface Realtime {
  ready(): Promise<void>;
  typing(
    scope: string,
    actor: string,
    peer: string,
    active?: boolean,
  ): Promise<{ typing: boolean; online: boolean }>;
  onInvalidation(fn: (event: Invalidation) => void): () => void;
  onUnavailable(fn: () => void): () => void;
  close(): Promise<void>;
}

async function redisResult<T>(command: Promise<T>): Promise<T> {
  const deadline = new AbortController();
  try {
    return await Promise.race([
      command,
      setTimeout(3000, undefined, { signal: deadline.signal, ref: false }).then(
        () => {
          throw new Error("Realtime timeout");
        },
      ),
    ]);
  } finally {
    deadline.abort();
  }
}

export class E2eeRealtime implements Realtime {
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
    namespace = "motherwell:e2ee:v2",
  ) {
    if (!/^[A-Za-z0-9:_-]{1,100}$/.test(namespace))
      throw new Error("Invalid Redis namespace");
    this.channel = `${namespace}:invalidations`;
    this.publisher = createClient({
      url,
      disableOfflineQueue: true,
      commandsQueueMaxLength: 128,
      commandOptions: { timeout: 3000 },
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
  async typing(
    scope: string,
    actor: string,
    peer: string,
    active?: boolean,
  ): Promise<{ typing: boolean; online: boolean }> {
    const key = (id: string) => `${this.channel}:typing:${scope}:${id}`;
    // Foreground conversation polling also renews a short presence lease.
    const presence = (id: string) => `${this.channel}:presence:${scope}:${id}`;
    const [[typing, online]] = await redisResult(
      Promise.all([
        this.publisher.mGet([key(peer), presence(peer)]),
        this.publisher.set(presence(actor), "1", { EX: 20 }),
        active === true
          ? this.publisher.set(key(actor), "1", { EX: 7 })
          : active === false
            ? this.publisher.del(key(actor))
            : undefined,
      ]),
    );
    return { typing: typing !== null, online: online !== null };
  }
  async ready(): Promise<void> {
    if (!this.publisher.isReady || !this.subscriber.isReady)
      throw new Error("Realtime unavailable");
    await redisResult(this.publisher.ping());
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
        "SELECT id,conversation_id,member_id,version FROM messaging_e2ee.outbox WHERE published_at IS NULL ORDER BY id LIMIT 100 FOR UPDATE SKIP LOCKED",
      );
      await redisResult(
        Promise.all(
          result.rows.map((row) =>
            this.publisher.publish(
              this.channel,
              JSON.stringify({
                conversation_id: row.conversation_id,
                member_id: row.member_id,
                version: row.version,
              }),
            ),
          ),
        ),
      );
      if (result.rows.length)
        await client.query(
          "UPDATE messaging_e2ee.outbox SET published_at=now() WHERE id=ANY($1::bigint[])",
          [result.rows.map((row) => row.id)],
        );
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
    // Keep shutdown bounded even if Redis has stopped answering.
    for (const client of [this.publisher, this.subscriber]) {
      if (client.isOpen) client.destroy();
    }
  }
}
