export type Json = Record<string, unknown>;
export type Row = Record<string, unknown>;
export class Failure extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
  }
}
export const fail = (status: number, code: string, message: string): never => {
  throw new Failure(status, code, message);
};
export const uuidPattern =
  /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
export function uuid(value: unknown): string {
  if (typeof value !== "string" || !uuidPattern.test(value))
    return fail(400, "invalid_request", "Use a valid identifier.");
  return value.toLowerCase();
}
export function object(value: unknown): Json {
  if (!value || typeof value !== "object" || Array.isArray(value))
    return fail(400, "invalid_request", "Use a JSON object.");
  return value as Json;
}
export function fields(
  value: unknown,
  allowed: string[],
  required = allowed,
): Json {
  const input = object(value);
  if (
    Object.keys(input).some((key) => !allowed.includes(key)) ||
    required.some((key) => !(key in input))
  )
    return fail(400, "invalid_request", "Check the submitted fields.");
  return input;
}
export function text(value: unknown, maximum: number, minimum = 1): string {
  if (
    typeof value !== "string" ||
    value.trim().length === 0 ||
    [...value].length < minimum ||
    [...value].length > maximum ||
    /[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/u.test(
      value,
    )
  )
    return fail(400, "invalid_request", "Use bounded nonblank text.");
  return value;
}
export function boolean(value: unknown): boolean {
  if (typeof value !== "boolean")
    return fail(400, "invalid_request", "Use an explicit true or false value.");
  return value;
}
export function version(value: unknown, minimum = 1): number {
  if (
    !Number.isInteger(value) ||
    (value as number) < minimum ||
    (value as number) > 2147483646
  )
    return fail(400, "invalid_request", "Use the current version.");
  return value as number;
}
export function canonical(value: unknown): string {
  if (value === null || typeof value === "boolean" || typeof value === "string")
    return JSON.stringify(value);
  if (typeof value === "number" && Number.isSafeInteger(value))
    return JSON.stringify(value);
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`;
  const input = object(value);
  return `{${Object.keys(input)
    .sort()
    .map((key) => `${JSON.stringify(key)}:${canonical(input[key])}`)
    .join(",")}}`;
}
export interface Credentials {
  token?: string;
  cookie?: string;
  binding?: string;
}
export interface Snapshot {
  operation: string;
  nonce: string;
  actor_id: string;
  actor_role: "member" | "staff";
  session_id: string;
  checked_at: string;
  valid_until: string;
  data: Json;
  browser_binding?: string;
}
export interface Authority {
  request(
    credentials: Credentials,
    operation: string,
    payload?: Json,
    key?: string,
  ): Promise<Snapshot>;
}
export interface Context {
  credentials: Credentials;
  actor: Snapshot;
}
export function fresh(snapshot: Snapshot): void {
  const now = Date.now(),
    checked = Date.parse(snapshot.checked_at),
    until = Date.parse(snapshot.valid_until);
  if (
    !Number.isFinite(checked) ||
    !Number.isFinite(until) ||
    checked > now + 1000 ||
    until <= checked ||
    until - checked > 5000 ||
    now >= until
  )
    return fail(
      503,
      "authorization_unavailable",
      "Community authorization needs a fresh check.",
    );
}
