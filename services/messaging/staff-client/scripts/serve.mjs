import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { fileURLToPath, pathToFileURL } from "node:url";
const root = new URL("../dist/", import.meta.url);
const csp =
  "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self'; connect-src 'self'; img-src 'self'; font-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'; object-src 'none'";
const assets = new Map([
  ["/", ["index.html", "text/html; charset=utf-8"]],
  ["/index.html", ["index.html", "text/html; charset=utf-8"]],
  ["/app.css", ["app.css", "text/css; charset=utf-8"]],
  ["/browser.js", ["browser.js", "text/javascript; charset=utf-8"]],
  [
    "/browser.js.LEGAL.txt",
    ["browser.js.LEGAL.txt", "text/plain; charset=utf-8"],
  ],
  [
    "/pkg/matrix_sdk_crypto_wasm_bg.wasm",
    ["pkg/matrix_sdk_crypto_wasm_bg.wasm", "application/wasm"],
  ],
  [
    "/MATRIX-SDK-LICENSE.txt",
    ["MATRIX-SDK-LICENSE.txt", "text/plain; charset=utf-8"],
  ],
]);
function loopbackOrigin(raw) {
  const u = new URL(raw);
  if (
    u.protocol !== "http:" ||
    !["127.0.0.1", "localhost", "[::1]"].includes(u.hostname) ||
    u.username ||
    u.password ||
    u.pathname !== "/" ||
    u.search ||
    u.hash
  )
    throw new Error("Only fixed loopback upstream origins are allowed");
  return u.origin;
}
const authRoutes = new Map([
  ["/auth/login", ["POST", "/api/v1/accounts/login/"]],
  ["/auth/mfa", ["POST", "/api/v1/accounts/mfa/verify/"]],
  ["/auth/refresh", ["POST", "/api/v1/accounts/refresh/"]],
  ["/auth/logout", ["POST", "/api/v1/accounts/logout/"]],
  ["/auth/me", ["GET", "/api/v1/accounts/me/"]],
]);
export function relayAllowed(method, path) {
  const id = "[a-fA-F0-9-]{36}";
  return (
    (method === "GET" &&
      (/^\/identity\/?$/.test(path) ||
        /^\/sync\/?$/.test(path) ||
        /^\/conversations\/?$/.test(path) ||
        new RegExp(`^/conversations/${id}(?:/(?:roster|events))?/?$`).test(
          path,
        ))) ||
    (method === "POST" &&
      (/^\/keys\/(?:upload|query|claim)\/?$/.test(path) ||
        /^\/conversations\/?$/.test(path) ||
        new RegExp(`^/conversations/${id}/(?:actions|claim|events)/?$`).test(
          path,
        ) ||
        /^\/devices\/[A-Za-z0-9_-]{1,64}\/revoke\/?$/.test(path))) ||
    (method === "PUT" &&
      /^\/to-device\/m\.[A-Za-z0-9_.-]{1,95}\/[A-Za-z0-9_%.-]{1,600}\/?$/.test(
        path,
      ))
  );
}
export function createUtilityServer(options = {}) {
  const django = loopbackOrigin(
      options.django ??
        process.env.CARE_CLIENT_DJANGO_ORIGIN ??
        "http://127.0.0.1:8000",
    ),
    relay = loopbackOrigin(
      options.relay ??
        process.env.CARE_CLIENT_RELAY_ORIGIN ??
        "http://127.0.0.1:8010",
    );
  return createServer(async (req, res) => {
    const common = {
      "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff",
      "Referrer-Policy": "no-referrer",
      "Content-Security-Policy": csp,
      "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
      "Cross-Origin-Opener-Policy": "same-origin",
    };
    const json = (status, code) => {
      res.writeHead(status, { ...common, "Content-Type": "application/json" });
      res.end(
        JSON.stringify({
          code,
          message: "The local care-client request could not be completed.",
        }),
      );
    };
    try {
      const host = req.headers.host,
        address = req.socket.localAddress,
        port = req.socket.localPort;
      if (
        !host ||
        ![`127.0.0.1:${port}`, `localhost:${port}`, `[::1]:${port}`].includes(
          host,
        ) ||
        !["127.0.0.1", "::1", "::ffff:127.0.0.1"].includes(address)
      ) {
        json(403, "local_origin_required");
        return;
      }
      const origin = req.headers.origin;
      if (origin !== undefined && origin !== `http://${host}`) {
        json(403, "local_origin_required");
        return;
      }
      const target = new URL(req.url ?? "/", `http://${host}`);
      if (
        target.origin !== `http://${host}` ||
        /%(?:2f|5c|00)/i.test(target.pathname) ||
        target.pathname.includes("..")
      ) {
        json(400, "invalid_path");
        return;
      }
      const method = req.method ?? "GET",
        auth = authRoutes.get(target.pathname);
      let upstream;
      if (auth) {
        if (method !== auth[0] || target.search) {
          json(405, "method_not_allowed");
          return;
        }
        upstream = django + auth[1];
      } else if (target.pathname.startsWith("/relay/")) {
        const path = target.pathname.slice("/relay".length);
        if (!relayAllowed(method, path)) {
          json(404, "route_unavailable");
          return;
        }
        upstream = relay + "/api/v1/messaging/e2ee" + path + target.search;
      } else {
        const asset = assets.get(target.pathname);
        if (method !== "GET" || !asset || target.search) {
          json(404, "route_unavailable");
          return;
        }
        let data;
        try {
          data = await readFile(new URL(asset[0], root));
        } catch {
          json(503, "assets_unavailable");
          return;
        }
        res.writeHead(200, { ...common, "Content-Type": asset[1] });
        res.end(data);
        return;
      }
      if (!["GET", "POST", "PUT"].includes(method)) {
        json(405, "method_not_allowed");
        return;
      }
      let body;
      if (method !== "GET") {
        if (
          !/^application\/json(?:;.*)?$/i.test(
            req.headers["content-type"] ?? "",
          )
        ) {
          json(415, "json_required");
          return;
        }
        let length = 0;
        const chunks = [];
        for await (const chunk of req) {
          length += chunk.length;
          if (length > 262144) {
            json(413, "request_too_large");
            return;
          }
          chunks.push(chunk);
        }
        body = Buffer.concat(chunks);
        try {
          JSON.parse(body.toString("utf8"));
        } catch {
          json(400, "invalid_json");
          return;
        }
      }
      const headers = {
        Accept: "application/json",
        ...(body ? { "Content-Type": "application/json" } : {}),
      };
      for (const name of [
        "authorization",
        "x-motherwell-device-id",
        "idempotency-key",
      ]) {
        const value = req.headers[name];
        if (typeof value === "string" && value.length <= 1024)
          headers[name] = value;
      }
      const response = await fetch(upstream, {
        method,
        headers,
        ...(body ? { body } : {}),
        redirect: "manual",
        signal: AbortSignal.timeout(8000),
      });
      if (response.status >= 300 && response.status < 400) {
        json(503, "upstream_redirect_rejected");
        return;
      }
      const reader = response.body?.getReader(),
        parts = [];
      let size = 0;
      if (reader) {
        while (true) {
          const next = await reader.read();
          if (next.done) break;
          size += next.value.length;
          if (size > 8 * 1024 * 1024) {
            await reader.cancel();
            json(503, "upstream_response_too_large");
            return;
          }
          parts.push(next.value);
        }
      }
      res.writeHead(response.status, {
        ...common,
        "Content-Type": "application/json",
      });
      res.end(Buffer.concat(parts));
    } catch {
      if (!res.headersSent) json(503, "service_unavailable");
      else res.destroy();
    }
  });
}
if (
  process.argv[1] &&
  import.meta.url === pathToFileURL(process.argv[1]).href
) {
  const port = Number(process.env.CARE_CLIENT_PORT ?? 8013);
  if (!Number.isInteger(port) || port < 1 || port > 65535)
    throw new Error("Invalid local care-client port");
  const server = createUtilityServer();
  server.requestTimeout = 10000;
  server.headersTimeout = 10000;
  server.listen(port, "127.0.0.1", () =>
    process.stdout.write(
      "Local encrypted care utility is ready on loopback.\n",
    ),
  );
  for (const signal of ["SIGTERM", "SIGINT"])
    process.once(signal, () => server.close());
}
