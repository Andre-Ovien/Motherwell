export const topics = [
  { code: "general", label: "General support" },
  { code: "mental_health", label: "Emotional wellbeing" },
  { code: "therapist", label: "Speak with a therapist" },
  { code: "program", label: "My program" },
  { code: "urgent", label: "I need help now" },
] as const;
export type Topic = (typeof topics)[number]["code"];
export type State =
  | "bot_intake"
  | "awaiting_assignment"
  | "awaiting_staff"
  | "staff_active"
  | "resolved";
export interface Conversation {
  id: string;
  member_id: string;
  state: State;
  topic: Topic | null;
  priority: "routine" | "urgent_requested";
  callback_requested: boolean;
  automation_active: boolean;
  version: number;
  assigned_to_id: string | null;
  created_at: string;
  updated_at: string;
  last_event_at: string;
}
export interface Event {
  id: string;
  conversation_id: string;
  origin: "member" | "automated_assistant" | "system" | "staff";
  sender_id: string | null;
  body: string;
  kind: "text" | "welcome" | "handover" | "status";
  options: readonly { code: string; label: string }[];
  created_at: string;
}
export interface Mutation {
  conversation: Conversation;
  event: Event | null;
  created: boolean;
  welcome_event?: Event;
}
export interface Page<T> {
  results: T[];
  next_cursor: string | null;
}
export interface Snapshot {
  actor_id: string;
  actor_role: "member" | "staff";
  session_id: string;
  checked_at: string;
  valid_until: string;
  member_id?: string;
  care_team_linked?: boolean;
  care_team_ids?: string[];
  assigned_member_ids?: string[];
  next_after?: string | null;
  /** Fixed member scope of an internal, MFA-bound browser delegation. */
  browser_member_id?: string;
}
export interface ScopeSnapshot extends Snapshot {
  scopes: Record<string, string[]>;
}
export interface Authority {
  routeCare(token: string): Promise<void>;
  authorize(
    token: string,
    operation: "member" | "scope" | "staff_list",
    memberId?: string,
    after?: string,
  ): Promise<Snapshot>;
  authorizeScopes(token: string, members: string[]): Promise<ScopeSnapshot>;
}
export class Failure extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
  ) {
    super(message);
  }
}
export const fail = (status: number, code: string, message: string): never => {
  throw new Failure(status, code, message);
};
export const uuidPattern =
  "^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$";
export function assertSnapshot(s: Snapshot, now = Date.now()): void {
  const checked = Date.parse(s.checked_at),
    until = Date.parse(s.valid_until);
  if (
    !Number.isFinite(checked) ||
    !Number.isFinite(until) ||
    until <= now ||
    checked > now + 1000 ||
    until > checked + 5100 ||
    now - checked > 5000
  ) {
    fail(
      503,
      "authorization_unavailable",
      "Authorization is temporarily unavailable.",
    );
  }
}
