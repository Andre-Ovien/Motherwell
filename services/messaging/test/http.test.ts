import { test } from "node:test";
import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import { fixture } from "./fixtures.js";
import { buildApp } from "../src/app.js";
test("HTTP validates unknown fields, idempotency header, blank and oversized text without echoing content", async () => {
  const f = fixture(),
    app = await buildApp(f.service, f.realtime);
  try {
    const path = "/api/v1/messaging/conversations/",
      headers = { authorization: `Bearer ${f.authority.memberToken}` };
    for (const payload of [
      { submission_id: randomUUID(), body: "secret", extra: "private" },
      { submission_id: randomUUID(), body: "   " },
      { submission_id: randomUUID(), body: "x".repeat(4001) },
    ]) {
      const r = await app.inject({
        method: "POST",
        url: path,
        headers,
        payload,
      });
      assert.equal(r.statusCode, 400);
      assert.ok(!r.body.includes("secret"));
    }
    const r = await app.inject({
      method: "POST",
      url: path,
      headers: { ...headers, "idempotency-key": randomUUID() },
      payload: { submission_id: randomUUID(), body: "Private" },
    });
    assert.equal(r.statusCode, 400);
    assert.equal(f.store.events.size, 0);
  } finally {
    await app.close();
  }
});
test("HTTP create, replay, paging, detail and errors use current service contract", async () => {
  const f = fixture(),
    app = await buildApp(f.service, f.realtime);
  try {
    const headers = { authorization: `Bearer ${f.authority.memberToken}` },
      payload = { submission_id: randomUUID(), body: "Hello" },
      url = "/api/v1/messaging/conversations";
    const first = await app.inject({ method: "POST", url, headers, payload });
    assert.equal(first.statusCode, 201);
    const id = first.json().conversation.id;
    const second = await app.inject({ method: "POST", url, headers, payload });
    assert.equal(second.statusCode, 200);
    assert.equal(second.json().created, false);
    const h = await app.inject({ url: `${url}/${id}/events?limit=1`, headers });
    assert.equal(h.json().results.length, 1);
    assert.ok(h.json().next_cursor);
    const next = await app.inject({
      url: `${url}/${id}/events?limit=1&cursor=${h.json().next_cursor}`,
      headers,
    });
    assert.equal(next.json().results[0].kind, "welcome");
    assert.equal((await app.inject({ url, headers })).json().results.length, 1);
    assert.equal((await app.inject({ url })).statusCode, 401);
    f.authority.unavailable = true;
    assert.equal((await app.inject({ url, headers })).statusCode, 503);
  } finally {
    await app.close();
  }
});
test("invalid action combinations and unknown UUID fail cleanly", async () => {
  const f = fixture(),
    app = await buildApp(f.service, f.realtime);
  try {
    const a = await f.service.create(
        f.authority.memberToken,
        randomUUID(),
        "Hello",
      ),
      headers = { authorization: `Bearer ${f.authority.memberToken}` };
    const r = await app.inject({
      method: "POST",
      url: `/api/v1/messaging/conversations/${a.conversation.id}/actions`,
      headers,
      payload: {
        action: "request_care",
        topic: "urgent",
        submission_id: randomUUID(),
        expected_version: 1,
      },
    });
    assert.equal(r.statusCode, 400);
    assert.equal(
      (
        await app.inject({
          url: "/api/v1/messaging/conversations/no-id",
          headers,
        })
      ).statusCode,
      400,
    );
  } finally {
    await app.close();
  }
});
