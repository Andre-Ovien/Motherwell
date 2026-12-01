import { test } from "node:test";
import assert from "node:assert/strict";
import { createHmac, randomBytes, randomUUID } from "node:crypto";
import { createServer } from "node:http";
import type { AddressInfo } from "node:net";
import { Pool } from "pg";
import { buildApp } from "../src/app.js";
import { ContentCipher, equal } from "../src/crypto.js";
import { config } from "../src/config.js";
import { DjangoCommunityAuthority } from "../src/authority.js";
import { CommunityService } from "../src/service.js";
import { Store } from "../src/store.js";
import { canonical, Failure, type Authority, type Json } from "../src/types.js";
import { Realtime } from "../src/realtime.js";
import { cleanPostImage } from "../src/post-image.js";
import { photo, photoWithMetadata } from "./photo-fixture.js";

test("post images preserve the bounded JPEG while discarding EXIF and other metadata", () => {
  assert.equal(cleanPostImage(photo), photo);
  assert.equal(cleanPostImage(photoWithMetadata()), photo);
  const plain = Buffer.from(photo, "base64");
  const noPadding = `${photo} `;
  const trailing = Buffer.concat([plain, Buffer.from("extra data")]);
  const oversized = Buffer.from(plain);
  const frameMarker = oversized.indexOf(Buffer.from([0xff, 0xc0]));
  oversized.writeUInt16BE(2049, frameMarker + 7);
  for (const invalid of [
    noPadding,
    trailing.toString("base64"),
    oversized.toString("base64"),
    plain.subarray(0, -1).toString("base64"),
    Buffer.alloc(256 * 1024 + 1).toString("base64"),
  ]) {
    assert.throws(() => cleanPostImage(invalid), Failure);
  }
});

