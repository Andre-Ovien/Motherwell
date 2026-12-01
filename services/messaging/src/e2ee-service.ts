import { randomUUID } from "node:crypto";
import { type PoolClient } from "pg";
import {
  assertSnapshot,
  fail,
  Failure,
  type Authority,
  type Snapshot,
  type ScopeSnapshot,
  type Page,
} from "./types.js";
import { E2eeStore, conversation } from "./e2ee-store.js";
import {
  userId,
  roomId,
  accountId,
  digest,
  fingerprint,
  object,
  fields,
  text,
  b64,
  validateDevice,
  verifySigned,
  validateRoomCipher,
  publicConversation,
  type E2eeContext,
  type E2eeConversation,
  type DeviceKeys,
  type E2eeMutation,
  type CipherEvent,
  type CipherHistoryPage,
  type Roster,
} from "./e2ee-types.js";
export class E2eeService {
  constructor(
    readonly store: E2eeStore,
    readonly authority: Authority,
    private readonly realtimeReady: () => Promise<void>,
  ) {}
  async ready() {
    await Promise.all([this.store.ready(), this.realtimeReady()]);
  }
  async actor(token: string): Promise<Snapshot> {
    try {
      return await this.authority.authorize(token, "member");
    } catch (e) {
      if (!(e instanceof Failure) || e.status !== 403) throw e;
      return this.authority.authorize(token, "staff_list");
    }
  }
  async context(token: string, device: string): Promise<E2eeContext> {
    await this.ready();
    const actor = await this.actor(token);
    assertSnapshot(actor);
    const revoked = await this.store.pool.query(
      "SELECT 1 FROM messaging_e2ee.device_revocations WHERE account_id=$1 AND device_id=$2",
      [actor.actor_id, device],
    );
    if (revoked.rowCount)
      return fail(
        409,
        "device_revoked",
        "This encryption device has been revoked. Use a new device identity.",
      );
    return { token, device, actor };
  }
  async refresh(
    ctx: E2eeContext,
    c?: E2eeConversation,
    claimed = false,
  ): Promise<Snapshot> {
    const a = c
      ? await this.authority.authorize(ctx.token, "scope", c.member_id)
      : await this.actor(ctx.token);
    this.assertCurrentActor(ctx, a);
    if (claimed && a.actor_role === "staff" && c?.assigned_to_id !== a.actor_id)
      return fail(
        403,
        "access_denied",
        "Only the claimed care-team endpoint can access encrypted content.",
      );
    return a;
  }
  private assertCurrentActor(ctx: E2eeContext, a: Snapshot): void {
    assertSnapshot(a);
    if (
      a.actor_id !== ctx.actor.actor_id ||
      a.actor_role !== ctx.actor.actor_role ||
      a.session_id !== ctx.actor.session_id ||
      a.browser_member_id !== ctx.actor.browser_member_id
    )
      return fail(401, "session_changed", "Please sign in again.");
  }
  async identity(ctx: E2eeContext) {
    const s = await this.refresh(ctx);
    return {
      actor_id: s.actor_id,
      actor_role: s.actor_role,
      user_id: userId(s.actor_id),
      device_id: ctx.device,
      enrolled: !!(await this.store.device(s.actor_id, ctx.device)),
      protocol: "matrix-olm-megolm",
      version: 2,
      care_team_linked: s.care_team_linked === true,
    };
  }
  async enrolled(ctx: E2eeContext, db?: PoolClient) {
    const d = await this.store.device(ctx.actor.actor_id, ctx.device, db);
    if (!d)
      return fail(
        409,
        "device_not_enrolled",
        "Enroll this encryption device before continuing.",
      );
    return d;
  }
  private async reconcile(
    ctx: E2eeContext,
    c: E2eeConversation,
    db: PoolClient,
  ): Promise<{ scope: Snapshot; devices: DeviceKeys[] }> {
    const scope = await this.refresh(ctx, c);
    const devices = await this.reconcileRoster(
      c,
      scope.care_team_ids ?? [],
      db,
    );
    return { scope, devices };
  }
  private async reconcileRoster(
    c: E2eeConversation,
    careTeam: string[],
    db: PoolClient,
    deviceMap?: Map<string, DeviceKeys[]>,
  ): Promise<DeviceKeys[]> {
    if (c.assigned_to_id && !careTeam.includes(c.assigned_to_id)) {
      c.assigned_to_id = null;
      if (c.state !== "resolved") {
        c.state = careTeam.length ? "awaiting_staff" : "awaiting_assignment";
        await this.store.requestCare(
          c.id,
          c.priority === "urgent_requested",
          db,
        );
      }
    }
    const accounts = [
      c.member_id,
      ...(c.assigned_to_id ? [c.assigned_to_id] : []),
    ].sort();
    const devices = deviceMap
      ? accounts.flatMap((account) => deviceMap.get(account) ?? [])
      : await this.store.devices(accounts, db);
    const roster = digest({
      member: c.member_id,
      staff: c.assigned_to_id,
      devices,
    });
    if (c.roster_fingerprint !== roster) {
      c.roster_generation++;
      c.version++;
      c.roster_fingerprint = roster;
      c.updated_at = new Date().toISOString();
      await this.store.save(c, db);
      await this.store.invalidate(db, c);
    }
    return devices;
  }
  private async devicesByAccount(accounts: string[], db: PoolClient) {
    const devices = await this.store.devices([...new Set(accounts)], db);
    const grouped = new Map<string, DeviceKeys[]>();
    for (const device of devices) {
      const account = accountId(device.user_id);
      const roster = grouped.get(account);
      if (roster) roster.push(device);
      else grouped.set(account, [device]);
    }
    return grouped;
  }
  private async reconcileBatch(
    ctx: E2eeContext,
    conversations: E2eeConversation[],
    db: PoolClient,
    requireAll = false,
  ): Promise<{
    conversations: Map<string, E2eeConversation>;
    checks: ScopeSnapshot[];
  }> {
    const members = [...new Set(conversations.map((c) => c.member_id))];
    const scopes = new Map<string, string[]>();
    const snapshots: ScopeSnapshot[] = [];
    for (let start = 0; start < members.length; start += 100) {
      const snapshot = await this.authority.authorizeScopes(
        ctx.token,
        members.slice(start, start + 100),
      );
      this.assertCurrentActor(ctx, snapshot);
      snapshots.push(snapshot);
      for (const [member, staff] of Object.entries(snapshot.scopes))
        scopes.set(member, staff);
    }
    if (requireAll && members.some((member) => !scopes.has(member)))
      return fail(403, "access_denied", "This conversation is unavailable.");
    const allowed = conversations.filter((c) => scopes.has(c.member_id));
    const devices = await this.devicesByAccount(
      allowed.flatMap((c) => [
        c.member_id,
        ...(c.assigned_to_id &&
        scopes.get(c.member_id)!.includes(c.assigned_to_id)
          ? [c.assigned_to_id]
          : []),
      ]),
      db,
    );
    const result = new Map<string, E2eeConversation>();
    for (const c of allowed) {
      await this.reconcileRoster(c, scopes.get(c.member_id)!, db, devices);
      result.set(c.id, c);
    }
    return { conversations: result, checks: snapshots };
  }
  async roster(ctx: E2eeContext, id: string): Promise<Roster> {
    await this.enrolled(ctx);
    return this.store.transaction(`conversation:${id}`, async (db) => {
      await this.enrolled(ctx, db);
      const c = await this.store.get(id, db, true),
        r = await this.reconcile(ctx, c, db);
      await this.refresh(ctx, c, true);
      return {
        room_id: c.room_id,
        generation: c.roster_generation,
        member_user_id: userId(c.member_id),
        staff_user_id: c.assigned_to_id ? userId(c.assigned_to_id) : null,
        devices: r.devices,
      };
    });
  }
  async typingParticipants(ctx: E2eeContext, id: string) {
    const conversation = await this.store.get(id);
    await this.enrolled(ctx);
    const scope = await this.refresh(ctx, conversation, true);
    const staff = conversation.assigned_to_id;
    if (
      conversation.state !== "staff_active" ||
      !staff ||
      !scope.care_team_ids?.includes(staff) ||
      (scope.actor_id !== staff && scope.actor_id !== conversation.member_id)
    ) {
      return fail(403, "access_denied", "This conversation is unavailable.");
    }
    return {
      scope: [id, staff, conversation.roster_generation].join(":"),
      actor: scope.actor_id,
      peer: scope.actor_id === staff ? conversation.member_id : staff,
    };
  }
  async detail(ctx: E2eeContext, id: string) {
    return this.store.transaction(`conversation:${id}`, async (db) => {
      const c = await this.store.get(id, db, true);
      await this.reconcile(ctx, c, db);
      return publicConversation(c);
    });
  }
  async inbox(
    ctx: E2eeContext,
    limit: number,
    cursor?: string,
  ): Promise<Page<E2eeConversation>> {
    const s = await this.refresh(ctx);
    if (s.next_after)
      return fail(
        503,
        "staff_scope_unavailable",
        "The assigned member list requires pagination.",
      );
    const page = await this.store.inbox(
      s.actor_role === "member" ? [s.actor_id] : (s.assigned_member_ids ?? []),
      limit,
      cursor,
    );
    if (!page.results.length) return page;
    return this.store.transaction(
      `inbox:${ctx.actor.actor_id}:${ctx.device}`,
      async (db) => {
        const ids = page.results.map((c) => c.id);
        const locked = await this.store.lockConversations(ids, db);
        if (locked.length !== ids.length)
          return fail(404, "not_found", "This conversation is unavailable.");
        const current = await this.reconcileBatch(ctx, locked, db, true);
        for (const snapshot of current.checks) assertSnapshot(snapshot);
        return {
          results: ids.map((id) =>
            publicConversation(current.conversations.get(id)!),
          ),
          next_cursor: page.next_cursor,
        };
      },
    );
  }
  async create(ctx: E2eeContext, submission: string): Promise<E2eeMutation> {
    await this.enrolled(ctx);
    if (ctx.actor.actor_role !== "member")
      return fail(
        403,
        "access_denied",
        "Only members can start a conversation.",
      );
    const input = { operation: "create" };
    return this.store.transaction(
      `receipt:${ctx.actor.actor_id}:${ctx.device}:${submission}`,
      async (db) => {
        await this.enrolled(ctx, db);
        await this.refresh(ctx);
        const old = await this.store.receipt<E2eeMutation>(
          db,
          ctx.actor.actor_id,
          ctx.device,
          submission,
          input,
        );
        if (old) {
          await this.refresh(ctx, old.conversation);
          return { ...old, created: false };
        }
        const now = new Date().toISOString(),
          id = randomUUID(),
          devices = await this.store.devices([ctx.actor.actor_id], db);
        const c: E2eeConversation = {
          id,
          member_id: ctx.actor.actor_id,
          state: "bot_intake",
          topic: null,
          priority: "routine",
          callback_requested: false,
          automation_active: false,
          version: 1,
          assigned_to_id: null,
          created_at: now,
          updated_at: now,
          last_event_at: now,
          room_id: roomId(id),
          roster_generation: 1,
          roster_fingerprint: digest({
            member: ctx.actor.actor_id,
            staff: null,
            devices,
          }),
        };
        await db.query(
          "INSERT INTO messaging_e2ee.conversations(id,member_id,state,priority,callback_requested,version,assigned_to_id,roster_generation,roster_fingerprint,created_at,updated_at,last_event_at) VALUES($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12)",
          [
            id,
            c.member_id,
            c.state,
            c.priority,
            false,
            1,
            null,
            1,
            c.roster_fingerprint,
            now,
            now,
            now,
          ],
        );
        const result: E2eeMutation = {
          conversation: publicConversation(c),
          event: null,
          created: true,
        };
        await this.store.record(
          db,
          ctx.actor.actor_id,
          ctx.device,
          submission,
          input,
          result,
          id,
        );
        await this.store.invalidate(db, c);
        assertSnapshot(await this.refresh(ctx, c));
        return result;
      },
    );
  }
  private async mutation(
    ctx: E2eeContext,
    id: string,
    submission: string,
    input: unknown,
    apply: (
      c: E2eeConversation,
      s: Snapshot,
      db: PoolClient,
    ) => Promise<E2eeMutation>,
  ): Promise<E2eeMutation> {
    await this.enrolled(ctx);
    return this.store.transaction(
      `receipt:${ctx.actor.actor_id}:${ctx.device}:${submission}`,
      async (db) => {
        await this.enrolled(ctx, db);
        const c = await this.store.get(id, db, true);
        const { scope } = await this.reconcile(ctx, c, db);
        const old = await this.store.receipt<E2eeMutation>(
          db,
          ctx.actor.actor_id,
          ctx.device,
          submission,
          input,
        );
        if (old) {
          await this.refresh(ctx, c, old.event !== null);
          return { ...old, created: false };
        }
        const value = await apply(c, scope, db);
        assertSnapshot(await this.refresh(ctx, c));
        await this.store.record(
          db,
          ctx.actor.actor_id,
          ctx.device,
          submission,
          input,
          value,
          id,
        );
        await this.store.invalidate(db, c);
        return value;
      },
    );
  }
  async action(
    ctx: E2eeContext,
    id: string,
    submission: string,
    expected: number,
    action: string,
    callback?: boolean,
  ): Promise<E2eeMutation> {
    return this.mutation(
      ctx,
      id,
      submission,
      {
        operation: "action",
        id,
        expected,
        action,
        ...(callback !== undefined ? { callback } : {}),
      },
      async (c, s, db) => {
        if (c.version !== expected)
          return fail(
            409,
            "version_conflict",
            "Refresh the conversation before trying again.",
          );
        if (c.state === "resolved")
          return fail(
            409,
            "conversation_resolved",
            "This conversation is resolved.",
          );
        if (
          s.actor_role !== "member" &&
          !(action === "resolve" && c.assigned_to_id === s.actor_id)
        )
          return fail(
            403,
            "access_denied",
            "This routing action is unavailable.",
          );
        if (action === "request_care" || action === "request_urgent") {
          if (!s.care_team_linked) {
            await this.authority.routeCare(ctx.token);
            s = await this.refresh(ctx, c);
          }
          await this.store.requestCare(c.id, action === "request_urgent", db);
        } else if (action === "resolve") {
          await this.store.clearCareRequest(c.id, db);
        }
        if (action === "resolve") c.state = "resolved";
        else if (action === "request_urgent") c.priority = "urgent_requested";
        else if (action === "set_callback") {
          if (typeof callback !== "boolean")
            return fail(
              400,
              "invalid_action",
              "Choose the callback preference.",
            );
          c.callback_requested = callback;
        } else if (action !== "request_care")
          return fail(400, "invalid_action", "Unknown routing action.");
        if (c.state !== "staff_active" && c.state !== "resolved")
          c.state = s.care_team_linked
            ? "awaiting_staff"
            : "awaiting_assignment";
        c.version++;
        c.updated_at = new Date().toISOString();
        await this.store.save(c, db);
        return {
          conversation: publicConversation(c),
          event: null,
          created: true,
        };
      },
    );
  }
  async claim(
    ctx: E2eeContext,
    id: string,
    submission: string,
    expected: number,
  ): Promise<E2eeMutation> {
    return this.mutation(
      ctx,
      id,
      submission,
      { operation: "claim", id, expected },
      async (c, s, db) => {
        if (s.actor_role !== "staff")
          return fail(
            403,
            "access_denied",
            "Only assigned care-team staff can accept a request.",
          );
        if (c.version !== expected)
          return fail(
            409,
            "version_conflict",
            "Refresh the conversation before trying again.",
          );
        if (!["awaiting_staff", "awaiting_assignment"].includes(c.state))
          return fail(
            409,
            "claim_unavailable",
            "This request is not awaiting a care-team response.",
          );
        await this.store.clearCareRequest(c.id, db);
        c.assigned_to_id = s.actor_id;
        c.state = "staff_active";
        c.version++;
        c.updated_at = new Date().toISOString();
        await this.store.save(c, db);
        await this.reconcile(ctx, c, db);
        return {
          conversation: publicConversation(c),
          event: null,
          created: true,
        };
      },
    );
  }
  async events(
    ctx: E2eeContext,
    id: string,
    limit: number,
    cursor?: string,
    newestFirst = false,
    includeCareProviders = false,
  ): Promise<CipherHistoryPage> {
    return this.store.transaction(`read-events:${id}`, async (db) => {
      await this.enrolled(ctx, db);
      const c = await this.store.get(id, db);
      const authorize = async () => {
        const scope = await this.refresh(ctx, c, true);
        if (includeCareProviders && scope.actor_role !== "staff")
          return fail(
            403,
            "access_denied",
            "This conversation is unavailable.",
          );
      };
      await authorize();
      const page = await this.store.history(
        id,
        limit,
        cursor,
        db,
        newestFirst,
        includeCareProviders ? c.member_id : undefined,
      );
      await authorize();
      return page;
    });
  }
  async send(
    ctx: E2eeContext,
    id: string,
    submission: string,
    generation: number,
    raw: unknown,
  ): Promise<E2eeMutation> {
    const device = await this.enrolled(ctx),
      content = validateRoomCipher(raw, device);
    return this.mutation(
      ctx,
      id,
      submission,
      { operation: "send", id, generation, content },
      async (c, _s, db) => {
        await this.refresh(ctx, c, true);
        if (c.roster_generation !== generation)
          return fail(
            409,
            "roster_changed",
            "Verify the changed participant devices before sending again.",
          );
        if (c.state === "resolved")
          return fail(
            409,
            "conversation_resolved",
            "This conversation is resolved.",
          );
        if (!c.assigned_to_id)
          return fail(
            409,
            "recipient_unavailable",
            "A verified care-team endpoint is required before sending health text.",
          );
        const eventId = randomUUID(),
          timestamp = Math.max(Date.now(), Date.parse(c.last_event_at) + 1),
          event: CipherEvent = {
            event_id: `$${eventId}`,
            room_id: c.room_id,
            sender: userId(ctx.actor.actor_id),
            type: "m.room.encrypted",
            content,
            origin_server_ts: timestamp,
          };
        await db.query(
          "INSERT INTO messaging_e2ee.events(id,conversation_id,sender_id,sender_device,roster_generation,event,created_at) VALUES($1,$2,$3,$4,$5,$6,$7)",
          [
            eventId,
            id,
            ctx.actor.actor_id,
            ctx.device,
            generation,
            event,
            new Date(timestamp).toISOString(),
          ],
        );
        c.version++;
        c.updated_at = new Date(timestamp).toISOString();
        c.last_event_at = c.updated_at;
        if (ctx.actor.actor_role === "staff")
          await this.store.clearCareRequest(c.id, db);
        await this.store.save(c, db);
        return { conversation: publicConversation(c), event, created: true };
      },
    );
  }
  async upload(ctx: E2eeContext, raw: unknown) {
    const body = fields(raw, ["device_keys", "one_time_keys", "fallback_keys"]);
    return this.store.transaction(
      `publish-device:${ctx.actor.actor_id}:${ctx.device}`,
      async (db) => {
        await db.query("SELECT pg_advisory_xact_lock(hashtextextended($1,0))", [
          `e2ee-devices:${ctx.actor.actor_id}`,
        ]);
        await this.refresh(ctx);
        const tombstone = await db.query(
          "SELECT 1 FROM messaging_e2ee.device_revocations WHERE account_id=$1 AND device_id=$2",
          [ctx.actor.actor_id, ctx.device],
        );
        if (tombstone.rowCount)
          return fail(
            409,
            "device_revoked",
            "This encryption device has been revoked.",
          );
        let newlyEnrolled = false;
        let device = await this.store.device(
          ctx.actor.actor_id,
          ctx.device,
          db,
        );
        if (body.device_keys) {
          const signed = validateDevice(
            body.device_keys,
            userId(ctx.actor.actor_id),
            ctx.device,
          );
          delete signed.unsigned;
          if (device && digest(device) !== digest(signed))
            return fail(
              409,
              "device_identity_changed",
              "This published device identity cannot be replaced.",
            );
          if (!device) {
            const count = await db.query(
              "SELECT count(*)::int AS count FROM messaging_e2ee.devices WHERE account_id=$1",
              [ctx.actor.actor_id],
            );
            if (count.rows[0].count >= 20)
              return fail(
                409,
                "device_limit",
                "The encryption device limit has been reached.",
              );
            await db.query(
              "INSERT INTO messaging_e2ee.devices(account_id,device_id,user_id,device_keys,identity_hash) VALUES($1,$2,$3,$4,$5)",
              [
                ctx.actor.actor_id,
                ctx.device,
                signed.user_id,
                signed,
                digest(signed),
              ],
            );
            newlyEnrolled = true;
            await db.query(
              "INSERT INTO messaging_e2ee.device_changes(account_id) VALUES($1)",
              [ctx.actor.actor_id],
            );
            device = signed;
          }
        }
        if (!device)
          return fail(
            409,
            "device_not_enrolled",
            "Publish the signed device identity first.",
          );
        for (const [field, kind] of [
          ["one_time_keys", "one_time"],
          ["fallback_keys", "fallback"],
        ] as const) {
          if (body[field] === undefined) continue;
          const keys = object(body[field], 200);
          if (kind === "fallback" && Object.keys(keys).length > 1)
            return fail(
              400,
              "invalid_key",
              "Only one current fallback key is allowed.",
            );
          for (const [id, v] of Object.entries(keys)) {
            if (!/^signed_curve25519:[A-Za-z0-9_+/-]{1,128}$/.test(id))
              return fail(
                400,
                "invalid_key",
                "Unsupported one-time key algorithm.",
              );
            const key = fields(
              v,
              ["key", "signatures", "fallback"],
              ["key", "signatures"],
            );
            b64(key.key, 32);
            if ((kind === "fallback") !== (key.fallback === true))
              return fail(400, "invalid_key", "Invalid fallback key marker.");
            verifySigned(
              key,
              device.user_id,
              device.device_id,
              device.keys[`ed25519:${device.device_id}`]!,
            );
            const old = await db.query(
              "SELECT key_object,kind FROM messaging_e2ee.public_keys WHERE account_id=$1 AND device_id=$2 AND key_id=$3 AND kind=$4",
              [ctx.actor.actor_id, ctx.device, id, kind],
            );
            if (
              old.rows[0] &&
              (digest(old.rows[0].key_object) !== digest(key) ||
                old.rows[0].kind !== kind)
            )
              return fail(
                409,
                "key_replaced",
                "An existing one-time key cannot be replaced.",
              );
            if (!old.rows[0]) {
              await db.query(
                "INSERT INTO messaging_e2ee.public_keys(account_id,device_id,key_id,kind,key_object) VALUES($1,$2,$3,$4,$5)",
                [ctx.actor.actor_id, ctx.device, id, kind, key],
              );
            }
          }
        }
        if (newlyEnrolled) await this.bumpDeviceRooms(ctx.actor.actor_id, db);
        const counts = await this.keyCounts(ctx, db);
        assertSnapshot(await this.refresh(ctx));
        return { one_time_key_counts: counts };
      },
    );
  }
  private async bumpDeviceRooms(account: string, db: PoolClient) {
    const rows = await db.query(
      "SELECT * FROM messaging_e2ee.conversations WHERE member_id=$1 OR assigned_to_id=$1 ORDER BY id FOR UPDATE",
      [account],
    );
    const conversations = rows.rows.map(conversation);
    const deviceMap = await this.devicesByAccount(
      conversations.flatMap((c) => [
        c.member_id,
        ...(c.assigned_to_id ? [c.assigned_to_id] : []),
      ]),
      db,
    );
    for (const c of conversations) {
      const devices = [
        c.member_id,
        ...(c.assigned_to_id ? [c.assigned_to_id] : []),
      ]
        .sort()
        .flatMap((owner) => deviceMap.get(owner) ?? []);
      c.roster_generation++;
      c.version++;
      c.roster_fingerprint = digest({
        member: c.member_id,
        staff: c.assigned_to_id,
        devices,
      });
      c.updated_at = new Date().toISOString();
      await this.store.save(c, db);
      await this.store.invalidate(db, c);
    }
  }
  async revokeDevice(ctx: E2eeContext, target: string, submission: string) {
    const input = { operation: "revoke_device", target };
    return this.store.transaction(
      `revoke-device:${ctx.actor.actor_id}:${ctx.device}:${submission}`,
      async (db) => {
        await this.enrolled(ctx, db);
        await this.refresh(ctx);
        const old = await this.store.receipt<Record<string, unknown>>(
          db,
          ctx.actor.actor_id,
          ctx.device,
          submission,
          input,
        );
        if (old) return { ...old, created: false };
        const exists = await db.query(
          "SELECT 1 FROM messaging_e2ee.devices WHERE account_id=$1 AND device_id=$2",
          [ctx.actor.actor_id, target],
        );
        if (!exists.rowCount)
          return fail(
            404,
            "device_unavailable",
            "This encryption device is unavailable.",
          );
        const changed = await db.query(
          "INSERT INTO messaging_e2ee.device_revocations(account_id,device_id,revoked_by_device) VALUES($1,$2,$3) ON CONFLICT DO NOTHING RETURNING device_id",
          [ctx.actor.actor_id, target, ctx.device],
        );
        if (changed.rowCount) {
          await db.query(
            "INSERT INTO messaging_e2ee.device_changes(account_id) VALUES($1)",
            [ctx.actor.actor_id],
          );
          await this.bumpDeviceRooms(ctx.actor.actor_id, db);
        }
        const result = {
          revoked: true,
          device_id: target,
          created: changed.rowCount === 1,
        };
        await this.store.record(
          db,
          ctx.actor.actor_id,
          ctx.device,
          submission,
          input,
          result,
          null,
        );
        assertSnapshot(await this.refresh(ctx));
        return result;
      },
    );
  }
  async keyCounts(
    ctx: E2eeContext,
    db: PoolClient | typeof this.store.pool = this.store.pool,
  ) {
    const r = await db.query(
      "SELECT count(*)::int AS count FROM messaging_e2ee.public_keys WHERE account_id=$1 AND device_id=$2 AND kind='one_time' AND NOT used",
      [ctx.actor.actor_id, ctx.device],
    );
    return { signed_curve25519: r.rows[0].count as number };
  }
  private async keyScope(
    ctx: E2eeContext,
    id: string | undefined,
    db: PoolClient,
  ): Promise<{
    users: string[];
    conversation: E2eeConversation | null;
    generation: number | null;
  }> {
    await this.enrolled(ctx, db);
    if (!id) {
      await this.refresh(ctx);
      return {
        users: [userId(ctx.actor.actor_id)],
        conversation: null,
        generation: null,
      };
    }
    const c = await this.store.get(id, db, true);
    await this.reconcile(ctx, c, db);
    await this.refresh(ctx, c, true);
    return {
      users: [
        userId(c.member_id),
        ...(c.assigned_to_id ? [userId(c.assigned_to_id)] : []),
      ],
      conversation: c,
      generation: c.roster_generation,
    };
  }
  private async currentPeers(ctx: E2eeContext, db: PoolClient) {
    const users = new Set<string>([userId(ctx.actor.actor_id)]);
    const ids = await this.store.participantConversationIds(
      ctx.actor.actor_id,
      db,
    );
    if (ids.length > 100)
      return fail(
        503,
        "peer_scope_unavailable",
        "The current encrypted peer scope exceeds its limit.",
      );
    const locked = await this.store.lockConversations(ids, db);
    const { conversations, checks } = await this.reconcileBatch(
      ctx,
      locked,
      db,
    );
    for (const c of conversations.values()) {
      if (
        ctx.actor.actor_role === "staff" &&
        c.assigned_to_id !== ctx.actor.actor_id
      )
        continue;
      users.add(userId(c.member_id));
      if (c.assigned_to_id) users.add(userId(c.assigned_to_id));
    }
    return { users, checks };
  }
  async query(ctx: E2eeContext, id: string | undefined, raw: unknown) {
    const body = fields(
      raw,
      ["device_keys", "timeout", "token"],
      ["device_keys"],
    );
    return this.store.transaction(
      id ? `conversation:${id}` : `device:${ctx.actor.actor_id}:${ctx.device}`,
      async (db) => {
        const scope = await this.keyScope(ctx, id, db),
          peers = id
            ? { users: new Set(scope.users), checks: [] as Snapshot[] }
            : await this.currentPeers(ctx, db),
          requested = object(body.device_keys, 100),
          result: Record<string, Record<string, DeviceKeys>> = {};
        const users = Object.keys(requested);
        if (
          !scope.conversation &&
          users.length > 0 &&
          !users.some((user) => peers.users.has(user))
        )
          return fail(
            403,
            "recipient_not_allowed",
            "Only current conversation participants can exchange keys.",
          );
        const devices = await this.devicesByAccount(
          users.filter((user) => peers.users.has(user)).map(accountId),
          db,
        );
        for (const [user, ids] of Object.entries(requested)) {
          const account = accountId(user);
          if (
            !Array.isArray(ids) ||
            ids.length > 20 ||
            ids.some((v) => typeof v !== "string")
          )
            return fail(400, "invalid_request", "Invalid device query.");
          if (!peers.users.has(user)) {
            if (scope.conversation)
              return fail(
                403,
                "recipient_not_allowed",
                "Only current conversation participants can exchange keys.",
              );
            // Upstream retains dirty former peers in global query batches.
            // Declare no deliverable devices without releasing any keys, so
            // the SDK can retire those devices while current peers progress.
            result[user] = {};
            continue;
          }
          result[user] = {};
          for (const device of devices.get(account) ?? [])
            if (ids.length === 0 || ids.includes(device.device_id))
              result[user]![device.device_id] = device;
        }
        if (scope.conversation)
          await this.refresh(ctx, scope.conversation, true);
        else await this.refresh(ctx);
        for (const check of peers.checks) assertSnapshot(check);
        return {
          device_keys: result,
          failures: {},
          master_keys: {},
          self_signing_keys: {},
          user_signing_keys: {},
        };
      },
    );
  }
  async claimKeys(
    ctx: E2eeContext,
    id: string | undefined,
    requestId: string,
    raw: unknown,
  ) {
    const body = fields(raw, ["one_time_keys", "timeout"], ["one_time_keys"]),
      input = { operation: "claim_keys", id: id ?? null, request: body };
    return this.store.transaction(
      `receipt:${ctx.actor.actor_id}:${ctx.device}:${requestId}`,
      async (db) => {
        const scope = await this.keyScope(ctx, id, db),
          old = await this.store.receipt<Record<string, unknown>>(
            db,
            ctx.actor.actor_id,
            ctx.device,
            requestId,
            input,
          );
        for (const user of Object.keys(object(body.one_time_keys, 2)))
          if (!scope.users.includes(user))
            return fail(
              403,
              "recipient_not_allowed",
              "Only current conversation participants can exchange keys.",
            );
        if (old) return old;
        const requested = object(body.one_time_keys, 2),
          result: Record<string, Record<string, Record<string, unknown>>> = {};
        for (const [user, deviceList] of Object.entries(requested)) {
          if (!scope.users.includes(user))
            return fail(
              403,
              "recipient_not_allowed",
              "Only current conversation participants can exchange keys.",
            );
          const devices = object(deviceList, 20);
          result[user] = {};
          for (const [device, algorithm] of Object.entries(devices)) {
            if (algorithm !== "signed_curve25519")
              return fail(
                400,
                "unsupported_algorithm",
                "Unsupported one-time key algorithm.",
              );
            const r = await db.query(
              "SELECT key_id,key_object,kind FROM messaging_e2ee.public_keys WHERE account_id=$1 AND device_id=$2 AND NOT EXISTS(SELECT 1 FROM messaging_e2ee.device_revocations r WHERE r.account_id=public_keys.account_id AND r.device_id=public_keys.device_id) AND (kind='fallback' OR NOT used) ORDER BY CASE kind WHEN 'one_time' THEN 0 ELSE 1 END,created_at DESC,key_id FOR UPDATE SKIP LOCKED LIMIT 1",
              [accountId(user), device],
            );
            const key = r.rows[0];
            if (key) {
              result[user]![device] = { [key.key_id]: key.key_object };
              await db.query(
                "UPDATE messaging_e2ee.public_keys SET used=true WHERE account_id=$1 AND device_id=$2 AND key_id=$3 AND kind=$4",
                [accountId(user), device, key.key_id, key.kind],
              );
            }
          }
        }
        const response = { one_time_keys: result, failures: {} };
        if (scope.conversation)
          await this.refresh(ctx, scope.conversation, true);
        await this.store.record(
          db,
          ctx.actor.actor_id,
          ctx.device,
          requestId,
          input,
          response,
          id ?? null,
        );
        return response;
      },
    );
  }
  async toDevice(
    ctx: E2eeContext,
    id: string | undefined,
    generation: number | undefined,
    eventType: string,
    requestId: string,
    raw: unknown,
  ) {
    const allowed = [
      "m.room.encrypted",
      "m.key.verification.request",
      "m.key.verification.ready",
      "m.key.verification.start",
      "m.key.verification.accept",
      "m.key.verification.key",
      "m.key.verification.mac",
      "m.key.verification.done",
      "m.key.verification.cancel",
      "m.room_key_request",
      "m.room_key.withheld",
      "m.dummy",
    ];
    if (!allowed.includes(eventType))
      return fail(400, "unsupported_event", "Unsupported device event.");
    const body = fields(raw, ["messages"], ["messages"]),
      input = {
        operation: "to_device",
        id: id ?? null,
        generation: generation ?? null,
        eventType,
        request: body,
      };
    return this.store.transaction(
      `receipt:${ctx.actor.actor_id}:${ctx.device}:${requestId}`,
      async (db) => {
        const scope = await this.keyScope(ctx, id, db),
          senderDevice = await this.enrolled(ctx, db);
        if (id && (generation === undefined || generation !== scope.generation))
          return fail(
            409,
            "roster_changed",
            "Verify the changed participant devices before sharing keys.",
          );
        const messages = object(body.messages, 2),
          deliveries: {
            recipient: string;
            device: string;
            content: unknown;
          }[] = [];
        const users = Object.keys(messages);
        for (const user of users) {
          if (!scope.users.includes(user))
            return fail(
              403,
              "recipient_not_allowed",
              "Only current conversation participants can exchange device messages.",
            );
        }
        const devicesByOwner = await this.devicesByAccount(
          users.map(accountId),
          db,
        );
        for (const [user, devices] of Object.entries(messages)) {
          const owner = accountId(user);
          const recipients = new Map(
            devicesByOwner
              .get(owner)
              ?.map((device) => [device.device_id, device]),
          );
          for (const [device, content] of Object.entries(object(devices, 20))) {
            if (device === "*")
              return fail(
                400,
                "explicit_device_required",
                "Choose explicit recipient devices.",
              );
            const recipient = recipients.get(device);
            if (!recipient)
              return fail(
                409,
                "recipient_device_unavailable",
                "A recipient encryption device is unavailable.",
              );
            this.validateToDevice(
              eventType,
              content,
              senderDevice,
              recipient,
              scope.conversation?.room_id,
            );
            deliveries.push({ recipient: owner, device, content });
          }
        }
        const old = await this.store.receipt<Record<string, unknown>>(
          db,
          ctx.actor.actor_id,
          ctx.device,
          requestId,
          input,
        );
        if (old) return old;
        if (deliveries.length) {
          // A mailbox cursor follows commit order. Serialize writes to each
          // recipient so a later ID cannot become visible before an earlier one.
          await db.query(
            `SELECT pg_advisory_xact_lock(hashtextextended('e2ee-mailbox:' || recipient,0))
             FROM (SELECT DISTINCT recipient FROM unnest($1::text[]) AS ids(recipient) ORDER BY recipient) ordered`,
            [deliveries.map((delivery) => delivery.recipient)],
          );
          await db.query(
            `INSERT INTO messaging_e2ee.to_device(sender_id,sender_device,recipient_id,recipient_device,conversation_id,roster_generation,event_type,content)
             SELECT $1,$2,(payload->>'recipient')::uuid,payload->>'device',$3,$4,$5,payload->'content'
             FROM jsonb_array_elements($6::jsonb) WITH ORDINALITY AS delivery(payload, position)
             ORDER BY position`,
            [
              ctx.actor.actor_id,
              ctx.device,
              id ?? null,
              generation ?? null,
              eventType,
              JSON.stringify(deliveries),
            ],
          );
        }
        if (scope.conversation)
          await this.refresh(ctx, scope.conversation, true);
        else await this.refresh(ctx);
        await this.store.record(
          db,
          ctx.actor.actor_id,
          ctx.device,
          requestId,
          input,
          {},
          id ?? null,
        );
        return {};
      },
    );
  }
  private validateToDevice(
    type: string,
    value: unknown,
    sender: DeviceKeys,
    recipient: DeviceKeys,
    room?: string,
  ): void {
    if (type === "m.room.encrypted") {
      const c = fields(
        value,
        ["algorithm", "sender_key", "ciphertext", "org.matrix.msgid"],
        ["algorithm", "sender_key", "ciphertext"],
      );
      if (c["org.matrix.msgid"] !== undefined) text(c["org.matrix.msgid"], 200);
      if (
        c.algorithm !== "m.olm.v1.curve25519-aes-sha2" ||
        c.sender_key !== sender.keys[`curve25519:${sender.device_id}`]
      )
        return fail(400, "invalid_ciphertext", "Invalid device ciphertext.");
      const target = recipient.keys[`curve25519:${recipient.device_id}`]!,
        cipher = fields(c.ciphertext, [target], [target]);
      const packet = fields(cipher[target], ["body", "type"], ["body", "type"]);
      if (packet.type !== 0 && packet.type !== 1)
        return fail(400, "invalid_ciphertext", "Invalid device ciphertext.");
      b64(packet.body, undefined, 100000);
      return;
    }
    if (type === "m.dummy") {
      fields(value, []);
      return;
    }
    if (type === "m.room_key_request") {
      const c = fields(
        value,
        ["action", "body", "request_id", "requesting_device_id"],
        ["action", "request_id", "requesting_device_id"],
      );
      if (c.requesting_device_id !== sender.device_id)
        return fail(400, "invalid_device_event", "Invalid requesting device.");
      text(c.request_id, 200);
      if (c.action === "request") {
        const b = fields(
          c.body,
          ["algorithm", "room_id", "sender_key", "session_id"],
          ["algorithm", "room_id", "sender_key", "session_id"],
        );
        if (
          !room ||
          b.room_id !== room ||
          b.algorithm !== "m.megolm.v1.aes-sha2"
        )
          return fail(400, "invalid_device_event", "Invalid room-key request.");
        b64(b.sender_key, 32);
        b64(b.session_id, 32);
      } else if (c.action !== "request_cancellation" || c.body !== undefined)
        return fail(400, "invalid_device_event", "Invalid room-key request.");
      return;
    }
    if (type === "m.room_key.withheld") {
      const c = fields(
        value,
        ["algorithm", "room_id", "sender_key", "session_id", "code", "reason"],
        ["algorithm", "sender_key", "code"],
      );
      if (
        c.algorithm !== "m.megolm.v1.aes-sha2" ||
        (c.room_id !== undefined && c.room_id !== room)
      )
        return fail(400, "invalid_device_event", "Invalid room-key status.");
      b64(c.sender_key, 32);
      if (c.session_id !== undefined) b64(c.session_id, 32);
      if (
        ![
          "m.blacklisted",
          "m.unverified",
          "m.unauthorised",
          "m.unavailable",
          "m.no_olm",
        ].includes(text(c.code, 50))
      )
        return fail(400, "invalid_device_event", "Invalid room-key status.");
      if (c.reason !== undefined) text(c.reason, 200);
      return;
    }
    const c = fields(
      value,
      [
        "transaction_id",
        "from_device",
        "methods",
        "timestamp",
        "method",
        "key_agreement_protocol",
        "hash",
        "message_authentication_code",
        "key_agreement_protocols",
        "hashes",
        "message_authentication_codes",
        "short_authentication_string",
        "commitment",
        "key",
        "mac",
        "keys",
        "code",
        "reason",
      ],
      ["transaction_id"],
    );
    text(c.transaction_id, 200);
    if (c.from_device !== undefined && c.from_device !== sender.device_id)
      return fail(400, "invalid_device_event", "Invalid verification device.");
    for (const field of [
      "methods",
      "key_agreement_protocols",
      "hashes",
      "message_authentication_codes",
      "short_authentication_string",
    ])
      if (c[field] !== undefined) {
        if (
          !Array.isArray(c[field]) ||
          c[field].length > 10 ||
          c[field].some((v: unknown) => typeof v !== "string" || v.length > 100)
        )
          return fail(
            400,
            "invalid_device_event",
            "Invalid verification event.",
          );
      }
    for (const field of [
      "method",
      "key_agreement_protocol",
      "hash",
      "message_authentication_code",
      "commitment",
      "key",
      "keys",
      "code",
      "reason",
    ])
      if (c[field] !== undefined) text(c[field], 200);
    if (
      c.timestamp !== undefined &&
      (!Number.isSafeInteger(c.timestamp) || (c.timestamp as number) < 0)
    )
      return fail(
        400,
        "invalid_device_event",
        "Invalid verification timestamp.",
      );
    if (c.mac !== undefined)
      for (const value of Object.values(object(c.mac, 20))) text(value, 200);
  }
  private cursor(
    ctx: E2eeContext,
    mailbox: number,
    changes: number,
    known: string[],
  ): string {
    const body = Buffer.from(
      JSON.stringify({
        actor: ctx.actor.actor_id,
        device: ctx.device,
        scope: ctx.actor.browser_member_id ?? null,
        mailbox,
        changes,
        known,
      }),
    ).toString("base64url");
    return `${body}.${fingerprint(this.store.receiptKey, body)}`;
  }
  private readCursor(
    ctx: E2eeContext,
    value?: string,
  ): { mailbox: number; changes: number; known: string[] } {
    if (!value) return { mailbox: 0, changes: 0, known: [] };
    try {
      if (value.length > 12000 || !/^[A-Za-z0-9_-]+\.[a-f0-9]{64}$/.test(value))
        throw new Error();
      const [body, mac] = value.split(".");
      if (fingerprint(this.store.receiptKey, body) !== mac) throw new Error();
      const o = JSON.parse(
        Buffer.from(body!, "base64url").toString(),
      ) as Record<string, unknown>;
      if (
        o.actor !== ctx.actor.actor_id ||
        o.device !== ctx.device ||
        (o.scope ?? null) !== (ctx.actor.browser_member_id ?? null) ||
        !Number.isSafeInteger(o.mailbox) ||
        !Number.isSafeInteger(o.changes) ||
        (o.mailbox as number) < 0 ||
        (o.changes as number) < 0 ||
        !Array.isArray(o.known) ||
        o.known.length > 200 ||
        o.known.some((v) => typeof v !== "string")
      )
        throw new Error();
      return {
        mailbox: o.mailbox as number,
        changes: o.changes as number,
        known: o.known as string[],
      };
    } catch {
      return fail(
        400,
        "invalid_cursor",
        "Invalid device synchronization cursor.",
      );
    }
  }
  async sync(ctx: E2eeContext, since: string | undefined, limit: number) {
    await this.enrolled(ctx);
    const cursor = this.readCursor(ctx, since);
    await this.refresh(ctx);
    return this.store.transaction(
      `sync:${ctx.actor.actor_id}:${ctx.device}`,
      async (db) => {
        await this.enrolled(ctx, db);
        const rows = await db.query(
          "SELECT * FROM messaging_e2ee.to_device WHERE recipient_id=$1 AND recipient_device=$2 AND id>$3 ORDER BY id LIMIT $4",
          [ctx.actor.actor_id, ctx.device, cursor.mailbox, limit],
        );
        const eligibleIds = await this.store.participantConversationIds(
          ctx.actor.actor_id,
          db,
        );
        if (eligibleIds.length > 100)
          return fail(
            503,
            "sync_scope_unavailable",
            "The encrypted synchronization scope exceeds its current limit.",
          );
        const locked = await this.store.lockConversations(
          [
            ...eligibleIds,
            ...rows.rows.flatMap((row) =>
              row.conversation_id ? [row.conversation_id as string] : [],
            ),
          ],
          db,
        );
        const { conversations, checks } = await this.reconcileBatch(
          ctx,
          locked,
          db,
        );
        const canRead = (
          c: E2eeConversation | undefined,
        ): c is E2eeConversation =>
          !!c &&
          (ctx.actor.actor_role === "member" ||
            c.assigned_to_id === ctx.actor.actor_id);
        const eligible = new Set<string>([userId(ctx.actor.actor_id)]);
        for (const id of eligibleIds) {
          const c = conversations.get(id);
          if (!canRead(c)) continue;
          eligible.add(userId(c.member_id));
          if (c.assigned_to_id) eligible.add(userId(c.assigned_to_id));
        }
        const events: { sender: string; type: string; content: unknown }[] = [];
        let mailbox = cursor.mailbox;
        for (const row of rows.rows) {
          mailbox = Number(row.id);
          if (row.conversation_id) {
            const c = conversations.get(row.conversation_id);
            if (!canRead(c) || c.roster_generation !== row.roster_generation)
              continue;
          } else if (row.sender_id !== ctx.actor.actor_id) continue;
          events.push({
            sender: userId(row.sender_id),
            type: row.event_type,
            content: row.content,
          });
        }
        const high = await db.query(
            "SELECT coalesce(max(id),0)::text AS id FROM messaging_e2ee.device_changes",
          ),
          changes = Number(high.rows[0].id),
          changed = await db.query(
            "SELECT DISTINCT account_id FROM messaging_e2ee.device_changes WHERE id>$1 AND id<=$2 AND account_id=ANY($3::uuid[])",
            [cursor.changes, changes, [...eligible].map(accountId)],
          );
        const known = [...eligible].sort(),
          left = cursor.known.filter((v) => !eligible.has(v)),
          changedSet = new Set(changed.rows.map((r) => userId(r.account_id)));
        for (const user of known)
          if (!cursor.known.includes(user)) changedSet.add(user);
        const unused = await db.query(
          "SELECT used FROM messaging_e2ee.public_keys WHERE account_id=$1 AND device_id=$2 AND kind='fallback' ORDER BY created_at DESC,key_id DESC LIMIT 1",
          [ctx.actor.actor_id, ctx.device],
        );
        const counts = await this.keyCounts(ctx, db);
        await this.refresh(ctx);
        for (const snapshot of checks) assertSnapshot(snapshot);
        return {
          next_batch: this.cursor(ctx, mailbox, changes, known),
          to_device: { events },
          device_lists: { changed: [...changedSet].sort(), left },
          device_one_time_keys_count: counts,
          device_unused_fallback_key_types:
            unused.rows[0] && !unused.rows[0].used ? ["signed_curve25519"] : [],
        };
      },
    );
  }
}
