import { createHmac } from "node:crypto";
import { equal } from "./crypto.js";
import { randomUUID } from "node:crypto";
import {
  canonical,
  fail,
  fresh,
  object,
  uuidPattern,
  type Authority,
  type Credentials,
  type Json,
  type Snapshot,
} from "./types.js";

export class DjangoCommunityAuthority implements Authority {
  constructor(
    private readonly url: string,
    private readonly key: string,
  ) {}
  async request(
    credentials: Credentials,
    operation: string,
    payload?: Json,
    key?: string,
  ): Promise<Snapshot> {
    const nonce = randomUUID();
    let response: Response;
    try {
      response = await fetch(this.url, {
        method: "POST",
        redirect: "error",
        signal: AbortSignal.timeout(4000),
        headers: {
          "Content-Type": "application/json",
          "X-Community-Service-Key": this.key,
          ...(credentials.token
            ? { Authorization: `Bearer ${credentials.token}` }
            : {}),
          ...(credentials.cookie ? { Cookie: credentials.cookie } : {}),
          ...(credentials.binding
            ? { "X-Community-Browser-Binding": credentials.binding }
            : {}),
          ...(key ? { "Idempotency-Key": key } : {}),
        },
        body: JSON.stringify({
          operation,
          nonce,
          ...(payload ? { payload } : {}),
        }),
      });
    } catch {
      return fail(
        503,
        "authorization_unavailable",
        "Community authorization is unavailable.",
      );
    }
    if (response.status === 401)
      return fail(401, "authentication_required", "Please sign in again.");
    if (response.status === 403)
      return fail(
        403,
        "access_denied",
        "Community access is unavailable for this account.",
      );
    if (response.status === 404)
      return fail(404, "not_found", "This Community record is unavailable.");
    if (response.status === 409)
      return fail(
        409,
        "version_conflict",
        "This policy changed. Refresh before trying again.",
      );
    if (response.status === 400)
      return fail(400, "invalid_request", "Check the submitted policy fields.");
    if (!response.ok)
      return fail(
        503,
        "authorization_unavailable",
        "Community authorization is unavailable.",
      );
    let raw: string;
    try {
      const reader = response.body?.getReader();
      if (!reader) throw new Error();
      const chunks: Uint8Array[] = [];
      let size = 0;
      try {
        while (true) {
          const part = await reader.read();
          if (part.done) break;
          size += part.value.byteLength;
          if (size > 131072) {
            await reader.cancel();
            throw new Error();
          }
          chunks.push(part.value);
        }
      } finally {
        reader.releaseLock();
      }
      raw = Buffer.concat(chunks).toString("utf8");
      const envelope = object(JSON.parse(raw)),
        snapshot = object(envelope.payload) as unknown as Snapshot;
      const signature = createHmac("sha256", this.key)
        .update("motherwell.community.bridge.v1\0" + canonical(snapshot))
        .digest("hex");
      if (
        typeof envelope.signature !== "string" ||
        !/^[a-f0-9]{64}$/.test(envelope.signature) ||
        !equal(signature, envelope.signature) ||
        snapshot.operation !== operation ||
        snapshot.nonce !== nonce ||
        !uuidPattern.test(snapshot.actor_id) ||
        !uuidPattern.test(snapshot.session_id) ||
        !["member", "staff"].includes(snapshot.actor_role)
      )
        throw new Error();
      object(snapshot.data);
      fresh(snapshot);
      return snapshot;
    } catch {
      return fail(
        503,
        "authorization_unavailable",
        "Community authorization could not be verified.",
      );
    }
  }
}
