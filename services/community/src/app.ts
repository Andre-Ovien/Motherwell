import Fastify, { type FastifyRequest, type RouteHandlerMethod } from "fastify";
import rateLimit from "@fastify/rate-limit";
import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { equal, fingerprint } from "./crypto.js";
import { CommunityService } from "./service.js";
import { postImageBodyLimit } from "./post-image.js";
import {
  Failure,
  fail,
  fields,
  object,
  uuid,
  type Context,
  type Credentials,
  type Json,
} from "./types.js";
import type { Config } from "./config.js";

const PREFIX = "/api/v1/community";
const staffRoot = fileURLToPath(
  new URL(
    import.meta.url.endsWith(".ts") ? "../staff/" : "../../staff/",
    import.meta.url,
  ),
);
const csrfCookie = "motherwell_community_staff_csrf";
const mobileBrowser =
  /iPhone|iPad|iPod|Android|Mobile|Tablet|Silk|Kindle|Opera Mini/i;
const escape = (value: string) =>
  value.replace(
    /[&<>"']/g,
    (char) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        char
      ]!,
  );
function cookie(header: string | undefined, name: string): string | undefined {
  const pairs = (header ?? "").split(";").map((value) => value.trim());
  const found = pairs.filter((value) => value.startsWith(name + "="));
  if (found.length > 1)
    return fail(401, "authentication_required", "Reload after signing in.");
  const value = found[0]?.slice(name.length + 1);
  if (value && !/^[A-Za-z0-9:_-]{1,2048}$/.test(value))
    return fail(401, "authentication_required", "Please sign in again.");
  return value;
}
function key(request: FastifyRequest) {
  const value = request.headers["idempotency-key"];
  if (
    typeof value !== "string" ||
    value.length < 8 ||
    value.length > 200 ||
    !/^[\x21-\x7e]+$/.test(value)
  )
    return fail(
      400,
      "idempotency_key_required",
      "Use the retained Idempotency-Key for this action.",
    );
  return value;
}
function page(request: FastifyRequest, status = false) {
  const q = fields(
    request.query,
    ["cursor", "page_size", ...(status ? ["status"] : [])],
    [],
  );
  let limit = 25;
  if (q.page_size !== undefined) {
    if (typeof q.page_size !== "string" || !/^\d+$/.test(q.page_size))
      return fail(400, "invalid_request", "Use a bounded page size.");
    limit = Number(q.page_size);
    if (limit < 1 || limit > 25)
      return fail(400, "invalid_request", "Use a page size between 1 and 25.");
  }
  if (
    q.cursor !== undefined &&
    (typeof q.cursor !== "string" || q.cursor.length > 2048)
  )
    return fail(400, "invalid_cursor", "Use the returned page cursor.");
  if (q.status !== undefined && typeof q.status !== "string")
    return fail(400, "invalid_status", "Use a supported status.");
  return {
    limit,
    cursor: q.cursor as string | undefined,
    status: q.status as string | undefined,
  };
}
const param = (request: FastifyRequest, name: string) =>
  uuid(object(request.params)[name]);

