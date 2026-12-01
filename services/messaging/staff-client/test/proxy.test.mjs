import { test } from "node:test";
import assert from "node:assert/strict";
import { createServer, request as httpRequest } from "node:http";
import { once } from "node:events";
import { createUtilityServer, relayAllowed } from "../scripts/serve.mjs";
async function listen(server) {
  server.listen(0, "127.0.0.1");
  await once(server, "listening");
  return `http://127.0.0.1:${server.address().port}`;
}
const stop = (server) => new Promise((resolve) => server.close(resolve));
test("utility rejects nonloopback upstreams and exposes only fixed routes", () => {
  assert.throws(() =>
    createUtilityServer({ django: "https://external.example" }),
  );
  assert.throws(() =>
    createUtilityServer({ relay: "http://192.168.1.1:8010" }),
  );
  assert.equal(relayAllowed("POST", "/keys/query"), true);
  assert.equal(relayAllowed("GET", "/internal/messaging/authorize"), false);
  assert.equal(relayAllowed("POST", "/../accounts/login"), false);
  assert.equal(relayAllowed("DELETE", "/conversations"), false);
});
test(
  "static assets have strict browser policy and private routes cannot be read",
  { timeout: 10000 },
  async () => {
    const server = createUtilityServer(),
      base = await listen(server);
    try {
      const index = await fetch(base + "/");
      assert.equal(index.status, 200);
      assert.match(
        index.headers.get("content-security-policy"),
        /frame-ancestors 'none'/,
      );
      assert.match(
        await index.text(),
        /No clinical message text|Unlock this device|Sign in securely/,
      );
      const wasm = await fetch(base + "/pkg/matrix_sdk_crypto_wasm_bg.wasm");
      assert.equal(wasm.headers.get("content-type"), "application/wasm");
      await wasm.arrayBuffer();
      assert.equal((await fetch(base + "/.env.e2ee")).status, 404);
      assert.equal(
        (await fetch(base + "/relay/internal/messaging/authorize")).status,
        404,
      );
      assert.equal((await fetch(base + "/auth/login")).status, 405);
      assert.equal(
        (
          await fetch(base + "/", {
            headers: { Origin: "https://external.example" },
          })
        ).status,
        403,
      );
      const hostile = await new Promise((resolve, reject) => {
        const req = httpRequest(
          base + "/",
          { headers: { Host: "attacker.invalid" } },
          (res) => {
            res.resume();
            resolve(res.statusCode);
          },
        );
        req.on("error", reject);
        req.end();
      });
      assert.equal(hostile, 403);
    } finally {
      await stop(server);
    }
  },
);
test(
  "proxy uses existing MFA auth and E2EE routes without forwarding cookies/service credentials",
  { timeout: 10000 },
  async () => {
    const received = [];
    let redirect = false;
    const upstream = createServer(async (req, res) => {
        const chunks = [];
        for await (const chunk of req) chunks.push(chunk);
        received.push({
          path: req.url,
          method: req.method,
          headers: req.headers,
          body: Buffer.concat(chunks).toString(),
        });
        if (redirect) {
          res.writeHead(302, { Location: "https://external.example" });
          res.end();
          return;
        }
        res.writeHead(200, {
          "Content-Type": "application/json",
          "Set-Cookie": "not-forwarded=synthetic",
        });
        res.end(
          JSON.stringify({
            mfa_required: true,
            challenge: "synthetic-challenge",
          }),
        );
      }),
      origin = await listen(upstream),
      proxy = createUtilityServer({ django: origin, relay: origin }),
      base = await listen(proxy);
    try {
      const headers = {
        "Content-Type": "application/json",
        Authorization: "Bearer synthetic-token",
        Cookie: "private-cookie=not-forwarded",
        "X-Messaging-Service-Key": "not-forwarded",
      };
      const response = await fetch(base + "/auth/login", {
        method: "POST",
        headers,
        body: JSON.stringify({
          email: "synthetic@example.invalid",
          password: "synthetic-only",
        }),
      });
      assert.equal(response.status, 200);
      assert.equal(response.headers.get("set-cookie"), null);
      assert.equal(received[0].path, "/api/v1/accounts/login/");
      assert.equal(received[0].headers.cookie, undefined);
      assert.equal(received[0].headers["x-messaging-service-key"], undefined);
      const relay = await fetch(base + "/relay/keys/query", {
        method: "POST",
        headers: { ...headers, "X-MotherWell-Device-ID": "SYNTHETIC" },
        body: JSON.stringify({ request: { device_keys: {} } }),
      });
      assert.equal(relay.status, 200);
      assert.equal(received[1].path, "/api/v1/messaging/e2ee/keys/query");
      assert.equal(received[1].headers["x-motherwell-device-id"], "SYNTHETIC");
      assert.equal(received[1].headers.authorization, "Bearer synthetic-token");
      assert.equal(
        (
          await fetch(base + "/auth/mfa", {
            method: "POST",
            headers: { "Content-Type": "text/plain" },
            body: "not-json",
          })
        ).status,
        415,
      );
      assert.equal(
        (
          await fetch(base + "/relay/keys/query", {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              Origin: "https://external.example",
            },
            body: "{}",
          })
        ).status,
        403,
      );
      const count = received.length;
      assert.equal(
        (
          await fetch(base + "/relay/../../internal/messaging/authorize", {
            method: "POST",
            headers,
            body: "{}",
          })
        ).status,
        404,
      );
      assert.equal(received.length, count);
      redirect = true;
      assert.equal(
        (
          await fetch(base + "/auth/refresh", {
            method: "POST",
            headers,
            body: "{}",
          })
        ).status,
        503,
      );
    } finally {
      await stop(proxy);
      await stop(upstream);
    }
  },
);
