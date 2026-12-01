import {
  CareCryptoClient,
  CryptoBoundaryError,
  type RelayTransport,
  type Roster,
  type CipherEvent,
  type Json,
  type CipherPacket,
} from "./crypto-client.js";
import { BrowserEncryptedState } from "./browser-state.js";
import { messageTextWithinLimit } from "./message-text.js";
interface Session {
  access: string;
  refresh: string;
  user: { id: string; role: string; first_name: string; last_name: string };
  expires_in: number;
}
interface Descriptor {
  id: string;
  identity?: { ed25519: string; curve25519: string };
  databases?: string[];
}
interface Conversation {
  id: string;
  member_id: string;
  state: string;
  priority: string;
  callback_requested: boolean;
  version: number;
  assigned_to_id: string | null;
  updated_at: string;
  room_id: string;
  roster_generation: number;
}
interface Page<T> {
  results: T[];
  next_cursor: string | null;
}
class RequestError extends Error {
  constructor(
    readonly code: string,
    readonly status = 0,
  ) {
    super("The requested operation could not be completed.");
  }
}
const el = <T extends HTMLElement>(id: string) => {
  const value = document.getElementById(id);
  if (!value) throw new Error("Missing interface element");
  return value as T;
};
const section = (id: string, show: boolean) => {
  el(id).hidden = !show;
};
const input = (id: string) => el<HTMLInputElement>(id);
const button = (id: string) => el<HTMLButtonElement>(id);
let refreshingEpoch = -1;
let session: Session | null = null,
  challenge: string | null = null,
  epoch = 0,
  refreshing: Promise<void> | null = null,
  client: CareCryptoClient | null = null,
  localState: BrowserEncryptedState | null = null,
  descriptor: Descriptor | null = null,
  selected: Conversation | null = null,
  roster: Roster | null = null,
  ready = false,
  sendBusy = false,
  networkBusy = false,
  cryptoQueue = Promise.resolve(),
  pollBusy = false;
let renderedRosterKey: string | null = null;
const seen = new Map<
  string,
  { wire: string; body: string; sender: string; timestamp: number }