export async function buildApp(
  service: CommunityService,
  cfg: Pick<
    Config,
    | "publicOrigin"
    | "receiptKey"
    | "staffCookie"
    | "staffOrigins"
    | "production"
  >,
  realtimeReady: () => Promise<void>,
) {
  const app = Fastify({
    logger: false,
    bodyLimit: 65536,
    trustProxy: false,
    connectionTimeout: 10000,
    requestTimeout: 15000,
    keepAliveTimeout: 15000,
    routerOptions: { ignoreTrailingSlash: true },
    ajv: { customOptions: { removeAdditional: false } },
  });
  await app.register(rateLimit, {
    max: 180,
    timeWindow: "1 minute",
    errorResponseBuilder: () => ({
      code: "rate_limited",
      message: "Please wait before trying again.",
    }),
  });
  const csrf = (ctx: Context) =>
    fingerprint(cfg.receiptKey, {
      purpose: "motherwell.community.staff.csrf.v1",
      actor: ctx.actor.actor_id,
      session: ctx.actor.session_id,
      binding: ctx.actor.browser_binding,
    });
  const credentials = (
    request: FastifyRequest,
    initial = false,
  ): Credentials => {
    const authorization = request.headers.authorization,
      session = cookie(request.headers.cookie, cfg.staffCookie);
    if (authorization && session)
      return fail(
        400,
        "ambiguous_authentication",
        "Use one authentication channel.",
      );
    if (authorization) {
      if (!/^Bearer mwa_[A-Za-z0-9_-]{20,256}$/.test(authorization))
        return fail(401, "authentication_required", "Please sign in again.");
      return { token: authorization.slice(7) };
    }
    if (!session)
      return fail(
        401,
        "authentication_required",
        "Sign into the staff dashboard on this host first.",
      );
    if (
      mobileBrowser.test(request.headers["user-agent"] ?? "") ||
      request.headers["sec-ch-ua-mobile"] === "?1"
    )
      return fail(403, "desktop_required", "Use the desktop staff workspace.");
    const binding = request.headers["x-community-browser-binding"];
    if (
      !initial &&
      (typeof binding !== "string" || !/^[a-f0-9]{64}$/.test(binding))
    )
      return fail(
        401,
        "authentication_required",
        "Reload this staff page after signing in.",
      );
    return {
      cookie: `${cfg.staffCookie}=${session}`,
      ...(typeof binding === "string" ? { binding } : {}),
    };
  };
  const context = async (request: FastifyRequest, initial = false) => {
    const auth = credentials(request, initial),
      ctx = await service.context(auth);
    if (auth.cookie) {
      if (
        !ctx.actor.browser_binding ||
        !/^[a-f0-9]{64}$/.test(ctx.actor.browser_binding)
      )
        return fail(
          503,
          "authorization_unavailable",
          "Staff authorization could not be verified.",
        );
      if (!initial) {
        const token = request.headers["x-community-csrf"],
          stored = cookie(request.headers.cookie, csrfCookie);
        if (
          typeof token !== "string" ||
          !stored ||
          !equal(token, stored) ||
          !equal(token, csrf(ctx))
        )
          return fail(
            403,
            "csrf_failed",
            "Reload this staff page before continuing.",
          );
        if (!["GET", "HEAD"].includes(request.method)) {
          const origin = request.headers.origin;
          if (typeof origin !== "string" || !cfg.staffOrigins.includes(origin))
            return fail(403, "origin_required", "Use the current staff page.");
        }
      }
    }
    return ctx;
  };
  // Browsers retain Django's /staff/ cookie scope. Register only moderation
  // handlers beneath that path; the public mobile API keeps its own routes.
  const requireBrowserCookie = async (request: FastifyRequest) => {
    if (
      request.headers.authorization ||
      !cookie(request.headers.cookie, cfg.staffCookie)
    ) {
      return fail(
        401,
        "authentication_required",
        "Use the signed-in staff workspace.",
      );
    }
  };
  const staffGet = (path: string, handler: RouteHandlerMethod) => {
    app.get(path, handler);
    app.get(`/staff${path}`, { preHandler: requireBrowserCookie }, handler);
  };
  const staffPost = (path: string, handler: RouteHandlerMethod) => {
    app.post(path, handler);
    app.post(`/staff${path}`, { preHandler: requireBrowserCookie }, handler);
  };
  app.setErrorHandler((error, _request, reply) => {
    if (error instanceof Failure)
      return reply
        .code(error.status)
        .send({ code: error.code, message: error.message });
    const status = (error as { statusCode?: number }).statusCode;
    if (status === 429)
      return reply.code(429).send({
        code: "rate_limited",
        message: "Please wait before trying again.",
      });
    if (status === 400 || status === 413 || status === 415)
      return reply.code(status).send({
        code: "invalid_request",
        message: "Check the submitted Community fields.",
      });
    return reply.code(503).send({
      code: "temporarily_unavailable",
      message:
        "Community is temporarily unavailable. Retain your pending action.",
    });
  });
  app.addHook("onSend", async (_request, reply, payload) => {
    reply.header("Cache-Control", "no-store");
    reply.header("X-Content-Type-Options", "nosniff");
    reply.header("Referrer-Policy", "no-referrer");
    reply.header("X-Frame-Options", "DENY");
    return payload;
  });
  app.get("/health/live", async () => ({
    status: "alive",
    service: "community",
    version: 1,
  }));
  app.get("/health/ready", async () => {
    await Promise.all([service.store.ready(), realtimeReady()]);
    return { status: "ready", service: "community" };
  });
  app.get("/staff/", async (request, reply) => {
    const query = fields(request.query, ["queue"], []);
    const initialQueue = query.queue ?? "posts";
    if (initialQueue !== "posts" && initialQueue !== "reports")
      return fail(400, "invalid_queue", "Choose the Posts or Reports queue.");
    const ctx = await context(request, true);
    if (!ctx.credentials.cookie || ctx.actor.data.is_moderator !== true)
      return fail(
        403,
        "access_denied",
        "An active staff moderator grant is required.",
      );
    const token = csrf(ctx);
    reply.header(
      "Set-Cookie",
      `${csrfCookie}=${token}; Path=/staff/; HttpOnly; SameSite=Strict; Max-Age=1200${cfg.production ? "; Secure" : ""}`,
    );
    const html = await readFile(staffRoot + "index.html", "utf8");
    reply.header(
      "Content-Security-Policy",
      "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
    );
    return reply
      .type("text/html; charset=utf-8")
      .send(
        html
          .replaceAll("__COMMUNITY_ACTOR_ID__", escape(ctx.actor.actor_id))
          .replaceAll(
            "__COMMUNITY_BROWSER_BINDING__",
            escape(ctx.actor.browser_binding!),
          )
          .replaceAll("__COMMUNITY_CSRF_TOKEN__", escape(token))
          .replaceAll("__COMMUNITY_INITIAL_QUEUE__", initialQueue),
      );
  });
  for (const [name, type] of [
    ["app.js", "text/javascript; charset=utf-8"],
    ["style.css", "text/css; charset=utf-8"],
  ])
    app.get(`/staff/${name}`, async (_request, reply) =>
      reply.type(type!).send(await readFile(staffRoot + name!)),
    );
  staffGet(`${PREFIX}/staff/bootstrap/`, async (request) => {
    const ctx = await context(request);
    if (!ctx.credentials.cookie || ctx.actor.data.is_moderator !== true)
      return fail(
        403,
        "access_denied",
        "An active moderator grant is required.",
      );
    return {
      actor_id: ctx.actor.actor_id,
      browser_binding: ctx.actor.browser_binding,
      csrf_token: csrf(ctx),
    };
  });
  const policy = async (
    request: FastifyRequest,
    operation: string,
    payload: Json = {},
    mutation = false,
  ) =>
    service.policy(
      await context(request),
      operation,
      payload,
      mutation ? key(request) : undefined,
    );
  const policyPage = async (
    request: FastifyRequest,
    operation: string,
    route: string,
  ) => {
    const p = page(request),
      data = await policy(request, operation, {
        limit: p.limit,
        ...(p.cursor ? { cursor: p.cursor } : {}),
      });
    if (!Array.isArray(data.results))
      return fail(
        503,
        "policy_unavailable",
        "Community policy is unavailable.",
      );
    const link = (cursor: unknown) => {
      if (cursor === null || cursor === undefined) return null;
      if (typeof cursor !== "string" || cursor.length > 2048)
        return fail(
          503,
          "policy_unavailable",
          "Community policy page is unavailable.",
        );
      const url = new URL(`${PREFIX}/${route}`, cfg.publicOrigin);
      url.searchParams.set("cursor", cursor);
      url.searchParams.set("page_size", String(p.limit));
      return url.href;
    };
    return {
      results: data.results,
      next: link(data.next_cursor),
      previous: link(data.previous_cursor),
    };
  };
  app.get(`${PREFIX}/profile/`, (request) => policy(request, "profile.get"));
  app.patch(`${PREFIX}/profile/`, (request) =>
    policy(
      request,
      "profile.update",
      fields(request.body, ["expected_version", "display_name"]),
      true,
    ),
  );
  app.get(`${PREFIX}/guidelines/`, (request) =>
    policy(request, "guidelines.get"),
  );
  app.post(`${PREFIX}/guidelines/accept/`, (request) =>
    policy(
      request,
      "guidelines.accept",
      fields(request.body, ["guidelines_id", "accepted"]),
      true,
    ),
  );
  app.get(`${PREFIX}/participation/`, (request) =>
    policy(request, "participation.get"),
  );
  app.post(`${PREFIX}/participation/`, (request) =>
    policy(
      request,
      "participation.set",
      fields(
        request.body,
        ["expected_version", "is_joined", "reason_code", "reason_details"],
        ["expected_version", "is_joined"],
      ),
      true,
    ),
  );
  app.get(`${PREFIX}/members/`, (request) =>
    policyPage(request, "members.list", "members/"),
  );
  app.get(`${PREFIX}/blocks/`, (request) =>
    policyPage(request, "blocks.list", "blocks/"),
  );
  app.post(`${PREFIX}/blocks/`, (request) =>
    policy(
      request,
      "blocks.set",
      fields(
        request.body,
        ["blocked_id", "expected_version", "is_active"],
        ["blocked_id", "expected_version"],
      ),
      true,
    ),
  );
  app.get(`${PREFIX}/blocks/:blocked_user_id/`, (request) =>
    policy(request, "blocks.get", {
      blocked_user_id: param(request, "blocked_user_id"),
    }),
  );
  app.get(`${PREFIX}/posts/`, async (request) => {
    const p = page(request);
    return service.listPosts(await context(request), p.limit, p.cursor);
  });
  app.get(`${PREFIX}/bookmarks/`, async (request) => {
    const p = page(request);
    return service.bookmarks(await context(request), p.limit, p.cursor);
  });
  app.post(`${PREFIX}/post-images/`, { bodyLimit: postImageBodyLimit }, async (request, reply) => {
    const result = await service.uploadPostImage(
      await context(request),
      key(request),
      request.body,
    );
    return reply.code(result.status).send(result.data);
  });
  app.post(`${PREFIX}/posts/`, async (request, reply) => {
    const result = await service.createPost(
      await context(request),
      key(request),
      request.body,
    );
    return reply.code(result.status).send(result.data);
  });
  app.get(`${PREFIX}/posts/:id/`, async (request) =>
    service.detailPost(await context(request), param(request, "id")),
  );
  app.delete(`${PREFIX}/posts/:id/`, async (request, reply) => {
    const result = await service.deletePost(
      await context(request),
      key(request),
      param(request, "id"),
    );
    return reply.code(result.status).send(result.data);
  });
  app.get(`${PREFIX}/posts/:id/image/`, async (request) =>
    service.postImage(await context(request), param(request, "id")),
  );
  app.get(`${PREFIX}/posts/:id/comments/`, async (request) => {
    const p = page(request);
    return service.listComments(
      await context(request),
      param(request, "id"),
      p.limit,
      p.cursor,
    );
  });
  app.post(`${PREFIX}/posts/:id/comments/`, async (request, reply) => {
    const result = await service.createComment(
      await context(request),
      key(request),
      param(request, "id"),
      request.body,
    );
    return reply.code(result.status).send(result.data);
  });
  app.put(`${PREFIX}/posts/:id/like/`, async (request, reply) => {
    const result = await service.like(
      await context(request),
      key(request),
      param(request, "id"),
      request.body,
    );
    return reply.code(result.status).send(result.data);
  });
  app.put(`${PREFIX}/posts/:id/bookmark/`, async (request, reply) => {
    const result = await service.bookmark(
      await context(request),
      key(request),
      param(request, "id"),
      request.body,
    );
    return reply.code(result.status).send(result.data);
  });
  app.get(`${PREFIX}/reports/`, async (request) => {
    const p = page(request);
    return service.reports(await context(request), p.limit, p.cursor);
  });
  app.post(`${PREFIX}/reports/`, async (request, reply) => {
    const result = await service.createReport(
      await context(request),
      key(request),
      request.body,
    );
    return reply.code(result.status).send(result.data);
  });
  app.get(`${PREFIX}/reports/:id/`, async (request) =>
    service.report(await context(request), param(request, "id")),
  );
  staffGet(`${PREFIX}/moderation/posts/`, async (request) => {
    const p = page(request, true);
    return service.listPosts(
      await context(request),
      p.limit,
      p.cursor,
      p.status,
      true,
    );
  });
  staffGet(`${PREFIX}/moderation/posts/:id/`, async (request) =>
    service.detailPost(await context(request), param(request, "id"), true),
  );
  staffGet(`${PREFIX}/moderation/posts/:id/image/`, async (request) =>
    service.postImage(await context(request), param(request, "id"), true),
  );
  staffGet(`${PREFIX}/moderation/posts/:id/comments/`, async (request) => {
    const p = page(request);
    return service.listComments(
      await context(request),
      param(request, "id"),
      p.limit,
      p.cursor,
      true,
    );
  });
  staffGet(`${PREFIX}/moderation/reports/`, async (request) => {
    const p = page(request, true);
    return service.reports(
      await context(request),
      p.limit,
      p.cursor,
      p.status,
      true,
    );
  });
  staffGet(`${PREFIX}/moderation/reports/:id/`, async (request) =>
    service.report(await context(request), param(request, "id"), true),
  );
  staffPost(
    `${PREFIX}/moderation/content/:target/:id/`,
    async (request, reply) => {
      const params = object(request.params),
        result = await service.moderateContent(
          await context(request),
          key(request),
          String(params.target),
          uuid(params.id),
          request.body,
        );
      return reply.code(result.status).send(result.data);
    },
  );
  staffPost(
    `${PREFIX}/moderation/reports/:id/actions/`,
    async (request, reply) => {
      const result = await service.moderateReport(
        await context(request),
        key(request),
        param(request, "id"),
        request.body,
      );
      return reply.code(result.status).send(result.data);
    },
  );
  staffGet(`${PREFIX}/moderation/members/:member_id/`, (request) =>
    policy(request, "members.restriction", {
      member_id: param(request, "member_id"),
    }),
  );
  staffPost(
    `${PREFIX}/moderation/members/:member_id/`,
    async (request, reply) => {
      const result = await service.restrict(
        await context(request),
        key(request),
        param(request, "member_id"),
        request.body,
      );
      return reply.code(result.status).send(result.data);
    },
  );
  staffGet(`${PREFIX}/moderation/history/:target/:id/`, async (request) => {
    const p = page(request),
      params = object(request.params);
    return service.history(
      await context(request),
      String(params.target),
      uuid(params.id),
      p.limit,
      p.cursor,
    );
  });
  return app;
}
