import { Pool } from "pg";
import { e2eeConfig } from "./e2ee-config.js";
import { E2eeStore } from "./e2ee-store.js";
import { DjangoAuthority } from "./authority.js";
import { E2eeRealtime } from "./e2ee-realtime.js";
import { E2eeService } from "./e2ee-service.js";
import { buildE2eeApp } from "./e2ee-app.js";
const cfg = e2eeConfig(),
  pool = new Pool({
    connectionString: cfg.databaseUrl,
    max: cfg.databasePoolMax,
    connectionTimeoutMillis: 3000,
    idleTimeoutMillis: 30000,
    maxLifetimeSeconds: 1800,
    statement_timeout: 10000,
    idle_in_transaction_session_timeout: 15000,
  });
pool.on("error", () =>
  process.stderr.write("Encrypted relay database unavailable.\n"),
);
const store = new E2eeStore(pool, cfg.idempotencyKey),
  realtime = new E2eeRealtime(cfg.redisUrl, pool, cfg.redisNamespace);
const apps: Awaited<ReturnType<typeof buildE2eeApp>>[] = [];
let stopping = false;
const stop = async () => {
  if (stopping) return;
  stopping = true;
  await Promise.allSettled(apps.map((app) => app.close()));
  await realtime.close().catch(() => undefined);
  await pool.end();
};
try {
  await store.ready();
  await realtime.start();
  const service = new E2eeService(
    store,
    new DjangoAuthority(cfg.bridgeUrl, cfg.bridgeKey),
    () => realtime.ready(),
  );
  const hosts = new Set([cfg.host]);
  if (cfg.localDashboardListener) hosts.add("127.0.0.1");
  for (const host of hosts) {
    const app = await buildE2eeApp(
      service,
      realtime,
      ["127.0.0.1", "::1", "localhost"].includes(host)
        ? cfg.bridgeKey
        : undefined,
    );
    apps.push(app);
    await app.listen({ host, port: cfg.port });
  }
  process.stdout.write("MotherWell encrypted relay is ready.\n");
  process.once("SIGTERM", () => void stop());
  process.once("SIGINT", () => void stop());
} catch {
  process.stderr.write(
    "Encrypted relay could not start. Check private configuration and dependencies.\n",
  );
  await stop();
  process.exitCode = 1;
}
