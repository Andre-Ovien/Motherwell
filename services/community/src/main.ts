import { Pool } from "pg";
import { buildApp } from "./app.js";
import { config, type Config } from "./config.js";
import { DjangoCommunityAuthority } from "./authority.js";
import { CommunityService } from "./service.js";
import { Store } from "./store.js";
import { Realtime } from "./realtime.js";
let cfg: Config;
try {
  cfg = config();
} catch {
  process.stderr.write("Community private configuration is invalid.\n");
  process.exit(1);
}
const pool = new Pool({
  connectionString: cfg.databaseUrl,
  max: cfg.databasePoolMax,
  connectionTimeoutMillis: 3000,
  idleTimeoutMillis: 30000,
  maxLifetimeSeconds: 1800,
  statement_timeout: 10000,
  idle_in_transaction_session_timeout: 15000,
});
pool.on("error", () =>
  process.stderr.write("Community datastore unavailable.\n"),
);
const store = new Store(pool, cfg.cipher, cfg.receiptKey),
  realtime = new Realtime(cfg.redisUrl, pool, cfg.redisNamespace);
const apps: Awaited<ReturnType<typeof buildApp>>[] = [];
let stopping = false;
let imageCleanupTimer: NodeJS.Timeout | undefined;
const stop = async () => {
  if (stopping) return;
  stopping = true;
  clearInterval(imageCleanupTimer);
  await Promise.allSettled(apps.map((app) => app.close()));
  await realtime.close().catch(() => undefined);
  await pool.end();
};
try {
  await store.ready();
  await realtime.start();
  const service = new CommunityService(
    store,
    new DjangoCommunityAuthority(cfg.bridgeUrl, cfg.bridgeKey),
    cfg.publicOrigin,
  );
  const hosts = new Set([cfg.host]);
  if (!cfg.production) hosts.add("127.0.0.1");
  for (const host of hosts) {
    const app = await buildApp(service, cfg, () => realtime.ready());
    apps.push(app);
    await app.listen({ host, port: cfg.port });
  }
  const pruneImages = () => void store.prunePostImages().catch(() => {
    process.stderr.write("Expired Community photos could not be cleaned up.\n");
  });
  pruneImages();
  imageCleanupTimer = setInterval(pruneImages, 5 * 60 * 1000);
  imageCleanupTimer.unref();
  process.stdout.write("MotherWell Community content service is ready.\n");
  process.once("SIGTERM", () => void stop());
  process.once("SIGINT", () => void stop());
} catch {
  process.stderr.write(
    "Community service could not start. Check private configuration and migration readiness.\n",
  );
  await stop();
  process.exitCode = 1;
}
