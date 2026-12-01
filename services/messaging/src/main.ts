import { Pool } from "pg";
import { config } from "./config.js";
import { Vault } from "./crypto.js";
import { PgStore } from "./store.js";
import { DjangoAuthority } from "./authority.js";
import { RedisRealtime } from "./realtime.js";
import { MessagingService } from "./service.js";
import { buildApp } from "./app.js";
const cfg = config();
const pool = new Pool({
  connectionString: cfg.databaseUrl,
  max: 10,
  connectionTimeoutMillis: 3000,
  idleTimeoutMillis: 30000,
});
pool.on("error", () =>
  process.stderr.write("Messaging database connection unavailable.\n"),
);
const vault = new Vault(
    cfg.encryptionKey,
    cfg.idempotencyKey,
    cfg.encryptionKeyId,
    cfg.previousEncryptionKeys,
  ),
  store = new PgStore(pool, vault),
  realtime = new RedisRealtime(cfg.redisUrl, pool, cfg.redisNamespace);
try {
  await store.ready();
  await realtime.start();
  const app = await buildApp(
    new MessagingService(
      store,
      new DjangoAuthority(cfg.bridgeUrl, cfg.bridgeKey),
      vault,
      () => realtime.ready(),
    ),
    realtime,
  );
  await app.listen({ host: cfg.host, port: cfg.port });
  process.stdout.write("MotherWell messaging service is ready.\n");
  let stopping = false;
  const stop = async () => {
    if (stopping) return;
    stopping = true;
    await app.close();
    await realtime.close();
    await pool.end();
  };
  process.once("SIGTERM", () => void stop());
  process.once("SIGINT", () => void stop());
} catch {
  process.stderr.write(
    "Messaging service could not start. Check private configuration and dependencies.\n",
  );
  await realtime.close().catch(() => undefined);
  await pool.end();
  process.exitCode = 1;
}
