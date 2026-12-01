import { isIP } from "node:net";
export interface Config {
  port: number;
  host: string;
  databaseUrl: string;
  redisUrl: string;
  bridgeUrl: string;
  bridgeKey: string;
  encryptionKey: Buffer;
  production: boolean;
  redisNamespace: string;
  idempotencyKey: Buffer;
  encryptionKeyId: string;
  previousEncryptionKeys: ReadonlyMap<string, Buffer>;
}
export function config(env: NodeJS.ProcessEnv = process.env): Config {
  const required = (name: string): string => {
    const v = env[name];
    if (!v) throw new Error(`Missing ${name}`);
    return v;
  };
  const production = env.NODE_ENV === "production";
  if (production || env.MESSAGING_ALLOW_SERVER_READABLE_PROTOTYPE !== "true") {
    throw new Error(
      "Server-readable prototype is disabled; the approved end-to-end encrypted relay is not implemented yet",
    );
  }
  const bridge = new URL(required("MESSAGING_AUTH_BRIDGE_URL"));
  const host = env.MESSAGING_HOST ?? "127.0.0.1";
  const port = Number(env.MESSAGING_PORT ?? 8010);
  if (!Number.isInteger(port) || port < 1 || port > 65535)
    throw new Error("Invalid messaging port");
  const privateIp = (h: string) =>
    h === "127.0.0.1" ||
    h === "localhost" ||
    h.startsWith("10.") ||
    h.startsWith("192.168.") ||
    /^172\.(1[6-9]|2\d|3[01])\./.test(h);
  if (bridge.username || bridge.password || bridge.search || bridge.hash)
    throw new Error("Invalid authorization bridge URL");
  if (
    bridge.protocol !== "https:" &&
    !(
      env.MESSAGING_ALLOW_LOCAL_HTTP === "true" &&
      !production &&
      bridge.protocol === "http:" &&
      privateIp(bridge.hostname)
    )
  )
    throw new Error(
      "Authorization bridge requires HTTPS or explicit local HTTP",
    );
  if (
    host !== "127.0.0.1" &&
    host !== "::1" &&
    !(
      env.MESSAGING_ALLOW_LAN === "true" &&
      !production &&
      isIP(host) &&
      privateIp(host)
    )
  )
    throw new Error(
      "LAN binding requires explicit private development address",
    );
  const bridgeKey = required("MESSAGING_AUTH_BRIDGE_KEY");
  if (bridgeKey.length < 32)
    throw new Error("Bridge key must contain at least 32 characters");
  const encoded = required("MESSAGING_ENCRYPTION_KEY");
  const encryptionKey = Buffer.from(encoded, "base64");
  if (
    encryptionKey.length !== 32 ||
    encryptionKey.toString("base64") !== encoded
  )
    throw new Error("Encryption key must be canonical base64 with 32 bytes");
  const idem = required("MESSAGING_IDEMPOTENCY_KEY"),
    idempotencyKey = Buffer.from(idem, "base64");
  if (
    idempotencyKey.length !== 32 ||
    idempotencyKey.toString("base64") !== idem ||
    idempotencyKey.equals(encryptionKey)
  )
    throw new Error(
      "Idempotency key must be a separate canonical 32-byte base64 secret",
    );
  const encryptionKeyId = env.MESSAGING_ENCRYPTION_KEY_ID ?? "v1";
  if (!/^[A-Za-z0-9_-]{1,32}$/.test(encryptionKeyId))
    throw new Error("Invalid encryption key identifier");
  const previousEncryptionKeys = new Map<string, Buffer>();
  let previous: unknown;
  try {
    previous = JSON.parse(env.MESSAGING_PREVIOUS_ENCRYPTION_KEYS_JSON ?? "{}");
  } catch {
    throw new Error("Invalid previous encryption keys");
  }
  if (!previous || typeof previous !== "object" || Array.isArray(previous))
    throw new Error("Invalid previous encryption keys");
  for (const [id, v] of Object.entries(previous)) {
    if (
      typeof v !== "string" ||
      !/^[A-Za-z0-9_-]{1,32}$/.test(id) ||
      id === encryptionKeyId
    )
      throw new Error("Invalid previous encryption key");
    const b = Buffer.from(v, "base64");
    if (b.length !== 32 || b.toString("base64") !== v)
      throw new Error("Invalid previous encryption key");
    previousEncryptionKeys.set(id, b);
  }
  const databaseUrl = required("MESSAGING_DATABASE_URL"),
    redisUrl = required("MESSAGING_REDIS_URL");
  for (const [value, protocols] of [
    [databaseUrl, ["postgres:", "postgresql:"]],
    [redisUrl, ["redis:", "rediss:"]],
  ] as const) {
    const u = new URL(value);
    if (!protocols.includes(u.protocol as never))
      throw new Error("Invalid datastore URL");
    if (
      production &&
      privateIp(u.hostname) === false &&
      u.protocol !== "rediss:" &&
      !(u.searchParams.get("sslmode") === "verify-full")
    )
      throw new Error("Remote production datastores require verified TLS");
  }
  const redisNamespace =
    env.MESSAGING_REDIS_NAMESPACE ?? "motherwell:messages:v1";
  if (!/^[A-Za-z0-9:_-]{1,100}$/.test(redisNamespace))
    throw new Error("Invalid Redis namespace");
  return {
    idempotencyKey,
    encryptionKeyId,
    previousEncryptionKeys,
    redisNamespace,
    port,
    host,
    databaseUrl,
    redisUrl,
    bridgeUrl: bridge.href,
    bridgeKey,
    encryptionKey,
    production,
  };
}
