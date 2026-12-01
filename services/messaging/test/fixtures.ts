import { randomUUID, randomBytes } from "node:crypto";
import {
  fail,
  Failure,
  type Authority,
  type Conversation,
  type Event,
  type Snapshot,
  type ScopeSnapshot,
  type Page,
} from "../src/types.js";
import type { Receipt, Store, Tx } from "../src/store.js";
import { cursorFor, decodeCursor } from "../src/store.js";
import { Vault } from "../src/crypto.js";
import { MessagingService } from "../src/service.js";
import type { Realtime, Invalidation } from "../src/realtime.js";
export class TestAuthority implements Authority {
  defaultResponder?: string;
  async routeCare(token: string): Promise<void> {
    const member = await this.authorize(token, "member");
    if (
      this.defaultResponder &&
      member.actor_id === this.member &&
      !this.assigned.size
    )
      this.assigned.add(this.defaultResponder);
  }
  member = randomUUID();
  other = randomUUID();
  staff = randomUUID();
  secondStaff = randomUUID();
  session = randomUUID();
  memberToken = `mwa_${randomBytes(32).toString("hex")}`;
  staffToken = `mwa_${randomBytes(32).toString("hex")}`;
  secondToken = `mwa_${randomBytes(32).toString("hex")}`;
  otherToken = `mwa_${randomBytes(32).toString("hex")}`;
  assigned = new Set<string>();
  extraAssignments = new Map<string, Set<string>>();
  revoked = new Set<string>();
  unavailable = false;
  stale = false;
  async authorizeScopes(
    token: string,
    members: string[],
  ): Promise<ScopeSnapshot> {
    let actor: Snapshot;
    try {
      actor = await this.authorize(token, "member");
    } catch (error) {
      if (!(error instanceof Failure) || error.status !== 403) throw error;
      actor = await this.authorize(token, "staff_list");
    }
    const scopes: Record<string, string[]> = {};
    for (const member of members) {
      try {
        const scope = await this.authorize(token, "scope", member);
        scopes[member] = scope.care_team_ids ?? [];
      } catch (error) {
        if (!(error instanceof Failure) || error.status !== 403) throw error;
      }
    }
    return { ...actor, scopes };
  }
  async authorize(
    token: string,
    operation: "member" | "scope" | "staff_list",
    memberId?: string,
  ): Promise<Snapshot> {
    if (this.unavailable)
      return fail(
        503,
        "authorization_unavailable",
        "Authorization unavailable.",
      );
    if (this.revoked.has(token))
      return fail(401, "authentication_required", "Sign in again.");
    const actor =
      token === this.memberToken
        ? this.member
        : token === this.staffToken
          ? this.staff
          : token === this.secondToken
            ? this.secondStaff
            : token === this.otherToken
              ? this.other
              : null;
    if (!actor) return fail(401, "authentication_required", "Sign in again.");
    const role =
      actor === this.staff || actor === this.secondStaff ? "staff" : "member";
    if (operation === "member" && role !== "member")
      return fail(403, "access_denied", "Unavailable.");
    if (operation === "staff_list" && role !== "staff")
      return fail(403, "access_denied", "Unavailable.");
    const care =
      (memberId ?? actor) === this.member
        ? this.assigned
        : (this.extraAssignments.get(memberId ?? actor) ?? new Set<string>());
    if (
      operation === "scope" &&
      (role === "member" ? memberId !== actor : !care.has(actor))
    )
      return fail(403, "access_denied", "Unavailable.");
    const checked = Date.now() - (this.stale ? 6000 : 0);
    return {
      actor_id: actor,
      actor_role: role,
      session_id: this.session,
      checked_at: new Date(checked).toISOString(),
      valid_until: new Date(checked + 5000).toISOString(),
      ...(operation === "staff_list"
        ? {
            assigned_member_ids: [
              ...(this.assigned.has(actor) ? [this.member] : []),
              ...[...this.extraAssignments]
                .filter(([, staff]) => staff.has(actor))
                .map(([member]) => member),
            ],
            next_after: null,
          }
        : {
            member_id: memberId ?? actor,
            care_team_linked: care.size > 0,
            care_team_ids: [...care],
          }),
    };
  }
}
export class MemoryStore implements Store {
  conversations = new Map<string, Conversation>();
  events = new Map<string, Event>();
  receipts = new Map<string, Receipt>();
  outbox: Invalidation[] = [];
  private queue = Promise.resolve();
  async ready() {}
  async get(id: string) {
    return structuredClone(this.conversations.get(id) ?? null);
  }
  async inbox(
    members: string[],
    limit: number,
    cursor?: string,
  ): Promise<Page<Conversation>> {
    const key = decodeCursor(cursor);
    let rows = [...this.conversations.values()]
      .filter((c) => members.includes(c.member_id))
      .sort(
        (a, b) =>
          b.last_event_at.localeCompare(a.last_event_at) ||
          b.id.localeCompare(a.id),
      );
    if (key)
      rows = rows.filter(
        (c) =>
          c.last_event_at < key[0] ||
          (c.last_event_at === key[0] && c.id < key[1]),
      );
    const results = structuredClone(rows.slice(0, limit)),
      last = results.at(-1);
    return {
      results,
      next_cursor:
        rows.length > limit && last
          ? cursorFor(last.last_event_at, last.id)
          : null,
    };
  }
  async history(
    id: string,
    limit: number,
    cursor?: string,
  ): Promise<Page<Event>> {
    const key = decodeCursor(cursor);
    let rows = [...this.events.values()]
      .filter((e) => e.conversation_id === id)
      .sort(
        (a, b) =>
          a.created_at.localeCompare(b.created_at) || a.id.localeCompare(b.id),
      );
    if (key)
      rows = rows.filter(
        (e) =>
          e.created_at > key[0] || (e.created_at === key[0] && e.id > key[1]),
      );
    const results = structuredClone(rows.slice(0, limit)),
      last = results.at(-1);
    return {
      results,
      next_cursor:
        rows.length > limit && last
          ? cursorFor(last.created_at, last.id)
          : null,
    };
  }
  async transaction<T>(
    actor: string,
    submission: string,
    work: (tx: Tx) => Promise<T>,
  ): Promise<T> {
    const previous = this.queue;
    let release!: () => void;
    this.queue = new Promise<void>((r) => {
      release = r;
    });
    await previous;
    const c = structuredClone(this.conversations),
      e = structuredClone(this.events),
      r = structuredClone(this.receipts),
      o = structuredClone(this.outbox);
    const tx: Tx = {
      get: async (id) => structuredClone(c.get(id) ?? null),
      receipt: async (a, id) => structuredClone(r.get(`${a}:${id}`) ?? null),
      insert: async (v) => {
        c.set(v.id, structuredClone(v));
      },
      save: async (v) => {
        c.set(v.id, structuredClone(v));
      },
      event: async (v) => {
        e.set(v.id, structuredClone(v));
      },
      record: async (a, id, hash, response) => {
        r.set(`${a}:${id}`, {
          hash,
          conversation_id: response.conversation.id,
          response: structuredClone(response),
        });
      },
      invalidate: async (v) => {
        o.push({
          conversation_id: v.id,
          member_id: v.member_id,
          version: v.version,
        });
      },
    };
    try {
      const result = await work(tx);
      this.conversations = c;
      this.events = e;
      this.receipts = r;
      this.outbox = o;
      return result;
    } finally {
      release();
    }
  }
}
export class TestRealtime implements Realtime {
  available = true;
  listeners = new Set<(e: Invalidation) => void>();
  unavailable = new Set<() => void>();
  async ready() {
    if (!this.available) throw new Error("Unavailable");
  }
  onInvalidation(fn: (e: Invalidation) => void) {
    this.listeners.add(fn);
    return () => this.listeners.delete(fn);
  }
  onUnavailable(fn: () => void) {
    this.unavailable.add(fn);
    return () => this.unavailable.delete(fn);
  }
  emit(e: Invalidation) {
    for (const fn of this.listeners) fn(e);
  }
  async close() {}
}
export function fixture() {
  const store = new MemoryStore(),
    authority = new TestAuthority(),
    realtime = new TestRealtime(),
    vault = new Vault(randomBytes(32), randomBytes(32));
  return {
    store,
    authority,
    realtime,
    vault,
    service: new MessagingService(store, authority, vault, () =>
      realtime.ready(),
    ),
  };
}
