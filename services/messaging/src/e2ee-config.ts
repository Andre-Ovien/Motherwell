import { isIP } from "node:net";
export interface E2eeConfig {
  host: string;
  localDashboardListener: boolean;
  port: number;
  databaseUrl: string;
  databasePoolMax: number;
  redisUrl: string;
  redisNamespace: string;
  bridgeUrl: string;
  bridgeKey: string;
  idempotencyKey: Buffer;
}
export function e2eeConfig(env: NodeJS.ProcessEnv = process.env): E2eeConfig {
  const required = (name: string) => {
      const s = env[name];
      if (!s) throw new Error(`Missing ${name}`);
      return s;
    },
    production = env.NODE_ENV === "production",
    renderWeb = production && env.RENDER === "true";
  const loopback = (h: string) =>
    h === "localhost" ||
    h === "[::1]" ||
    h === "::1" ||
    (isIP(h) === 4 && h.startsWith("127."));
  const privateHost = (h: string) =>
    loopback(h) ||
    (isIP(h) === 4 && /^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)/.test(h));
  const host = env.MESSAGING_HOST ?? (renderWeb ? "0.0.0.0" : "127.0.0.1"),
    port = Number(env.MESSAGING_PORT ?? (renderWeb ? env.PORT : 8010)),
    databasePoolMax = Number(env.MESSAGING_DB_POOL_MAX ?? 10),
    bridge = new URL(required("MESSAGING_AUTH_BRIDGE_URL"));
  if (
    !Number.isInteger(databasePoolMax) ||
    databasePoolMax < 1 ||
    databasePoolMax > 20
  )
    throw new Error("Invalid messaging database pool size");
  if (!Number.isInteger(port) || port < 1 || port > 65535)
    throw new Error("Invalid messaging port");
  if (
    host !== "127.0.0.1" &&
    host !== "::1" &&
    !(renderWeb && host === "0.0.0.0") &&
    !(
      env.MESSAGING_ALLOW_LAN === "true" &&
      !production &&
      isIP(host) &&
      privateHost(host)
    )
  )
    throw new Error("Invalid messaging binding");
  if (
    bridge.username ||
    bridge.password ||
    bridge.search ||
    bridge.hash ||
    (bridge.protocol !== "https:" &&
      !(
        env.MESSAGING_ALLOW_LOCAL_HTTP === "true" &&
        !production &&
        bridge.protocol === "http:" &&
        privateHost(bridge.hostname)
      ))
  )
    throw new Error("Authorization bridge requires verified HTTPS");
  const bridgeKey = required("MESSAGING_AUTH_BRIDGE_KEY");
  if (bridgeKey.length < 32)
    throw new Error("Invalid authorization bridge key");
  const raw = required("MESSAGING_IDEMPOTENCY_KEY"),
    idempotencyKey = Buffer.from(raw, "base64");
  if (idempotencyKey.length !== 32 || idempotencyKey.toString("base64") !== raw)
    throw new Error("Invalid stable idempotency key");
  const databaseUrl = required("MESSAGING_DATABASE_URL"),
    redisUrl = required("MESSAGING_REDIS_URL"),
    redisNamespace = env.MESSAGING_REDIS_NAMESPACE ?? "motherwell:e2ee:v2";
  if (!/^[A-Za-z0-9:_-]{1,100}$/.test(redisNamespace))
    throw new Error("Invalid messaging namespace");
  for (const [value, schemes] of [
    [databaseUrl, ["postgres:", "postgresql:"]],
    [redisUrl, ["redis:", "rediss:"]],
  ] as const) {
    const u = new URL(value);
    if (!u.hostname || !schemes.includes(u.protocol as never))
      throw new Error("Invalid datastore URL");
    if (production && !loopback(u.hostname)) {
      const secure = u.protocol.startsWith("postgres")
        ? u.searchParams.getAll("sslmode").join(",") === "verify-full"
        : u.protocol === "rediss:" && !u.search;
      if (!secure) throw new Error("Verified datastore TLS required");
    }
  }
  return {
    host,
    localDashboardListener:
      !production && env.MESSAGING_LOCAL_DASHBOARD_LISTENER === "true",
    port,
    databaseUrl,
    databasePoolMax,
    redisUrl,
    redisNamespace,
    bridgeUrl: bridge.href,
    bridgeKey,
    idempotencyKey,
  };
}
