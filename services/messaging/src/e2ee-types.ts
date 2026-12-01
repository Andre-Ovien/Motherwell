import { createPublicKey, verify, createHash, createHmac } from "node:crypto";
import { fail, uuidPattern, type Page, type Snapshot } from "./types.js";
export const realm = "motherwell.local";
export const userId = (id: string) => `@${id.toLowerCase()}:${realm}`;
export const roomId = (id: string) => `!${id.toLowerCase()}:${realm}`;
export const devicePattern = /^[A-Za-z0-9_-]{1,64}$/;
export function accountId(user: string): string {
  const r = /^@([a-f0-9-]{36}):motherwell\.local$/.exec(user);
  if (!r || !new RegExp(uuidPattern).test(r[1]!))
    return fail(400, "invalid_identity", "Invalid encryption identity.");
  return r[1]!;
}
export interface DeviceKeys {
  user_id: string;
  device_id: string;
  algorithms: string[];
  keys: Record<string, string>;
  signatures: Record<string, Record<string, string>>;
  unsigned?: Record<string, unknown>;
}
export interface EncryptedContent {
  algorithm: "m.megolm.v1.aes-sha2";
  ciphertext: string;
  session_id: string;
  sender_key?: string;
  device_id?: string;
}
export interface CipherEvent {
  event_id: string;
  room_id: string;
  sender: string;
  type: "m.room.encrypted";
  content: EncryptedContent;
  origin_server_ts: number;
}
export interface CipherHistoryPage extends Page<CipherEvent> {
  care_providers?: Record<string, string>;
}
export interface E2eeConversation {
  id: string;
  member_id: string;
  state:
    | "bot_intake"
    | "awaiting_assignment"
    | "awaiting_staff"
    | "staff_active"
    | "resolved";
  topic: null;
  priority: "routine" | "urgent_requested";
  callback_requested: boolean;
  automation_active: false;
  version: number;
  assigned_to_id: string | null;
  created_at: string;
  updated_at: string;
  last_event_at: string;
  room_id: string;
  roster_generation: number;
  roster_fingerprint?: string;
}
export interface E2eeMutation {
  conversation: E2eeConversation;
  event: CipherEvent | null;
  created: boolean;
}
export interface E2eeContext {
  token: string;
  device: string;
  actor: Snapshot;
}
export interface Roster {
  room_id: string;
  generation: number;
  member_user_id: string;
  staff_user_id: string | null;
  devices: DeviceKeys[];
}
export type JsonObject = Record<string, unknown>;
export function object(value: unknown, max = 1000): JsonObject {
  if (
    !value ||
    typeof value !== "object" ||
    Array.isArray(value) ||
    Object.keys(value).length > max
  )
    return fail(400, "invalid_request", "Invalid encryption request.");
  return value as JsonObject;
}
export function fields(
  value: unknown,
  allowed: string[],
  required: string[] = [],
  max = 1000,
): JsonObject {
  const o = object(value, max);
  if (
    Object.keys(o).some((k) => !allowed.includes(k)) ||
    required.some((k) => !(k in o))
  )
    return fail(400, "invalid_request", "Invalid encryption request.");
  return o;
}
export function text(value: unknown, max = 200): string {
  if (typeof value !== "string" || !value.length || value.length > max)
    return fail(400, "invalid_request", "Invalid encryption request.");
  return value;
}
export function b64(value: unknown, length?: number, max = 100000): string {
  const s = text(value, max);
  if (!/^[A-Za-z0-9+/]+={0,2}$/.test(s))
    return fail(400, "invalid_key", "Invalid encrypted key or event.");
  const raw = Buffer.from(s, "base64");
  if (
    (length !== undefined && raw.length !== length) ||
    raw.toString("base64").replace(/=+$/, "") !== s.replace(/=+$/, "")
  )
    return fail(400, "invalid_key", "Invalid encrypted key or event.");
  return s;
}
export function canonical(value: unknown): string {
  if (value === null || typeof value === "boolean")
    return JSON.stringify(value);
  if (typeof value === "number") {
    if (!Number.isSafeInteger(value))
      return fail(
        400,
        "invalid_request",
        "Canonical JSON requires safe integers.",
      );
    return JSON.stringify(value);
  }
  if (typeof value === "string") {
    if (
      /[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/u.test(
        value,
      )
    )
      return fail(400, "invalid_request", "Invalid Unicode.");
    return JSON.stringify(value);
  }
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`;
  const o = object(value);
  return `{${Object.keys(o)
    .sort()
    .map((k) => `${canonical(k)}:${canonical(o[k])}`)
    .join(",")}}`;
}
export const digest = (value: unknown) =>
  createHash("sha256").update(canonical(value)).digest("hex");
export const fingerprint = (key: Buffer, value: unknown) =>
  createHmac("sha256", key).update(canonical(value)).digest("hex");
export function verifySigned(
  value: unknown,
  user: string,
  device: string,
  publicKey: string,
): void {
  const o = object(value),
    signed = { ...o };
  delete signed.signatures;
  delete signed.unsigned;
  const signatures = object(o.signatures),
    own = object(signatures[user]);
  const signature = b64(own[`ed25519:${device}`], 64);
  const key = Buffer.concat([
    Buffer.from("302a300506032b6570032100", "hex"),
    Buffer.from(b64(publicKey, 32), "base64"),
  ]);
  if (
    !verify(
      null,
      Buffer.from(canonical(signed)),
      createPublicKey({ key, format: "der", type: "spki" }),
      Buffer.from(signature, "base64"),
    )
  )
    return fail(
      400,
      "invalid_signature",
      "The encryption signature is invalid.",
    );
}
export function validateDevice(
  value: unknown,
  user: string,
  device: string,
): DeviceKeys {
  const o = fields(
    value,
    ["user_id", "device_id", "algorithms", "keys", "signatures", "unsigned"],
    ["user_id", "device_id", "algorithms", "keys", "signatures"],
  );
  if (o.user_id !== user || o.device_id !== device)
    return fail(
      403,
      "identity_mismatch",
      "Device identity does not match the current account.",
    );
  if (
    !Array.isArray(o.algorithms) ||
    o.algorithms.length > 5 ||
    !o.algorithms.includes("m.olm.v1.curve25519-aes-sha2") ||
    !o.algorithms.includes("m.megolm.v1.aes-sha2") ||
    o.algorithms.some((v) => typeof v !== "string")
  )
    return fail(
      400,
      "unsupported_algorithm",
      "Unsupported encryption algorithm.",
    );
  const keys = fields(
    o.keys,
    [`curve25519:${device}`, `ed25519:${device}`],
    [`curve25519:${device}`, `ed25519:${device}`],
  );
  b64(keys[`curve25519:${device}`], 32);
  b64(keys[`ed25519:${device}`], 32);
  const d = o as unknown as DeviceKeys;
  verifySigned(d, user, device, d.keys[`ed25519:${device}`]!);
  return d;
}
export function validateRoomCipher(
  value: unknown,
  device: DeviceKeys,
): EncryptedContent {
  const o = fields(
    value,
    ["algorithm", "ciphertext", "session_id", "sender_key", "device_id"],
    ["algorithm", "ciphertext", "session_id"],
  );
  if (
    o.algorithm !== "m.megolm.v1.aes-sha2" ||
    (o.device_id !== undefined && o.device_id !== device.device_id) ||
    (o.sender_key !== undefined &&
      o.sender_key !== device.keys[`curve25519:${device.device_id}`])
  )
    return fail(400, "invalid_ciphertext", "Invalid encrypted event.");
  b64(o.ciphertext, undefined, 100000);
  b64(o.session_id, 32, 128);
  return o as unknown as EncryptedContent;
}
export function publicConversation(c: E2eeConversation): E2eeConversation {
  const r = { ...c };
  delete r.roster_fingerprint;
  return r;
}
