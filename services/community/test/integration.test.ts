import { test } from "node:test";
import assert from "node:assert/strict";
import { randomBytes, randomUUID } from "node:crypto";
import { Pool } from "pg";
import { createClient } from "redis";
import { buildApp } from "../src/app.js";
import { ContentCipher } from "../src/crypto.js";
import { CommunityService } from "../src/service.js";
import { Store } from "../src/store.js";
import { Realtime } from "../src/realtime.js";
import { photo, photoWithMetadata } from "./photo-fixture.js";
import {
  fail,
  type Authority,
  type Credentials,
  type Json,
  type Snapshot,
} from "../src/types.js";

class PolicyAuthority implements Authority {
  readonly actors = new Map<
    string,
    {
      id: string;
      session: string;
      eligible: boolean;
      moderator: boolean;
      blocks: string[];
      alias: string;
      binding: string;
    }
  >();
  readonly calls: { operation: string; payload: Json; cookie?: string }[] = [];
  readonly restrictions = new Map<
    string,
    { id: string; version: number; is_suspended: boolean }
  >();
  pageCursor: string | null = null;
  add(name: string, moderator = false) {
    const token = `mwa_${randomUUID()}_${randomUUID()}`;
    this.actors.set(token, {
      id: randomUUID(),
      session: randomUUID(),
      eligible: !moderator,
      moderator,
      blocks: [],
      alias: name,
      binding: randomBytes(32).toString("hex"),
    });
    return token;
  }
  async request(
    credentials: Credentials,
    operation: string,
    payload: Json = {},
  ): Promise<Snapshot> {
    const token =
        credentials.token ??
        (credentials.cookie === "sessionid=staff-a"
          ? this.staffToken
          : undefined),
      actor = token ? this.actors.get(token) : undefined;
    if (!actor)
      return fail(401, "authentication_required", "Synthetic denied session");
    if (credentials.binding && credentials.binding !== actor.binding)
      return fail(401, "session_changed", "Synthetic changed session");
    this.calls.push({
      operation,
      payload: structuredClone(payload),
      ...(credentials.cookie ? { cookie: credentials.cookie } : {}),
    });
    let data: Json;
    if (operation === "authorize")
      data = {
        can_participate: actor.eligible,
        can_configure_profile: actor.eligible,
        can_read_guidelines: actor.eligible || actor.moderator,
        is_joined: actor.eligible,
        accepted_guidelines: actor.eligible,
        is_moderator: actor.moderator,
        blocked_member_ids: [...actor.blocks].sort(),
      };
    else if (operation === "profiles.resolve") {
      const ids = payload.user_ids as string[];
      data = {
        results: [...this.actors.values()]
          .filter(
            (value) =>
              ids.includes(value.id) && !actor.blocks.includes(value.id),
          )
          .map((value) => ({ user_id: value.id, display_name: value.alias })),
      };
    } else if (
      operation === "profile.ensure" ||
      operation === "profile.get" ||
      operation === "profile.update"
    ) {
      if (!actor.eligible)
        return fail(403, "access_denied", "Synthetic policy denial");
      if (operation === "profile.update")
        actor.alias = String(payload.display_name);
      data = {
        id: actor.id,
        user_id: actor.id,
        display_name: actor.alias,
        version: 1,
        created_at: new Date().toISOString(),
      };
    } else if (operation === "members.list" || operation === "blocks.list")
      data = {
        results: [],
        next_cursor: this.pageCursor,
        previous_cursor: this.pageCursor,
      };
    else if (operation === "members.restrict") {
      if (!actor.moderator)
        return fail(403, "access_denied", "Synthetic moderator denied");
      assert.equal(payload.note, undefined);
      const id = String(payload.member_id),
        old = this.restrictions.get(id);
      const row = {
        id: old?.id ?? randomUUID(),
        version: (old?.version ?? 0) + 1,
        is_suspended: payload.is_suspended === true,
      };
      this.restrictions.set(id, row);
      data = {
        ...row,
        user_id: id,
        suspended_until: null,
        video_enforcement_pending: true,
      };
    } else if (operation === "members.restriction") {
      if (!actor.moderator)
        return fail(403, "access_denied", "Synthetic moderator denied");
      data = this.restrictions.get(String(payload.member_id)) ?? {
        version: 0,
        is_suspended: false,
        suspended_until: null,
      };
    } else if (
      operation === "members.report_target" ||
      operation === "session.report_target"
    )
      data = { allowed: true, ...payload };
    else
      data = {
        is_joined: true,
        version: 0,
        updated_at: null,
        video_enforcement_pending: false,
      };
    const now = Date.now();
    return {
      operation,
      nonce: randomUUID(),
      actor_id: actor.id,
      actor_role: actor.moderator ? "staff" : "member",
      session_id: actor.session,
      checked_at: new Date(now).toISOString(),
      valid_until: new Date(now + 4900).toISOString(),
      data,
      ...(credentials.cookie ? { browser_binding: actor.binding } : {}),
    };
  }
  staffToken = "";
}

