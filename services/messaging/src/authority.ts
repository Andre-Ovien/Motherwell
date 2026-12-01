import {
  assertSnapshot,
  fail,
  type Authority,
  type ScopeSnapshot,
  type Snapshot,
  uuidPattern,
} from "./types.js";
const uuid = new RegExp(uuidPattern);
export class DjangoAuthority implements Authority {
  constructor(
    private readonly url: string,
    private readonly key: string,
  ) {}
  private async post(
    url: string,
    token: string,
    body: object,
  ): Promise<Response> {
    let response: Response;
    try {
      response = await fetch(url, {
        method: "POST",
        redirect: "error",
        signal: AbortSignal.timeout(3000),
        headers: {
          "Content-Type": "application/json",
          "X-Messaging-Service-Key": this.key,
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(body),
      });
    } catch {
      return fail(
        503,
        "authorization_unavailable",
        "Authorization is temporarily unavailable.",
      );
    }
    if (response.status === 401)
      return fail(401, "authentication_required", "Please sign in again.");
    if (response.status === 403)
      return fail(403, "access_denied", "This conversation is unavailable.");
    if (!response.ok)
      return fail(
        503,
        "authorization_unavailable",
        "Authorization is temporarily unavailable.",
      );
    return response;
  }
  async routeCare(token: string): Promise<void> {
    const url = new URL("../route-care/", this.url).href;
    const response = await this.post(url, token, {});
    if (response.status !== 204)
      return fail(
        503,
        "routing_unavailable",
        "Care routing is temporarily unavailable.",
      );
  }
  async authorize(
    token: string,
    operation: "member" | "scope" | "staff_list",
    memberId?: string,
    after?: string,
  ): Promise<Snapshot> {
    const s = await this.snapshot(token, {
      operation,
      ...(memberId ? { member_id: memberId } : {}),
      ...(after ? { after } : {}),
    });
    if (
      (operation === "member" &&
        (s.actor_role !== "member" || s.member_id !== s.actor_id)) ||
      (operation === "scope" && s.member_id !== memberId) ||
      (operation === "staff_list" && s.actor_role !== "staff")
    )
      return fail(
        503,
        "authorization_unavailable",
        "Authorization is temporarily unavailable.",
      );
    return s;
  }
  async authorizeScopes(
    token: string,
    members: string[],
  ): Promise<ScopeSnapshot> {
    const s = (await this.snapshot(
      token,
      { operation: "scopes", member_ids: members },
      524_288,
    )) as ScopeSnapshot;
    const requested = new Set(members);
    if (
      !s.scopes ||
      typeof s.scopes !== "object" ||
      Array.isArray(s.scopes) ||
      Object.entries(s.scopes).some(
        ([member, ids]) =>
          !requested.has(member) ||
          (s.browser_member_id !== undefined &&
            member !== s.browser_member_id) ||
          (s.actor_role === "member" && member !== s.actor_id) ||
          !Array.isArray(ids) ||
          ids.length > 100 ||
          ids.some((id) => typeof id !== "string" || !uuid.test(id)) ||
          (s.actor_role === "staff" && !ids.includes(s.actor_id)),
      )
    )
      return fail(
        503,
        "authorization_unavailable",
        "Authorization is temporarily unavailable.",
      );
    return s;
  }
  private async snapshot(
    token: string,
    body: object,
    maxBytes = 32_768,
  ): Promise<Snapshot> {
    const response = await this.post(this.url, token, body);
    const reader = response.body?.getReader();
    if (!reader)
      return fail(
        503,
        "authorization_unavailable",
        "Authorization is temporarily unavailable.",
      );
    let raw: string;
    let size = 0;
    const chunks: Uint8Array[] = [];
    try {
      while (true) {
        const part = await reader.read();
        if (part.done) break;
        size += part.value.byteLength;
        if (size > maxBytes) {
          await reader.cancel();
          return fail(
            503,
            "authorization_unavailable",
            "Authorization is temporarily unavailable.",
          );
        }
        chunks.push(part.value);
      }
      raw = Buffer.concat(chunks).toString("utf8");
    } catch {
      return fail(
        503,
        "authorization_unavailable",
        "Authorization is temporarily unavailable.",
      );
    } finally {
      reader.releaseLock();
    }
    let s: Snapshot;
    try {
      s = JSON.parse(raw) as Snapshot;
    } catch {
      return fail(
        503,
        "authorization_unavailable",
        "Authorization is temporarily unavailable.",
      );
    }
    if (
      !s ||
      !uuid.test(s.actor_id) ||
      !uuid.test(s.session_id) ||
      !["member", "staff"].includes(s.actor_role) ||
      (s.member_id !== undefined && !uuid.test(s.member_id)) ||
      (s.browser_member_id !== undefined &&
        (!uuid.test(s.browser_member_id) || s.actor_role !== "staff")) ||
      (s.care_team_ids !== undefined &&
        (!Array.isArray(s.care_team_ids) ||
          s.care_team_ids.some((v) => !uuid.test(v)))) ||
      (s.assigned_member_ids !== undefined &&
        (!Array.isArray(s.assigned_member_ids) ||
          s.assigned_member_ids.length > 100 ||
          s.assigned_member_ids.some((v) => !uuid.test(v))))
    )
      return fail(
        503,
        "authorization_unavailable",
        "Authorization is temporarily unavailable.",
      );
    assertSnapshot(s);
    return s;
  }
}
