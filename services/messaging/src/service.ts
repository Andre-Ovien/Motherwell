import { randomUUID } from "node:crypto";
import { Vault } from "./crypto.js";
import {
  assertSnapshot,
  fail,
  topics,
  Failure,
  type Authority,
  type Conversation,
  type Event,
  type Mutation,
  type Page,
  type Snapshot,
  type Topic,
} from "./types.js";
import { type Store, type Tx } from "./store.js";
export interface Action {
  action:
    | "select_topic"
    | "request_care"
    | "request_urgent"
    | "set_callback"
    | "resolve";
  expected_version: number;
  topic?: Topic;
  callback_requested?: boolean;
}
export class MessagingService {
  constructor(
    readonly store: Store,
    readonly authority: Authority,
    readonly vault: Vault,
    private readonly realtimeReady: () => Promise<void>,
  ) {}
  async ready(): Promise<void> {
    await Promise.all([this.store.ready(), this.realtimeReady()]);
  }
  async member(token: string): Promise<Snapshot> {
    const s = await this.authority.authorize(token, "member");
    assertSnapshot(s);
    return s;
  }
  async scope(token: string, c: Conversation): Promise<Snapshot> {
    const s = await this.authority.authorize(token, "scope", c.member_id);
    assertSnapshot(s);
    return s;
  }
  async requireConversation(id: string): Promise<Conversation> {
    return (
      (await this.store.get(id)) ??
      fail(404, "not_found", "This conversation is unavailable.")
    );
  }
  async readiness(token: string) {
    await this.ready();
    const s = await this.member(token);
    return {
      mode: "structured",
      flow_version: 1,
      urgent_action_supported: true,
      free_text_triage_configured: false,
      care_team_linked: s.care_team_linked === true,
    };
  }
  async inbox(
    token: string,
    limit: number,
    cursor?: string,
  ): Promise<Page<Conversation>> {
    await this.ready();
    let s: Snapshot;
    try {
      s = await this.member(token);
    } catch (e) {
      if (!(e instanceof Failure) || e.status !== 403) throw e;
      s = await this.authority.authorize(token, "staff_list");
      assertSnapshot(s);
    }
    const members =
      s.actor_role === "member" ? [s.actor_id] : (s.assigned_member_ids ?? []);
    // Never silently claim a complete staff inbox when the authority's scope is paginated.
    if (s.next_after)
      return fail(
        503,
        "staff_scope_unavailable",
        "Use an assigned member conversation.",
      );
    const page = await this.store.inbox(members, limit, cursor);
    for (const c of page.results) await this.scope(token, c);
    return page;
  }
  async detail(token: string, id: string): Promise<Conversation> {
    await this.ready();
    const c = await this.requireConversation(id);
    await this.scope(token, c);
    return c;
  }
  async history(
    token: string,
    id: string,
    limit: number,
    cursor?: string,
  ): Promise<Page<Event>> {
    await this.ready();
    const c = await this.requireConversation(id);
    await this.scope(token, c);
    const page = await this.store.history(id, limit, cursor);
    await this.scope(token, c);
    return page;
  }
  async create(
    token: string,
    submission: string,
    body: string,
  ): Promise<Mutation> {
    const initial = await this.member(token);
    return this.mutate(
      token,
      initial,
      submission,
      { operation: "create", body },
      null,
      async (tx, s) => {
        if (s.actor_role !== "member")
          return fail(
            403,
            "access_denied",
            "Only members can start a conversation.",
          );
        const now = new Date().toISOString();
        const c: Conversation = {
          id: randomUUID(),
          member_id: s.actor_id,
          state: "bot_intake",
          topic: null,
          priority: "routine",
          callback_requested: false,
          automation_active: true,
          version: 1,
          assigned_to_id: null,
          created_at: now,
          updated_at: now,
          last_event_at: new Date(Date.parse(now) + 1).toISOString(),
        };
        const event = this.event(c, "member", s.actor_id, body, "text", now);
        const welcome = this.event(
          c,
          "automated_assistant",
          null,
          "I’m MotherWell’s automated assistant. What would you like support with? You can request your care team at any time. If you need urgent help, open Emergency & Crisis Support now.",
          "welcome",
          c.last_event_at,
        );
        await tx.insert(c);
        await tx.event(event);
        await tx.event(welcome);
        return {
          conversation: c,
          event,
          created: true,
          welcome_event: welcome,
        };
      },
    );
  }
  async send(
    token: string,
    id: string,
    submission: string,
    body: string,
  ): Promise<Mutation> {
    const c = await this.requireConversation(id),
      initial = await this.scope(token, c);
    return this.mutate(
      token,
      initial,
      submission,
      { operation: "send", id, body },
      id,
      async (tx, s, locked) => {
        const current = locked!;
        if (current.state === "resolved")
          return fail(
            409,
            "conversation_resolved",
            "This conversation has been resolved.",
          );
        if (
          s.actor_role === "staff" &&
          (current.state !== "staff_active" ||
            current.assigned_to_id !== s.actor_id)
        )
          return fail(
            409,
            "claim_required",
            "Accept this care request before replying.",
          );
        const event = this.event(
          current,
          s.actor_role === "staff" ? "staff" : "member",
          s.actor_id,
          body,
          "text",
        );
        this.touch(current, event.created_at);
        await tx.event(event);
        await tx.save(current);
        return { conversation: current, event, created: true };
      },
    );
  }
  async action(
    token: string,
    id: string,
    submission: string,
    action: Action,
  ): Promise<Mutation> {
    const c = await this.requireConversation(id),
      initial = await this.scope(token, c);
    return this.mutate(
      token,
      initial,
      submission,
      { operation: "action", id, ...action },
      id,
      async (tx, s, current) => {
        const c = current!;
        if (c.version !== action.expected_version)
          return fail(
            409,
            "version_conflict",
            "Refresh this conversation before trying again.",
          );
        if (c.state === "resolved")
          return fail(
            409,
            "conversation_resolved",
            "This conversation has been resolved.",
          );
        if (
          s.actor_role !== "member" &&
          !(action.action === "resolve" && c.assigned_to_id === s.actor_id)
        )
          return fail(403, "access_denied", "This action is unavailable.");
        let message = "";
        switch (action.action) {
          case "select_topic":
            if (!action.topic || !topics.some((t) => t.code === action.topic))
              return fail(400, "invalid_topic", "Choose an available topic.");
            c.topic = action.topic;
            if (action.topic === "urgent") {
              c.priority = "urgent_requested";
              message =
                "Open Emergency & Crisis Support now for immediate help. Your care-team request remains open; this chat is not an emergency service.";
            } else message = "Your care-team request is open.";
            break;
          case "request_urgent":
            c.priority = "urgent_requested";
            message =
              "Open Emergency & Crisis Support now for immediate help. Your care-team request remains open; this chat is not an emergency service.";
            break;
          case "request_care":
            message = "Your care-team request is open.";
            break;
          case "set_callback":
            if (typeof action.callback_requested !== "boolean")
              return fail(
                400,
                "invalid_action",
                "Choose whether you would like a callback.",
              );
            c.callback_requested = action.callback_requested;
            message = action.callback_requested
              ? "Your callback request is saved. A callback time has not been confirmed."
              : "Your callback request has been removed.";
            break;
          case "resolve":
            c.state = "resolved";
            c.automation_active = false;
            message = "This conversation has been resolved.";
            break;
        }
        if (c.state !== "staff_active" && c.state !== "resolved") {
          c.state = s.care_team_linked
            ? "awaiting_staff"
            : "awaiting_assignment";
          message += s.care_team_linked
            ? " Your assigned care team has not accepted it yet."
            : " No care team is assigned yet. An administrator must arrange an authorized assignment.";
        }
        const event = this.event(
          c,
          c.automation_active ? "automated_assistant" : "system",
          null,
          message,
          "status",
        );
        this.touch(c, event.created_at);
        await tx.event(event);
        await tx.save(c);
        return { conversation: c, event, created: true };
      },
    );
  }
  async claim(
    token: string,
    id: string,
    submission: string,
    expected: number,
  ): Promise<Mutation> {
    const c = await this.requireConversation(id),
      initial = await this.scope(token, c);
    return this.mutate(
      token,
      initial,
      submission,
      { operation: "claim", id, expected_version: expected },
      id,
      async (tx, s, current) => {
        const c = current!;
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
            "Refresh this conversation before trying again.",
          );
        const previousAssignmentRevoked =
          c.state === "staff_active" &&
          c.assigned_to_id !== null &&
          s.care_team_ids !== undefined &&
          !s.care_team_ids.includes(c.assigned_to_id);
        if (
          c.state !== "awaiting_staff" &&
          c.state !== "awaiting_assignment" &&
          !previousAssignmentRevoked
        )
          return fail(
            409,
            "claim_unavailable",
            "This request is not awaiting a care-team response.",
          );
        c.state = "staff_active";
        c.assigned_to_id = s.actor_id;
        c.automation_active = false;
        const event = this.event(
          c,
          "system",
          null,
          "An authorized care-team member has accepted this conversation. The automated assistant has paused.",
          "handover",
        );
        this.touch(c, event.created_at);
        await tx.event(event);
        await tx.save(c);
        return { conversation: c, event, created: true };
      },
    );
  }
  private async mutate(
    token: string,
    initial: Snapshot,
    submission: string,
    input: unknown,
    id: string | null,
    apply: (tx: Tx, s: Snapshot, c: Conversation | null) => Promise<Mutation>,
  ): Promise<Mutation> {
    await this.ready();
    const hash = this.vault.fingerprint(input);
    return this.store.transaction(initial.actor_id, submission, async (tx) => {
      const receipt = await tx.receipt(initial.actor_id, submission);
      if (receipt) {
        const c = await tx.get(receipt.conversation_id);
        if (!c)
          return fail(404, "not_found", "This conversation is unavailable.");
        const s = await this.scope(token, c);
        if (
          s.actor_id !== initial.actor_id ||
          s.session_id !== initial.session_id
        )
          return fail(401, "session_changed", "Please sign in again.");
        if (receipt.hash !== hash)
          return fail(
            409,
            "submission_conflict",
            "This submission identifier was already used for another action.",
          );
        return { ...receipt.response, created: false };
      }
      const c = id ? await tx.get(id) : null;
      if (id && !c)
        return fail(404, "not_found", "This conversation is unavailable.");
      const s = c ? await this.scope(token, c) : await this.member(token);
      if (
        s.actor_id !== initial.actor_id ||
        s.session_id !== initial.session_id
      )
        return fail(401, "session_changed", "Please sign in again.");
      const result = await apply(tx, s, c);
      assertSnapshot(s);
      await tx.record(s.actor_id, submission, hash, result);
      await tx.invalidate(result.conversation);
      assertSnapshot(s);
      return result;
    });
  }
  private event(
    c: Conversation,
    origin: Event["origin"],
    sender: string | null,
    body: string,
    kind: Event["kind"],
    at?: string,
  ): Event {
    const created_at =
      at ??
      new Date(
        Math.max(Date.now(), Date.parse(c.last_event_at) + 1),
      ).toISOString();
    return {
      id: randomUUID(),
      conversation_id: c.id,
      origin,
      sender_id: sender,
      body,
      kind,
      options: kind === "welcome" ? topics : [],
      created_at,
    };
  }
  private touch(c: Conversation, at: string): void {
    c.version++;
    c.updated_at = at;
    c.last_event_at = at;
  }
}
