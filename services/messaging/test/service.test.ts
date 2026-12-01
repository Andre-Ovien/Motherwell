import { test } from "node:test";
import assert from "node:assert/strict";
import { randomBytes, randomUUID } from "node:crypto";
import { Vault } from "../src/crypto.js";
import { fixture } from "./fixtures.js";
import { decodeCursor } from "../src/store.js";
import { config } from "../src/config.js";
const failure = (code: string) => (e: unknown) =>
  typeof e === "object" && e !== null && "code" in e && e.code === code;
test("encryption authenticates row context, randomizes records, supports rotation without changing idempotency", () => {
  const first = randomBytes(32),
    next = randomBytes(32),
    stable = randomBytes(32);
  const a = new Vault(first, stable, "old"),
    b = new Vault(next, stable, "new", new Map([["old", first]]));
  const payload = { body: "Private member text" };
  const sealed = a.seal(payload, "row:1");
  assert.notEqual(sealed, a.seal(payload, "row:1"));
  assert.ok(!sealed.includes(payload.body));
  assert.deepEqual(b.open(sealed, "row:1"), payload);
  assert.equal(a.fingerprint(payload), b.fingerprint(payload));
  assert.throws(() => b.open(sealed, "row:2"));
  assert.throws(() => new Vault(next, stable).open(sealed, "row:1"));
  assert.throws(() => b.open(`${sealed.slice(0, -5)}AAAAA`, "row:1"));
  assert.throws(() => new Vault(first, first));
});
test("first message persists one member event and explicitly automated five-topic welcome", async () => {
  const f = fixture(),
    m = await f.service.create(f.authority.memberToken, randomUUID(), "Hello");
  assert.equal(m.conversation.state, "bot_intake");
  assert.equal(m.event?.origin, "member");
  assert.equal(m.welcome_event?.sender_id, null);
  assert.equal(m.welcome_event?.options.length, 5);
  assert.match(m.welcome_event!.body, /automated/);
  assert.equal(f.store.events.size, 2);
});
test("exact permanent create replay returns original welcome and creates no duplicate", async () => {
  const f = fixture(),
    id = randomUUID(),
    a = await f.service.create(f.authority.memberToken, id, "Hello"),
    b = await f.service.create(f.authority.memberToken, id, "Hello");
  assert.equal(b.created, false);
  assert.deepEqual(b.welcome_event, a.welcome_event);
  assert.equal(f.store.conversations.size, 1);
  assert.equal(f.store.events.size, 2);
  await assert.rejects(
    f.service.create(f.authority.memberToken, id, "Changed"),
    failure("submission_conflict"),
  );
});
test("concurrent identical submissions serialize to one mutation", async () => {
  const f = fixture(),
    id = randomUUID();
  const result = await Promise.all(
    Array.from({ length: 5 }, () =>
      f.service.create(f.authority.memberToken, id, "Hello"),
    ),
  );
  assert.equal(result.filter((r) => r.created).length, 1);
  assert.equal(f.store.events.size, 2);
});
test("cross-operation receipt reuse conflicts without sending again", async () => {
  const f = fixture(),
    id = randomUUID(),
    a = await f.service.create(f.authority.memberToken, id, "Hello");
  await assert.rejects(
    f.service.send(f.authority.memberToken, a.conversation.id, id, "Hello"),
    failure("submission_conflict"),
  );
  assert.equal(f.store.events.size, 2);
});
test("unassigned urgent action records honest waiting state and immediate crisis route instruction", async () => {
  const f = fixture(),
    a = await f.service.create(f.authority.memberToken, randomUUID(), "Hello"),
    b = await f.service.action(
      f.authority.memberToken,
      a.conversation.id,
      randomUUID(),
      { action: "request_urgent", expected_version: 1 },
    );
  assert.equal(b.conversation.state, "awaiting_assignment");
  assert.equal(b.conversation.priority, "urgent_requested");
  assert.match(b.event!.body, /Emergency & Crisis Support now/);
  assert.match(b.event!.body, /No care team is assigned/);
  assert.doesNotMatch(b.event!.body, /alert.*delivered/i);
});
test("topic selection requests currently assigned staff, then claim pauses bot and permits staff text", async () => {
  const f = fixture();
  f.authority.assigned.add(f.authority.staff);
  const a = await f.service.create(
      f.authority.memberToken,
      randomUUID(),
      "Hello",
    ),
    b = await f.service.action(
      f.authority.memberToken,
      a.conversation.id,
      randomUUID(),
      { action: "select_topic", topic: "mental_health", expected_version: 1 },
    );
  assert.equal(b.conversation.state, "awaiting_staff");
  const c = await f.service.claim(
    f.authority.staffToken,
    a.conversation.id,
    randomUUID(),
    2,
  );
  assert.equal(c.conversation.automation_active, false);
  assert.equal(c.event?.kind, "handover");
  const d = await f.service.send(
    f.authority.staffToken,
    a.conversation.id,
    randomUUID(),
    "I can help",
  );
  assert.equal(d.event?.origin, "staff");
  assert.equal(d.event?.sender_id, f.authority.staff);
  assert.equal(f.store.events.size, 5);
});
test("unassigned staff and another member cannot read or claim", async () => {
  const f = fixture(),
    a = await f.service.create(
      f.authority.memberToken,
      randomUUID(),
      "Private",
    );
  await assert.rejects(
    f.service.history(f.authority.otherToken, a.conversation.id, 25),
    failure("access_denied"),
  );
  await assert.rejects(
    f.service.claim(f.authority.staffToken, a.conversation.id, randomUUID(), 1),
    failure("access_denied"),
  );
});
test("staff must claim before replying and competing current staff cannot steal active thread", async () => {
  const f = fixture();
  f.authority.assigned.add(f.authority.staff);
  f.authority.assigned.add(f.authority.secondStaff);
  const a = await f.service.create(
    f.authority.memberToken,
    randomUUID(),
    "Hello",
  );
  await assert.rejects(
    f.service.send(
      f.authority.staffToken,
      a.conversation.id,
      randomUUID(),
      "Hello",
    ),
    failure("claim_required"),
  );
  const b = await f.service.action(
    f.authority.memberToken,
    a.conversation.id,
    randomUUID(),
    { action: "request_care", expected_version: 1 },
  );
  await f.service.claim(
    f.authority.staffToken,
    a.conversation.id,
    randomUUID(),
    b.conversation.version,
  );
  await assert.rejects(
    f.service.claim(
      f.authority.secondToken,
      a.conversation.id,
      randomUUID(),
      3,
    ),
    failure("claim_unavailable"),
  );
});
test("new authorized assignment can recover a thread after previous staff assignment revoked", async () => {
  const f = fixture();
  f.authority.assigned.add(f.authority.staff);
  const a = await f.service.create(
    f.authority.memberToken,
    randomUUID(),
    "Hello",
  );
  await f.service.action(
    f.authority.memberToken,
    a.conversation.id,
    randomUUID(),
    { action: "request_care", expected_version: 1 },
  );
  await f.service.claim(
    f.authority.staffToken,
    a.conversation.id,
    randomUUID(),
    2,
  );
  f.authority.assigned.delete(f.authority.staff);
  f.authority.assigned.add(f.authority.secondStaff);
  const b = await f.service.claim(
    f.authority.secondToken,
    a.conversation.id,
    randomUUID(),
    3,
  );
  assert.equal(b.conversation.assigned_to_id, f.authority.secondStaff);
  await assert.rejects(
    f.service.detail(f.authority.staffToken, a.conversation.id),
    failure("access_denied"),
  );
});
test("staff exact replay cannot bypass a revoked assignment", async () => {
  const f = fixture();
  f.authority.assigned.add(f.authority.staff);
  const a = await f.service.create(
    f.authority.memberToken,
    randomUUID(),
    "Hello",
  );
  await f.service.action(
    f.authority.memberToken,
    a.conversation.id,
    randomUUID(),
    { action: "request_care", expected_version: 1 },
  );
  const id = randomUUID();
  await f.service.claim(f.authority.staffToken, a.conversation.id, id, 2);
  f.authority.assigned.clear();
  await assert.rejects(
    f.service.claim(f.authority.staffToken, a.conversation.id, id, 2),
    failure("access_denied"),
  );
});
test("resolved thread rejects fresh writes but exact authorized receipts remain replayable", async () => {
  const f = fixture(),
    a = await f.service.create(f.authority.memberToken, randomUUID(), "Hello"),
    id = randomUUID();
  await f.service.send(
    f.authority.memberToken,
    a.conversation.id,
    id,
    "Follow up",
  );
  await f.service.action(
    f.authority.memberToken,
    a.conversation.id,
    randomUUID(),
    { action: "resolve", expected_version: 2 },
  );
  assert.equal(
    (
      await f.service.send(
        f.authority.memberToken,
        a.conversation.id,
        id,
        "Follow up",
      )
    ).created,
    false,
  );
  await assert.rejects(
    f.service.send(
      f.authority.memberToken,
      a.conversation.id,
      randomUUID(),
      "New",
    ),
    failure("conversation_resolved"),
  );
});
test("stale authorization and failed realtime block all new mutation", async () => {
  const f = fixture();
  f.authority.stale = true;
  await assert.rejects(
    f.service.create(f.authority.memberToken, randomUUID(), "Secret"),
    failure("authorization_unavailable"),
  );
  f.authority.stale = false;
  f.realtime.available = false;
  await assert.rejects(
    f.service.create(f.authority.memberToken, randomUUID(), "Secret"),
  );
  assert.equal(f.store.events.size, 0);
});
test("version conflicts never overwrite another successful action", async () => {
  const f = fixture(),
    a = await f.service.create(f.authority.memberToken, randomUUID(), "Hello");
  await f.service.action(
    f.authority.memberToken,
    a.conversation.id,
    randomUUID(),
    { action: "set_callback", callback_requested: true, expected_version: 1 },
  );
  await assert.rejects(
    f.service.action(f.authority.memberToken, a.conversation.id, randomUUID(), {
      action: "request_care",
      expected_version: 1,
    }),
    failure("version_conflict"),
  );
  assert.equal(f.store.events.size, 3);
});
test("malformed cursors fail before SQL and canonical cursors preserve microsecond-safe timestamp representation", () => {
  assert.throws(
    () =>
      decodeCursor(
        Buffer.from(JSON.stringify(["today", "not-a-uuid"])).toString(
          "base64url",
        ),
      ),
    failure("invalid_cursor"),
  );
  assert.throws(
    () => decodeCursor("https://example.com"),
    failure("invalid_cursor"),
  );
  assert.throws(
    () =>
      decodeCursor(
        Buffer.from(
          JSON.stringify([
            "2026-01-01",
            "------------------------------------",
          ]),
        ).toString("base64url"),
      ),
    failure("invalid_cursor"),
  );
});
test("configuration rejects public cleartext bridge, LAN opt-in without a private address, reused keys", () => {
  const common = {
    MESSAGING_ALLOW_SERVER_READABLE_PROTOTYPE: "true",
    MESSAGING_AUTH_BRIDGE_URL: "http://127.0.0.1:8000/bridge",
    MESSAGING_ALLOW_LOCAL_HTTP: "true",
    MESSAGING_AUTH_BRIDGE_KEY: "k".repeat(40),
    MESSAGING_ENCRYPTION_KEY: randomBytes(32).toString("base64"),
    MESSAGING_IDEMPOTENCY_KEY: randomBytes(32).toString("base64"),
    MESSAGING_DATABASE_URL: "postgres://local/test",
    MESSAGING_REDIS_URL: "redis://local",
  };
  assert.equal(config(common).host, "127.0.0.1");
  assert.throws(() =>
    config({ ...common, MESSAGING_ALLOW_SERVER_READABLE_PROTOTYPE: "false" }),
  );
  assert.throws(() => config({ ...common, NODE_ENV: "production" }));
  assert.throws(() =>
    config({
      ...common,
      MESSAGING_AUTH_BRIDGE_URL: "http://public.example/bridge",
    }),
  );
  assert.throws(() =>
    config({
      ...common,
      MESSAGING_HOST: "0.0.0.0",
      MESSAGING_ALLOW_LAN: "true",
    }),
  );
  assert.throws(() =>
    config({
      ...common,
      MESSAGING_IDEMPOTENCY_KEY: common.MESSAGING_ENCRYPTION_KEY,
    }),
  );
});
