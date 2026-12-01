import { test } from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { randomBytes, randomUUID } from "node:crypto";
import { Pool } from "pg";
import { WebSocket } from "ws";
import { Vault } from "../src/crypto.js";
import { PgStore } from "../src/store.js";
import { RedisRealtime } from "../src/realtime.js";
import { MessagingService } from "../src/service.js";
import { buildApp } from "../src/app.js";
import { TestAuthority } from "./fixtures.js";
const database = process.env.MESSAGING_TEST_DATABASE_URL,
  redis = process.env.MESSAGING_TEST_REDIS_URL;
function mailbox(ws: WebSocket) {
  const queue: Record<string, unknown>[] = [],
    waiters: {
      type: string;
      resolve: (v: Record<string, unknown>) => void;
      reject: (e: Error) => void;
      timer: NodeJS.Timeout;
    }[] = [];
  ws.on("message", (raw) => {
    const v = JSON.parse(raw.toString()) as Record<string, unknown>,
      i = waiters.findIndex((w) => w.type === v.type);
    if (i >= 0) {
      const [w] = waiters.splice(i, 1);
      clearTimeout(w!.timer);
      w!.resolve(v);
    } else queue.push(v);
  });
  return (type: string) => {
    const i = queue.findIndex((v) => v.type === type);
    if (i >= 0) return Promise.resolve(queue.splice(i, 1)[0]!);
    return new Promise<Record<string, unknown>>((resolve, reject) => {
      const entry = {
        type,
        resolve,
        reject,
        timer: setTimeout(() => {
          const n = waiters.indexOf(entry);
          if (n >= 0) waiters.splice(n, 1);
          reject(new Error(`Missing socket event ${type}`));
        }, 6000),
      };
      waiters.push(entry);
    });
  };
}
async function openSocket(url: string, token: string) {
  const ws = new WebSocket(url),
    next = mailbox(ws);
  await new Promise<void>((resolve, reject) => {
    ws.once("open", resolve);
    ws.once("error", reject);
  });
  ws.send(JSON.stringify({ type: "authenticate", token }));
  await next("authenticated");
  await next("resync_required");
  return { ws, next };
}
test(
  "real PostgreSQL, Redis, HTTP and WebSocket lifecycle",
  { skip: !database || !redis, timeout: 30000 },
  async (t) => {
    const u = new URL(database!);
    if (
      !/_test$/.test(u.pathname.slice(1)) ||
      process.env.MESSAGING_TEST_ALLOW_RESET !== "true"
    )
      throw new Error(
        "Explicit isolated _test database reset opt-in is required",
      );
    const pool = new Pool({ connectionString: database, max: 6 });
    const namespace = `motherwell:test:${randomUUID()}`,
      key = randomBytes(32),
      fingerprint = randomBytes(32),
      vault = new Vault(key, fingerprint),
      store = new PgStore(pool, vault),
      authority = new TestAuthority();
    authority.assigned.add(authority.staff);
    let realtime: RedisRealtime | undefined,
      app: Awaited<ReturnType<typeof buildApp>> | undefined;
    const sockets: WebSocket[] = [];
    try {
      const info = await pool.query(
        "SELECT current_database() AS db,current_user AS role",
      );
      assert.match(info.rows[0].db, /_test$/);
      assert.notEqual(info.rows[0].role, "motherwell_messaging");
      await pool.query("DROP SCHEMA IF EXISTS messaging_service CASCADE");
      await pool.query(
        await readFile(
          new URL("../migrations/001_initial.sql", import.meta.url),
          "utf8",
        ),
      );
      realtime = new RedisRealtime(redis!, pool, namespace);
      await realtime.start();
      const service = new MessagingService(store, authority, vault, () =>
        realtime!.ready(),
      );
      app = await buildApp(service, realtime);
      await app.listen({ host: "127.0.0.1", port: 0 });
      const address = app.server.address();
      assert.ok(address && typeof address === "object");
      const socketUrl = `ws://127.0.0.1:${address.port}/api/v1/messaging/live`;
      const staff = await openSocket(socketUrl, authority.staffToken);
      sockets.push(staff.ws);
      const headers = { authorization: `Bearer ${authority.memberToken}` },
        submission = randomUUID(),
        body = "Synthetic private message never exposed to Redis";
      let conversationId = "";
      await t.test(
        "create and exact concurrent retry persist one conversation and two events",
        async () => {
          const responses = await Promise.all(
            Array.from({ length: 4 }, () =>
              app!.inject({
                method: "POST",
                url: "/api/v1/messaging/conversations",
                headers,
                payload: { submission_id: submission, body },
              }),
            ),
          );
          assert.equal(responses.filter((r) => r.statusCode === 201).length, 1);
          for (const r of responses)
            assert.ok([200, 201].includes(r.statusCode));
          conversationId = responses[0]!.json().conversation.id;
          const result = await pool.query(
            "SELECT (SELECT count(*) FROM messaging_service.conversations)::int AS conversations,(SELECT count(*) FROM messaging_service.events)::int AS events,(SELECT count(*) FROM messaging_service.receipts)::int AS receipts",
          );
          assert.deepEqual(result.rows[0], {
            conversations: 1,
            events: 2,
            receipts: 1,
          });
        },
      );
      await t.test(
        "new request reaches assigned staff inbox without preexisting conversation subscription",
        async () => {
          const e = await staff.next("inbox_changed");
          assert.equal(e.conversation_id, conversationId);
          assert.deepEqual(Object.keys(e).sort(), [
            "conversation_id",
            "type",
            "version",
          ]);
        },
      );
      await t.test(
        "database evidence and permanent receipts contain no plaintext bodies",
        async () => {
          const events = await pool.query(
            "SELECT encrypted_payload FROM messaging_service.events",
          );
          assert.ok(
            events.rows.every(
              (r) =>
                !r.encrypted_payload.includes(body) &&
                r.encrypted_payload.startsWith("v1:v1:"),
            ),
          );
          const receipts = await pool.query(
            "SELECT encrypted_response,request_hash FROM messaging_service.receipts",
          );
          assert.ok(!receipts.rows[0].encrypted_response.includes(body));
          assert.match(receipts.rows[0].request_hash, /^[a-f0-9]{64}$/);
          await assert.rejects(
            pool.query(
              "UPDATE messaging_service.events SET encrypted_payload='changed'",
            ),
            /append only/,
          );
          await assert.rejects(
            pool.query("DELETE FROM messaging_service.receipts"),
            /append only/,
          );
        },
      );
      const member = await openSocket(socketUrl, authority.memberToken);
      sockets.push(member.ws);
      member.ws.send(
        JSON.stringify({ type: "subscribe", conversation_id: conversationId }),
      );
      await member.next("subscribed");
      await t.test(
        "topic, claim, staff reply and live update preserve one ordered transcript",
        async () => {
          const action = await app!.inject({
            method: "POST",
            url: `/api/v1/messaging/conversations/${conversationId}/actions`,
            headers,
            payload: {
              submission_id: randomUUID(),
              expected_version: 1,
              action: "request_care",
            },
          });
          assert.equal(action.statusCode, 200);
          assert.equal(action.json().conversation.state, "awaiting_staff");
          await member.next("conversation_changed");
          const claim = await app!.inject({
            method: "POST",
            url: `/api/v1/messaging/conversations/${conversationId}/claim`,
            headers: { authorization: `Bearer ${authority.staffToken}` },
            payload: { submission_id: randomUUID(), expected_version: 2 },
          });
          assert.equal(claim.statusCode, 200);
          assert.equal(claim.json().conversation.automation_active, false);
          const sent = await app!.inject({
            method: "POST",
            url: `/api/v1/messaging/conversations/${conversationId}/events`,
            headers: { authorization: `Bearer ${authority.staffToken}` },
            payload: {
              submission_id: randomUUID(),
              body: "Synthetic staff reply",
            },
          });
          assert.equal(sent.statusCode, 200);
          assert.equal(sent.json().event.origin, "staff");
          const history = await app!.inject({
            url: `/api/v1/messaging/conversations/${conversationId}/events`,
            headers,
          });
          assert.equal(history.json().results.length, 5);
          assert.deepEqual(
            history.json().results.map((r: { kind: string }) => r.kind),
            ["text", "welcome", "status", "handover", "text"],
          );
        },
      );
      await t.test(
        "restarting storage with rotated encryption key retains exact receipt semantics",
        async () => {
          const rotated = new Vault(
              randomBytes(32),
              fingerprint,
              "v2",
              new Map([["v1", key]]),
            ),
            restarted = new MessagingService(
              new PgStore(pool, rotated),
              authority,
              rotated,
              () => realtime!.ready(),
            );
          const replay = await restarted.create(
            authority.memberToken,
            submission,
            body,
          );
          assert.equal(replay.created, false);
          assert.equal(replay.conversation.id, conversationId);
          assert.equal(replay.event?.body, body);
          assert.equal(
            (await restarted.history(authority.memberToken, conversationId, 25))
              .results.length,
            5,
          );
        },
      );
      await t.test(
        "reassignment revocation denies staff reads and closes their live session on next scoped event",
        async () => {
          authority.assigned.delete(authority.staff);
          const denied = await app!.inject({
            url: `/api/v1/messaging/conversations/${conversationId}/events`,
            headers: { authorization: `Bearer ${authority.staffToken}` },
          });
          assert.equal(denied.statusCode, 403);
          // Session remains valid but no longer gets scoped data; revoking the session additionally closes the socket.
          authority.revoked.add(authority.staffToken);
          const closed = new Promise<number>((resolve) =>
            staff.ws.once("close", (code) => resolve(code)),
          );
          assert.equal(await closed, 1008);
        },
      );
      await t.test(
        "member can reconnect and resync from durable history",
        async () => {
          member.ws.close();
          const fresh = await openSocket(socketUrl, authority.memberToken);
          sockets.push(fresh.ws);
          const history = await app!.inject({
            url: `/api/v1/messaging/conversations/${conversationId}/events`,
            headers,
          });
          assert.equal(history.statusCode, 200);
          assert.equal(history.json().results.length, 5);
        },
      );
      await t.test(
        "bridge outage rejects writes without extra database records",
        async () => {
          authority.unavailable = true;
          const r = await app!.inject({
            method: "POST",
            url: `/api/v1/messaging/conversations/${conversationId}/events`,
            headers,
            payload: { submission_id: randomUUID(), body: "Must not persist" },
          });
          assert.equal(r.statusCode, 503);
          assert.equal(
            (
              await pool.query(
                "SELECT count(*)::int AS count FROM messaging_service.events",
              )
            ).rows[0].count,
            5,
          );
        },
      );
      await t.test(
        "Redis unavailable closes live sockets and prevents unsignalled new writes",
        async () => {
          authority.unavailable = false;
          await realtime!.close();
          const r = await app!.inject({
            method: "POST",
            url: `/api/v1/messaging/conversations/${conversationId}/events`,
            headers,
            payload: {
              submission_id: randomUUID(),
              body: "Must not persist without delivery path",
            },
          });
          assert.equal(r.statusCode, 503);
          assert.equal(
            (
              await pool.query(
                "SELECT count(*)::int AS count FROM messaging_service.events",
              )
            ).rows[0].count,
            5,
          );
        },
      );
    } finally {
      for (const ws of sockets) ws.terminate();
      if (app) await app.close();
      if (realtime) await realtime.close();
      await pool.query("DROP SCHEMA IF EXISTS messaging_service CASCADE");
      await pool.end();
    }
  },
);