test(
  "Community content uses real isolated PostgreSQL/Redis with controlled current policy",
  { skip: !process.env.COMMUNITY_TEST_DATABASE_URL, timeout: 120000 },
  async (t) => {
    const url = process.env.COMMUNITY_TEST_DATABASE_URL!,
      adminUrl = process.env.COMMUNITY_TEST_ADMIN_DATABASE_URL!,
      redisUrl = process.env.COMMUNITY_TEST_REDIS_URL!;
    if (
      !new URL(url).pathname.endsWith("_test") ||
      new URL(url).port !== "55436" ||
      process.env.COMMUNITY_TEST_ALLOW_RESET !== "true"
    )
      throw new Error(
        "An explicitly isolated Community test database is required",
      );
    const admin = new Pool({ connectionString: adminUrl, max: 1 });
    await admin.query(
      "TRUNCATE community_content.posts,community_content.comments,community_content.likes,community_content.reports,community_content.events,community_content.receipts,community_content.outbox,community_content.post_images RESTART IDENTITY CASCADE",
    );
    const pool = new Pool({ connectionString: url, max: 6 }),
      cipher = new ContentCipher("test", new Map([["test", randomBytes(32)]])),
      receiptKey = randomBytes(32),
      store = new Store(pool, cipher, receiptKey),
      authority = new PolicyAuthority();
    const a = authority.add("Circle A"),
      b = authority.add("Circle B"),
      c = authority.add("Circle C"),
      mod = authority.add("Moderator", true);
    authority.staffToken = mod;
    const namespace = `community:test:${randomUUID()}`,
      realtime = new Realtime(redisUrl, pool, namespace),
      subscriber = createClient({ url: redisUrl });
    subscriber.on("error", () => undefined);
    const notices: string[] = [];
    await realtime.start();
    await subscriber.connect();
    await subscriber.subscribe(namespace + ":invalidations", (raw) => {
      notices.push(raw);
    });
    const service = new CommunityService(
        store,
        authority,
        "http://192.168.1.114:8020",
      ),
      app = await buildApp(
        service,
        {
          publicOrigin: "http://192.168.1.114:8020",
          staffOrigins: ["http://192.168.1.114:8020", "http://127.0.0.1:8120"],
          staffCookie: "sessionid",
          production: false,
          receiptKey,
        },
        () => realtime.ready(),
      );
    const base = "/api/v1/community",
      sentinel = "SYNTHETIC-CONTENT-NOT-FOR-DJANGO-" + randomUUID();
    const call = (
      method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE",
      path: string,
      token = a,
      payload?: Json,
      key: string = randomUUID(),
    ) =>
      app.inject({
        method,
        url: base + path,
        headers: { authorization: "Bearer " + token, "idempotency-key": key },
        ...(payload ? { payload } : {}),
      });
    let postId = "",
      commentId = "",
      reportId = "",
      postBody: Json = {},
      likeBody: Json = {},
      likeKey = "";
    try {
      await t.test(
        "runtime database role cannot own schema, mutate evidence or execute DDL",
        async () => {
          const result = (
            await pool.query(
              "SELECT current_user AS name,has_schema_privilege(current_user,'community_content','CREATE') AS create_schema,has_schema_privilege(current_user,'public','CREATE') AS create_public,has_table_privilege(current_user,'community_content.receipts','UPDATE') AS update_receipt,has_table_privilege(current_user,'community_content.posts','TRUNCATE') AS truncate_posts",
            )
          ).rows[0];
          assert.equal(result.create_schema, false);
          assert.equal(result.create_public, false);
          assert.equal(result.update_receipt, false);
          assert.equal(result.truncate_posts, false);
          const role = (
            await pool.query(
              "SELECT rolsuper,rolcreatedb,rolcreaterole,rolinherit FROM pg_roles WHERE rolname=current_user",
            )
          ).rows[0];
          assert.deepEqual(role, {
            rolsuper: false,
            rolcreatedb: false,
            rolcreaterole: false,
            rolinherit: false,
          });
          const database = (
            await pool.query(
              "SELECT has_database_privilege(current_user,current_database(),'CREATE') AS create_database_objects,has_column_privilege(current_user,'community_content.posts','body_ciphertext','UPDATE') AS change_original,has_table_privilege(current_user,'community_content.receipts','DELETE') AS delete_receipt",
            )
          ).rows[0];
          assert.deepEqual(database, {
            create_database_objects: false,
            change_original: false,
            delete_receipt: false,
          });
          const owners = (
            await pool.query(
              "SELECT tableowner FROM pg_tables WHERE schemaname='community_content'",
            )
          ).rows;
          assert.ok(owners.every((row) => row.tableowner !== result.name));
          const schemaOwner = (
            await pool.query(
              "SELECT r.rolcanlogin,pg_has_role(current_user,r.rolname,'MEMBER') AS inherited_owner FROM pg_namespace n JOIN pg_roles r ON r.oid=n.nspowner WHERE n.nspname='community_content'",
            )
          ).rows[0];
          assert.deepEqual(schemaOwner, {
            rolcanlogin: false,
            inherited_owner: false,
          });
          await assert.rejects(
            pool.query("CREATE TABLE community_content.forbidden(id integer)"),
          );
          await assert.rejects(pool.query("TRUNCATE community_content.posts"));
          await assert.rejects(
            pool.query("CREATE TEMP TABLE forbidden_temp(id integer)"),
          );
          await assert.rejects(
            pool.query(
              "UPDATE community_content.receipts SET response_status=200 WHERE false",
            ),
          );
        },
      );
      await t.test(
        "real post creation, aliases, privacy and permanent exact retry",
        async () => {
          postBody = { submission_id: randomUUID(), body: sentinel };
          const key = randomUUID(),
            created = await call("POST", "/posts/", a, postBody, key);
          assert.equal(created.statusCode, 201, created.body);
          const value = created.json();
          postId = value.id;
          assert.equal(value.author_display_name, "Circle A");
          assert.equal(value.body, sentinel);
          assert.equal(value.like_count, 0);
          assert.equal(value.comment_count, 0);
          assert.equal(value.viewer_has_liked, false);
          const replay = await call("POST", "/posts/", a, postBody, key);
          assert.deepEqual(replay.json(), value);
          assert.equal(
            (await pool.query("SELECT count(*) FROM community_content.posts"))
              .rows[0].count,
            "1",
          );
          assert.equal(
            (
              await call("POST", "/posts/", a, {
                ...postBody,
                body: "different",
              })
            ).statusCode,
            409,
          );
          const encrypted = (
            await pool.query(
              "SELECT body_ciphertext FROM community_content.posts",
            )
          ).rows[0].body_ciphertext;
          assert.ok(!encrypted.includes(sentinel));
          assert.equal(
            (
              await call("POST", "/posts/", a, {
                submission_id: randomUUID(),
                body: "😀".repeat(8001),
              })
            ).statusCode,
            400,
          );
        },
      );
      await t.test(
        "comments are separate real records and viewer-visible totals are accurate",
        async () => {
          const result = await call("POST", `/posts/${postId}/comments/`, b, {
            submission_id: randomUUID(),
            body: sentinel + "-reply",
          });
          assert.equal(result.statusCode, 201, result.body);
          commentId = result.json().id;
          assert.equal(result.json().like_count, undefined);
          const post = await call("GET", `/posts/${postId}/`, b);
          assert.equal(post.json().comment_count, 1);
          const comments = await call("GET", `/posts/${postId}/comments/`, a);
          assert.equal(comments.json().results.length, 1);
        },
      );
      await t.test(
        "desired-state likes persist once and an old retry never reverses a later unlike",
        async () => {
          likeBody = { submission_id: randomUUID(), liked: true };
          likeKey = randomUUID();
          const liked = await call(
            "PUT",
            `/posts/${postId}/like/`,
            b,
            likeBody,
            likeKey,
          );
          assert.equal(liked.statusCode, 200, liked.body);
          assert.deepEqual(liked.json(), {
            post_id: postId,
            liked: true,
            like_count: 1,
            comment_count: 1,
          });
          assert.deepEqual(
            (
              await call("PUT", `/posts/${postId}/like/`, b, likeBody, likeKey)
            ).json(),
            liked.json(),
          );
          assert.equal(
            (
              await call("PUT", `/posts/${postId}/like/`, b, {
                submission_id: randomUUID(),
                liked: false,
              })
            ).json().like_count,
            0,
          );
          assert.deepEqual(
            (await call("PUT", `/posts/${postId}/like/`, b, likeBody)).json(),
            liked.json(),
          );
          const current = (await call("GET", `/posts/${postId}/`, b)).json();
          assert.equal(current.viewer_has_liked, false);
          assert.equal(current.like_count, 0);
          const invalidations = async () => Number(
            (await admin.query(
              "SELECT count(*) FROM community_content.outbox WHERE kind='engagement_changed' AND target_id=$1",
              [postId],
            )).rows[0].count
          );
          const before = await invalidations();
          const repeated = await call("PUT", `/posts/${postId}/like/`, b, {
            submission_id: randomUUID(),
            liked: false,
          });
          assert.equal(repeated.statusCode, 200, repeated.body);
          assert.equal(await invalidations(), before);
          assert.equal(
            (
              await call("PUT", `/posts/${postId}/like/`, b, {
                ...likeBody,
                liked: false,
              })
            ).statusCode,
            409,
          );
          assert.equal(
            (
              await call("PUT", `/posts/${postId}/like/`, b, {
                submission_id: randomUUID(),
                liked: "true",
              })
            ).statusCode,
            400,
          );
        },
      );
      await t.test(
        "concurrent like writes do not duplicate pairs and blocked interactions are excluded",
        async () => {
          const results = await Promise.all([
            call("PUT", `/posts/${postId}/like/`, b, {
              submission_id: randomUUID(),
              liked: true,
            }),
            call("PUT", `/posts/${postId}/like/`, b, {
              submission_id: randomUUID(),
              liked: true,
            }),
            call("PUT", `/posts/${postId}/like/`, c, {
              submission_id: randomUUID(),
              liked: true,
            }),
          ]);
          assert.ok(
            results.every((result) => result.statusCode === 200),
            results.map((result) => result.body).join(),
          );
          assert.equal(
            (
              await pool.query(
                "SELECT count(*) FROM community_content.likes WHERE is_active",
              )
            ).rows[0].count,
            "2",
          );
          authority.actors.get(c)!.blocks = [authority.actors.get(b)!.id];
          const visible = (await call("GET", `/posts/${postId}/`, c)).json();
          assert.equal(visible.like_count, 1);
          assert.equal(visible.comment_count, 0);
          assert.equal(
            (await call("GET", `/posts/${postId}/comments/`, c)).json().results
              .length,
            0,
          );
          authority.actors.get(c)!.blocks = [];
        },
      );
      await t.test(
        "moderation and current blocks are enforced before cached replay",
        async () => {
          const removed = await call(
            "POST",
            `/moderation/content/post/${postId}/`,
            mod,
            {
              expected_version: 1,
              action: "remove",
              note: "Synthetic moderation note",
            },
          );
          assert.equal(removed.statusCode, 200, removed.body);
          assert.equal(
            (await call("GET", `/posts/${postId}/`, a)).statusCode,
            404,
          );
          assert.equal(
            (await call("POST", "/posts/", a, postBody)).statusCode,
            404,
          );
          assert.equal(
            (await call("PUT", `/posts/${postId}/like/`, b, likeBody, likeKey))
              .statusCode,
            404,
          );
          assert.equal(
            (await call("GET", `/moderation/posts/${postId}/`, mod)).json()
              .body,
            sentinel,
          );
          assert.equal(
            (
              await call("POST", `/moderation/content/post/${postId}/`, mod, {
                expected_version: 2,
                action: "restore",
                note: "Synthetic restoration",
              })
            ).statusCode,
            200,
          );
          authority.actors.get(b)!.blocks = [authority.actors.get(a)!.id];
          assert.equal(
            (await call("GET", `/posts/${postId}/`, b)).statusCode,
            404,
          );
          assert.equal(
            (await call("PUT", `/posts/${postId}/like/`, b, likeBody, likeKey))
              .statusCode,
            404,
          );
          authority.actors.get(b)!.blocks = [];
          authority.actors.get(mod)!.moderator = false;
          assert.equal(
            (await call("GET", "/moderation/posts/", mod)).statusCode,
            403,
          );
          authority.actors.get(mod)!.moderator = true;
        },
      );
      await t.test(
        "reports keep encrypted evidence private from members and grant moderators real actions",
        async () => {
          const created = await call("POST", "/reports/", b, {
            submission_id: randomUUID(),
            target_type: "post",
            target_id: postId,
            reason_code: "privacy",
            statement: sentinel + "-report",
          });
          assert.equal(created.statusCode, 201, created.body);
          reportId = created.json().id;
          assert.equal(created.json().snapshot, undefined);
          assert.equal(
            (await call("GET", `/reports/${reportId}/`, a)).statusCode,
            404,
          );
          const detail = (
            await call("GET", `/moderation/reports/${reportId}/`, mod)
          ).json();
          assert.equal(detail.snapshot.body, sentinel);
          assert.equal(detail.statement.statement, sentinel + "-report");
          assert.equal(
            (
              await call(
                "POST",
                `/moderation/reports/${reportId}/actions/`,
                mod,
                { expected_version: 1, action: "start", note: "Reviewing" },
              )
            ).statusCode,
            200,
          );
          assert.equal(
            (
              await call(
                "POST",
                `/moderation/reports/${reportId}/actions/`,
                mod,
                {
                  expected_version: 2,
                  action: "resolve",
                  note: "Synthetic resolution",
                },
              )
            ).statusCode,
            400,
          );
          assert.equal(
            (
              await call(
                "POST",
                `/moderation/reports/${reportId}/actions/`,
                mod,
                {
                  expected_version: 2,
                  action: "resolve",
                  note: "Synthetic resolution",
                  resolution_code: "action_taken",
                },
              )
            ).statusCode,
            200,
          );
          const own = (await call("GET", `/reports/${reportId}/`, b)).json();
          assert.equal(own.status, "resolved");
          assert.equal(own.snapshot, undefined);
          assert.equal(
            (
              await call(
                "GET",
                `/moderation/history/communityreport/${reportId}/`,
                a,
              )
            ).statusCode,
            403,
          );
          assert.ok(
            (
              await call(
                "GET",
                `/moderation/history/communityreport/${reportId}/`,
                mod,
              )
            ).json().results.length >= 3,
          );
        },
      );
      await t.test(
        "removed comments disappear from visible counts without erasing evidence",
        async () => {
          assert.equal(
            (
              await call(
                "POST",
                `/moderation/content/comment/${commentId}/`,
                mod,
                {
                  expected_version: 1,
                  action: "remove",
                  note: "Synthetic reply removal",
                },
              )
            ).statusCode,
            200,
          );
          assert.equal(
            (await call("GET", `/posts/${postId}/`, a)).json().comment_count,
            0,
          );
          assert.equal(
            (
              await call("GET", `/moderation/posts/${postId}/comments/`, mod)
            ).json().results[0].body,
            sentinel + "-reply",
          );
        },
      );
      await t.test(
        "Node pagination keeps mobile page_size and opaque signed cursors without duplicates",
        async () => {
          for (let index = 0; index < 21; index++) {
            const result = await call("POST", "/posts/", a, {
              submission_id: randomUUID(),
              body: "Synthetic page " + index,
            });
            assert.equal(result.statusCode, 201, result.body);
          }
          const first = (await call("GET", "/posts/?page_size=20", a)).json();
          assert.equal(first.results.length, 20);
          const next = new URL(first.next);
          assert.equal(next.searchParams.get("page_size"), "20");
          assert.match(next.searchParams.get("cursor")!, /^[A-Za-z0-9_+/=-]+$/);
          const second = (
            await call("GET", next.pathname.slice(base.length) + next.search, a)
          ).json();
          assert.equal(second.results.length, 2);
          assert.equal(
            new Set([...first.results, ...second.results].map((row) => row.id))
              .size,
            22,
          );
          const crossActor = await call(
            "GET",
            next.pathname.slice(base.length) + next.search,
            b,
          );
          assert.equal(crossActor.statusCode, 400);
          authority.pageCursor = "cGFnZTE=";
          for (const path of [
            "/members/?page_size=20",
            "/blocks/?page_size=20",
          ]) {
            const value = (await call("GET", path, a)).json();
            assert.equal(
              new URL(value.next).searchParams.get("page_size"),
              "20",
            );
            assert.equal(
              new URL(value.previous).searchParams.get("page_size"),
              "20",
            );
          }
          authority.pageCursor = null;
        },
      );
      await t.test(
        "staff cookie requests bind original actor and require CSRF with explicit loopback origin",
        async () => {
          const html = await app.inject({
            method: "GET",
            url: "/staff/",
            headers: { cookie: "sessionid=staff-a; unrelated=not-forwarded" },
          });
          assert.equal(html.statusCode, 200, html.body);
          for (const asset of ["/staff/app.js", "/staff/style.css"])
            assert.equal(
              (await app.inject({ method: "GET", url: asset })).statusCode,
              200,
            );
          const bound = authority.actors.get(mod)!.binding;
          assert.ok(html.body.includes(bound));
          const set = html.headers["set-cookie"];
          const cookieValue = (Array.isArray(set) ? set[0] : set)!
            .split(";")[0]!
            .split("=")[1]!;
          const cookie = `sessionid=staff-a; motherwell_community_staff_csrf=${cookieValue}; unrelated=not-forwarded`;
          const headers = {
            cookie,
            "x-community-browser-binding": bound,
            "x-community-csrf": cookieValue,
            origin: "http://127.0.0.1:8120",
            "idempotency-key": randomUUID(),
          };
          assert.equal(
            (
              await app.inject({
                method: "GET",
                url: base + "/staff/bootstrap/",
                headers,
              })
            ).statusCode,
            200,
          );
          assert.equal(
            (
              await app.inject({
                method: "GET",
                url: base + "/moderation/posts/",
                headers: { cookie },
              })
            ).statusCode,
            401,
          );
          assert.equal(
            (
              await app.inject({
                method: "GET",
                url: base + "/moderation/posts/",
                headers: { ...headers, "x-community-csrf": "é".repeat(64) },
              })
            ).statusCode,
            403,
          );
          const request = {
            expected_version: 3,
            action: "remove",
            note: "Loopback origin moderation",
          };
          const result = await app.inject({
            method: "POST",
            url: base + `/moderation/content/post/${postId}/`,
            headers,
            payload: request,
          });
          assert.equal(result.statusCode, 200, result.body);
          assert.equal(
            (
              await app.inject({
                method: "POST",
                url: base + `/moderation/content/post/${postId}/`,
                headers: {
                  ...headers,
                  origin: "https://attacker.example.test",
                },
                payload: request,
              })
            ).statusCode,
            403,
          );
          authority.actors.get(mod)!.binding = randomBytes(32).toString("hex");
          assert.equal(
            (
              await app.inject({
                method: "GET",
                url: base + "/moderation/posts/",
                headers,
              })
            ).statusCode,
            401,
          );
          assert.ok(
            authority.calls
              .filter((call) => call.cookie)
              .every((call) => call.cookie === "sessionid=staff-a"),
          );
        },
      );
      await t.test(
        "browser-only staff paths reuse policy guards without changing the public API",
        async () => {
          const launch = await app.inject({
            method: "GET",
            url: "/staff/?queue=reports",
            headers: { cookie: "sessionid=staff-a" },
          });
          assert.equal(launch.statusCode, 200, launch.body);
          assert.ok(launch.body.includes('data-queue="reports"'));
          const set = String(launch.headers["set-cookie"]);
          assert.ok(set.includes("Path=/staff/"));
          const csrf = set.split(";")[0]!.split("=")[1]!;
          const headers = {
            cookie: `sessionid=staff-a; motherwell_community_staff_csrf=${csrf}`,
            "x-community-browser-binding": authority.actors.get(mod)!.binding,
            "x-community-csrf": csrf,
            origin: "http://127.0.0.1:8120",
          };
          const url = "/staff/api/v1/community";
          assert.equal(
            (
              await app.inject({
                method: "GET",
                url: url + "/staff/bootstrap/",
                headers,
              })
            ).statusCode,
            200,
          );
          assert.equal(
            (
              await app.inject({
                method: "GET",
                url: url + "/moderation/reports/",
                headers,
              })
            ).statusCode,
            200,
          );
          assert.equal(
            (
              await app.inject({
                method: "GET",
                url: url + "/moderation/posts/",
                headers: { authorization: "Bearer " + mod },
              })
            ).statusCode,
            401,
          );
          assert.equal(
            (
              await app.inject({
                method: "GET",
                url: url + "/moderation/posts/",
                headers: { cookie: headers.cookie },
              })
            ).statusCode,
            401,
          );
          assert.equal(
            (
              await app.inject({
                method: "GET",
                url: url + "/moderation/posts/",
                headers: { ...headers, "x-community-csrf": "wrong" },
              })
            ).statusCode,
            403,
          );
          assert.equal(
            (
              await app.inject({
                method: "POST",
                url: url + "/moderation/content/post/" + randomUUID() + "/",
                headers: {
                  ...headers,
                  origin: "https://untrusted.example.test",
                  "idempotency-key": randomUUID(),
                },
                payload: {
                  expected_version: 1,
                  action: "remove",
                  note: "Synthetic browser-origin check",
                },
              })
            ).statusCode,
            403,
          );
          assert.equal(
            (await call("GET", "/moderation/posts/", mod)).statusCode,
            200,
          );
          assert.equal((await call("GET", "/posts/", a)).statusCode, 200);
          assert.equal(
            (
              await app.inject({
                method: "GET",
                url: "/staff/?queue=untrusted",
                headers: { cookie: "sessionid=staff-a" },
              })
            ).statusCode,
            400,
          );
        },
      );
      await t.test(
        "no Community text or private moderation notes cross the policy bridge or Redis",
        async () => {
          await realtime.flush();
          assert.ok(notices.length > 0);
          assert.ok(
            authority.calls.every(
              (call) => !JSON.stringify(call.payload).includes(sentinel),
            ),
          );
          assert.ok(notices.every((raw) => !raw.includes(sentinel)));
          const raw = (
            await pool.query(
              "SELECT response_ciphertext FROM community_content.receipts",
            )
          ).rows;
          assert.ok(
            raw.every(
              (row) => !String(row.response_ciphertext).includes(sentinel),
            ),
          );
          const allowed = new Set([
            "authorize",
            "profiles.resolve",
            "profile.ensure",
            "profile.get",
            "profile.update",
            "members.list",
            "blocks.list",
          ]);
          assert.ok(
            authority.calls.every((call) => allowed.has(call.operation)),
          );
          assert.equal(
            (await app.inject({ method: "GET", url: "/health/ready" }))
              .statusCode,
            200,
          );
        },
      );
      await t.test("photos are encrypted, bound once, visibility checked, and expired drafts pruned", async () => {
        const author = authority.add("Photo author");
        const viewer = authority.add("Photo viewer");
        const actor = authority.actors.get(author)!;
        const staged = { image: photoWithMetadata() };
        const uploadKey = randomUUID();
        assert.ok(JSON.stringify(staged).length > 64 * 1024);
        assert.equal((await call("POST", "/post-images/", "unsupported", staged)).statusCode, 401);
        assert.equal((await call("POST", "/post-images/", author, { image: "invalid" })).statusCode, 400);
        const uploaded = await call("POST", "/post-images/", author, staged, uploadKey);
        assert.equal(uploaded.statusCode, 201, uploaded.body);
        const imageId = uploaded.json().id;
        assert.deepEqual(uploaded.json(), { id: imageId });
        const uploadReplay = await call("POST", "/post-images/", author, staged, uploadKey);
        assert.equal(uploadReplay.statusCode, 201);
        assert.deepEqual(uploadReplay.json(), { id: imageId });
        const cipherRow = (await admin.query(
          "SELECT image_ciphertext FROM community_content.post_images WHERE id=$1", [imageId],
        )).rows[0];
        assert.match(cipherRow.image_ciphertext, /^v1:test:/);
        assert.ok(!cipherRow.image_ciphertext.includes(photo));
        await assert.rejects(pool.query("DELETE FROM community_content.post_images WHERE id=$1", [imageId]));

        const body = { submission_id: randomUUID(), body: "", image_id: imageId };
        assert.equal((await call("POST", "/posts/", viewer, body)).statusCode, 404);
        const result = await call("POST", "/posts/", author, body);
        assert.equal(result.statusCode, 201, result.body);
        const post = result.json();
        assert.equal(post.has_image, true);
        assert.equal(post.image, undefined);
        assert.equal(post.body, "");
        assert.deepEqual((await call("POST", "/posts/", author, body)).json(), post);
        assert.equal((await call("POST", "/posts/", author, { ...body, submission_id: randomUUID() })).statusCode, 404);
        const postRoute = `/posts/${post.id}/image/`;
        const image = await call("GET", postRoute, viewer);
        assert.equal(image.statusCode, 200, image.body);
        assert.equal(image.headers["cache-control"], "no-store");
        assert.deepEqual(image.json(), { image: photo });
        assert.equal((await call("GET", "/posts/", viewer)).json().results.find((p: Json) => p.id === post.id).has_image, true);
        authority.actors.get(viewer)!.blocks = [actor.id];
        assert.equal((await call("GET", postRoute, viewer)).statusCode, 404);
        authority.actors.get(viewer)!.blocks = [];
        assert.equal((await call("POST", `/moderation/content/post/${post.id}/`, mod, {
          expected_version: 1, action: "remove", note: "Synthetic photo review",
        })).statusCode, 200);
        assert.equal((await call("GET", postRoute, author)).statusCode, 404);
        assert.deepEqual((await call("GET", `/moderation${postRoute}`, mod)).json(), { image: photo });

        const expiredId = randomUUID();
        await admin.query(
          "INSERT INTO community_content.post_images(id,owner_id,upload_key_digest,payload_digest,image_ciphertext,expires_at) VALUES($1,$2,$3,$4,$5,now()-interval '1 hour')",
          [expiredId, actor.id, randomBytes(32).toString("hex"), randomBytes(32).toString("hex"), cipherRow.image_ciphertext],
        );
        assert.equal((await call("POST", "/posts/", author, { ...body, submission_id: randomUUID(), image_id: expiredId })).statusCode, 404);
        await store.prunePostImages();
        assert.equal((await admin.query("SELECT id FROM community_content.post_images WHERE id=$1", [expiredId])).rowCount, 0);
        await assert.rejects(pool.query("DELETE FROM community_content.post_images WHERE id=$1", [imageId]));
        assert.ok(authority.calls.every((call) => !JSON.stringify(call.payload).includes(photo)));
        assert.ok(notices.every((notice) => !notice.includes(photo)));
      });
      await t.test("bookmarks are private, replay-safe, and paginated in save order", async () => {
        const author = authority.add("Bookmark author");
        const reader = authority.add("Bookmark reader");
        const peer = authority.add("Bookmark peer");
        const publish = async (body: string) => {
          const result = await call("POST", "/posts/", author, {
            body, submission_id: randomUUID(),
          });
          assert.equal(result.statusCode, 201, result.body);
          return result.json().id as string;
        };
        const earlier = await publish("First bookmarked candidate");
        const later = await publish("Second bookmarked candidate");
        const save = (token: string, id: string, bookmarked: boolean, key?: string) =>
          call("PUT", `/posts/${id}/bookmark/`, token, { bookmarked }, key);
        const savedKey = randomUUID();
        assert.deepEqual((await save(reader, later, true, savedKey)).json(), {
          post_id: later, bookmarked: true,
        });
        assert.deepEqual((await save(reader, earlier, true)).json(), {
          post_id: earlier, bookmarked: true,
        });
        assert.equal((await save(reader, later, false, savedKey)).statusCode, 409);
        assert.equal((await save(reader, earlier, true, savedKey)).statusCode, 409);
        assert.equal((await call("GET", "/bookmarks/", "unsupported")).statusCode, 401);
        assert.equal((await call("GET", "/bookmarks/", mod)).statusCode, 403);
        assert.deepEqual((await call("GET", "/bookmarks/", peer)).json().results, []);
        assert.equal((await call("GET", `/posts/${earlier}/`, reader)).json().viewer_has_bookmarked, true);
        assert.equal((await call("GET", `/posts/${earlier}/`, peer)).json().viewer_has_bookmarked, false);

        const first = (await call("GET", "/bookmarks/?page_size=1", reader)).json();
        assert.deepEqual(first.results.map((post: Json) => post.id), [earlier]);
        assert.equal(first.results[0].viewer_has_bookmarked, true);
        const next = new URL(first.next);
        assert.equal(next.pathname, `${base}/bookmarks/`);
        assert.equal(next.searchParams.get("page_size"), "1");
        const following = `/bookmarks/${next.search}`;
        assert.equal((await call("GET", following, peer)).statusCode, 400);
        const second = (await call("GET", following, reader)).json();
        assert.deepEqual(second.results.map((post: Json) => post.id), [later]);
        assert.equal(second.next, null);

        assert.equal((await save(reader, later, false)).statusCode, 200);
        assert.equal((await save(reader, later, true, savedKey)).json().bookmarked, true);
        assert.equal((await call("GET", `/posts/${later}/`, reader)).json().viewer_has_bookmarked, false);
        assert.deepEqual((await call("GET", "/bookmarks/", reader)).json().results.map((post: Json) => post.id), [earlier]);
        authority.actors.get(reader)!.blocks = [authority.actors.get(author)!.id];
        assert.deepEqual((await call("GET", "/bookmarks/", reader)).json().results, []);
        assert.equal((await save(reader, earlier, true)).statusCode, 404);
        authority.actors.get(reader)!.blocks = [];
        assert.equal((await call("POST", `/moderation/content/post/${earlier}/`, mod, {
          expected_version: 1, action: "remove", note: "Synthetic bookmark review",
        })).statusCode, 200);
        assert.deepEqual((await call("GET", "/bookmarks/", reader)).json().results, []);
        assert.equal((await save(reader, earlier, true)).statusCode, 404);
        await assert.rejects(pool.query("UPDATE community_content.post_bookmarks SET saved_at=now() WHERE false"));
      });
      await t.test("only the author can delete a post, with replay and moderation evidence retained", async () => {
        const author = authority.add("Delete test author");
        const reader = authority.add("Delete test reader");
        const created = await call("POST", "/posts/", author, {
          submission_id: randomUUID(), body: "A synthetic post to remove",
        });
        assert.equal(created.statusCode, 201, created.body);
        const id = created.json().id as string;
        const path = `/posts/${id}/`;
        assert.equal((await call("PUT", path + "bookmark/", reader, { bookmarked: true })).statusCode, 200);
        assert.equal((await call("DELETE", path, reader)).statusCode, 404);
        assert.equal((await call("GET", path, reader)).statusCode, 200);
        const key = randomUUID();
        for (const replayKey of [key, key, randomUUID()]) {
          const response = await call("DELETE", path, author, {}, replayKey);
          assert.equal(response.statusCode, 200, response.body);
          assert.deepEqual(response.json(), { id, status: "removed" });
        }
        assert.equal((await call("GET", path, author)).statusCode, 404);
        assert.equal((await call("GET", path + "comments/", reader)).statusCode, 404);
        assert.equal((await call("GET", path + "image/", reader)).statusCode, 404);
        assert.deepEqual((await call("GET", "/bookmarks/", reader)).json().results, []);
        const staff = await call("GET", `/moderation/posts/${id}/`, mod);
        assert.equal(staff.statusCode, 200, staff.body);
        assert.equal(staff.json().status, "removed");
        assert.equal(staff.json().version, 2);
        assert.equal((await call("POST", `/moderation/content/post/${id}/`, mod, {
          expected_version: 2, action: "restore", note: "Synthetic restore attempt",
        })).statusCode, 409);
      });
    } finally {
      await app.close();
      await realtime.close();
      await subscriber.quit();
      await pool.end();
      await admin.end();
    }
  },
);