>();
function notice(id: string, text: string, error = false) {
  const p = el(id);
  p.textContent = text;
  p.classList.toggle("error", error);
  p.classList.remove("success");
}
function humanError(error: unknown): string {
  const code =
    error instanceof CryptoBoundaryError || error instanceof RequestError
      ? error.code
      : "";
  const known: Record<string, string> = {
    unverified_device:
      "Compare every current participant device before sending or reading care text.",
    identity_changed:
      "The device identity changed. Text is blocked until the change is reviewed.",
    crypto_recovery_required:
      "The saved crypto identity is missing or incompatible. Do not reset this device; use a new verified device or the recovery process.",
    storage_locked:
      "The local unlock code is incorrect, or the encrypted store cannot be opened.",
    storage_unavailable:
      "Encrypted local storage is unavailable. No reply was sent.",
    device_revoked: "This encryption device was revoked. It cannot be reused.",
    roster_changed:
      "The participant devices changed. Review the new roster before starting another send.",
    recipient_unavailable:
      "The member and care-team endpoints must be verified before sending.",
    awaiting_care_device:
      "Accept the assigned request, then verify the member device.",
    pending_message:
      "An encrypted reply is pending. Retry its exact packet or explicitly stop retrying.",
    submission_conflict:
      "This pending send differs from its saved encrypted packet. It has not been replaced.",
    version_conflict: "The request changed. Refresh it before trying again.",
    authentication_required:
      "Sign in again to continue. The encrypted local store has been kept.",
    invalid_credentials:
      "Check your staff sign-in details or authenticator code.",
    access_denied:
      "This account is not currently authorized for that care conversation.",
    staff_scope_unavailable:
      "This staff assignment list needs server pagination support.",
    rate_limited: "Please wait briefly before trying again.",
    service_unavailable:
      "The local services are unavailable. Your session and any pending encrypted reply are kept.",
    unsupported_crypto_request:
      "This crypto operation is not supported yet. Sending remains blocked.",
  };
  return (
    known[code] ??
    "This operation could not be completed. Your encrypted local data has been kept."
  );
}
async function jsonFetch<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, {
      ...options,
      credentials: "omit",
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(10000),
    });
  } catch {
    throw new RequestError("service_unavailable");
  }
  if (response.status === 204) return undefined as T;
  let data: unknown;
  try {
    data = await response.json();
  } catch {
    throw new RequestError("service_unavailable", response.status);
  }
  if (!response.ok) {
    const c =
      data && typeof data === "object" && "code" in data
        ? String(data.code)
        : response.status === 401
          ? "invalid_credentials"
          : "service_unavailable";
    throw new RequestError(c, response.status);
  }
  return data as T;
}
const auth = <T>(path: string, body: Json, access?: string) =>
  jsonFetch<T>(`/auth/${path}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(access ? { Authorization: `Bearer ${access}` } : {}),
    },
    body: JSON.stringify(body),
  });
async function refreshSession(expected: number) {
  const current = session;
  if (!current || expected !== epoch)
    throw new RequestError("authentication_required", 401);
  if (refreshing && refreshingEpoch === expected) return refreshing;
  refreshingEpoch = expected;
  refreshing = (async () => {
    try {
      const next = await auth<Session>("refresh", { refresh: current.refresh });
      if (
        expected !== epoch ||
        !session ||
        session.user.id !== current.user.id ||
        next.user.id !== current.user.id
      )
        throw new RequestError("authentication_required", 401);
      session = next;
    } catch (error) {
      if (
        expected === epoch &&
        session?.user.id === current.user.id &&
        error instanceof RequestError &&
        error.status === 401
      ) {
        lockLocal();
        notice(
          "auth-status",
          "Your session expired. Sign in to unlock the same encrypted device.",
          true,
        );
      }
      throw error;
    } finally {
      if (refreshingEpoch === expected) refreshing = null;
    }
  })();
  return refreshing;
}
function transport(
  expected: number,
  actor: string,
  device: string,
): RelayTransport {
  const check = () => {
    if (expected !== epoch || !session || session.user.id !== actor)
      throw new RequestError("authentication_required", 401);
  };
  return {
    async request<T>(method: string, path: string, body?: Json): Promise<T> {
      check();
      const run = async () => {
        check();
        const access = session!.access;
        const value = await jsonFetch<T>(`/relay${path}`, {
          method,
          headers: {
            Authorization: `Bearer ${access}`,
            "X-MotherWell-Device-ID": device,
            ...(body ? { "Content-Type": "application/json" } : {}),
          },
          ...(body ? { body: JSON.stringify(body) } : {}),
        });
        check();
        return value;
      };
      try {
        return await run();
      } catch (error) {
        check();
        if (error instanceof RequestError && error.status === 401) {
          await refreshSession(expected);
          check();
          return await run();
        }
        throw error;
      }
    },
  };
}
function uiCurrent(
  expected: number,
  owner: CareCryptoClient,
  cid?: string,
): boolean {
  return (
    expected === epoch && client === owner && (!cid || selected?.id === cid)
  );
}
function enqueue<T>(work: () => Promise<T>): Promise<T> {
  const run = cryptoQueue.then(work);
  cryptoQueue = run.then(
    () => undefined,
    () => undefined,
  );
  return run;
}
function publicDescriptor(actor: string): Descriptor {
  const saved = localStorage.getItem(`motherwell-care-device:${actor}`);
  if (saved) {
    try {
      const v = JSON.parse(saved) as Descriptor;
      if (
        !/^[A-Za-z0-9_-]{1,64}$/.test(v.id) ||
        (v.identity && (!v.identity.ed25519 || !v.identity.curve25519))
      )
        throw new Error();
      return v;
    } catch {
      throw new CryptoBoundaryError("crypto_recovery_required");
    }
  }
  const v = { id: crypto.randomUUID() };
  localStorage.setItem(`motherwell-care-device:${actor}`, JSON.stringify(v));
  return v;
}
function storeDescriptor(actor: string, value: Descriptor) {
  localStorage.setItem(
    `motherwell-care-device:${actor}`,
    JSON.stringify(value),
  );
}
function lockLocal() {
  epoch++;
  client?.close();
  client = null;
  session = null;
  challenge = null;
  localState = null;
  descriptor = null;
  selected = null;
  roster = null;
  ready = false;
  seen.clear();
  renderedRosterKey = null;
  input("password").value = "";
  input("mfa-code").value = "";
  input("unlock-code").value = "";
  el<HTMLTextAreaElement>("message-input").value = "";
  el("message-list").replaceChildren();
  el("peer-devices").replaceChildren();
  section("workspace", false);
  section("unlock-view", false);
  section("sign-in-view", true);
  section("sign-in-form", true);
  section("mfa-form", false);
  section("sign-out", false);
}
function lockEndpoint() {
  if (!session) return;
  epoch++;
  client?.close();
  client = null;
  localState = null;
  selected = null;
  roster = null;
  ready = false;
  sendBusy = false;
  pollBusy = false;
  networkBusy = false;
  seen.clear();
  renderedRosterKey = null;
  input("unlock-code").value = "";
  input("unlock-code").type = "password";
  button("reveal-unlock").textContent = "Show code";
  button("new-unlock").disabled = !!descriptor?.identity;
  el<HTMLTextAreaElement>("message-input").value = "";
  el("message-list").replaceChildren();
  el("peer-devices").replaceChildren();
  section("workspace", false);
  section("sign-in-view", false);
  section("unlock-view", true);
  notice(
    "unlock-status",
    "Care inbox locked. Re-enter the local unlock code. Typed drafts were cleared; staged encrypted retries were kept.",
  );
}
async function acceptSession(next: Session) {
  if (!next.user || !["care", "clinical", "admin"].includes(next.user.role))
    throw new RequestError("access_denied", 403);
  epoch++;
  session = next;
  challenge = null;
  descriptor = publicDescriptor(next.user.id);
  section("sign-in-view", false);
  section("unlock-view", true);
  section("sign-out", true);
  el("device-status").textContent = descriptor.identity
    ? "This account has a saved device identity. Use its existing local unlock code."
    : "This is a new encryption endpoint. Create and safely keep a local unlock code; member verification will be required.";
  button("new-unlock").disabled = !!descriptor.identity;
  notice("unlock-status", "");
}
el<HTMLFormElement>("sign-in-form").addEventListener("submit", (event) => {
  event.preventDefault();
  if (networkBusy) return;
  networkBusy = true;
  const email = input("email").value.trim(),
    password = input("password").value;
  void (async () => {
    try {
      notice("auth-status", "Checking staff sign-in…");
      const result = await auth<Json>("login", { email, password });
      input("password").value = "";
      if (result.mfa_required !== true || typeof result.challenge !== "string")
        throw new RequestError("access_denied", 403);
      challenge = result.challenge;
      section("sign-in-form", false);
      section("mfa-form", true);
      input("mfa-code").focus();
      notice("auth-status", "Enter the code from your staff authenticator.");
    } catch (error) {
      input("password").value = "";
      notice("auth-status", humanError(error), true);
    } finally {
      networkBusy = false;
    }
  })();
});
el<HTMLFormElement>("mfa-form").addEventListener("submit", (event) => {
  event.preventDefault();
  if (networkBusy || !challenge) return;
  networkBusy = true;
  const current = challenge,
    expected = epoch,
    code = input("mfa-code").value;
  void (async () => {
    try {
      const next = await auth<Session>("mfa", { challenge: current, code });
      if (expected !== epoch || challenge !== current) return;
      input("mfa-code").value = "";
      await acceptSession(next);
    } catch (error) {
      input("mfa-code").value = "";
      notice("auth-status", humanError(error), true);
    } finally {
      networkBusy = false;
    }
  })();
});
button("cancel-mfa").addEventListener("click", () => {
  challenge = null;
  input("mfa-code").value = "";
  section("sign-in-form", true);
  section("mfa-form", false);
  notice("auth-status", "");
});
button("new-unlock").addEventListener("click", () => {
  if (descriptor?.identity) return;
  input("unlock-code").value = BrowserEncryptedState.newUnlockSecret();
  notice(
    "unlock-status",
    "Keep a copy of this code offline before continuing.",
  );
});
button("reveal-unlock").addEventListener("click", () => {
  const field = input("unlock-code");
  field.type = field.type === "password" ? "text" : "password";
  button("reveal-unlock").textContent =
    field.type === "password" ? "Show code" : "Hide code";
});
button("copy-unlock").addEventListener("click", () => {
  const value = input("unlock-code").value;
  if (value)
    void navigator.clipboard.writeText(value).then(
      () => notice("unlock-status", "Unlock code copied. Keep it offline."),
      () =>
        notice(
          "unlock-status",
          "Copy is unavailable; select and copy the code directly.",
          true,
        ),
    );
});
el<HTMLFormElement>("unlock-form").addEventListener("submit", (event) => {
  event.preventDefault();
  if (networkBusy || !session || !descriptor) return;
  networkBusy = true;
  const expected = epoch,
    current = session,
    identity = descriptor,
    secret = input("unlock-code").value;
  void enqueue(async () => {
    let opened: CareCryptoClient | undefined;
    try {
      if (expected !== epoch) return;
      notice("unlock-status", "Opening encrypted endpoint storage…");
      const state = await BrowserEncryptedState.open(
        current.user.id,
        identity.id,
        secret,
      );
      if (expected !== epoch) return;
      if (identity.identity && !(await state.load()))
        throw new CryptoBoundaryError("crypto_recovery_required");
      const names = await indexedDB.databases?.();
      if (expected !== epoch) return;
      if (
        identity.databases &&
        names &&
        identity.databases.some((name) => !names.some((db) => db.name === name))
      )
        throw new CryptoBoundaryError("crypto_recovery_required");
      const before = new Set(names?.map((db) => db.name));
      opened = await CareCryptoClient.open({
        actorId: current.user.id,
        deviceId: identity.id,
        storeName: `motherwell-care-crypto-${current.user.id}-${identity.id}`,
        unlockSecret: secret,
        storage: state,
        transport: transport(expected, current.user.id, identity.id),
        ...(identity.identity ? { expectedIdentity: identity.identity } : {}),
      });
      if (expected !== epoch) throw new RequestError("authentication_required");
      const after = await indexedDB.databases?.();
      if (expected !== epoch) throw new RequestError("authentication_required");
      const next: Descriptor = {
        ...identity,
        identity: opened.identity.identityKeys,
        databases:
          identity.databases ??
          after
            ?.map((db) => db.name)
            .filter((name): name is string => !!name && !before.has(name)) ??
          [],
      };
      storeDescriptor(current.user.id, next);
      const remote = await opened.transport.request<Json>("GET", "/identity");
      if (expected !== epoch) throw new RequestError("authentication_required");
      if (remote.actor_role !== "staff" || remote.actor_id !== current.user.id)
        throw new RequestError("access_denied", 403);
      await opened.flush();
      if (expected !== epoch) throw new RequestError("authentication_required");
      await opened.sync();
      if (expected !== epoch) throw new RequestError("authentication_required");
      client = opened;
      opened = undefined;
      descriptor = next;
      localState = state;
      input("unlock-code").value = "";
      section("unlock-view", false);
      section("workspace", true);
      el("signed-in-name").textContent =
        [current.user.first_name, current.user.last_name]
          .filter(Boolean)
          .join(" ") || "Care-team endpoint";
      el("own-device").textContent = client.identity.deviceId;
      el("own-fingerprint").textContent =
        client.identity.identityKeys.ed25519.match(/.{1,4}/g)?.join(" ") ??
        client.identity.identityKeys.ed25519;
      await refreshInbox();
    } catch (error) {
      opened?.close();
      if (expected === epoch) notice("unlock-status", humanError(error), true);
    } finally {
      if (expected === epoch) networkBusy = false;
    }
  });
});
button("sign-out").addEventListener("click", () => {
  const current = session;
  lockLocal();
  if (current)
    void auth("logout", {}, current.access).catch(() =>
      notice(
        "auth-status",
        "This client is locked. Server sign-out could not be confirmed; no credentials remain in this page.",
        true,
      ),
    );
});
button("copy-fingerprint").addEventListener("click", () => {
  if (client)
    void navigator.clipboard
      .writeText(client.identity.identityKeys.ed25519)
      .then(
        () =>
          notice(
            "trust-status",
            "Your fingerprint was copied. Compare it directly with the member.",
          ),
        () =>
          notice(
            "trust-status",
            "Copy is unavailable; select your fingerprint directly.",
            true,
          ),
      );
});
const stateLabel = (state: string) =>
  ({
    awaiting_staff: "Awaiting care response",
    awaiting_assignment: "Awaiting assignment",
    staff_active: "Care conversation",
    resolved: "Resolved",
    bot_intake: "Local intake",
  })[state] ?? "Care request";
async function refreshInbox() {
  if (!client) return;
  const current = client,
    expected = epoch;
  notice("inbox-status", "Loading assigned requests…");
  try {
    const page = await current.transport.request<Page<Conversation>>(
      "GET",
      "/conversations?limit=50",
    );
    if (current !== client || expected !== epoch) return;
    const rows = page.results.filter((c) => c.state !== "bot_intake");
    const target = el("inbox-list");
    target.replaceChildren();
    if (!rows.length) {
      const p = document.createElement("p");
      p.className = "muted small";
      p.textContent = "No assigned care requests yet.";
      target.append(p);
    }
    for (const c of rows) {
      const b = document.createElement("button");
      b.className = `inbox-item${selected?.id === c.id ? " selected" : ""}`;
      const title = document.createElement("strong");
      title.textContent = `Member ${c.member_id.slice(0, 8)}`;
      const status = document.createElement("span");
      status.className = "meta";
      status.textContent = stateLabel(c.state);
      b.append(title, status);
      if (c.priority === "urgent_requested") {
        const flag = document.createElement("span");
        flag.className = "badge urgent";
        flag.textContent = "Member requested urgent help";
        b.append(flag);
      }
      if (c.callback_requested) {
        const flag = document.createElement("span");
        flag.className = "badge";
        flag.textContent = "Callback requested";
        b.append(flag);
      }
      b.addEventListener(
        "click",
        () => void enqueue(() => openConversation(c.id)),
      );
      target.append(b);
    }
    notice(
      "inbox-status",
      page.next_cursor
        ? "More requests are available beyond this page. Current utility displays the first page."
        : "",
    );
  } catch (error) {
    notice("inbox-status", humanError(error), true);
  }
}
button("refresh-inbox").addEventListener("click", () => void refreshInbox());
async function openConversation(id: string) {
  if (!client) return;
  const owner = client,
    expected = epoch;
  if (selected?.id !== id) el<HTMLTextAreaElement>("message-input").value = "";
  ready = false;
  roster = null;
  seen.clear();
  renderedRosterKey = null;
  el("message-list").replaceChildren();
  button("send-message").disabled = true;
  el<HTMLTextAreaElement>("message-input").disabled = true;
  try {
    const value = await owner.transport.request<Conversation>(
      "GET",
      `/conversations/${id}`,
    );
    if (expected !== epoch || owner !== client) return;
    selected = value;
    el("conversation-title").textContent =
      `Member ${value.member_id.slice(0, 8)}`;
    el("conversation-state").textContent = stateLabel(value.state);
    button("claim-request").hidden = ![
      "awaiting_staff",
      "awaiting_assignment",
    ].includes(value.state);
    if (value.assigned_to_id !== session?.user.id) {
      notice(
        "conversation-notice",
        "Accept this currently assigned request before receiving participant keys. No clinical message text is available here yet.",
      );
      el("peer-devices").replaceChildren();
      notice("send-state", "Not accepted by this care endpoint.");
      return;
    }
    await refreshConversation();
    if (uiCurrent(expected, owner, id)) void refreshInbox();
  } catch (error) {
    if (expected === epoch && owner === client)
      notice("conversation-notice", humanError(error), true);
  }
}
button("claim-request").addEventListener("click", () => {
  if (!client || !selected) return;
  const owner = client,
    expected = epoch,
    cid = selected.id,
    version = selected.version;
  void enqueue(async () => {
    if (!uiCurrent(expected, owner, cid)) return;
    try {
      const value = await owner.transport.request<{
        conversation: Conversation;
      }>("POST", `/conversations/${cid}/claim`, {
        submission_id: crypto.randomUUID(),
        expected_version: version,
      });
      if (!uiCurrent(expected, owner, cid)) return;
      selected = value.conversation;
      button("claim-request").hidden = true;
      await refreshConversation();
      if (uiCurrent(expected, owner, cid)) await refreshInbox();
    } catch (error) {
      if (!uiCurrent(expected, owner, cid)) return;
      notice("conversation-notice", humanError(error), true);
      if (error instanceof RequestError && error.code === "version_conflict")
        await openConversation(cid);
    }
  });
});
async function renderPeerDevices(current: Roster) {
  if (!client || !localState) return;
  const owner = client,
    expected = epoch,
    cid = selected?.id;
  const saved = await localState.load();
  if (!uiCurrent(expected, owner, cid)) return;
  const key = JSON.stringify({
    room: current.room_id,
    generation: current.generation,
    pins: saved?.pins ?? {},
  });
  if (renderedRosterKey === key) return;
  renderedRosterKey = key;
  const container = el("peer-devices");
  container.replaceChildren();
  for (const d of current.devices) {
    if (
      d.user_id === client.identity.userId &&
      d.device_id === client.identity.deviceId
    )
      continue;
    const card = document.createElement("section");
    card.className = "peer-card";
    const title = document.createElement("h3");
    title.textContent =
      d.user_id === current.member_user_id
        ? "Member device"
        : "Your other device";
    const id = document.createElement("p");
    id.className = "mono small muted";
    id.textContent = d.device_id;
    card.append(title, id);
    const pin = saved?.pins[`${d.user_id}|${d.device_id}`],
      ed = d.keys[`ed25519:${d.device_id}`];
    if (
      pin?.ed25519 === ed &&
      pin?.curve25519 === d.keys[`curve25519:${d.device_id}`]
    ) {
      const p = document.createElement("p");
      p.className = "badge";
      p.textContent = "Fingerprint compared";
      card.append(p);
    } else {
      const label = document.createElement("label");
      label.textContent = "Fingerprint from the other endpoint";
      const field = document.createElement("input");
      field.type = "text";
      field.autocomplete = "off";
      field.spellcheck = false;
      field.placeholder =
        "Compare directly; do not copy from a server directory";
      label.append(field);
      const checkLabel = document.createElement("label");
      checkLabel.className = "check-row";
      const check = document.createElement("input");
      check.type = "checkbox";
      const note = document.createElement("span");
      note.textContent =
        "I compared this fingerprint through a trusted channel.";
      checkLabel.append(check, note);
      const verify = document.createElement("button");
      verify.className = "quiet";
      verify.textContent = "Verify this device";
      verify.disabled = true;
      const update = () => {
        verify.disabled = !check.checked || !field.value.trim();
      };
      field.addEventListener("input", update);
      check.addEventListener("change", update);
      verify.addEventListener(
        "click",
        () =>
          void enqueue(async () => {
            if (
              !client ||
              !selected ||
              !check.checked ||
              !uiCurrent(expected, owner, cid)
            )
              return;
            try {
              await owner.verifyFingerprint(
                d.user_id,
                d.device_id,
                field.value.replace(/\s+/g, ""),
              );
              if (uiCurrent(expected, owner, cid)) {
                renderedRosterKey = null;
                await refreshConversation();
              }
            } catch (error) {
              if (uiCurrent(expected, owner, cid))
                notice("trust-status", humanError(error), true);
            }
          }),
      );
      card.append(label, checkLabel, verify);
    }
    container.append(card);
  }
}
async function refreshConversation() {
  if (!client || !selected || selected.assigned_to_id !== session?.user.id)
    return;
  const current = client,
    expected = epoch,
    cid = selected.id;
  const check = () => uiCurrent(expected, current, cid);
  ready = false;
  button("send-message").disabled = true;
  try {
    const metadata = await current.transport.request<Conversation>(
      "GET",
      `/conversations/${cid}`,
    );
    if (!check()) return;
    const currentRoster = await current.transport.request<Roster>(
      "GET",
      `/conversations/${cid}/roster`,
    );
    if (!check()) return;
    if (
      selected.member_id !== metadata.member_id ||
      currentRoster.member_user_id !==
        `@${metadata.member_id.toLowerCase()}:motherwell.local`
    )
      throw new CryptoBoundaryError("identity_changed");
    selected = metadata;
    roster = currentRoster;
    await current.sync();
    if (!check()) return;
    await current.discover(cid, currentRoster);
    if (!check()) return;
    await renderPeerDevices(currentRoster);
    if (!check()) return;
    try {
      await current.prepare(cid, currentRoster);
      if (!check()) return;
      ready = metadata.state !== "resolved";
      notice(
        "conversation-notice",
        ready
          ? "Verified endpoints. Replies are encrypted locally before they leave this browser."
          : "This conversation has been resolved.",
      );
      notice("trust-status", ready ? "Current device roster verified." : "");
    } catch (error) {
      if (!check()) return;
      notice("conversation-notice", humanError(error), true);
      notice(
        "trust-status",
        "New or changed devices remain blocked until a trusted comparison.",
      );
    }
    await current.sync();
    if (!check()) return;
    await renderHistory(cid);
    if (!check()) return;
    const pending = await current.pendingPacket(cid);
    if (!check()) return;
    button("discard-pending").hidden = !pending;
    button("send-message").textContent = pending
      ? "Retry encrypted reply"
      : "Send encrypted reply";
    button("send-message").disabled = !ready || sendBusy;
    el<HTMLTextAreaElement>("message-input").disabled = !ready || !!pending;
    el<HTMLTextAreaElement>("message-input").placeholder = ready
      ? "Write a private care-team reply"
      : "Verify the member device before replying";
    notice(
      "send-state",
      pending
        ? "Exact encrypted packet saved locally; no new encryption on retry."
        : ready
          ? "Only verified participant endpoints can decrypt."
          : "Sending is blocked.",
    );
  } catch (error) {
    if (!check()) return;
    ready = false;
    if (error instanceof RequestError && [401, 403].includes(error.status)) {
      seen.clear();
      el("message-list").replaceChildren();
    }
    notice("conversation-notice", humanError(error), true);
  }
}
async function renderHistory(cid: string) {
  if (!client) return;
  const current = client,
    expected = epoch,
    check = () => uiCurrent(expected, current, cid);
  let cursor: string | null = null,
    pages = 0;
  const rows: CipherEvent[] = [];
  do {
    const page: Page<CipherEvent> = await current.transport.request<
      Page<CipherEvent>
    >(
      "GET",
      `/conversations/${cid}/events?limit=50${cursor ? `&cursor=${encodeURIComponent(cursor)}` : ""}`,
    );
    if (!check()) return;
    rows.push(...page.results);
    cursor = page.next_cursor;
  } while (cursor && ++pages < 20);
  const fragment = document.createDocumentFragment();
  for (const event of rows) {
    if (!check()) return;
    const wire = JSON.stringify(event),
      cached = seen.get(event.event_id);
    if (cached && cached.wire !== wire)
      throw new CryptoBoundaryError("identity_changed");
    const node = document.createElement("article");
    node.className = `message${event.sender === current.identity.userId ? " outgoing" : ""}`;
    const bubble = document.createElement("p");
    bubble.className = "bubble";
    const meta = document.createElement("span");
    meta.className = "message-meta";
    try {
      let clear = cached;
      if (!clear) {
        const message = await current.decrypt(event);
        if (!check()) return;
        const content = message.content as Json | undefined;
        if (
          message.type !== "m.room.message" ||
          !content ||
          content.msgtype !== "m.text" ||
          !messageTextWithinLimit(content.body)
        )
          throw new CryptoBoundaryError("unsupported_crypto_request");
        clear = {
          wire,
          body: content.body,
          sender: event.sender,
          timestamp: event.origin_server_ts,
        };
        seen.set(event.event_id, clear);
      }
      if (!check()) return;
      bubble.textContent = clear.body;
      meta.textContent = `${event.sender === current.identity.userId ? "You" : "Member"} · ${new Date(event.origin_server_ts).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`;
    } catch {
      if (!check()) return;
      node.classList.add("locked");
      bubble.textContent =
        "Encrypted message — verify the sender device to read it.";
      meta.textContent =
        "Content is not displayed without verified decryption.";
    }
    node.append(bubble, meta);
    fragment.append(node);
  }
  if (!check()) return;
  if (!rows.length) {
    const p = document.createElement("p");
    p.className = "muted small";
    p.textContent = "No encrypted messages in this conversation yet.";
    fragment.append(p);
  }
  const target = el("message-list");
  target.replaceChildren(fragment);
  target.scrollTop = target.scrollHeight;
}
el<HTMLFormElement>("message-form").addEventListener("submit", (event) => {
  event.preventDefault();
  if (sendBusy || !ready || !client || !selected || !roster) return;
  const current = client,
    expected = epoch,
    cid = selected.id,
    currentGeneration = roster.generation,
    draft = el<HTMLTextAreaElement>("message-input").value,
    check = () => uiCurrent(expected, current, cid);
  sendBusy = true;
  button("send-message").disabled = true;
  void enqueue(async () => {
    try {
      if (!check() || !ready) return;
      const pending = await current.pendingPacket(cid);
      if (!check()) return;
      if (!pending && !draft.trim()) return;
      if (!pending && !messageTextWithinLimit(draft)) {
        notice("send-state", "Use 4,000 characters or fewer.", true);
        return;
      }
      const latest = await current.transport.request<Roster>(
        "GET",
        `/conversations/${cid}/roster`,
      );
      if (!check()) return;
      if (latest.generation !== currentGeneration) {
        ready = false;
        throw new CryptoBoundaryError("roster_changed");
      }
      const packet: CipherPacket =
        pending ??
        (await current.encryptAndStage(cid, latest, crypto.randomUUID(), {
          msgtype: "m.text",
          body: draft,
        }));
      if (!check()) return;
      notice("send-state", "Sending the saved encrypted packet…");
      await current.transport.request(
        "POST",
        `/conversations/${cid}/events`,
        packet as unknown as Json,
      );
      if (!check()) return;
      await current.acknowledge(packet.submission_id);
      if (!check()) return;
      el<HTMLTextAreaElement>("message-input").value = "";
      await refreshConversation();
      if (check()) await refreshInbox();
    } catch (error) {
      if (!check()) return;
      notice("conversation-notice", humanError(error), true);
      const code =
        error instanceof CryptoBoundaryError || error instanceof RequestError
          ? error.code
          : "";
      if (["roster_changed", "access_denied", "device_revoked"].includes(code))
        ready = false;
      const pending = await current.pendingPacket(cid);
      if (!check()) return;
      button("discard-pending").hidden = !pending;
      notice(
        "send-state",
        "Pending encrypted content stays on this endpoint. Retry preserves the exact packet.",
      );
    } finally {
      if (check()) {
        sendBusy = false;
        button("send-message").disabled = !ready;
      }
    }
  });
});
button("discard-pending").addEventListener("click", () => {
  if (!client || !selected) return;
  const owner = client,
    expected = epoch,
    cid = selected.id;
  void enqueue(async () => {
    try {
      if (!uiCurrent(expected, owner, cid)) return;
      const pending = await owner.pendingPacket(cid);
      if (!uiCurrent(expected, owner, cid) || !pending) return;
      if (
        !window.confirm(
          "Stop retrying this pending encrypted reply? This does not undo a message the server may already have accepted.",
        )
      )
        return;
      if (!uiCurrent(expected, owner, cid)) return;
      await owner.discardPending(pending.submission_id);
      if (!uiCurrent(expected, owner, cid)) return;
      notice(
        "send-state",
        "Stopped local retries. No delivery status was invented.",
      );
      await refreshConversation();
    } catch (error) {
      if (uiCurrent(expected, owner, cid))
        notice("send-state", humanError(error), true);
    }
  });
});
setInterval(() => {
  if (!client || pollBusy || document.hidden) return;
  pollBusy = true;
  void enqueue(async () => {
    try {
      await refreshInbox();
      if (selected) await refreshConversation();
      else {
        await client?.sync();
        await client?.flush();
      }
    } catch (error) {
      if (client) notice("inbox-status", humanError(error), true);
    }
  }).finally(() => {
    pollBusy = false;
  });
}, 5000);
document.addEventListener("visibilitychange", () => {
  if (document.hidden && session) lockEndpoint();
});
window.addEventListener("pagehide", () => lockLocal());
