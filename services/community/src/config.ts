import { isIP } from "node:net";
import { ContentCipher } from "./crypto.js";

export interface Config {
  host: string;
  port: number;
  databasePoolMax: number;
  publicOrigin: string;
  databaseUrl: string;
  redisUrl: string;
  redisNamespace: string;
  bridgeUrl: string;
  bridgeKey: string;
  receiptKey: Buffer;
  cipher: ContentCipher;
  staffCookie: string;
  staffOrigins: readonly string[];
  production: boolean;
}
export function config(env: NodeJS.ProcessEnv = process.env): Config {
  const required = (key: string) => {
    const value = env[key];
    if (!value) throw new Error(`Missing ${key}`);
    return value;
  };
  const production = env.NODE_ENV === "production",
    renderWeb = production && env.RENDER === "true",
    host = env.COMMUNITY_HOST ?? (renderWeb ? "0.0.0.0" : "127.0.0.1"),
    port = Number(env.COMMUNITY_PORT ?? (renderWeb ? env.PORT : 8020)),
    databasePoolMax = Number(env.COMMUNITY_DB_POOL_MAX ?? 10);
  if (!Number.isInteger(databasePoolMax) || databasePoolMax < 1 || databasePoolMax > 20)
    throw new Error("Invalid Community database pool size");
  const ip = (name: string) => name.replace(/^\[|\]$/g, "");
  const loopback = (name: string) =>
    name === "localhost" ||
    ip(name) === "::1" ||
    (isIP(ip(name)) === 4 && ip(name).split(".")[0] === "127");
  const privateHost = (name: string) => {
    if (loopback(name)) return true;
    if (isIP(ip(name)) !== 4) return false;
    const parts = ip(name).split(".").map(Number);
    return (
      parts[0] === 10 ||
      (parts[0] === 192 && parts[1] === 168) ||
      (parts[0] === 172 && parts[1]! >= 16 && parts[1]! <= 31)
    );
  };
  if (
    !Number.isInteger(port) ||
    port < 1 ||
    port > 65535 ||
    (!["127.0.0.1", "::1"].includes(host) && !(renderWeb && host === "0.0.0.0") &&
      !(
        env.COMMUNITY_ALLOW_LAN === "true" &&
        !production &&
        isIP(host) &&
        privateHost(host)
      ))
  )
    throw new Error("Invalid Community binding");
  const bridge = new URL(required("COMMUNITY_AUTH_BRIDGE_URL")),
    origin = new URL(required("COMMUNITY_PUBLIC_ORIGIN"));
  for (const url of [bridge, origin])
    if (
      url.username ||
      url.password ||
      url.search ||
      url.hash ||
      (url.protocol !== "https:" &&
        !(
          env.COMMUNITY_ALLOW_LOCAL_HTTP === "true" &&
          !production &&
          url.protocol === "http:" &&
          privateHost(url.hostname)
        ))
    )
      throw new Error("Community transport needs verified HTTPS");
  if (!["", "/"].includes(origin.pathname))
    throw new Error("Invalid Community public origin");
  const bridgeKey = required("COMMUNITY_AUTH_BRIDGE_KEY");
  if (
    bridgeKey.length < 32 ||
    bridgeKey.length > 256 ||
    !/^[\x21-\x7e]+$/.test(bridgeKey)
  )
    throw new Error("Invalid Community bridge key");
  const decode = (value: string) => {
    const result = Buffer.from(value, "base64");
    if (result.length !== 32 || result.toString("base64") !== value)
      throw new Error("Invalid Community encryption key");
    return result;
  };
  const receiptKey = decode(required("COMMUNITY_RECEIPT_KEY")),
    raw = JSON.parse(required("COMMUNITY_CONTENT_KEYS")) as Record<
      string,
      string
    >;
  if (
    !raw ||
    typeof raw !== "object" ||
    Array.isArray(raw) ||
    Object.keys(raw).length > 20
  )
    throw new Error("Invalid Community keyring");
  const keys = new Map(
    Object.entries(raw).map(([id, key]) => [id, decode(key)]),
  );
  if ([...keys.values()].some((key) => key.equals(receiptKey)))
    throw new Error("Separate Community content and receipt keys are required");
  const cipher = new ContentCipher(
      required("COMMUNITY_ACTIVE_CONTENT_KEY"),
      keys,
    ),
    databaseUrl = required("COMMUNITY_DATABASE_URL"),
    redisUrl = required("COMMUNITY_REDIS_URL");
  for (const [value, schemes] of [
    [databaseUrl, ["postgres:", "postgresql:"]],
    [redisUrl, ["redis:", "rediss:"]],
  ] as const) {
    const url = new URL(value);
    if (!url.hostname || !schemes.includes(url.protocol as never))
      throw new Error("Invalid Community datastore configuration");
    if (production && !loopback(url.hostname)) {
      const secure = url.protocol.startsWith("postgres")
        ? url.searchParams.getAll("sslmode").join(",") === "verify-full"
        : url.protocol === "rediss:" && !url.search;
      if (!secure) throw new Error("Verified datastore TLS is required");
    }
  }
  const redisNamespace =
    env.COMMUNITY_REDIS_NAMESPACE ?? "motherwell:community:v1";
  if (!/^[A-Za-z0-9:_-]{1,100}$/.test(redisNamespace))
    throw new Error("Invalid Community namespace");
  const staffCookie =
    env.COMMUNITY_DJANGO_SESSION_COOKIE_NAME ?? "motherwell_staff_session";
  if (!/^[A-Za-z0-9_-]{1,80}$/.test(staffCookie))
    throw new Error("Invalid staff cookie name");
  const rawOrigins = env.COMMUNITY_STAFF_ORIGINS
    ? JSON.parse(env.COMMUNITY_STAFF_ORIGINS)
    : [origin.origin];
  if (
    !Array.isArray(rawOrigins) ||
    rawOrigins.length < 1 ||
    rawOrigins.length > 10 ||
    rawOrigins.some((value) => typeof value !== "string")
  )
    throw new Error("Invalid staff origins");
  const staffOrigins = rawOrigins.map((value: string) => {
    const url = new URL(value);
    if (
      url.origin !== value ||
      url.username ||
      url.password ||
      url.search ||
      url.hash ||
      (url.protocol !== "https:" &&
        !(
          env.COMMUNITY_ALLOW_LOCAL_HTTP === "true" &&
          !production &&
          url.protocol === "http:" &&
          privateHost(url.hostname)
        ))
    )
      throw new Error("Invalid staff origin");
    return url.origin;
  });
  return {
    host,
    port,
    databasePoolMax,
    publicOrigin: origin.origin,
    databaseUrl,
    redisUrl,
    redisNamespace,
    bridgeUrl: bridge.href,
    bridgeKey,
    receiptKey,
    cipher,
    staffCookie,
    staffOrigins,
    production,
  };
}