const key = () => randomBytes(32).toString("base64");
const environment = () => ({
  NODE_ENV: "development",
  COMMUNITY_PUBLIC_ORIGIN: "http://127.0.0.1:8120",
  COMMUNITY_AUTH_BRIDGE_URL: "http://127.0.0.1:8090/api/v1/internal/community/",
  COMMUNITY_ALLOW_LOCAL_HTTP: "true",
  COMMUNITY_AUTH_BRIDGE_KEY: randomBytes(48).toString("base64url"),
  COMMUNITY_CONTENT_KEYS: JSON.stringify({ initial: key() }),
  COMMUNITY_ACTIVE_CONTENT_KEY: "initial",
  COMMUNITY_RECEIPT_KEY: key(),
  COMMUNITY_DATABASE_URL:
    "postgres://app:synthetic@127.0.0.1:55436/mw_community_test",
  COMMUNITY_REDIS_URL: "redis://127.0.0.1:6392",
});
test("Render production binding uses its port and a bounded pool with verified remote TLS", () => {
  const env = {
    ...environment(),
    NODE_ENV: "production",
    RENDER: "true",
    PORT: "10000",
    COMMUNITY_DB_POOL_MAX: "5",
    COMMUNITY_PUBLIC_ORIGIN: "https://community.example.test",
    COMMUNITY_AUTH_BRIDGE_URL: "https://api.example.test/api/v1/internal/community/",
    COMMUNITY_DATABASE_URL: "postgres://database.example.test/community?sslmode=verify-full",
    COMMUNITY_REDIS_URL: "rediss://cache.example.test",
  };
  const result = config(env);
  assert.equal(result.host, "0.0.0.0");
  assert.equal(result.port, 10000);
  assert.equal(result.databasePoolMax, 5);
  assert.throws(() => config({ ...env, COMMUNITY_DB_POOL_MAX: "21" }));
  assert.throws(() => config({ ...env, COMMUNITY_REDIS_URL: "redis://10.0.0.2" }));
  assert.throws(() => config({ ...env, RENDER: "false", COMMUNITY_HOST: "0.0.0.0" }));
});
test("participation routes forward optional leave feedback only to the policy service", async () => {
  const pool = new Pool();
  const receiptKey = randomBytes(32);
  const cipher = new ContentCipher("test", new Map([["test", randomBytes(32)]]));
  const actorId = randomUUID();
  const sessionId = randomUUID();
  const forwarded: Array<{ payload: Json | undefined; key: string | undefined }> = [];
  const receipt = {
    is_joined: false,
    version: 1,
    updated_at: null,
    video_enforcement_pending: false,
  };
  const authority: Authority = {
    async request(_credentials, operation, payload, key) {
      const now = Date.now();
      if (operation === "participation.set") forwarded.push({ payload, key });
      return {
        operation,
        nonce: randomUUID(),
        actor_id: actorId,
        actor_role: "member",
        session_id: sessionId,
        checked_at: new Date(now).toISOString(),
        valid_until: new Date(now + 4900).toISOString(),
        data: operation === "authorize" ? { blocked_member_ids: [] } : receipt,
      };
    },
  };
  const origin = "http://127.0.0.1:8020";
  const app = await buildApp(
    new CommunityService(new Store(pool, cipher, receiptKey), authority, origin),
    {
      publicOrigin: origin,
      staffOrigins: [origin],
      staffCookie: "sessionid",
      production: false,
      receiptKey,
    },
    async () => {},
  );
  try {
    const authorization = "Bearer mwa_synthetic_community_user";
    const legacy = { expected_version: 0, is_joined: false };
    const feedback = {
      ...legacy,
      reason_code: "other",
      reason_details: "Synthetic leave feedback",
    };
    for (const payload of [legacy, feedback]) {
      const key = randomUUID();
      const response = await app.inject({
        method: "POST",
        url: "/api/v1/community/participation/",
        headers: { authorization, "idempotency-key": key },
        payload,
      });
      assert.equal(response.statusCode, 200, response.body);
      assert.deepEqual(response.json(), receipt);
      assert.deepEqual(forwarded.at(-1), { payload, key });
    }
    const invalid = await app.inject({
      method: "POST",
      url: "/api/v1/community/participation/",
      headers: {
        authorization,
        "idempotency-key": randomUUID(),
      },
      payload: { ...feedback, actor_id: actorId },
    });
    assert.equal(invalid.statusCode, 400);
    assert.equal(forwarded.length, 2);
  } finally {
    await app.close();
    await pool.end();
  }
});
test("Community content uses authenticated purpose-bound encryption with retained key rotation", () => {
  const first = randomBytes(32),
    second = randomBytes(32),
    old = new ContentCipher("old", new Map([["old", first]])),
    rotated = new ContentCipher(
      "current",
      new Map([
        ["old", first],
        ["current", second],
      ]),
    );
  const sentinel = { body: "Synthetic private Community content" },
    sealed = old.seal(sentinel, "post:one:body");
  assert.deepEqual(rotated.open(sealed, "post:one:body"), sentinel);
  assert.notEqual(old.seal(sentinel, "post:one:body"), sealed);
  assert.ok(!sealed.includes(sentinel.body));
  const replacement = rotated.seal(sentinel, "post:one:body");
  assert.match(replacement, /^v1:current:/);
  assert.throws(() => rotated.open(sealed, "post:two:body"), Failure);
  const parts = sealed.split(":");
  parts[3] = (parts[3]![0] === "A" ? "B" : "A") + parts[3]!.slice(1);
  assert.throws(() => rotated.open(parts.join(":"), "post:one:body"), Failure);
  assert.throws(
    () =>
      new ContentCipher("current", new Map([["current", second]])).open(
        sealed,
        "post:one:body",
      ),
    Failure,
  );
});
test("constant-time token comparison safely rejects same-character-length Unicode", () => {
  assert.equal(equal("é".repeat(64), "a".repeat(64)), false);
  assert.equal(equal("abc", "abc"), true);
});
test("staff cookie default matches Django while isolated deployments can explicitly override it", () => {
  const base = environment();
  assert.equal(config(base).staffCookie, "motherwell_staff_session");
  assert.equal(
    config({
      ...base,
      COMMUNITY_DJANGO_SESSION_COOKIE_NAME:
        "motherwell_dashboard_preview_session",
    }).staffCookie,
    "motherwell_dashboard_preview_session",
  );
  assert.throws(() =>
    config({
      ...base,
      COMMUNITY_DJANGO_SESSION_COOKIE_NAME: "session; injected=bad",
    }),
  );
});
test("Community configuration rejects lookalike private names and unverified remote production datastores", () => {
  const base = environment();
  assert.equal(config(base).port, 8020);
  for (const hostname of [
    "10.attacker.example",
    "192.168.attacker.example",
    "172.16.attacker.example",
    "127.attacker.example",
  ])
    assert.throws(() =>
      config({
        ...base,
        COMMUNITY_AUTH_BRIDGE_URL: `http://${hostname}/bridge/`,
      }),
    );
  const production = {
    ...base,
    NODE_ENV: "production",
    COMMUNITY_ALLOW_LOCAL_HTTP: "false",
    COMMUNITY_PUBLIC_ORIGIN: "https://community.example.test",
    COMMUNITY_AUTH_BRIDGE_URL: "https://accounts.example.test/bridge/",
  };
  assert.throws(() =>
    config({
      ...production,
      COMMUNITY_DATABASE_URL: "postgres://app@192.168.1.20/community",
    }),
  );
  assert.throws(() =>
    config({
      ...production,
      COMMUNITY_REDIS_URL: "redis://10.1.2.3/0?sslmode=verify-full",
    }),
  );
  assert.doesNotThrow(() =>
    config({
      ...production,
      COMMUNITY_DATABASE_URL:
        "postgres://app@192.168.1.20/community?sslmode=verify-full",
      COMMUNITY_REDIS_URL: "rediss://10.1.2.3/0",
    }),
  );
  assert.throws(() =>
    config({
      ...production,
      COMMUNITY_STAFF_ORIGINS: '["http://127.0.0.1:8020"]',
    }),
  );
  assert.throws(() =>
    config({
      ...base,
      COMMUNITY_STAFF_ORIGINS: '["http://127.attacker.example:8020"]',
    }),
  );
});
test("signed bridge rejects tampering, expired snapshots and nonce substitution", async () => {
  const shared = randomBytes(48).toString("base64url");
  let mode = "valid";
  let requestCount = 0;
  const server = createServer(async (req, res) => {
    const chunks: Buffer[] = [];
    for await (const chunk of req) chunks.push(chunk);
    const input = JSON.parse(Buffer.concat(chunks).toString());
    assert.equal(req.headers["x-community-service-key"], shared);
    requestCount++;
    const now = Date.now(),
      payload = {
        operation: input.operation,
        nonce: mode === "nonce" ? randomUUID() : input.nonce,
        actor_id: "00000000-0000-4000-8000-000000000001",
        actor_role: "member",
        session_id: "00000000-0000-4000-8000-000000000002",
        checked_at: new Date(
          mode === "expired" ? now - 10000 : now,
        ).toISOString(),
        valid_until: new Date(
          mode === "expired" ? now - 5000 : now + 4500,
        ).toISOString(),
        data: { can_participate: true, blocked_member_ids: [] },
      };
    const signature = createHmac("sha256", shared)
      .update("motherwell.community.bridge.v1\0" + canonical(payload))
      .digest("hex");
    if (mode === "tampered") payload.data.can_participate = false;
    res.setHeader("Content-Type", "application/json");
    res.end(JSON.stringify({ payload, signature }));
  });
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  try {
    const authority = new DjangoCommunityAuthority(
      `http://127.0.0.1:${(server.address() as AddressInfo).port}/bridge`,
      shared,
    );
    assert.equal(
      (await authority.request({ token: "synthetic" }, "authorize")).data
        .can_participate,
      true,
    );
    for (mode of ["nonce", "expired", "tampered"])
      await assert.rejects(
        authority.request({ token: "synthetic" }, "authorize"),
        (error) => error instanceof Failure && error.status === 503,
      );
    assert.equal(requestCount, 4);
  } finally {
    await new Promise<void>((resolve) => server.close(() => resolve()));
  }
});
test("outbox connection failure is contained and a later flush can recover", async () => {
  let attempts = 0,
    released = 0;
  const db = {
    async query() {
      return { rows: [] };
    },
    release() {
      released++;
    },
  };
  const pool = {
    async connect() {
      if (++attempts === 1)
        throw new Error("Synthetic transient PostgreSQL outage");
      return db;
    },
  } as unknown as Pool;
  const worker = new Realtime("redis://127.0.0.1:1", pool, "synthetic:test");
  Reflect.set(worker, "client", { isReady: true, async publish() {} });
  await assert.doesNotReject(worker.flush());
  await assert.doesNotReject(worker.flush());
  assert.equal(attempts, 2);
  assert.equal(released, 1);
});
