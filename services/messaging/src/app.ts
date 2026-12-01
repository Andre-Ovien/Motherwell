import Fastify, { type FastifyRequest } from "fastify";
import websocket from "@fastify/websocket";
import rateLimit from "@fastify/rate-limit";
import type { WebSocket } from "ws";
import {
  Failure,
  fail,
  topics,
  uuidPattern,
  assertSnapshot,
  type Snapshot,
} from "./types.js";
import { MessagingService, type Action } from "./service.js";
import type { Realtime } from "./realtime.js";
const uuid = { type: "string", pattern: uuidPattern };
const bodyText = {
  type: "string",
  minLength: 1,
  maxLength: 4000,
  pattern: "\\S",
};
const submission = { submission_id: uuid };
const strict = (properties: Record<string, unknown>, required: string[]) => ({
  type: "object",
  properties,
  required,
  additionalProperties: false,
});
const pagination = strict(
  {
    limit: { type: "integer", minimum: 1, maximum: 100 },
    cursor: { type: "string", maxLength: 1024, pattern: "^[A-Za-z0-9_-]+$" },
  },
  [],
);
const params = strict({ id: uuid }, ["id"]);
export function bearer(request: FastifyRequest): string {
  const value = request.headers.authorization;
  if (!value || !/^Bearer mwa_[A-Za-z0-9_-]{20,256}$/.test(value))
    return fail(401, "authentication_required", "Please sign in again.");
  return value.slice(7);
}
export async function buildApp(service: MessagingService, realtime: Realtime) {
  const app = Fastify({
    logger: false,
    bodyLimit: 16_384,
    trustProxy: false,
    routerOptions: { ignoreTrailingSlash: true },
    ajv: { customOptions: { removeAdditional: false, coerceTypes: "array" } },
  });
  await app.register(rateLimit, {
    max: 120,
    timeWindow: "1 minute",
    errorResponseBuilder: () => ({
      code: "rate_limited",
      message: "Please wait before trying again.",
    }),
  });
  await app.register(websocket, {
    options: { maxPayload: 2048, perMessageDeflate: false },
  });
  app.setErrorHandler((error, request, reply) => {
    if (error instanceof Failure)
      return reply
        .code(error.status)
        .send({ code: error.code, message: error.message });
    const e = error as { validation?: unknown; statusCode?: number };
    if (e.validation)
      return reply.code(400).send({
        code: "invalid_request",
        message: "Check the request details and try again.",
      });
    if (e.statusCode === 429)
      return reply.code(429).send({
        code: "rate_limited",
        message: "Please wait before trying again.",
      });
    // Intentionally never serialize request bodies, credentials, SQL errors, or internal exception messages.
    return reply.code(503).send({
      code: "service_unavailable",
      message: "Messages are temporarily unavailable. Please try again.",
    });
  });
  app.addHook("onSend", async (_request, reply, payload) => {
    reply.header("Cache-Control", "no-store");
    reply.header("X-Content-Type-Options", "nosniff");
    return payload;
  });
  app.get("/health/live", async () => ({ status: "alive" }));
  app.get("/health/ready", async () => {
    await service.ready();
    return { status: "ready" };
  });
  const base = "/api/v1/messaging";
  app.get(`${base}/readiness`, async (req) => service.readiness(bearer(req)));
  app.get<{ Querystring: { limit?: number; cursor?: string } }>(
    `${base}/conversations`,
    { schema: { querystring: pagination } },
    async (req) =>
      service.inbox(bearer(req), req.query.limit ?? 25, req.query.cursor),
  );
  const writeSchema = {
    body: strict({ ...submission, body: bodyText }, ["submission_id", "body"]),
  };
  function receipt(
    req: FastifyRequest,
    body: { submission_id: string },
  ): string {
    const key = req.headers["idempotency-key"];
    if (key !== undefined && key !== body.submission_id)
      return fail(
        400,
        "invalid_submission",
        "The submission identifiers do not match.",
      );
    return body.submission_id;
  }
  app.post<{ Body: { body: string; submission_id: string } }>(
    `${base}/conversations`,
    {
      schema: writeSchema,
      config: { rateLimit: { max: 30, timeWindow: "1 minute" } },
    },
    async (req, reply) => {
      const m = await service.create(
        bearer(req),
        receipt(req, req.body),
        req.body.body,
      );
      return reply.code(m.created ? 201 : 200).send(m);
    },
  );
  app.get<{ Params: { id: string } }>(
    `${base}/conversations/:id`,
    { schema: { params } },
    async (req) => service.detail(bearer(req), req.params.id),
  );
  app.get<{
    Params: { id: string };
    Querystring: { limit?: number; cursor?: string };
  }>(
    `${base}/conversations/:id/events`,
    { schema: { params, querystring: pagination } },
    async (req) =>
      service.history(
        bearer(req),
        req.params.id,
        req.query.limit ?? 25,
        req.query.cursor,
      ),
  );
  app.post<{
    Params: { id: string };
    Body: { body: string; submission_id: string };
  }>(
    `${base}/conversations/:id/events`,
    {
      schema: { params, ...writeSchema },
      config: { rateLimit: { max: 60, timeWindow: "1 minute" } },
    },
    async (req) =>
      service.send(
        bearer(req),
        req.params.id,
        receipt(req, req.body),
        req.body.body,
      ),
  );
  const actionSchema = strict(
    {
      ...submission,
      action: {
        type: "string",
        enum: [
          "select_topic",
          "request_care",
          "request_urgent",
          "set_callback",
          "resolve",
        ],
      },
      expected_version: { type: "integer", minimum: 1, maximum: 2147483647 },
      topic: { type: "string", enum: topics.map((t) => t.code) },
      callback_requested: { type: "boolean" },
    },
    ["submission_id", "action", "expected_version"],
  );
  app.post<{
    Params: { id: string };
    Body: Action & { submission_id: string };
  }>(
    `${base}/conversations/:id/actions`,
    {
      schema: { params, body: actionSchema },
      config: { rateLimit: { max: 30, timeWindow: "1 minute" } },
    },
    async (req) => {
      const b = req.body;
      if (
        (b.action === "select_topic") !== (b.topic !== undefined) ||
        (b.action === "set_callback") !== (b.callback_requested !== undefined)
      )
        return fail(400, "invalid_action", "Check the selected action.");
      const { submission_id, ...action } = b;
      return service.action(
        bearer(req),
        req.params.id,
        receipt(req, { submission_id }),
        action,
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
        body: strict(
          {
            ...submission,
            expected_version: {
              type: "integer",
              minimum: 1,
              maximum: 2147483647,
            },
          },
          ["submission_id", "expected_version"],
        ),
      },
    },
    async (req) =>
      service.claim(
        bearer(req),
        req.params.id,
        receipt(req, req.body),
        req.body.expected_version,
      ),
  );
  const sockets = new Set<WebSocket>();
  app.get(`${base}/live`, { websocket: true }, (socket, _request) => {
    if (sockets.size >= 250) {
      socket.close(1013, "Service busy");
      return;
    }
    sockets.add(socket);
    let token: string | null = null,
      identity: Snapshot | null = null,
      busy = false,
      closed = false;
    const subscriptions = new Set<string>();
    let count = 0,
      window = Date.now();
    const send = (value: unknown) => {
      if (!closed && socket.readyState === 1) {
        if (socket.bufferedAmount > 65_536) {
          socket.close(1013, "Resync required");
          return;
        }
        socket.send(JSON.stringify(value));
      }
    };
    const close = () => {
      if (!closed) socket.close(1008, "Authorization or service unavailable");
    };
    const authenticate = async (t: string) => {
      try {
        return await service.member(t);
      } catch (e) {
        if (!(e instanceof Failure) || e.status !== 403) throw e;
        const s = await service.authority.authorize(t, "staff_list");
        assertSnapshot(s);
        return s;
      }
    };
    const recheck = async () => {
      if (!token || !identity) return;
      const s = await authenticate(token);
      if (
        s.actor_id !== identity.actor_id ||
        s.session_id !== identity.session_id
      )
        throw new Error("Session changed");
    };
    const deadline = setTimeout(() => {
      if (!identity) socket.close(1008, "Authentication required");
    }, 5000);
    deadline.unref();
    const tick = setInterval(() => {
      if (identity) void recheck().catch(close);
    }, 3000);
    tick.unref();
    let chain = Promise.resolve();
    const off = realtime.onInvalidation((event) => {
      if (!token || !identity) return;
      if (
        identity.actor_role === "member" &&
        identity.actor_id !== event.member_id
      )
        return;
      chain = chain
        .then(async () => {
          if (!token || !identity || closed) return;
          try {
            const s = await service.authority.authorize(
              token,
              "scope",
              event.member_id,
            );
            assertSnapshot(s);
            if (
              s.actor_id !== identity.actor_id ||
              s.session_id !== identity.session_id
            )
              throw new Error("Session changed");
            send({
              type: "inbox_changed",
              conversation_id: event.conversation_id,
              version: event.version,
            });
            if (subscriptions.has(event.conversation_id))
              send({
                type: "conversation_changed",
                conversation_id: event.conversation_id,
                version: event.version,
              });
          } catch (e) {
            if (e instanceof Failure && e.status === 403) return;
            throw e;
          }
        })
        .catch(close);
    });
    const unavailable = realtime.onUnavailable(() => {
      send({ type: "resync_required" });
      socket.close(1013, "Reconnect and resync");
    });
    socket.on("message", (raw, isBinary) => {
      if (isBinary || busy) {
        socket.close(1008, "Invalid message");
        return;
      }
      if (Date.now() - window > 60_000) {
        window = Date.now();
        count = 0;
      }
      if (++count > 60) {
        socket.close(1008, "Rate limited");
        return;
      }
      busy = true;
      void (async () => {
        const input = JSON.parse(raw.toString()) as Record<string, unknown>;
        if (!input || typeof input !== "object" || Array.isArray(input))
          throw new Error();
        if (
          input.type === "authenticate" &&
          !identity &&
          Object.keys(input).length === 2 &&
          typeof input.token === "string" &&
          /^mwa_[A-Za-z0-9_-]{20,256}$/.test(input.token)
        ) {
          await service.ready();
          identity = await authenticate(input.token);
          token = input.token;
          clearTimeout(deadline);
          send({ type: "authenticated" });
          send({ type: "resync_required" });
          return;
        }
        if (!token || !identity) throw new Error();
        if (
          input.type === "subscribe" &&
          Object.keys(input).length === 2 &&
          typeof input.conversation_id === "string" &&
          new RegExp(uuidPattern).test(input.conversation_id) &&
          subscriptions.size < 20
        ) {
          await service.detail(token, input.conversation_id);
          subscriptions.add(input.conversation_id);
          send({ type: "subscribed", conversation_id: input.conversation_id });
          return;
        }
        if (
          input.type === "unsubscribe" &&
          Object.keys(input).length === 2 &&
          typeof input.conversation_id === "string"
        ) {
          await recheck();
          subscriptions.delete(input.conversation_id);
          send({
            type: "unsubscribed",
            conversation_id: input.conversation_id,
          });
          return;
        }
        if (input.type === "ping" && Object.keys(input).length === 1) {
          await service.ready();
          await recheck();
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
      token = null;
      identity = null;
      subscriptions.clear();
      clearTimeout(deadline);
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
