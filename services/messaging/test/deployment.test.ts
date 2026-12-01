import assert from "node:assert/strict";
import { randomBytes } from "node:crypto";
import { test } from "node:test";
import { e2eeConfig } from "../src/e2ee-config.js";

test("Render production relay uses its port and a bounded pool with verified remote TLS", () => {
  const env = {
    NODE_ENV: "production",
    RENDER: "true",
    PORT: "10000",
    MESSAGING_DB_POOL_MAX: "5",
    MESSAGING_AUTH_BRIDGE_URL:
      "https://api.example.test/api/v1/internal/messaging/authorize/",
    MESSAGING_AUTH_BRIDGE_KEY: randomBytes(32).toString("base64"),
    MESSAGING_IDEMPOTENCY_KEY: randomBytes(32).toString("base64"),
    MESSAGING_DATABASE_URL:
      "postgres://database.example.test/messages?sslmode=verify-full",
    MESSAGING_REDIS_URL: "rediss://cache.example.test",
  };
  const result = e2eeConfig(env);
  assert.equal(result.host, "0.0.0.0");
  assert.equal(result.port, 10000);
  assert.equal(result.databasePoolMax, 5);
  assert.throws(() => e2eeConfig({ ...env, MESSAGING_DB_POOL_MAX: "21" }));
  assert.throws(() =>
    e2eeConfig({
      ...env,
      MESSAGING_DATABASE_URL: "postgres://10.0.0.2/messages",
    }),
  );
  assert.throws(() =>
    e2eeConfig({ ...env, MESSAGING_REDIS_URL: "redis://cache.example.test" }),
  );
  assert.throws(() =>
    e2eeConfig({ ...env, RENDER: "false", MESSAGING_HOST: "0.0.0.0" }),
  );
});
