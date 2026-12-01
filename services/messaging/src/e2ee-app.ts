import { createHmac, timingSafeEqual } from "node:crypto";
import Fastify, { type FastifyRequest } from "fastify";
import websocket from "@fastify/websocket";
import rateLimit from "@fastify/rate-limit";
import type { WebSocket } from "ws";
import { Failure, fail, assertSnapshot, uuidPattern } from "./types.js";
import { devicePattern, type E2eeContext } from "./e2ee-types.js";
import { E2eeService } from "./e2ee-service.js";
import type { Invalidation, Realtime } from "./e2ee-realtime.js";
const uuid = { type: "string", pattern: uuidPattern },
  requestId = { type: "string", minLength: 1, maxLength: 200 },
  generation = { type: "integer", minimum: 1, maximum: 2147483647 };
const strict = (
  properties: Record<string, unknown>,
  required: string[] = [],
) => ({ type: "object", properties, required, additionalProperties: false });
const page = strict({
    limit: { type: "integer", minimum: 1, maximum: 100 },
    cursor: { type: "string", maxLength: 1024, pattern: "^[A-Za-z0-9_-]+$" },
  }),
  params = strict({ id: uuid }, ["id"]);
function token(req: FastifyRequest): string {
  const a = req.headers.authorization;
  if (!a || !/^Bearer mwa_[A-Za-z0-9_-]{20,256}$/.test(a))
    return fail(401, "authentication_required", "Please sign in again.");
  return a.slice(7);
}
function device(req: FastifyRequest): string {
  const d = req.headers["x-motherwell-device-id"];
  if (typeof d !== "string" || !devicePattern.test(d))
    return fail(
      400,
      "device_required",
      "A valid encryption device identity is required.",
    );
  return d;
}
function receipt(req: FastifyRequest, id: string): string {
  const k = req.headers["idempotency-key"];
  if (k !== undefined && k !== id)
    return fail(
      400,
      "invalid_submission",
      "The submission identifiers do not match.",
    );
  return id;
}
export async function buildE2eeApp(
  service: E2eeService,
  realtime: Realtime,
  dashboardKey?: string,
) {
  const app = Fastify({
    logger: false,
    bodyLimit: 262144,
    trustProxy: false,
    routerOptions: { ignoreTrailingSlash: true },
    ajv: { customOptions: { removeAdditional: false, coerceTypes: "array" } },
  });
  await app.register(rateLimit, {
    max: 180,
    timeWindow: "1 minute",
    errorResponseBuilder: () => ({
      code: "rate_limited",
      message: "Please wait before trying again.",
    }),
  });
  await app.register(websocket, {
    options: { maxPayload: 2048, perMessageDeflate: false },
  });
  app.setErrorHandler((error, _req, reply) => {
    if (error instanceof Failure)
      return reply
        .code(error.status)
        .send({ code: error.code, message: error.message });
    const e = error as { validation?: unknown; statusCode?: number };
    if (e.validation)
      return reply.code(400).send({
        code: "invalid_request",
        message: "Check the encryption request details.",
      });
    if (e.statusCode === 429)
      return reply.code(429).send({
        code: "rate_limited",
        message: "Please wait before trying again.",
      });
    return reply.code(503).send({
      code: "service_unavailable",
      message: "Encrypted messages are temporarily unavailable.",
    });
  });
  app.addHook("onSend", async (_req, reply, payload) => {
    reply.header("Cache-Control", "no-store");
    reply.header("X-Content-Type-Options", "nosniff");
    return payload;
  });
  // Registered only on the dashboard's loopback listener. The BFF signs a batch of
  // its current assignments; this read route cannot fetch messages or act as staff.
  if (dashboardKey) {
    app.post<{
      Body: {
        issued: number;
        staff: string;
        members: string[];
        after?: { urgent: boolean; at: string; id: string };
      };
    }>(
      "/internal/dashboard/care-requests",
      {
        schema: {
          body: strict(
            {
              issued: { type: "integer" },
              staff: uuid,
              members: {
                type: "array",
                items: uuid,
                minItems: 1,
                maxItems: 256,
                uniqueItems: true,
              },
              after: strict(
                {
                  urgent: { type: "boolean" },
                  at: { type: "string", format: "date-time" },
                  id: uuid,
                },
                ["urgent", "at", "id"],
              ),
            },
            ["issued", "staff", "members"],
          ),
        },
      },
      async (req) => {
        const { issued, staff, members, after } = req.body;
        const cursor: [boolean, string, string] | undefined = after
          ? [after.urgent, after.at, after.id]
          : undefined;
        const signature = req.headers["x-motherwell-pickup-signature"];
        const expected = createHmac("sha256", dashboardKey)
          .update("care-requests.v1\0")
          .update(JSON.stringify([issued, staff, members, cursor ?? null]))
          .digest();
        const age = Math.floor(Date.now() / 1000) - issued;
        if (
          age < 0 ||
          age > 5 ||
          typeof signature !== "string" ||
          !/^[0-9a-f]{64}$/.test(signature) ||
          !timingSafeEqual(expected, Buffer.from(signature, "hex"))
        ) {
          return fail(
            403,
            "access_denied",
            "Dashboard authorization required.",
          );
        }
        return service.store.careRequests(staff, members, cursor);
      },
    );
  }
  const ctx = (req: FastifyRequest) => service.context(token(req), device(req));
  const base = "/api/v1/messaging/e2ee";
  app.get("/health/live", async () => ({
    status: "alive",
    protocol: "matrix-olm-megolm",
    version: 2,
  }));
  app.get("/health/ready", async () => {
    await service.ready();
    return { status: "ready", e2ee_relay: true };
  });
  app.post<{ Params: { device_id: string }; Body: { submission_id: string } }>(
    `${base}/devices/:device_id/revoke`,
    {
      schema: {
        params: strict(
          { device_id: { type: "string", pattern: "^[A-Za-z0-9_-]{1,64}$" } },
          ["device_id"],
        ),
        body: strict({ submission_id: uuid }, ["submission_id"]),
      },
    },
    async (req) =>
      service.revokeDevice(
        await ctx(req),
        req.params.device_id,
        receipt(req, req.body.submission_id),
      ),
  );
  app.get(`${base}/identity`, async (req) => service.identity(await ctx(req)));
  app.post<{ Body: Record<string, unknown> }>(
    `${base}/keys/upload`,
    {
      schema: {
        body: strict({
          device_keys: { type: "object" },
          one_time_keys: { type: "object" },
          fallback_keys: { type: "object" },
        }),
      },
      config: { rateLimit: { max: 30, timeWindow: "1 minute" } },
    },
    async (req) => service.upload(await ctx(req), req.body),
  );
  app.post<{ Body: { conversation_id?: string; request: unknown } }>(
    `${base}/keys/query`,
    {
      schema: {
        body: strict({ conversation_id: uuid, request: { type: "object" } }, [
          "request",
        ]),
      },
    },
    async (req) =>
      service.query(await ctx(req), req.body.conversation_id, req.body.request),
  );
  app.post<{
    Body: { conversation_id?: string; request_id: string; request: unknown };
  }>(
    `${base}/keys/claim`,
    {
      schema: {
        body: strict(
          {
            conversation_id: uuid,
            request_id: requestId,
            request: { type: "object" },
          },
          ["request_id", "request"],
        ),
      },
    },
    async (req) =>
      service.claimKeys(
        await ctx(req),
        req.body.conversation_id,
        req.body.request_id,
        req.body.request,
      ),
  );
  app.put<{
    Params: { event_type: string; txn_id: string };
    Body: {
      conversation_id?: string;
      roster_generation?: number;
      request: unknown;
    };
  }>(
    `${base}/to-device/:event_type/:txn_id`,
    {
      schema: {
        params: strict(
          {
            event_type: { type: "string", minLength: 1, maxLength: 100 },
            txn_id: requestId,
          },
          ["event_type", "txn_id"],
        ),
        body: strict(
          {
            conversation_id: uuid,
            roster_generation: generation,
            request: { type: "object" },
          },
          ["request"],
        ),
      },
    },
    async (req) => {
      if (
        (req.body.conversation_id !== undefined) !==
        (req.body.roster_generation !== undefined)
      )
        return fail(
          400,
          "roster_generation_required",
          "A conversation key share requires its roster generation.",
        );
      return service.toDevice(
        await ctx(req),
        req.body.conversation_id,
        req.body.roster_generation,
        req.params.event_type,
        req.params.txn_id,
        req.body.request,
      );
    },
  );
  app.get<{ Querystring: { since?: string; limit?: number } }>(
    `${base}/sync`,
    {
      schema: {
        querystring: strict({
          since: {
            type: "string",
            maxLength: 12000,
            pattern: "^[A-Za-z0-9_-]+\\.[a-f0-9]{64}$",
          },
          limit: { type: "integer", minimum: 1, maximum: 100 },
        }),
      },
    },
    async (req) =>
      service.sync(await ctx(req), req.query.since, req.query.limit ?? 50),
  );
  app.get<{ Querystring: { limit?: number; cursor?: string } }>(
    `${base}/conversations`,
    { schema: { querystring: page } },
    async (req) =>
      service.inbox(await ctx(req), req.query.limit ?? 25, req.query.cursor),
  );
  app.post<{ Body: { submission_id: string } }>(
    `${base}/conversations`,
    { schema: { body: strict({ submission_id: uuid }, ["submission_id"]) } },
    async (req, reply) => {
      const result = await service.create(
        await ctx(req),
        receipt(req, req.body.submission_id),
      );
      return reply.code(result.created ? 201 : 200).send(result);
    },
  );
  app.get<{ Params: { id: string } }>(
    `${base}/conversations/:id`,
    { schema: { params } },
    async (req) => service.detail(await ctx(req), req.params.id),
  );
  async function typing(req: FastifyRequest, id: string, active?: boolean) {
    const participants = await service.typingParticipants(await ctx(req), id);
    return realtime.typing(
      participants.scope,
      participants.actor,
      participants.peer,
      active,
    );
  }
  app.get<{ Params: { id: string } }>(
    `${base}/conversations/:id/typing`,
    { schema: { params } },
    (req) => typing(req, req.params.id),
  );
  app.post<{ Params: { id: string }; Body: { active: boolean } }>(
    `${base}/conversations/:id/typing`,
    {
      schema: {
        params,
        body: strict({ active: { type: "boolean" } }, ["active"]),
      },
    },
    (req) => typing(req, req.params.id, req.body.active),
  );
  app.get<{ Params: { id: string } }>(
    `${base}/conversations/:id/roster`,
    { schema: { params } },
    async (req) => service.roster(await ctx(req), req.params.id),
  );
  app.post<{
    Params: { id: string };
    Body: {
      submission_id: string;
      expected_version: number;
      action: string;
      callback_requested?: boolean;
    };
  }>(
    `${base}/conversations/:id/actions`,
    {
      schema: {
        params,
        body: strict(
          {
            submission_id: uuid,
            expected_version: generation,
            action: {
              type: "string",
              enum: [
                "request_care",
                "request_urgent",
                "set_callback",
                "resolve",
              ],
            },
            callback_requested: { type: "boolean" },
          },
          ["submission_id", "expected_version", "action"],
        ),
      },
    },
    async (req) => {
      if (
        (req.body.action === "set_callback") !==
        (req.body.callback_requested !== undefined)
      )
        return fail(400, "invalid_action", "Invalid callback action.");
      return service.action(
        await ctx(req),
        req.params.id,
        receipt(req, req.body.submission_id),
        req.body.expected_version,
        req.body.action,
        req.body.callback_requested,
      );
    },
  );
  app.post<{
    Params: { id: string };
    Body: { submission_id: string; expected_version: number };
  }>(
    `${base}/conversations/:id/claim`,
    {
      schema: {
        params,
        body: strict({ submission_id: uuid, expected_version: generation }, [
          "submission_id",
          "expected_version",
        ]),
      },
    },
    async (req) =>
      service.claim(
        await ctx(req),
        req.params.id,
        receipt(req, req.body.submission_id),
        req.body.expected_version,
      ),
  );
  app.get<{
    Params: { id: string };
    Querystring: {
      limit?: number;
      cursor?: string;
      order?: "newest";
      care_providers?: "1";
    };
  }>(
    `${base}/conversations/:id/events`,
    {
      schema: {
        params,
        querystring: strict({
          ...page.properties,
          order: { const: "newest" },
          care_providers: { const: "1" },
        }),
      },
    },
    async (req) =>
      service.events(
        await ctx(req),
        req.params.id,
        req.query.limit ?? 25,
        req.query.cursor,
        req.query.order === "newest",
        req.query.care_providers === "1",
      ),
  );
  app.post<{
    Params: { id: string };
    Body: {
      submission_id: string;
      roster_generation: number;
      type: string;
      content: unknown;
    };
  }>(
    `${base}/conversations/:id/events`,
    {
      schema: {
        params,
        body: strict(
          {
            submission_id: uuid,
            roster_generation: generation,
            type: { const: "m.room.encrypted" },
            content: { type: "object" },
          },
          ["submission_id", "roster_generation", "type", "content"],
        ),
      },
    },
    async (req) =>
      service.send(
        await ctx(req),
        req.params.id,
        receipt(req, req.body.submission_id),
        req.body.roster_generation,
        req.body.content,
      ),
  );
  const sockets = new Set<WebSocket>();
  app.get(`${base}/live`, { websocket: true }, (socket) => {
    if (sockets.size >= 250) {
      socket.close(1013, "Service busy");
      return;
    }
    sockets.add(socket);
    let context: E2eeContext | null = null,
      busy = false,
      closed = false,
      count = 0,
      window = Date.now(),
      checking = false,
      draining = false;
    const subscribed = new Set<string>();
    const pending = new Map<string, Invalidation>();
    const send = (value: unknown) => {
      if (!closed && socket.readyState === 1) {
        if (socket.bufferedAmount > 65536) {
          socket.close(1013, "Resync required");
          return;
        }
        socket.send(JSON.stringify(value));
      }
    };
    const close = () =>
      socket.close(1008, "Authorization or service unavailable");
    const timeout = setTimeout(() => {
      if (!context) close();
    }, 5000);
    timeout.unref();
    const tick = setInterval(() => {
      const active = context;
      if (!active || closed || socket.readyState !== 1 || checking) return;
      checking = true;
      void service
        .enrolled(active)
        .then(() => service.refresh(active))
        .catch(close)
        .finally(() => {
          checking = false;
        });
    }, 3000);
    tick.unref();
    const drainInvalidations = async () => {
      if (draining) return;
      draining = true;
      try {
        while (context && !closed && socket.readyState === 1) {
          const event = pending.values().next().value;
          if (!event) break;
          pending.delete(event.conversation_id);
          const active = context;
          try {
            await service.enrolled(active);
            if (closed || socket.readyState !== 1) return;
            const s = await service.authority.authorize(
              active.token,
              "scope",
              event.member_id,
            );
            assertSnapshot(s);
            if (
              s.actor_id !== active.actor.actor_id ||
              s.actor_role !== active.actor.actor_role ||
              s.session_id !== active.actor.session_id ||
              s.browser_member_id !== active.actor.browser_member_id
            )
              throw new Error("Session changed");
            send({
              type: "inbox_changed",
              conversation_id: event.conversation_id,
              version: event.version,
            });
            if (subscribed.has(event.conversation_id))
              send({
                type: "conversation_changed",
                conversation_id: event.conversation_id,
                version: event.version,
              });
          } catch (e) {
            if (e instanceof Failure && e.status === 403) continue;
            throw e;
          }
        }
      } finally {
        draining = false;
      }
    };
    const off = realtime.onInvalidation((event) => {
      if (
        !context ||
        closed ||
        socket.readyState !== 1 ||
        (context.actor.browser_member_id !== undefined &&
          context.actor.browser_member_id !== event.member_id) ||
        (context.actor.actor_role === "member" &&
          context.actor.actor_id !== event.member_id)
      )
        return;
      const queued = pending.get(event.conversation_id);
      if (queued && queued.version >= event.version) return;
      if (!queued && pending.size >= 100) {
        socket.close(1013, "Resync required");
        return;
      }
      pending.set(event.conversation_id, event);
      void drainInvalidations().catch(close);
    });
    const unavailable = realtime.onUnavailable(() => {
      send({ type: "resync_required" });
      socket.close(1013, "Reconnect and resync");
    });
    socket.on("message", (raw, binary) => {
      if (binary || busy) {
        close();
        return;
      }
      if (Date.now() - window > 60000) {
        window = Date.now();
        count = 0;
      }
      if (++count > 60) {
        close();
        return;
      }
      busy = true;
      void (async () => {
        const o = JSON.parse(raw.toString()) as Record<string, unknown>;
        if (!o || typeof o !== "object" || Array.isArray(o)) throw new Error();
        if (
          o.type === "authenticate" &&
          !context &&
          Object.keys(o).length === 3 &&
          typeof o.token === "string" &&
          /^mwa_[A-Za-z0-9_-]{20,256}$/.test(o.token) &&
          typeof o.device_id === "string" &&
          devicePattern.test(o.device_id)
        ) {
          const active = await service.context(o.token, o.device_id);
          await service.enrolled(active);
          if (closed || socket.readyState !== 1) return;
          context = active;
          clearTimeout(timeout);
          send({ type: "authenticated" });
          send({ type: "resync_required" });
          return;
        }
        if (!context) throw new Error();
        if (
          o.type === "subscribe" &&
          Object.keys(o).length === 2 &&
          typeof o.conversation_id === "string" &&
          new RegExp(uuidPattern).test(o.conversation_id) &&
          subscribed.size < 20
        ) {
          await service.detail(context, o.conversation_id);
          if (closed || socket.readyState !== 1) return;
          subscribed.add(o.conversation_id);
          send({ type: "subscribed", conversation_id: o.conversation_id });
          return;
        }
        if (
          o.type === "unsubscribe" &&
          Object.keys(o).length === 2 &&
          typeof o.conversation_id === "string"
        ) {
          await service.refresh(context);
          subscribed.delete(o.conversation_id);
          send({ type: "unsubscribed", conversation_id: o.conversation_id });
          return;
        }
        if (o.type === "ping" && Object.keys(o).length === 1) {
          await service.ready();
          await service.refresh(context);
          send({ type: "pong" });
          return;
        }
        throw new Error();
      })()
        .catch(close)
        .finally(() => {
          busy = false;
        });
    });
    socket.on("close", () => {
      closed = true;
      context = null;
      subscribed.clear();
      pending.clear();
      clearTimeout(timeout);
      clearInterval(tick);
      off();
      unavailable();
      sockets.delete(socket);
    });
    socket.on("error", close);
  });
  app.addHook("preClose", async () => {
    for (const socket of sockets) socket.close(1001, "Service restarting");
  });
  return app;
}
