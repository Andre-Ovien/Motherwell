import { CareCryptoClient, CryptoBoundaryError, type CipherEvent, type CipherPacket, type Json, type RelayTransport, type Roster, type ConversationDeviceProofs } from "./crypto-client.js";
import { recalledSecret, rememberSecret } from "./trusted-browser.js";
import { BrowserEncryptedState } from "./browser-state.js";
import { messageTextWithinLimit } from "./message-text.js";
import { nextMemberProofCheck, type MemberProofCheck } from "./member-proof-retry.js";

interface Bootstrap { actor_id: string; member_id: string; browser_binding: string; relay_base: string }
interface Descriptor { id: string; identity?: { ed25519: string; curve25519: string }; databases?: string[] }
interface Conversation { id: string; member_id: string; assigned_to_id: string | null; state: string; version: number; roster_generation: number }
interface Page<T> { results: T[]; next_cursor: string | null }
class PanelError extends Error { constructor(readonly code: string) { super("Encrypted messaging needs attention."); } }
const target = document.querySelector<HTMLElement>(".dashboard-message-panel[data-bootstrap-url]");
if (target) void mount(target);

async function mount(panel: HTMLElement) {
  const get = <T extends HTMLElement>(id: string) => {
    const value = panel.querySelector<T>(`#${id}`);
    if (!value) throw new PanelError("interface_unavailable");
    return value;
  };
  const input = (id: string) => get<HTMLInputElement>(id);
  const button = (id: string) => get<HTMLButtonElement>(id);
  const send = button("e2ee-send");
  const draft = get<HTMLTextAreaElement>("e2ee-draft");
  const status = get("e2ee-status");
  const messages = get("e2ee-message-list");
  const historyItems = get("chat-history-items");
  const activeConversation = get("care-active-conversation");
  const providerPanel = get("care-team-history"), providerList = get("care-history-providers");
  const moreProviders = button("care-history-more-providers");
  const historyThread = get("care-history-thread"), archiveMessages = get("care-history-messages");
  const historyTitle = get("care-history-provider"), sharedList = get("care-history-list");
  const sharedStatus = get("care-history-status"), older = button("care-history-older");
  type Provider = {id: string; name: string; last_at: string};
  type HistoryEntry = {id: string; member: boolean; at: string; body: string};
  let providers: Provider[] = [], providerCursor: string | null = null;
  let providerRead = 0, nextProviderCheck = 0;
  let historyProvider: Provider | null = null, before: string | null = null, historyRead = 0;
  let activeScroll: {offset: number; atEnd: boolean} | null = null;
  const stored = new Set<string>();
  let recording = false;
  let archiveCursor: string | null = null, catchingUp = false;
  const historyDate = new Intl.DateTimeFormat(undefined, {year: "numeric", month: "short", day: "numeric"});
  const historyTime = new Intl.DateTimeFormat(undefined, {dateStyle: "medium", timeStyle: "short"});

  function renderHistoryProviders() {
    const listed = providers.filter(provider => provider.id !== (selected?.assigned_to_id ?? originalActor));
    providerPanel.hidden = !listed.length && !providerCursor;
    moreProviders.hidden = !providerCursor;
    const focusedProvider = document.activeElement instanceof HTMLButtonElement ? document.activeElement.dataset.provider : undefined;
    const fragment = document.createDocumentFragment();
    for (const provider of listed) {
      const item = document.createElement("li"), control = document.createElement("button");
      control.type = "button";
      control.className = "care-history-provider";
      control.dataset.provider = provider.id;
      if (historyProvider?.id === provider.id) control.setAttribute("aria-current", "true");
      const name = document.createElement("span"), date = document.createElement("time");
      name.textContent = provider.name;
      date.dateTime = provider.last_at;
      date.textContent = historyDate.format(new Date(provider.last_at));
      control.append(name, date); item.append(control); fragment.append(item);
    }
    providerList.replaceChildren(fragment);
    if (focusedProvider) providerList.querySelector<HTMLButtonElement>(`[data-provider="${CSS.escape(focusedProvider)}"]`)?.focus();
  }
  async function readHistoryProviders(earlier = false) {
    if (earlier ? !providerCursor : Date.now() < nextProviderCheck) return;
    nextProviderCheck = Date.now() + 30_000;
    const version = ++providerRead, expected = epoch;
    const url = new URL(panel.dataset.historyUrl!, location.href);
    url.searchParams.set("view", "providers");
    if (earlier && providerCursor) url.searchParams.set("before", providerCursor);
    moreProviders.disabled = true;
    try {
      const data = await json<{providers: Provider[]; before: string | null}>(url.href,
        {headers: {"X-MotherWell-Browser-Binding": originalBinding, "X-MotherWell-Background-Poll": "1"}});
      if (!current(expected) || providerRead !== version) return;
      const merged = new Map((earlier ? providers : []).map(provider => [provider.id, provider]));
      for (const provider of data.providers) merged.set(provider.id, provider);
      providers = [...merged.values()];
      providerCursor = data.before;
      nextProviderCheck = Number.POSITIVE_INFINITY;
      renderHistoryProviders();
    } catch { /* Leave the last confirmed list available and retry on a later poll. */ }
    finally { if (providerRead === version) moreProviders.disabled = false; }
  }
  function closeCareHistory(restoreFocus = false) {
    const previous = historyProvider;
    historyProvider = null; ++historyRead; before = null;
    historyThread.hidden = true; activeConversation.hidden = false;
    if (activeScroll) messages.scrollTop = activeScroll.atEnd ? messages.scrollHeight : activeScroll.offset;
    activeScroll = null;
    historyTitle.textContent = ""; sharedList.replaceChildren(); sharedStatus.textContent = "";
    older.hidden = true; older.disabled = false;
    if (previous) renderHistoryProviders();
    if (restoreFocus && previous) providerList.querySelector<HTMLButtonElement>(`[data-provider="${CSS.escape(previous.id)}"]`)?.focus();
  }
  async function readCareHistory(earlier = false) {
    const provider = historyProvider;
    if (!provider || (earlier && (!before || older.disabled))) return;
    const version = ++historyRead, expected = epoch;
    const url = new URL(panel.dataset.historyUrl!, location.href);
    url.searchParams.set("provider", provider.id);
    if (earlier && before) url.searchParams.set("before", before);
    older.disabled = true;
    try {
      const data = await json<{entries: HistoryEntry[]; before: string | null}>(url.href,
        {headers: {"X-MotherWell-Browser-Binding": originalBinding}});
      if (!current(expected) || historyRead !== version) return;
      const fragment = document.createDocumentFragment();
      for (const entry of [...data.entries].reverse()) {
        const row = document.createElement("article"), body = document.createElement("p"), label = document.createElement("span");
        row.className = entry.member ? "e2ee-message" : "e2ee-message e2ee-message--outgoing";
        body.className = "e2ee-message-text"; body.textContent = entry.body;
        label.className = "e2ee-message-meta";
        label.textContent = (entry.member ? "Member" : provider.name) + " · " + historyTime.format(new Date(entry.at));
        row.append(body, label); fragment.append(row);
      }
      const oldHeight = archiveMessages.scrollHeight, oldOffset = archiveMessages.scrollTop;
      if (earlier) sharedList.prepend(fragment);
      else sharedList.replaceChildren(fragment);
      before = data.before; older.hidden = !before;
      sharedStatus.textContent = sharedList.childElementCount ? "" : "No saved messages yet.";
      archiveMessages.scrollTop = earlier ? oldOffset + archiveMessages.scrollHeight - oldHeight : archiveMessages.scrollHeight;
    } catch {
      if (historyRead === version && current(expected)) sharedStatus.textContent = "History couldn’t load. Select the provider to try again.";
    } finally { if (historyRead === version) older.disabled = false; }
  }
  providerList.addEventListener("click", event => {
    const control = event.target instanceof Element ? event.target.closest<HTMLButtonElement>("button[data-provider]") : null;
    const provider = providers.find(item => item.id === control?.dataset.provider);
    if (!provider || provider.id === (selected?.assigned_to_id ?? originalActor)) return;
    if (!historyProvider) activeScroll = {offset: messages.scrollTop, atEnd: messages.scrollHeight - messages.clientHeight - messages.scrollTop < 30};
    historyProvider = provider;
    historyTitle.textContent = provider.name;
    sharedList.replaceChildren(); before = null; older.hidden = true; sharedStatus.textContent = "Opening history…";
    activeConversation.hidden = true; historyThread.hidden = false;
    renderHistoryProviders(); historyTitle.focus();
    void readCareHistory(); void catchUpHistory();
  });
  button("care-history-back").addEventListener("click", () => closeCareHistory(true));
  moreProviders.addEventListener("click", () => void readHistoryProviders(true));
  older.addEventListener("click", () => void readCareHistory(true));
  async function recordCareHistory(entries: {id:string;body:string}[], conversation: string, expected: number, owner: CareCryptoClient, cursor?: string) {
    for (let i = 0; i < entries.length; i += 4) {
      if (!current(expected,owner,conversation)) return false;
      const batch = entries.slice(i,i+4);
      try {
        const response = await json<{saved:string[]}>(panel.dataset.historyUrl!, {method:"POST", headers:{
          "Content-Type":"application/json","X-CSRFToken":input("e2ee-csrf").value,"X-MotherWell-Device-ID":owner.identity.deviceId,
          "X-MotherWell-Background-Poll":"1","X-MotherWell-Browser-Binding":originalBinding}, body:JSON.stringify({conversation, entries:batch, cursor})});
        if (!current(expected,owner,conversation)) return false;
        for (const id of response.saved) stored.add("$"+id);
      } catch { return false; }
    }
    return true;
  }
  const choices = get<HTMLSelectElement>("e2ee-conversations");
  const originalActor = panel.dataset.renderActor ?? "";
  const originalBinding = panel.dataset.renderBinding ?? "";
  const originalMember = panel.dataset.memberId ?? "";
  let context: Bootstrap | null = null, descriptor: Descriptor | null = null;
  let client: CareCryptoClient | null = null, local: BrowserEncryptedState | null = null;
  let selected: Conversation | null = null, roster: Roster | null = null;
  let epoch = 0, busy = false, ready = false, pending: CipherPacket | null = null;
  let refreshingDraftFor: string | null = null;
  let polling = false;
  let deferredSend: {epoch:number; conversation:string; draft:string} | null = null;
  let typingBusy = false, queuedTyping: boolean | undefined;
  let lastPulse = 0;
  const typingBubble = get("e2ee-typing");
  const presence = get("chat-presence");
  let lastPresenceAt = 0;
  const mood = get("chat-mood");
  function showPresence(online?: boolean) {
    lastPresenceAt = online === undefined ? 0 : Date.now();
    if (presence.hidden === (online === undefined) && presence.dataset.online === String(online === true)) return;
    presence.hidden = online === undefined;
    presence.dataset.online = String(online === true);
    presence.textContent = online === undefined ? "" : online ? "Online in chat" : "Offline";
  }

  let moodBusy = false;
  async function refreshMood() {
    if (document.hidden || !context || moodBusy || !panel.dataset.moodUrl) return;
    const expected = epoch;
    moodBusy = true;
    try {
      const data = await json<{state:string; label?:string}>(panel.dataset.moodUrl, {headers:{
        "X-MotherWell-Browser-Binding": originalBinding, "X-MotherWell-Background-Poll": "1"
      }});
      if (!current(expected)) return;
      mood.hidden = data.state !== "available" || !data.label;
      mood.textContent = mood.hidden ? "" : `Today’s mood: ${data.label} · Self-reported`;
    } catch {
      if (current(expected)) { mood.hidden = true; mood.textContent = ""; }
    } finally { moodBusy = false; }
  }
  window.setInterval(() => void refreshMood(), 30000);

  function showTyping(active: boolean) {
    if (typingBubble.hidden === !active) return;
    const atEnd = messages.scrollHeight - messages.clientHeight - messages.scrollTop < 30;
    typingBubble.hidden = !active;
    if (active && atEnd) messages.scrollTop = messages.scrollHeight;
  }

  async function syncTyping(active?: boolean) {
    if (!client || !context || !selected || selected.state !== "staff_active" || selected.assigned_to_id !== originalActor || !descriptor || document.hidden) {
      typingBubble.hidden = true; showPresence(); return;
    }
    if (typingBusy) { if (active !== undefined) queuedTyping = active; return; }
    const conversation = selected.id, expected = epoch, owner = client;
    typingBusy = true;
    try {
      const options: RequestInit = {method: active === undefined ? "GET" : "POST",
        headers: {"X-MotherWell-Browser-Binding": originalBinding, "X-MotherWell-Device-ID": descriptor.id, "X-MotherWell-Background-Poll":"1",
          ...(active === undefined ? {} : {"Content-Type":"application/json","X-CSRFToken":input("e2ee-csrf").value})},
        credentials:"same-origin", redirect:"error", cache:"no-store", signal:AbortSignal.timeout(3500),
        ...(active === undefined ? {} : {body:JSON.stringify({active})})};
      const response = await fetch(context.relay_base + "conversations/" + conversation + "/typing", options);
      if (!response.ok && response.status !== 401 && response.status !== 403) throw new PanelError("unavailable");
      const peer = response.ok ? await response.json() : null;
      if (current(expected, owner, conversation)) {
        showTyping(peer?.typing === true);
        showPresence(typeof peer?.online === "boolean" ? peer.online : undefined);
      }
    } catch {
      if (current(expected, owner, conversation)) {
        showTyping(false);
        if (Date.now() - lastPresenceAt >= 22000) showPresence();
      }
    }
    finally { typingBusy = false; }
    const next = queuedTyping; queuedTyping = undefined;
    if (next !== undefined && current(expected,owner,conversation)) void syncTyping(next);
  }
  function typingEdit(active: boolean) {
    if (active && Date.now() - lastPulse < 2000 || !active && !lastPulse) return;
    lastPulse = active ? Date.now() : 0;
    void syncTyping(active);
  }
  draft.addEventListener("input", () => typingEdit(!!draft.value.trim()));
  draft.addEventListener("blur", () => typingEdit(false));
  window.setInterval(() => void syncTyping(), 3000);
  let openingAgain = false;
  let needsRecovery = false;
  let linkedConversation = new URLSearchParams(location.search).get("conversation");
  let proofCheck: MemberProofCheck | null = null;
  let pendingClaim: { id: string; conversation: string; version: number } | null = null;
  let releaseDeviceLock: (() => void) | null = null;
  const notice = (text: string, error = false) => {
    if (status.textContent !== text) status.textContent = text;
    status.classList.toggle("is-error", error);
  };
  const explain = (error: unknown) => {
    const code = error instanceof PanelError || error instanceof CryptoBoundaryError ? error.code : "unavailable";
    const repliesUnavailable = "Replies are temporarily unavailable. Contact support if this continues.";
    return ({
      authentication_required: "Your staff session changed or expired. Reload and sign in to open messages.",
      access_denied: "Your current assignment does not allow this conversation.",
      unverified_device: repliesUnavailable,
      identity_changed: repliesUnavailable,
      crypto_recovery_required: "Messages couldn’t open in this browser. Contact support.",
      storage_locked: "Messages couldn’t open in this browser. Contact support.",
      storage_unavailable: "Messages are unavailable in this browser. Contact support if this continues.",
      roster_changed: "Refreshing this conversation. Try sending again in a moment.",
      recipient_unavailable: repliesUnavailable,
      device_revoked: "Messages are unavailable in this browser. Contact support.",
      pending_message: "A reply is waiting to send. Use the send arrow to retry or choose Stop retrying.",
      submission_conflict: "The saved reply couldn’t be sent. Contact support if this continues.",
      version_conflict: "This request changed. Refresh the conversation before trying again.",
      rate_limited: "Please wait briefly before trying again.",
      invalid_message: "Enter a message of 4,000 characters or fewer.",
      device_in_use: "Messages are open in another tab. Return to that tab or close it to reply here.",
    } as Record<string, string>)[code] ?? (pending ? "Your reply is saved. Use the send arrow to retry." : "This action couldn’t finish. Try again.");
  };
  const current = (expected: number, owner?: CareCryptoClient, conversation?: string) =>
    expected === epoch && !!context && context.actor_id === originalActor && (!owner || client === owner) && (!conversation || selected?.id === conversation);
  const controls = () => {
    const callConversation = context && client && selected?.state === "staff_active" && selected.assigned_to_id === originalActor ? selected.id : "";
    if (panel.dataset.callConversation !== callConversation) panel.dataset.callConversation = callConversation;
    const callDevice = callConversation ? (descriptor?.id ?? "") : "";
    if (panel.dataset.callDevice !== callDevice) panel.dataset.callDevice = callDevice;
    const editingDuringRefresh = !!selected && selected.id === refreshingDraftFor;
    send.disabled = !client || !!deferredSend || (!editingDuringRefresh && (!ready || busy));
    draft.disabled = !client || !!pending || (!editingDuringRefresh && (!ready || busy));
    draft.placeholder = "Write a reply…";
    const sendLabel = pending ? "Retry sending message" : "Send message";
    send.setAttribute("aria-label", sendLabel);
    send.title = sendLabel;
    button("e2ee-stop-retrying").hidden = !pending;
    button("e2ee-stop-retrying").disabled = busy;
    choices.disabled = busy;
    button("e2ee-claim").disabled = busy;
  };
  const lock = (message = "Opening conversation…") => {
    closeCareHistory(); ++providerRead; providers = []; providerCursor = null; nextProviderCheck = 0;
    providerList.replaceChildren(); providerPanel.hidden = true; stored.clear(); archiveCursor = null;
    showPresence(); mood.hidden = true; mood.textContent = "";
    ++epoch; deferredSend = null; typingBubble.hidden = true; queuedTyping = undefined; lastPulse = 0;
    client?.close(); client = null; local = null;
    releaseDeviceLock?.(); releaseDeviceLock = null;
    selected = null; roster = null; ready = false; pending = null; pendingClaim = null;
    refreshingDraftFor = null; proofCheck = null;
    historyItems.replaceChildren(); draft.value = "";
    button("e2ee-claim").hidden = true;
    choices.replaceChildren(); choices.hidden = true;
    notice(message); controls();
  };
  const transient = (error: unknown) => error instanceof PanelError &&
    ["unavailable", "upstream_unavailable", "service_unavailable", "messaging_unavailable", "rate_limited", "network_unavailable", "timeout"].includes(error.code);
  const run = async (work: () => Promise<void>) => {
    if (busy) return;
    busy = true; controls();
    const expected = epoch;
    try { await work(); } catch (error) { if (expected === epoch && !(polling && transient(error))) notice(explain(error), true); }
    finally { busy = false; controls(); }
  };
  const json = async <T>(url: string, options: RequestInit = {}): Promise<T> => {
    let response: Response;
    try { response = await fetch(url, { ...options, credentials: "same-origin", redirect: "error", cache: "no-store", signal: AbortSignal.timeout(10000) }); }
    catch { throw new PanelError("unavailable"); }
    if (response.status === 401 || response.status === 403) {
      lock(response.status === 401 ? "Your staff session changed or expired. Reload to open messages." : "This care conversation is no longer available to your account.");
      context = null; controls();
      throw new PanelError(response.status === 401 ? "authentication_required" : "access_denied");
    }
    if (response.status >= 500) throw new PanelError("unavailable");
    if (response.status === 429) throw new PanelError("rate_limited");
    let value: unknown;
    try { value = await response.json(); } catch { throw new PanelError("unavailable"); }
    if (!response.ok) throw new PanelError(value && typeof value === "object" && "code" in value ? String(value.code) : "unavailable");
    return value as T;
  };
  const transport = (expected: number, device: string): RelayTransport => ({
    async request<T>(method: string, path: string, body?: Json): Promise<T> {
      if (!current(expected) || !context) throw new PanelError("authentication_required");
      const owner = context;
      const value = await json<T>(owner.relay_base + path.replace(/^\//, ""), {
        method,
        headers: { "X-MotherWell-Browser-Binding": originalBinding, "X-MotherWell-Device-ID": device, ...(polling ? { "X-MotherWell-Background-Poll": "1" } : {}), ...(body ? { "Content-Type": "application/json", "X-CSRFToken": input("e2ee-csrf").value } : {}) },
        ...(body ? { body: JSON.stringify(body) } : {}),
      });
      if (!current(expected) || context !== owner) throw new PanelError("authentication_required");
      return value;
    },
  });
  const descriptorKey = `motherwell-care-device:${originalActor}`;
  const acquireDeviceLock = async (expected: number): Promise<() => void> => {
    if (!navigator.locks) throw new PanelError("storage_unavailable");
    return new Promise((resolve, reject) => {
      void navigator.locks.request(`motherwell-care-device:${originalActor}`, { ifAvailable: true }, async (lock) => {
        if (!lock || !current(expected)) { reject(new PanelError("device_in_use")); return; }
        await new Promise<void>((release) => resolve(release));
      }).catch(reject);
    });
  };
  const loadDescriptor = (): Descriptor => {
    const stored = localStorage.getItem(descriptorKey);
    if (stored) {
      let value: Descriptor;
      try { value = JSON.parse(stored) as Descriptor; } catch { throw new CryptoBoundaryError("crypto_recovery_required"); }
      if (!/^[A-Za-z0-9_-]{1,64}$/.test(value.id) || (value.identity && (!value.identity.ed25519 || !value.identity.curve25519))) throw new CryptoBoundaryError("crypto_recovery_required");
      return value;
    }
    const value = { id: crypto.randomUUID() };
    localStorage.setItem(descriptorKey, JSON.stringify(value));
    return value;
  };

  async function verifyConversationDevices(owner: CareCryptoClient, expected: number, conversation: string, currentRoster: Roster) {
    const missing = owner.unpinnedDevices(currentRoster);
    if (!missing.length) { proofCheck = null; return; }
    const scope = JSON.stringify([conversation, currentRoster.generation, missing.map(d => [d.user_id, d.device_id])]);
    const next = nextMemberProofCheck(proofCheck, scope, Date.now());
    if (!next) {
      if (proofCheck?.conflict) throw new CryptoBoundaryError("identity_changed");
      return;
    }
    proofCheck = next;
    const proofs = await json<ConversationDeviceProofs>(panel.dataset.deviceProofUrl ?? "", {
      headers: {
        "X-MotherWell-Browser-Binding": originalBinding,
        "X-MotherWell-Device-ID": owner.identity.deviceId,
        "X-MotherWell-Conversation": conversation,
        ...(polling ? { "X-MotherWell-Background-Poll": "1" } : {}),
      },
    });
    if (!current(expected, owner, conversation)) return;
    try {
      await owner.verifyAttestedDevices(currentRoster, proofs, () => current(expected, owner, conversation));
    } catch (error) {
      if (proofCheck?.roster === scope && error instanceof CryptoBoundaryError && error.code === "identity_changed") proofCheck.conflict = true;
      throw error;
    }
    if (!owner.unpinnedDevices(currentRoster).length) proofCheck = null;
    else if (proofCheck?.conflict) throw new CryptoBoundaryError("identity_changed");
  }
  async function catchUpHistory() {
    if (catchingUp || !client || !selected || !archiveCursor || !historyProvider) return;
    const owner = client, conversation = selected.id, expected = epoch;
    catchingUp = true;
    try {
      while (historyProvider && archiveCursor && current(expected,owner,conversation)) {
        const cursor: string = archiveCursor;
        const page = await owner.transport.request<Page<CipherEvent>>("GET",`/conversations/${conversation}/events?limit=100&order=newest&cursor=${encodeURIComponent(cursor)}`);
        if (!current(expected,owner,conversation) || !historyProvider) return;
        const entries: {id:string;body:string}[] = [];
        for (const event of page.results) {
          if (stored.has(event.event_id)) continue;
          try {
            const clear = await owner.decrypt(event);
            if (!current(expected,owner,conversation)) return;
            const content = clear.content as Json | undefined;
            if(clear.type === "m.room.message" && content?.msgtype === "m.text" && messageTextWithinLimit(content.body))
              entries.push({id:event.event_id,body:content.body as string});
          } catch { /* Unreadable or unverified messages cannot be copied. */ }
        }
        if (!await recordCareHistory(entries,conversation,expected,owner,cursor)) return;
        archiveCursor = page.next_cursor;
      }
      if (current(expected,owner,conversation)) {
        nextProviderCheck = 0;
        void readHistoryProviders();
      }
    } catch { /* An incomplete archive can continue on the next history visit. */ }
    finally { catchingUp = false; }
  }
  async function renderHistory(owner: CareCryptoClient, expected: number, conversation: string) {
    const page = await owner.transport.request<Page<CipherEvent>>("GET", `/conversations/${conversation}/events?limit=100&order=newest`);
    if (!current(expected, owner, conversation)) return;
    const fragment = document.createDocumentFragment();
    if (archiveCursor === null && page.next_cursor && !stored.has(page.results[page.results.length-1]?.event_id ?? "")) archiveCursor = page.next_cursor;
    const records: {id:string;body:string}[] = [];
    for (const event of [...page.results].reverse()) {
      const bubble = document.createElement("article"); bubble.className = `e2ee-message${event.sender === owner.identity.userId ? " e2ee-message--outgoing" : ""}`;
      const text = document.createElement("p"); text.className = "e2ee-message-text";
      try {
        const clear = await owner.decrypt(event); if (!current(expected, owner, conversation)) return;
        const content = clear.content as Json | undefined;
        if (clear.type !== "m.room.message" || content?.msgtype !== "m.text" || !messageTextWithinLimit(content.body)) throw new CryptoBoundaryError("unsupported_crypto_request");
        text.textContent = content.body as string;
        if (!stored.has(event.event_id)) records.push({id:event.event_id, body:content.body as string});
      } catch { if (!current(expected, owner, conversation)) return; text.textContent = "This earlier message is unavailable on this device."; }
      const meta = document.createElement("span"); meta.className = "e2ee-message-meta";
      meta.textContent = `${event.sender === owner.identity.userId ? "You" : "Member"} · ${new Date(event.origin_server_ts).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`;
      bubble.append(text, meta); fragment.append(bubble);
    }
    if (!page.results.length) { const empty = document.createElement("p"); empty.className = "muted"; empty.textContent = "No encrypted messages in this conversation yet."; fragment.append(empty); }
    if (page.next_cursor) { const more = document.createElement("p"); more.className = "muted"; more.textContent = "Showing the latest page of this conversation."; fragment.append(more); }
    // Refreshing an unchanged history must not scroll the staff member away from an earlier message.
    if (records.length && !recording) { recording = true; void recordCareHistory(records,conversation,expected,owner).finally(() => { recording = false; }); }
    if (!current(expected,owner,conversation)) return;
    const atEnd = messages.scrollHeight - messages.clientHeight - messages.scrollTop < 30;
    const oldOffset = messages.scrollTop;
    const nodes = [...fragment.childNodes];
    if (nodes.length === historyItems.childNodes.length && nodes.every((node, i) => node.isEqualNode(historyItems.childNodes.item(i)))) return;
    historyItems.replaceChildren(fragment);
    messages.scrollTop = atEnd ? messages.scrollHeight : oldOffset;
  }
  async function refreshConversation() {
    if (!client || !selected || !context) return;
    const owner = client, expected = epoch, conversation = selected.id;
    const keepDraft = polling && ready && refreshingDraftFor === conversation;
    if (!keepDraft) { ready = false; controls(); }
    const metadata = await owner.transport.request<Conversation>("GET", `/conversations/${conversation}`);
    if (!current(expected, owner, conversation)) return;
    if (metadata.member_id !== originalMember) { ready = false; refreshingDraftFor = null; throw new PanelError("access_denied"); }
    const previousProvider = selected?.assigned_to_id;
    selected = metadata;
    if (previousProvider !== metadata.assigned_to_id) {
      renderHistoryProviders();
      nextProviderCheck = 0;
      void readHistoryProviders();
    }
    button("e2ee-claim").hidden = metadata.assigned_to_id === originalActor || !["awaiting_staff", "awaiting_assignment"].includes(metadata.state);
    if (metadata.assigned_to_id !== originalActor) { ready = false; refreshingDraftFor = null; showTyping(false); showPresence(); historyItems.replaceChildren(); notice("Accept this request to reply."); return; }
    const currentRoster = await owner.transport.request<Roster>("GET", `/conversations/${conversation}/roster`);
    if (!current(expected, owner, conversation)) return;
    if (currentRoster.member_user_id !== `@${originalMember.toLowerCase()}:motherwell.local`) { ready = false; refreshingDraftFor = null; throw new CryptoBoundaryError("identity_changed"); }
    if (keepDraft && metadata.state === "staff_active" && roster && JSON.stringify(roster) === JSON.stringify(currentRoster)) {
      // Always authorize the roster and message read. Reuse the established session.
      await owner.sync();
      if (current(expected, owner, conversation)) await renderHistory(owner, expected, conversation);
      return;
    }
    ready = false; refreshingDraftFor = null; controls();
    roster = currentRoster;
    await owner.sync(); if (!current(expected, owner, conversation)) return;
    await owner.discover(conversation, currentRoster); if (!current(expected, owner, conversation)) return;
    try {
      await verifyConversationDevices(owner, expected, conversation, currentRoster);
      if (!current(expected, owner, conversation)) return;
      await owner.prepare(conversation, currentRoster);
      if (!current(expected, owner, conversation)) return;
      ready = metadata.state !== "resolved";
      notice(ready ? "" : "This conversation is resolved.");
    } catch (error) {
      if (!current(expected, owner, conversation)) return;
      if (polling && transient(error)) throw error;
      const waitingForProof = error instanceof CryptoBoundaryError && error.code === "unverified_device" && proofCheck && proofCheck.attempts < 3;
      notice(waitingForProof ? "Getting this conversation ready…" : explain(error));
    }
    await owner.sync(); if (!current(expected, owner, conversation)) return;
    await renderHistory(owner, expected, conversation); if (!current(expected, owner, conversation)) return;
    pending = await owner.pendingPacket(conversation); controls();
  }
  async function refreshInbox() {
    if (!client || !context) return;
    const owner = client, expected = epoch;
    const page = await owner.transport.request<Page<Conversation>>("GET", "/conversations?limit=100");
    if (!current(expected, owner)) return;
    const rows = page.results.filter((row) => row.member_id === originalMember);
    const preferred = linkedConversation ?? selected?.id;
    if (preferred && /^[a-f0-9-]{36}$/.test(preferred) && !rows.some(row => row.id === preferred)) {
      const linked = await owner.transport.request<Conversation>("GET", `/conversations/${preferred}`);
      if (!current(expected,owner)) return;
      if (linked.member_id !== originalMember) throw new PanelError("access_denied");
      rows.unshift(linked);
    }
    choices.replaceChildren();
    for (const row of rows) { const option = document.createElement("option"); option.value = row.id; option.textContent = row.state === "resolved" ? "Resolved conversation" : row.assigned_to_id === originalActor ? "Care conversation" : "Awaiting care response"; choices.append(option); }
    choices.hidden = rows.length < 2;
    const previous = selected;
    selected = rows.find((row) => row.id === linkedConversation) ?? rows.find((row) => row.id === previous?.id) ?? rows.find((row) => row.assigned_to_id === originalActor && row.state !== "resolved") ?? rows[0] ?? null;
    linkedConversation = null;
    if (previous?.id !== selected?.id) {
      closeCareHistory();
      archiveCursor = null; showPresence(); typingBubble.hidden = true; draft.value = ""; pending = null; roster = null; ready = false;
      proofCheck = null; refreshingDraftFor = null;
      historyItems.replaceChildren();
    }
    if (previous?.assigned_to_id !== selected?.assigned_to_id) {
      renderHistoryProviders();
      nextProviderCheck = 0;
    }
    void readHistoryProviders();
    if (!selected) { ready = false; historyItems.replaceChildren(); notice("This member has not requested a care conversation yet."); controls(); return; }
    choices.value = selected.id;
    await refreshConversation();
  }

  async function openEndpoint() {
    if (!context || !descriptor || document.hidden) return;
    const expected = epoch, identity = descriptor;
    let opened: CareCryptoClient | null = null;
    let release: (() => void) | null = null;
    try {
      release = await acquireDeviceLock(expected);
      if (!current(expected)) return;
      const response = await json<{access_share: string}>(panel.dataset.deviceAccessUrl ?? "", {
        headers: {"X-MotherWell-Browser-Binding": originalBinding, "X-MotherWell-Device-ID": identity.id, "X-MotherWell-Background-Poll": "1"},
      });
      if (!current(expected)) return;
      const id = originalActor + "|" + identity.id;
      const saved = await recalledSecret(id, response.access_share);
      if (!current(expected)) return;
      if (!saved && identity.identity) throw new CryptoBoundaryError("crypto_recovery_required");
      const secret = saved ?? BrowserEncryptedState.newUnlockSecret();
      if (!saved) await rememberSecret(id, response.access_share, secret);
      if (!current(expected)) return;
      const storage = await BrowserEncryptedState.open(originalActor, identity.id, secret);
      if (!current(expected)) return;
      if (identity.identity && !(await storage.load())) throw new CryptoBoundaryError("crypto_recovery_required");
      const names = await indexedDB.databases?.();
      if (!current(expected)) return;
      if (identity.databases && names && identity.databases.some((name) => !names.some((database) => database.name === name))) throw new CryptoBoundaryError("crypto_recovery_required");
      const before = new Set(names?.map((database) => database.name));
      opened = await CareCryptoClient.open({ actorId: originalActor, deviceId: identity.id, storeName: `motherwell-care-crypto-${originalActor}-${identity.id}`, unlockSecret: secret, storage, transport: transport(expected, identity.id), syncScope: originalMember, ...(identity.identity ? { expectedIdentity: identity.identity } : {}) });
      if (!current(expected)) throw new PanelError("authentication_required");
      const after = await indexedDB.databases?.();
      if (!current(expected)) throw new PanelError("authentication_required");
      descriptor = { ...identity, identity: opened.identity.identityKeys, databases: identity.databases ?? after?.map((database) => database.name).filter((name): name is string => !!name && !before.has(name)) ?? [] };
      localStorage.setItem(descriptorKey, JSON.stringify(descriptor));
      const remote = await opened.transport.request<Json>("GET", "/identity");
      if (!current(expected) || remote.actor_id !== originalActor || remote.actor_role !== "staff") throw new PanelError("access_denied");
      await opened.flush(); if (!current(expected)) throw new PanelError("authentication_required");
      const proof = await opened.staffDeviceProof();
      if (!current(expected)) throw new PanelError("authentication_required");
      await json(panel.dataset.deviceAccessUrl ?? "", {
        method: "POST",
        headers: {"Content-Type": "application/json", "X-CSRFToken": input("e2ee-csrf").value,
          "X-MotherWell-Browser-Binding": originalBinding, "X-MotherWell-Device-ID": proof.device_id},
        body: JSON.stringify(proof),
      });
      if (!current(expected)) throw new PanelError("authentication_required");
      await opened.sync(); if (!current(expected)) throw new PanelError("authentication_required");
      client = opened; opened = null; local = storage;
      releaseDeviceLock = release; release = null;
      void refreshMood();
      await refreshInbox();
    } catch (error) {
      if (current(expected) && error instanceof CryptoBoundaryError && ["crypto_recovery_required", "storage_locked"].includes(error.code))
        needsRecovery = true;
      throw error;
    } finally { opened?.close(); release?.(); }
  }
  async function autoOpen() {
    if (document.hidden || !context || client || needsRecovery || openingAgain) return;
    if (busy) return;
    openingAgain = true;
    try { await run(() => openEndpoint()); }
    finally { openingAgain = false; }
  }
  choices.addEventListener("change", () => { if (!client || !selected) return; const id = choices.value; closeCareHistory(); archiveCursor = null; draft.value = ""; ready = false; historyItems.replaceChildren(); selected = { ...selected, id }; void run(refreshConversation); });
  button("e2ee-claim").addEventListener("click", () => void run(async () => {
    if (!client || !selected) return;
    const owner = client, expected = epoch, conversation = selected.id;
    if (!pendingClaim || pendingClaim.conversation !== conversation) pendingClaim = { id: crypto.randomUUID(), conversation, version: selected.version };
    const result = await owner.transport.request<{ conversation: Conversation }>("POST", `/conversations/${conversation}/claim`, { submission_id: pendingClaim.id, expected_version: pendingClaim.version });
    if (!current(expected, owner, conversation)) return;
    pendingClaim = null; selected = result.conversation; await refreshConversation();
  }));
  const composer = get<HTMLFormElement>("e2ee-composer");
  draft.addEventListener("keydown", event => {
    if (event.key !== "Enter" || event.shiftKey || event.altKey || event.ctrlKey || event.metaKey ||
        event.isComposing || event.keyCode === 229) return;
    event.preventDefault();
    if (!event.repeat && !send.disabled && draft.value.trim()) composer.requestSubmit(send);
  });
  composer.addEventListener("submit", (event) => {
    event.preventDefault();
    if (busy && polling && selected && selected.id === refreshingDraftFor) {
      deferredSend = {epoch, conversation:selected.id, draft:draft.value}; controls(); return;
    }
    void run(async () => {
    if (!client || !selected || !roster || !ready) return;
    const owner = client, expected = epoch, conversation = selected.id, generation = roster.generation;
    const previous = await owner.pendingPacket(conversation); if (!current(expected, owner, conversation)) return;
    if (!previous && (!draft.value.trim() || !messageTextWithinLimit(draft.value))) throw new PanelError("invalid_message");
    const latest = await owner.transport.request<Roster>("GET", `/conversations/${conversation}/roster`);
    if (!current(expected, owner, conversation)) return;
    if (latest.generation !== generation) { ready = false; throw new CryptoBoundaryError("roster_changed"); }
    const packet = previous ?? await owner.encryptAndStage(conversation, latest, crypto.randomUUID(), { msgtype: "m.text", body: draft.value });
    if (!current(expected, owner, conversation)) return;
    pending = packet; draft.value = ""; typingEdit(false);
    const deliver = () => owner.transport.request("POST", `/conversations/${conversation}/events`, packet as unknown as Json);
    try { await deliver(); }
    catch (error) {
      if (!(error instanceof PanelError) || !["unavailable","upstream_unavailable","service_unavailable","messaging_unavailable"].includes(error.code)) throw error;
      if (!current(expected,owner,conversation)) return;
      await deliver(); // Same durable packet and submission ID after an ambiguous transport failure.
    }
    if (!current(expected, owner, conversation)) return;
    await owner.acknowledge(packet.submission_id); if (!current(expected, owner, conversation)) return;
    pending = null;
    try { await refreshConversation(); }
    catch (error) { if (!transient(error)) throw error; }
  }); });
  button("e2ee-stop-retrying").addEventListener("click", () => void run(async () => { if (!client || !selected) return; const owner = client, expected = epoch, conversation = selected.id; const packet = await owner.pendingPacket(conversation); if (!current(expected, owner, conversation) || !packet) return; await owner.discardPending(packet.submission_id); if (!current(expected, owner, conversation)) return; pending = null; notice("Local retries stopped. A packet already accepted by the service cannot be unsent."); }));
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) { needsRecovery = false; lock(); }
    else void autoOpen();
  });
  window.addEventListener("pageshow", () => void autoOpen());
  window.addEventListener("pagehide", () => lock());
  window.setInterval(() => {
    if (document.hidden || busy || !context) return;
    if (!client) { void autoOpen(); return; }
    refreshingDraftFor = ready && selected ? selected.id : null;
    polling = true;
    void run(refreshInbox).finally(() => {
      polling = false; refreshingDraftFor = null;
      const queued = deferredSend; deferredSend = null;
      controls();
      if (queued && ready && epoch === queued.epoch && selected?.id === queued.conversation && draft.value === queued.draft)
        composer.requestSubmit();
    });
  }, 5000);
  controls();
  try {
    if (!/^[a-f0-9]{64}$/.test(originalBinding) || !originalActor || !originalMember) throw new PanelError("authentication_required");
    const metadata = await json<Bootstrap>(panel.dataset.bootstrapUrl ?? "", { headers: { "X-MotherWell-Browser-Binding": originalBinding } });
    if (metadata.actor_id !== originalActor || metadata.member_id !== originalMember || metadata.browser_binding !== originalBinding || new URL(metadata.relay_base, location.href).origin !== location.origin) throw new PanelError("authentication_required");
    context = metadata; descriptor = loadDescriptor();
    await autoOpen();
  } catch (error) { notice(explain(error), true); controls(); }
}
