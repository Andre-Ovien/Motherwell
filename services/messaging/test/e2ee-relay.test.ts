import { test } from "node:test";
import assert from "node:assert/strict";
import {
  createHmac,
  generateKeyPairSync,
  sign,
  randomBytes,
  randomUUID,
} from "node:crypto";
import { readFile } from "node:fs/promises";
import { EventEmitter, once } from "node:events";
import { setTimeout as delay } from "node:timers/promises";
import { Pool, type PoolClient } from "pg";
import { WebSocket, type RawData } from "ws";
import { TestAuthority } from "./fixtures.js";
import { E2eeStore } from "../src/e2ee-store.js";
import { E2eeService } from "../src/e2ee-service.js";
import { E2eeRealtime, type Invalidation } from "../src/e2ee-realtime.js";
import { buildE2eeApp } from "../src/e2ee-app.js";
import {
  canonical,
  userId,
  type CipherHistoryPage,
  type DeviceKeys,
  type E2eeMutation,
} from "../src/e2ee-types.js";
const database = process.env.MESSAGING_TEST_DATABASE_URL,
  redis = process.env.MESSAGING_TEST_REDIS_URL;
function keys(account: string, device: string) {
  const pair = generateKeyPairSync("ed25519"),
    pub = (pair.publicKey.export({ format: "der", type: "spki" }) as Buffer)
      .subarray(-32)
      .toString("base64")
      .replace(/=+$/, "");
  const signObject = (o: Record<string, unknown>) => ({
    ...o,
    signatures: {
      [userId(account)]: {
        [`ed25519:${device}`]: sign(
          null,
          Buffer.from(canonical(o)),
          pair.privateKey,
        )
          .toString("base64")
          .replace(/=+$/, ""),
      },
    },
  });
  const d = signObject({
    user_id: userId(account),
    device_id: device,
    algorithms: ["m.olm.v1.curve25519-aes-sha2", "m.megolm.v1.aes-sha2"],
    keys: {
      [`ed25519:${device}`]: pub,
      [`curve25519:${device}`]: randomBytes(32)
        .toString("base64")
        .replace(/=+$/, ""),
    },
  }) as unknown as DeviceKeys;
  return {
    device: d,
    otk: (id: string, fallback = false) => ({
      [id]: signObject({
        key: randomBytes(32).toString("base64").replace(/=+$/, ""),
        ...(fallback ? { fallback: true } : {}),
      }),
    }),
  };
}
test(
  "opaque relay uses real PostgreSQL/Redis and rejects plaintext and scope changes",
  { skip: !database || !redis, timeout: 60000 },
  async (t) => {
    const url = new URL(database!);
    if (
      !/_test$/.test(url.pathname) ||
      process.env.MESSAGING_TEST_ALLOW_RESET !== "true"
    )
      throw new Error("Explicit isolated test database required");
    const pool = new Pool({ connectionString: database, max: 8 }),
      authority = new TestAuthority();
    authority.assigned.add(authority.staff);
    const store = new E2eeStore(pool, randomBytes(32)),
      realtime = new E2eeRealtime(
        redis!,
        pool,
        `motherwell:e2ee:test:${randomUUID()}`,
      );
    let app: Awaited<ReturnType<typeof buildE2eeApp>> | undefined;
    const member = keys(authority.member, "MEMBER"),
      staff = keys(authority.staff, "STAFF"),
      other = keys(authority.other, "OTHER");
    try {
      await pool.query("DROP SCHEMA IF EXISTS messaging_e2ee CASCADE");
      await pool.query(
        await readFile(
          new URL("../migrations/002_e2ee_relay.sql", import.meta.url),
          "utf8",
        ),
      );
      await pool.query(
        await readFile(
          new URL("../migrations/002_e2ee_relay.sql", import.meta.url),
          "utf8",
        ),
      );
      await pool.query(
        await readFile(
          new URL("../migrations/003_e2ee_assigned_index.sql", import.meta.url),
          "utf8",
        ),
      );
      await realtime.start();
      const service = new E2eeService(store, authority, () => realtime.ready());
      const queueKey = randomBytes(32).toString("hex");
      app = await buildE2eeApp(service, realtime, queueKey);
      async function queue(members: string[], staffId = authority.staff) {
        const issued = Math.floor(Date.now() / 1000);
        const signature = createHmac("sha256", queueKey)
          .update("care-requests.v1\0")
          .update(JSON.stringify([issued, staffId, members, null]))
          .digest("hex");
        const response = await app!.inject({
          method: "POST",
          url: "/internal/dashboard/care-requests",
          headers: { "X-MotherWell-Pickup-Signature": signature },
          payload: { issued, staff: staffId, members },
        });
        assert.equal(response.statusCode, 200, response.body);
        return response.json();
      }
      const headers = (token: string, device: string) => ({
        authorization: `Bearer ${token}`,
        "x-motherwell-device-id": device,
      });
      const mh = headers(authority.memberToken, "MEMBER"),
        sh = headers(authority.staffToken, "STAFF"),
        oh = headers(authority.otherToken, "OTHER"),
        base = "/api/v1/messaging/e2ee";
      const call = async (
        method: "GET" | "POST" | "PUT",
        path: string,
        head = mh,
        payload?: Record<string, unknown>,
      ) =>
        app!.inject({
          method,
          url: `${base}${path}`,
          headers: head,
          ...(payload === undefined ? {} : { payload }),
        });
      let id = "",
        generation = 0,
        version = 0;
      await t.test(
        "signed identity and key uploads enroll only owned immutable devices",
        async () => {
          const before = await call("GET", "/identity");
          assert.equal(before.json().enrolled, false);
          for (const [k, h] of [
            [member, mh],
            [staff, sh],
            [other, oh],
          ] as const) {
            const r = await call("POST", "/keys/upload", h, {
              device_keys: k.device,
              one_time_keys: k.otk("signed_curve25519:one"),
              fallback_keys: k.otk("signed_curve25519:one", true),
            });
            assert.equal(r.statusCode, 200, r.body);
            assert.equal(r.json().one_time_key_counts.signed_curve25519, 1);
          }
          assert.equal((await call("GET", "/identity")).json().enrolled, true);
          const changed = keys(authority.member, "MEMBER");
          assert.equal(
            (
              await call("POST", "/keys/upload", mh, {
                device_keys: changed.device,
              })
            ).statusCode,
            409,
          );
          const forged = structuredClone(member.device);
          forged.keys["curve25519:MEMBER"] = randomBytes(32).toString("base64");
          assert.equal(
            (await call("POST", "/keys/upload", mh, { device_keys: forged }))
              .statusCode,
            400,
          );
        },
      );
      await t.test(
        "metadata create rejects plaintext and has no server bot event",
        async () => {
          const invalid = await call("POST", "/conversations", mh, {
            submission_id: randomUUID(),
            body: "Synthetic secret not accepted",
          });
          assert.equal(invalid.statusCode, 400);
          const sid = randomUUID(),
            r = await call("POST", "/conversations", mh, {
              submission_id: sid,
            });
          assert.equal(r.statusCode, 201, r.body);
          id = r.json().conversation.id;
          generation = r.json().conversation.roster_generation;
          version = r.json().conversation.version;
          assert.equal(r.json().event, null);
          assert.equal(r.json().conversation.automation_active, false);
          assert.equal(
            (
              await call("POST", "/conversations", mh, { submission_id: sid })
            ).json().created,
            false,
          );
          assert.equal(
            (
              await pool.query(
                "SELECT count(*)::int AS count FROM messaging_e2ee.events",
              )
            ).rows[0].count,
            0,
          );
        },
      );
      await t.test(
        "inbox and sync keep conversation and device reads constant as more conversations are added",
        async (test) => {
          const client = await pool.connect();
          const query = test.mock.method(
            Object.getPrototypeOf(client) as PoolClient,
            "query",
          );
          client.release();
          const authorizeScopes = test.mock.method(
            authority,
            "authorizeScopes",
          );
          const read = async (path: string) => {
            query.mock.resetCalls();
            authorizeScopes.mock.resetCalls();
            const response = await call("GET", path);
            assert.equal(response.statusCode, 200, response.body);
            const reads = query.mock.calls.filter(
              ({ arguments: [sql] }) =>
                typeof sql === "string" &&
                /FROM messaging_e2ee\.(conversations|devices)\b/.test(sql),
            ).length;
            assert.equal(authorizeScopes.mock.callCount(), 1);
            return { reads, data: response.json() };
          };
          const inbox = await read("/conversations");
          const sync = await read("/sync");
          assert.equal(inbox.data.results.length, 1);
          for (let i = 0; i < 4; i++) {
            const response = await call("POST", "/conversations", mh, {
              submission_id: randomUUID(),
            });
            assert.equal(response.statusCode, 201, response.body);
          }
          const nextInbox = await read("/conversations");
          assert.equal(nextInbox.data.results.length, 5);
          assert.equal(nextInbox.reads, inbox.reads);
          assert.equal((await read("/sync")).reads, sync.reads);
        },
      );
      await t.test(
        "live invalidations keep the newest pending version and release their listener on close",
        async (test) => {
          let emit: ((event: Invalidation) => void) | undefined;
          const events = new EventEmitter();
          const deadline = { signal: AbortSignal.timeout(5000) };
          test.mock.method(
            realtime,
            "onInvalidation",
            (listener: (event: Invalidation) => void) => {
              emit = listener;
              return () => events.emit("removed");
            },
          );
          const address = await app!.listen({ host: "127.0.0.1", port: 0 });
          const ws = new WebSocket(
            `${address.replace(/^http:/, "ws:")}${base}/live`,
          );
          test.after(() => ws.terminate());
          const versions: number[] = [];
          ws.on("message", (raw: RawData) => {
            const event = JSON.parse(raw.toString());
            if (event.type === "authenticated") events.emit("authenticated");
            if (event.type === "inbox_changed") {
              versions.push(event.version);
              if (versions.length === 2) events.emit("delivered");
            }
          });
          await once(ws, "open", deadline);
          const ready = once(events, "authenticated", deadline);
          ws.send(
            JSON.stringify({
              type: "authenticate",
              token: authority.memberToken,
              device_id: "MEMBER",
            }),
          );
          await ready;
          assert.ok(emit);
          const delivered = once(events, "delivered", deadline);
          for (let version = 1; version <= 50; version++) {
            emit({ conversation_id: id, member_id: authority.member, version });
          }
          await delivered;
          assert.deepEqual(versions, [1, 50]);
          const removed = once(events, "removed", deadline);
          ws.close();
          await removed;
        },
      );
      await t.test(
        "unclaimed staff cannot query member keys or read ciphertext; direct urgency stays metadata",
        async () => {
          assert.equal(
            (
              await call("POST", "/keys/query", sh, {
                conversation_id: id,
                request: { device_keys: { [member.device.user_id]: [] } },
              })
            ).statusCode,
            403,
          );
          const request = {
            submission_id: randomUUID(),
            expected_version: version,
            action: "request_care",
          };
          const path = `/conversations/${id}/actions`;
          authority.assigned.clear();
          authority.defaultResponder = authority.staff;
          const routine = await call("POST", path, mh, request);
          assert.equal(routine.statusCode, 200, routine.body);
          assert.equal(routine.json().conversation.state, "awaiting_staff");
          assert.ok(authority.assigned.has(authority.staff));
          assert.equal((await call("POST", path, mh, request)).statusCode, 200);
          version = routine.json().conversation.version;
          const initial = await queue([authority.member]);
          assert.equal(initial.remaining, 1);
          assert.equal(initial.requests[0].urgent, false);
          assert.deepEqual(Object.keys(initial.requests[0]).sort(), [
            "id",
            "member_id",
            "requested_at",
            "urgent",
          ]);
          assert.equal((await queue([authority.other])).remaining, 0);
          const noSignature = await app!.inject({
            method: "POST",
            url: "/internal/dashboard/care-requests",
            payload: {
              issued: Math.floor(Date.now() / 1000),
              staff: authority.staff,
              members: [authority.member],
            },
          });
          assert.equal(noSignature.statusCode, 403);
          const urgent = await call(
            "POST",
            `/conversations/${id}/actions`,
            mh,
            {
              submission_id: randomUUID(),
              expected_version: version,
              action: "request_urgent",
            },
          );
          assert.equal(urgent.statusCode, 200, urgent.body);
          assert.equal(urgent.json().conversation.priority, "urgent_requested");
          version = urgent.json().conversation.version;
          const escalated = await queue([authority.member]);
          assert.equal(escalated.remaining, 1);
          assert.equal(escalated.requests[0].urgent, true);
          assert.equal(escalated.requests[0].id, id);
          assert.equal(
            escalated.requests[0].requested_at,
            initial.requests[0].requested_at,
          );
          assert.equal(
            (await call("GET", `/conversations/${id}/events`, sh)).statusCode,
            403,
          );
        },
      );
      await t.test(
        "authorized claim advances roster; queries restricted to member and fixed participant",
        async () => {
          const r = await call("POST", `/conversations/${id}/claim`, sh, {
            submission_id: randomUUID(),
            expected_version: version,
          });
          assert.equal(r.statusCode, 200, r.body);
          version = r.json().conversation.version;
          assert.equal((await queue([authority.member])).remaining, 0);
          const roster = await call("GET", `/conversations/${id}/roster`);
          assert.equal(roster.statusCode, 200, roster.body);
          generation = roster.json().generation;
          assert.ok(generation > 1);
          assert.equal(roster.json().devices.length, 2);
          const query = await call("POST", "/keys/query", mh, {
            conversation_id: id,
            request: { device_keys: { [staff.device.user_id]: [] } },
          });
          assert.equal(query.statusCode, 200, query.body);
          assert.deepEqual(
            query.json().device_keys[staff.device.user_id].STAFF,
            staff.device,
          );
          assert.equal(
            (
              await call("POST", "/keys/query", mh, {
                conversation_id: id,
                request: { device_keys: { [other.device.user_id]: [] } },
              })
            ).statusCode,
            403,
          );
        },
      );
      await t.test(
        "typing reaches only the current peer, stops and expires without a message",
        async () => {
          const path = `/conversations/${id}/typing`;
          const peer = async (identity: typeof sh) =>
            (await call("GET", path, identity)).json();
          assert.deepEqual(await peer(sh), { typing: false, online: false });
          assert.equal(
            (await call("POST", path, mh, { active: true })).statusCode,
            200,
          );
          assert.deepEqual(await peer(sh), { typing: true, online: true });
          assert.deepEqual(await peer(mh), { typing: false, online: true });
          assert.ok(
            [401, 403, 404, 409].includes(
              (await call("GET", path, oh)).statusCode,
            ),
          );
          await call("POST", path, mh, { active: false });
          assert.deepEqual(await peer(sh), { typing: false, online: true });
          await call("POST", path, sh, { active: true });
          assert.deepEqual(await peer(mh), { typing: true, online: true });
          await new Promise((resolve) => setTimeout(resolve, 7200));
          assert.deepEqual(await peer(mh), { typing: false, online: true });
          await new Promise((resolve) => setTimeout(resolve, 13200));
          assert.deepEqual(await peer(mh), { typing: false, online: false });
        },
      );
      await t.test(
        "SDK global key query batches only currently claimed peers across conversations",
        async () => {
          const denied = await call("POST", "/keys/query", mh, {
            request: { device_keys: { [other.device.user_id]: [] } },
          });
          assert.equal(denied.statusCode, 403);
          const mixed = await call("POST", "/keys/query", mh, {
            request: {
              device_keys: {
                [member.device.user_id]: [],
                [other.device.user_id]: [],
              },
            },
          });
          assert.equal(mixed.statusCode, 200, mixed.body);
          assert.ok(mixed.json().device_keys[member.device.user_id].MEMBER);
          assert.deepEqual(mixed.json().device_keys[other.device.user_id], {});
          authority.extraAssignments.set(
            authority.other,
            new Set([authority.staff]),
          );
          const created = await call("POST", "/conversations", oh, {
            submission_id: randomUUID(),
          });
          assert.equal(created.statusCode, 201, created.body);
          const second = created.json().conversation;
          const action = await call(
            "POST",
            `/conversations/${second.id}/actions`,
            oh,
            {
              submission_id: randomUUID(),
              expected_version: second.version,
              action: "request_care",
            },
          );
          assert.equal(action.statusCode, 200, action.body);
          const claim = await call(
            "POST",
            `/conversations/${second.id}/claim`,
            sh,
            {
              submission_id: randomUUID(),
              expected_version: action.json().conversation.version,
            },
          );
          assert.equal(claim.statusCode, 200, claim.body);
          const batch = await call("POST", "/keys/query", sh, {
            request: {
              device_keys: {
                [member.device.user_id]: [],
                [other.device.user_id]: [],
                [staff.device.user_id]: [],
              },
            },
          });
          assert.equal(batch.statusCode, 200, batch.body);
          assert.equal(Object.keys(batch.json().device_keys).length, 3);
          assert.equal(
            (
              await call("POST", "/keys/query", mh, {
                conversation_id: id,
                request: { device_keys: { [other.device.user_id]: [] } },
              })
            ).statusCode,
            403,
          );
          assert.equal(
            (
              await call("POST", "/keys/claim", sh, {
                request_id: "scope-denied",
                request: {
                  one_time_keys: {
                    [other.device.user_id]: { OTHER: "signed_curve25519" },
                  },
                },
              })
            ).statusCode,
            403,
          );
        },
      );
      let firstKey: unknown;
      await t.test(
        "one-time key claims are single use; exact request retry is stable; fallback reuse standard",
        async () => {
          const payload = {
            conversation_id: id,
            request_id: "claim-1",
            request: {
              one_time_keys: {
                [staff.device.user_id]: { STAFF: "signed_curve25519" },
              },
            },
          };
          const first = await call("POST", "/keys/claim", mh, payload);
          assert.equal(first.statusCode, 200, first.body);
          firstKey = first.json();
          const second = await call("POST", "/keys/claim", mh, payload);
          assert.deepEqual(second.json(), firstKey);
          const fallback = await call("POST", "/keys/claim", mh, {
            ...payload,
            request_id: "claim-2",
          });
          assert.equal(fallback.statusCode, 200, fallback.body);
          assert.ok(
            fallback.json().one_time_keys[staff.device.user_id].STAFF[
              "signed_curve25519:one"
            ].fallback,
          );
          const repeated = await call("POST", "/keys/claim", mh, {
            ...payload,
            request_id: "claim-3",
          });
          assert.deepEqual(repeated.json(), fallback.json());
          const collision = await call("POST", "/keys/upload", sh, {
            one_time_keys: staff.otk("signed_curve25519:one"),
          });
          assert.equal(collision.statusCode, 409);
        },
      );
      const opaque = Buffer.from(
        "Synthetic opaque ciphertext fixture, not a real encrypted clinical message",
      ).toString("base64");
      await t.test(
        "encrypted to-device deliveries are device scoped, replayable and cursor binding is enforced",
        async () => {
          const content = {
              algorithm: "m.olm.v1.curve25519-aes-sha2",
              "org.matrix.msgid": randomUUID(),
              sender_key: member.device.keys["curve25519:MEMBER"],
              ciphertext: {
                [staff.device.keys["curve25519:STAFF"]!]: {
                  type: 0,
                  body: opaque,
                },
              },
            },
            payload = {
              conversation_id: id,
              roster_generation: generation,
              request: {
                messages: { [staff.device.user_id]: { STAFF: content } },
              },
            };
          const sent = await call(
            "PUT",
            "/to-device/m.room.encrypted/txn-1",
            mh,
            payload,
          );
          assert.equal(sent.statusCode, 200, sent.body);
          assert.equal(
            (
              await call(
                "PUT",
                "/to-device/m.room.encrypted/txn-1",
                mh,
                payload,
              )
            ).statusCode,
            200,
          );
          assert.equal(
            (
              await pool.query(
                "SELECT count(*)::int AS count FROM messaging_e2ee.to_device",
              )
            ).rows[0].count,
            1,
          );
          const sync = await call("GET", "/sync", sh);
          assert.equal(sync.statusCode, 200, sync.body);
          assert.deepEqual(sync.json().to_device.events, [
            {
              sender: member.device.user_id,
              type: "m.room.encrypted",
              content,
            },
          ]);
          const repeated = await call("GET", "/sync", sh);
          assert.deepEqual(
            repeated.json().to_device.events,
            sync.json().to_device.events,
          );
          const next = await call(
            "GET",
            `/sync?since=${encodeURIComponent(sync.json().next_batch)}`,
            sh,
          );
          assert.equal(next.json().to_device.events.length, 0);
          assert.equal(
            (
              await call(
                "GET",
                `/sync?since=${encodeURIComponent(sync.json().next_batch)}`,
                mh,
              )
            ).statusCode,
            400,
          );
          assert.equal(
            (
              await call(
                "PUT",
                "/to-device/m.room.message/cleartext",
                mh,
                payload,
              )
            ).statusCode,
            400,
          );
        },
      );
      let eventBody: Record<string, unknown>;
      await t.test(
        "room events are opaque Matrix packets with immutable exact retries and no plaintext fields",
        async () => {
          eventBody = {
            submission_id: randomUUID(),
            roster_generation: generation,
            type: "m.room.encrypted",
            content: {
              algorithm: "m.megolm.v1.aes-sha2",
              ciphertext: opaque,
              session_id: randomBytes(32).toString("base64"),
              sender_key: member.device.keys["curve25519:MEMBER"],
              device_id: "MEMBER",
            },
          };
          const sent = await call(
            "POST",
            `/conversations/${id}/events`,
            mh,
            eventBody,
          );
          assert.equal(sent.statusCode, 200, sent.body);
          assert.equal(sent.json().event.sender, member.device.user_id);
          assert.ok(sent.json().event.event_id.startsWith("$"));
          assert.equal(
            (
              await call("POST", `/conversations/${id}/events`, mh, eventBody)
            ).json().created,
            false,
          );
          assert.equal(
            (
              await call("POST", `/conversations/${id}/events`, mh, {
                ...eventBody,
                body: "cleartext",
              })
            ).statusCode,
            400,
          );
          const history = await call("GET", `/conversations/${id}/events`, sh);
          assert.equal(history.json().results.length, 1);
          assert.ok(
            !JSON.stringify(history.json()).includes("Synthetic secret"),
          );
        },
      );
      await t.test(
        "the newest history page includes a new DM and its cursor returns older DMs",
        async () => {
          const path = `/conversations/${id}/events`;
          const first = (await call("GET", path, sh)).json().results[0]
            .event_id;
          const second = await call("POST", path, mh, {
            ...eventBody,
            submission_id: randomUUID(),
          });
          assert.equal(second.statusCode, 200);
          const latest = (
            await call("GET", path + "?limit=1&order=newest", sh)
          ).json();
          assert.equal(
            latest.results[0].event_id,
            second.json().event.event_id,
          );
          assert.ok(latest.next_cursor);
          const older = (
            await call(
              "GET",
              path + "?limit=1&order=newest&cursor=" + latest.next_cursor,
              sh,
            )
          ).json();
          assert.equal(older.results[0].event_id, first);
          assert.equal(older.next_cursor, null);
          assert.equal(
            (await call("GET", path + "?limit=1", sh)).json().results[0]
              .event_id,
            first,
          );
        },
      );
      await t.test(
        "a fresh urgent request in a claimed chat belongs to the claimant until their encrypted reply",
        async () => {
          const path = `/conversations/${id}`;
          const before = (await call("GET", path, mh)).json();
          const wanted = await call("POST", path + "/actions", mh, {
            submission_id: randomUUID(),
            expected_version: before.version,
            action: "request_urgent",
          });
          assert.equal(wanted.statusCode, 200, wanted.body);
          assert.equal(
            (await queue([authority.member], authority.other)).remaining,
            0,
          );
          assert.equal(
            (await queue([authority.member])).requests[0].urgent,
            true,
          );
          const response = await call("POST", path + "/events", sh, {
            ...eventBody,
            submission_id: randomUUID(),
            content: {
              ...(eventBody.content as Record<string, unknown>),
              device_id: "STAFF",
              sender_key: staff.device.keys["curve25519:STAFF"],
            },
          });
          assert.equal(response.statusCode, 200, response.body);
          assert.equal((await queue([authority.member])).remaining, 0);
        },
      );
      await t.test(
        "new endpoint changes generation and stops stale sends and key shares",
        async () => {
          const extra = keys(authority.member, "NEWDEVICE");
          const h = headers(authority.memberToken, "NEWDEVICE");
          assert.equal(
            (
              await call("POST", "/keys/upload", h, {
                device_keys: extra.device,
              })
            ).statusCode,
            200,
          );
          const roster = await call("GET", `/conversations/${id}/roster`);
          assert.ok(roster.json().generation > generation);
          assert.equal(
            (
              await call("POST", `/conversations/${id}/events`, mh, {
                ...eventBody,
                submission_id: randomUUID(),
              })
            ).statusCode,
            409,
          );
          const share = await call("PUT", "/to-device/m.dummy/stale", mh, {
            conversation_id: id,
            roster_generation: generation,
            request: { messages: { [staff.device.user_id]: { STAFF: {} } } },
          });
          assert.equal(share.statusCode, 409);
          generation = roster.json().generation;
        },
      );
      await t.test(
        "device revocation is owner-only, immediate, immutable and replay-safe",
        async () => {
          const before = await call("GET", "/sync");
          const sid = randomUUID();
          const revoked = await call("POST", "/devices/NEWDEVICE/revoke", mh, {
            submission_id: sid,
          });
          assert.equal(revoked.statusCode, 200, revoked.body);
          assert.equal(revoked.json().revoked, true);
          const replay = await call("POST", "/devices/NEWDEVICE/revoke", mh, {
            submission_id: sid,
          });
          assert.equal(replay.statusCode, 200);
          assert.equal(replay.json().created, false);
          assert.equal(
            (
              await call("POST", "/devices/MEMBER/revoke", mh, {
                submission_id: sid,
              })
            ).statusCode,
            409,
          );
          assert.equal(
            (
              await call("POST", "/devices/MEMBER/revoke", oh, {
                submission_id: randomUUID(),
              })
            ).statusCode,
            404,
          );
          assert.equal(
            (
              await call(
                "GET",
                "/identity",
                headers(authority.memberToken, "NEWDEVICE"),
              )
            ).statusCode,
            409,
          );
          assert.equal(
            (
              await call(
                "GET",
                "/sync",
                headers(authority.memberToken, "NEWDEVICE"),
              )
            ).statusCode,
            409,
          );
          const roster = await call("GET", `/conversations/${id}/roster`);
          assert.ok(roster.json().generation > generation);
          assert.equal(roster.json().devices.length, 2);
          generation = roster.json().generation;
          const sync = await call(
            "GET",
            `/sync?since=${encodeURIComponent(before.json().next_batch)}`,
          );
          assert.ok(
            sync.json().device_lists.changed.includes(member.device.user_id),
          );
          const self = keys(authority.member, "SELF");
          const selfHeaders = headers(authority.memberToken, "SELF");
          assert.equal(
            (
              await call("POST", "/keys/upload", selfHeaders, {
                device_keys: self.device,
              })
            ).statusCode,
            200,
          );
          const selfId = randomUUID();
          assert.equal(
            (
              await call("POST", "/devices/SELF/revoke", selfHeaders, {
                submission_id: selfId,
              })
            ).statusCode,
            200,
          );
          assert.equal(
            (
              await call("POST", "/devices/SELF/revoke", selfHeaders, {
                submission_id: selfId,
              })
            ).statusCode,
            409,
          );
          assert.equal(
            (
              await call("POST", "/keys/upload", selfHeaders, {
                device_keys: self.device,
              })
            ).statusCode,
            409,
          );
          generation = (await call("GET", `/conversations/${id}/roster`)).json()
            .generation;
        },
      );
      await t.test(
        "revoked assignment denies former staff, removes room recipient and prevents old key receipts",
        async () => {
          authority.assigned.clear();
          assert.equal(
            (await call("GET", `/conversations/${id}/events`, sh)).statusCode,
            403,
          );
          const roster = await call("GET", `/conversations/${id}/roster`);
          assert.equal(roster.json().staff_user_id, null);
          assert.equal(roster.json().devices.length, 1);
          assert.equal(
            (
              await call("POST", "/keys/claim", mh, {
                conversation_id: id,
                request_id: "claim-1",
                request: {
                  one_time_keys: {
                    [staff.device.user_id]: { STAFF: "signed_curve25519" },
                  },
                },
              })
            ).statusCode,
            403,
          );
        },
      );
      await t.test(
        "optional care provider evidence follows the send-time assignment across transfers",
        async () => {
          const path = `/conversations/${id}`;
          const eventsPath = path + "/events";
          const defaultHistory = (
            await call("GET", eventsPath)
          ).json<CipherHistoryPage>();
          assert.ok(defaultHistory.results.length >= 2);
          assert.equal("care_providers" in defaultHistory, false);
          assert.equal(
            (await call("GET", eventsPath + "?care_providers=1")).statusCode,
            403,
          );
          assert.equal(
            (await call("GET", eventsPath + "?care_providers=other", sh))
              .statusCode,
            400,
          );
          assert.equal(
            (await call("GET", eventsPath + "?care_providers=1", sh))
              .statusCode,
            403,
          );

          const successor = keys(authority.secondStaff, "SUCCESSOR");
          const successorHeaders = headers(authority.secondToken, "SUCCESSOR");
          authority.assigned.add(authority.secondStaff);
          assert.equal(
            (
              await call("POST", "/keys/upload", successorHeaders, {
                device_keys: successor.device,
              })
            ).statusCode,
            200,
          );
          assert.equal(
            (
              await call(
                "GET",
                eventsPath + "?care_providers=1",
                successorHeaders,
              )
            ).statusCode,
            403,
          );
          const available = (await call("GET", path)).json();
          const claim = await call("POST", path + "/claim", successorHeaders, {
            submission_id: randomUUID(),
            expected_version: available.version,
          });
          assert.equal(claim.statusCode, 200, claim.body);
          const newGeneration =
            claim.json<E2eeMutation>().conversation.roster_generation;
          const sent = await call("POST", eventsPath, mh, {
            ...eventBody,
            submission_id: randomUUID(),
            roster_generation: newGeneration,
          });
          assert.equal(sent.statusCode, 200, sent.body);
          const receipt = sent.json<E2eeMutation>();
          assert.ok(receipt.event);

          const latest = (
            await call(
              "GET",
              eventsPath + "?limit=1&order=newest&care_providers=1",
              successorHeaders,
            )
          ).json<CipherHistoryPage>();
          assert.deepEqual(latest.results, [receipt.event]);
          assert.deepEqual(latest.care_providers, {
            [receipt.event.event_id]: authority.secondStaff,
          });
          assert.ok(latest.next_cursor);
          const older = (
            await call(
              "GET",
              eventsPath +
                "?order=newest&care_providers=1&cursor=" +
                latest.next_cursor,
              successorHeaders,
            )
          ).json<CipherHistoryPage>();
          assert.deepEqual(
            older.care_providers,
            Object.fromEntries(
              defaultHistory.results.map((event) => [
                event.event_id,
                authority.staff,
              ]),
            ),
          );

          // Copy an event without its valid send receipt and add receipts from
          // the wrong actor and wrong device. Neither is evidence of ownership.
          const legacyId = randomUUID();
          const legacyEvent = {
            ...receipt.event,
            event_id: `$${legacyId}`,
            origin_server_ts: receipt.event.origin_server_ts + 1,
          };
          await pool.query(
            `INSERT INTO messaging_e2ee.events
               (id,conversation_id,sender_id,sender_device,roster_generation,event,created_at)
             VALUES($1,$2,$3,'MEMBER',$4,$5,$6)`,
            [
              legacyId,
              id,
              authority.member,
              newGeneration,
              legacyEvent,
              new Date(legacyEvent.origin_server_ts).toISOString(),
            ],
          );
          for (const [actor, device] of [
            [authority.other, "MEMBER"],
            [authority.member, "WRONG"],
          ]) {
            await pool.query(
              `INSERT INTO messaging_e2ee.receipts
                 (actor_id,device_id,request_id,request_hash,conversation_id,response)
               VALUES($1,$2,$3,'synthetic-mismatch',$4,$5)`,
              [
                actor,
                device,
                randomUUID(),
                id,
                { ...receipt, event: legacyEvent },
              ],
            );
          }
          const missing = (
            await call(
              "GET",
              eventsPath + "?limit=1&order=newest&care_providers=1",
              successorHeaders,
            )
          ).json<CipherHistoryPage>();
          assert.deepEqual(missing.results, [legacyEvent]);
          assert.deepEqual(missing.care_providers, {});

          const history = store.history;
          store.history = async (...args) => {
            const page = await history.apply(store, args);
            authority.revoked.add(authority.secondToken);
            return page;
          };
          try {
            const revoked = await call(
              "GET",
              eventsPath + "?care_providers=1",
              successorHeaders,
            );
            assert.equal(revoked.statusCode, 401);
            assert.equal("care_providers" in revoked.json(), false);
          } finally {
            store.history = history;
            authority.revoked.delete(authority.secondToken);
          }
        },
      );
      await t.test(
        "writes to a device mailbox serialize before assigning synchronization IDs",
        async () => {
          const blocker = await pool.connect();
          const prefix = "/to-device/m.dummy/";
          const body = {
            request: { messages: { [other.device.user_id]: { OTHER: {} } } },
          };
          try {
            await blocker.query("BEGIN");
            await blocker.query(
              "SELECT pg_advisory_xact_lock(hashtextextended($1,0))",
              [`e2ee-mailbox:${authority.other}`],
            );
            const pid = (await blocker.query("SELECT pg_backend_pid() AS pid"))
              .rows[0].pid;
            const first = call("PUT", prefix + randomUUID(), oh, body);
            const second = call("PUT", prefix + randomUUID(), oh, body);
            try {
              let waiting = 0;
              for (let attempt = 0; attempt < 30 && waiting < 2; attempt++) {
                const result = await pool.query(
                  `SELECT count(*)::int AS count FROM pg_stat_activity
                   WHERE datname=current_database() AND $1=ANY(pg_blocking_pids(pid))`,
                  [pid],
                );
                waiting = result.rows[0].count;
                if (waiting < 2) await delay(10);
              }
              assert.equal(waiting, 2);
              const during = await call("GET", "/sync", oh);
              assert.equal(during.statusCode, 200, during.body);
              assert.equal(during.json().to_device.events.length, 0);
            } finally {
              await blocker.query("ROLLBACK");
              const responses = await Promise.all([first, second]);
              for (const response of responses)
                assert.equal(response.statusCode, 200, response.body);
            }
            const after = await call("GET", "/sync", oh);
            assert.equal(after.statusCode, 200, after.body);
            assert.equal(after.json().to_device.events.length, 2);
          } finally {
            blocker.release();
          }
        },
      );
      await t.test(
        "ciphertext evidence cannot be rewritten or deleted",
        async () => {
          await assert.rejects(
            pool.query("UPDATE messaging_e2ee.events SET event='{}'"),
            /append only/,
          );
          await assert.rejects(
            pool.query("DELETE FROM messaging_e2ee.receipts"),
            /append only/,
          );
        },
      );
    } finally {
      if (app) await app.close();
      await realtime.close();
      await pool.query("DROP SCHEMA IF EXISTS messaging_e2ee CASCADE");
      await pool.end();
    }
  },
);
