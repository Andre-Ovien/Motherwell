import { spawn } from "node:child_process";
import { createInterface } from "node:readline";
import { randomUUID } from "node:crypto";
import { readFile, unlink } from "node:fs/promises";
import { join } from "node:path";
import {
  UserId,
  DeviceId,
  RoomId,
  EncryptionSettings,
  EncryptionAlgorithm,
  HistoryVisibility,
  CollectStrategy,
  DecryptionSettings,
  TrustRequirement,
} from "@matrix-org/matrix-sdk-crypto-wasm";
import {
  CareCryptoClient,
  CryptoBoundaryError,
  type ClientState,
  type EncryptedStateStore,
  type RelayTransport,
  type Roster,
  type CipherEvent,
  type Json,
} from "../src/crypto-client.js";

interface Settings {
  base: string;
  nativeBinary: string;
  nativeDirectory: string;
  keychainService: string;
  member: { id: string; token: string };
  staff: { id: string; token: string };
  other: { id: string; token: string };
  replacement: { id: string; token: string };
  sentinels: string[];
}
const controlInput = createInterface({
  input: process.stdin,
  crlfDelay: Infinity,
});
const controlLines = controlInput[Symbol.asyncIterator]();
const first = await controlLines.next();
if (first.done) throw new Error("Missing isolated endpoint settings");
const cfg = JSON.parse(first.value) as Settings;
if (!cfg.replacement || cfg.sentinels.length < 6)
  throw new Error("Isolated endpoint settings are incomplete");
let stage = "initialization";
async function control(
  action:
    "replace_assignment" | "revoke_member_session" | "expire_other_session",
) {
  const id = randomUUID();
  process.stdout.write(JSON.stringify({ control: action, id }) + "\n");
  let timer: NodeJS.Timeout | undefined;
  try {
    const response = await Promise.race([
      controlLines.next(),
      new Promise<never>((_, reject) => {
        timer = setTimeout(
          () => reject(new Error("Synthetic control timed out")),
          30000,
        );
      }),
    ]);
    if (response.done) throw new Error("Synthetic control ended");
    const result = JSON.parse(response.value) as {
      control_reply: string;
      ok: boolean;
    };
    if (result.control_reply !== id || result.ok !== true)
      throw new Error("Synthetic control rejected");
  } finally {
    if (timer) clearTimeout(timer);
  }
}
class GateFailure extends Error {}
class NativeFailure extends Error {}
class RelayFailure extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    readonly operation: string,
  ) {
    super("Synthetic relay rejected request");
  }
}
const checks: string[] = [],
  wire: string[] = [];
const check = (condition: unknown, name: string) => {
  if (!condition) throw new GateFailure(name);
  checks.push(name);
};
const rejected = async (action: () => Promise<unknown>, name: string) => {
  let denied = false;
  try {
    await action();
  } catch {
    denied = true;
  }
  check(denied, name);
};
const rejectedHttp = async (
  action: () => Promise<unknown>,
  expected: number,
  name: string,
) => {
  let status: number | undefined;
  try {
    await action();
  } catch (error) {
    if (!(error instanceof RelayFailure)) throw error;
    status = error.status;
  }
  check(status === expected, name);
};
class Relay implements RelayTransport {
  private published = new Map<string, { kind: string; value: Json }>();
  constructor(
    readonly token: string,
    readonly device: string,
  ) {}
  async request<T>(method: string, path: string, body?: Json): Promise<T> {
    const serialized = body ? JSON.stringify(body) : undefined;
    if (serialized) wire.push(serialized);
    const response = await fetch(cfg.base + path, {
      method,
      headers: {
        Authorization: `Bearer ${this.token}`,
        "X-MotherWell-Device-ID": this.device,
        ...(serialized ? { "Content-Type": "application/json" } : {}),
      },
      ...(serialized ? { body: serialized } : {}),
    });
    const text = await response.text();
    wire.push(text);
    const result = JSON.parse(text) as Json;
    if (!response.ok) {
      const changes: unknown[] = [];
      if (path === "/keys/upload" && body)
        for (const kind of ["one_time_keys", "fallback_keys"])
          for (const [id, value] of Object.entries(
            (body[kind] ?? {}) as Record<string, Json>,
          )) {
            const old = this.published.get(id);
            if (old)
              changes.push({
                previousKind: old.kind,
                newKind: kind,
                changedFields: Object.keys(value).filter(
                  (key) =>
                    JSON.stringify(value[key]) !==
                    JSON.stringify(old.value[key]),
                ),
              });
          }
      throw new RelayFailure(
        response.status,
        typeof result.code === "string" && /^[a-z_]{1,80}$/.test(result.code)
          ? result.code
          : "request_rejected",
        `${method} ${path.split("?")[0]}${
          path === "/keys/upload"
            ? "_shape_" +
              JSON.stringify(
                Object.fromEntries(
                  ["device_keys", "one_time_keys", "fallback_keys"].map(
                    (key) => [
                      key,
                      body?.[key] === null ? "null" : typeof body?.[key],
                    ],
                  ),
                ),
              )
            : ""
        }`,
      );
    }
    if (path === "/keys/upload" && body)
      for (const kind of ["one_time_keys", "fallback_keys"])
        for (const [id, value] of Object.entries(
          (body[kind] ?? {}) as Record<string, Json>,
        ))
          this.published.set(id, { kind, value });
    return result as T;
  }
}
class MemoryState implements EncryptedStateStore {
  private value: ClientState | null = null;
  async load() {
    return this.value ? structuredClone(this.value) : null;
  }
  async save(value: ClientState) {
    this.value = structuredClone(value);
  }
}
class Native {
  readonly child = spawn(
    cfg.nativeBinary,
    [cfg.nativeDirectory, cfg.keychainService],
    { stdio: ["pipe", "pipe", "ignore"] },
  );
  private waiting: Array<{
    resolve: (v: unknown) => void;
    reject: (e: Error) => void;
  }> = [];
  constructor() {
    createInterface({ input: this.child.stdout }).on("line", (line) => {
      const waiter = this.waiting.shift();
      if (!waiter) return;
      const result = JSON.parse(line) as {
        ok: boolean;
        result: unknown;
        error: string;
      };
      if (result.ok) waiter.resolve(result.result);
      else waiter.reject(new NativeFailure(`native_${result.error}`));
    });
    this.child.on("exit", () => {
      for (const waiter of this.waiting)
        waiter.reject(new Error("Native endpoint exited"));
    });
  }
  call<T>(method: string, args: Json = {}): Promise<T> {
    return new Promise((resolve, reject) => {
      this.waiting.push({
        resolve: (v) => resolve(v as T),
        reject: (e) => reject(new NativeFailure(`${method}: ${e.message}`)),
      });
      this.child.stdin.write(
        JSON.stringify({
          method,
          arguments: { memberId: cfg.member.id, ...args },
        }) + "\n",
      );
    });
  }
  async close() {
    try {
      const purge = this.call("purgeSyntheticState");
      this.child.stdin.end();
      await purge.catch(() => undefined);
    } finally {
      this.child.kill("SIGTERM");
    }
  }
}
const native = new Native();
let bob: CareCryptoClient | undefined,
  charlie: CareCryptoClient | undefined,
  replacement: CareCryptoClient | undefined,
  adversary: CareCryptoClient | undefined;
try {
  const alice = await native.call<{
    userId: string;
    deviceId: string;
    identityKeys: { curve25519: string; ed25519: string };
    ready: boolean;
    syncToken: string | null;
    sdk: { version: string; vodozemac: string; commit: string };
  }>("initialize");
  check(
    alice.ready,
    "actual native Matrix SDK initializes encrypted endpoint state",
  );
  check(
    alice.sdk.version === "0.19.1" &&
      alice.sdk.vodozemac === "0.11.2" &&
      alice.sdk.commit === "10c366f2e000567aa1461232974c9f2d0c353290",
    "actual native endpoint confirms the pinned patched upstream SDK and vodozemac build",
  );
  const ar = new Relay(cfg.member.token, alice.deviceId),
    br = new Relay(cfg.staff.token, randomUUID()),
    cr = new Relay(cfg.other.token, randomUUID());
  let nativeSince = alice.syncToken;
  const syncNative = async () => {
    const response = await ar.request<Json>(
      "GET",
      `/sync${nativeSince ? `?since=${encodeURIComponent(nativeSince)}` : ""}`,
    );
    await native.call("receiveSync", { response });
    nativeSince = response.next_batch as string;
    return response;
  };
  bob = await CareCryptoClient.open({
    actorId: cfg.staff.id,
    deviceId: br.device,
    transport: br,
    storage: new MemoryState(),
    syntheticEphemeral: true,
  });
  const b = bob;
  const drainNative = async (conversation?: string, generation?: number) => {
    for (let loop = 0; loop < 8; loop++) {
      const requests = await native.call<
        Array<{
          id: string;
          type: string;
          body: Json;
          eventType?: string;
          txnId?: string;
          conversationId?: string;
          rosterGeneration?: number;
        }>
      >("outgoingRequests");
      if (!requests.length) return;
      for (const r of requests) {
        const id = r.conversationId,
          gen = r.rosterGeneration,
          scope = id ? { conversation_id: id } : {};
        let response: unknown;
        if (["keys_claim", "to_device"].includes(r.type) && (!id || !gen))
          throw new Error("Native private request has no immutable scope");
        if (r.type === "keys_upload")
          response = await ar.request("POST", "/keys/upload", r.body);
        else if (r.type === "keys_query")
          response = await ar.request("POST", "/keys/query", {
            request: r.body,
          });
        else if (r.type === "keys_claim")
          response = await ar.request("POST", "/keys/claim", {
            ...scope,
            request_id: r.id,
            request: r.body,
          });
        else if (r.type === "to_device") {
          try {
            response = await ar.request(
              "PUT",
              `/to-device/${encodeURIComponent(r.eventType!)}/${encodeURIComponent(r.txnId!)}`,
              {
                ...scope,
                ...(gen ? { roster_generation: gen } : {}),
                request: r.body,
              },
            );
          } catch (error) {
            const messages = (r.body.messages ?? r.body) as Record<
              string,
              Record<string, Json>
            >;
            const shape = Object.values(messages).flatMap((devices) =>
              Object.values(devices).map((content) =>
                Object.keys(content).sort(),
              ),
            );
            throw new Error(
              `Native to-device structural keys ${JSON.stringify(shape)}: ${(error as Error).message}`,
            );
          }
        } else throw new Error("Unexpected native request");
        await native.call("markRequestAsSent", {
          id: r.id,
          type: r.type,
          response,
        });
      }
    }
    throw new Error("Native crypto request loop did not converge");
  };
  await drainNative();
  await b.flush();
  check(
    (await ar.request<Json>("GET", "/identity")).enrolled === true,
    "native signed device identity enrolled without private key upload",
  );
  check(
    (await br.request<Json>("GET", "/identity")).enrolled === true,
    "official browser WASM signed identity enrolled",
  );
  const start = await ar.request<{ conversation: Json }>(
    "POST",
    "/conversations",
    { submission_id: randomUUID() },
  );
  const conversation = start.conversation.id as string,
    path = `/conversations/${conversation}`;
  await native.call("appendLocalEvent", {
    conversationId: conversation,
    event: {
      id: randomUUID(),
      origin: "member",
      body: cfg.sentinels[0],
      created_at: new Date().toISOString(),
    },
  });
  const local = await native.call<Json[]>("readLocalEvents", {
    conversationId: conversation,
  });
  check(
    local.length === 1 && local[0]!.body === cfg.sentinels[0],
    "initial member text stays in encrypted endpoint-only history",
  );
  await rejected(
    () =>
      native.call("readLocalEvents", {
        memberId: cfg.other.id,
        conversationId: conversation,
      }),
    "native rejects a delayed request belonging to another account",
  );
  const requested = await ar.request<{ conversation: Json }>(
    "POST",
    path + "/actions",
    {
      submission_id: randomUUID(),
      expected_version: start.conversation.version,
      action: "request_care",
    },
  );
  const claimed = await br.request<{ conversation: Json }>(
    "POST",
    path + "/claim",
    {
      submission_id: randomUUID(),
      expected_version: requested.conversation.version,
    },
  );
  check(
    claimed.conversation.state === "staff_active",
    "real assigned staff accepts routing request without reading a body",
  );
  const roster = await ar.request<Roster>("GET", path + "/roster");
  const before = await native.call<{ ready: boolean }>("prepareRoom", {
    roster,
  });
  check(!before.ready, "native endpoint refuses an unverified care device");
  await drainNative(conversation, roster.generation);
  await b.discover(conversation, roster);
  await rejected(
    () => b.prepare(conversation, roster),
    "browser endpoint refuses an unverified member device",
  );
  // This is an explicit trusted comparison between endpoint values, not values
  // read back from the relay. A real user compares the endpoint fingerprints through a trusted independent channel.
  await native.call("verifyDeviceFingerprint", {
    userId: b.identity.userId,
    deviceId: b.identity.deviceId,
    ed25519: b.identity.identityKeys.ed25519,
  });
  await b.verifyFingerprint(
    alice.userId,
    alice.deviceId,
    alice.identityKeys.ed25519,
  );
  let prepared = false;
  for (let loop = 0; loop < 8; loop++) {
    const result = await native.call<{
      ready: boolean;
      unverifiedDeviceIds: string[];
    }>("prepareRoom", { roster });
    if (result.ready) {
      prepared = true;
      break;
    }
    if (result.unverifiedDeviceIds.length)
      throw new Error("Native peer remains unverified");
    await drainNative(conversation, roster.generation);
  }
  check(prepared, "native verified Olm session and Megolm key share complete");
  await b.sync();
  const submission = randomUUID();
  const packet = await native.call<Json>("encryptAndStage", {
    conversationId: conversation,
    roomId: roster.room_id,
    rosterGeneration: roster.generation,
    submissionId: submission,
    eventType: "m.room.message",
    content: { msgtype: "m.text", body: cfg.sentinels[0] },
  });
  const sendFields = {
    submission_id: packet.submission_id,
    roster_generation: packet.roster_generation,
    type: packet.type,
    content: packet.content,
  };
  const sent = await ar.request<{ event: CipherEvent }>(
    "POST",
    path + "/events",
    sendFields,
  );
  const opened = await b.decrypt(sent.event);
  check(
    (opened.content as Json).body === cfg.sentinels[0],
    "native member → browser staff actual SDK decryption",
  );
  const retryPacket = await native.call<Json>("encryptAndStage", {
    conversationId: conversation,
    roomId: roster.room_id,
    rosterGeneration: roster.generation,
    submissionId: submission,
    eventType: "m.room.message",
    content: { msgtype: "m.text", body: cfg.sentinels[0] },
  });
  check(
    JSON.stringify(retryPacket) === JSON.stringify(packet),
    "native stages exact ciphertext before transmission and retries unchanged",
  );
  const retried = await ar.request<{ event: CipherEvent; created: boolean }>(
    "POST",
    path + "/events",
    sendFields,
  );
  check(
    !retried.created && retried.event.event_id === sent.event.event_id,
    "opaque server receipt permanently deduplicates exact retry",
  );
  await rejected(
    () =>
      native.call("encryptAndStage", {
        conversationId: conversation,
        roomId: roster.room_id,
        rosterGeneration: roster.generation,
        submissionId: submission,
        eventType: "m.room.message",
        content: { msgtype: "m.text", body: "different" },
      }),
    "native rejects changed content under an existing submission UUID",
  );
  const reply = await b.encryptAndStage(conversation, roster, randomUUID(), {
    msgtype: "m.text",
    body: cfg.sentinels[1],
  });
  const returned = await br.request<{ event: CipherEvent }>(
    "POST",
    path + "/events",
    reply as unknown as Json,
  );
  await syncNative();
  const nativeOpened = await native.call<Json>("decryptEvent", {
    event: returned.event,
  });
  check(
    (nativeOpened.content as Json).body === cfg.sentinels[1],
    "browser staff → native member actual SDK decryption",
  );
  check(
    nativeOpened.event_id === returned.event.event_id &&
      nativeOpened.room_id === returned.event.room_id &&
      nativeOpened.sender === returned.event.sender &&
      nativeOpened.type === "m.room.message",
    "native decrypted event preserves exact client identity and room DTO",
  );
  const identityAgain = await native.call<typeof alice>("initialize");
  nativeSince = identityAgain.syncToken;
  check(
    identityAgain.deviceId === alice.deviceId &&
      identityAgain.identityKeys.ed25519 === alice.identityKeys.ed25519,
    "native restart retains device identity and protocol state",
  );
  const stored = await native.call<Json>("pendingPacket", {
    conversationId: conversation,
  });
  check(
    stored.submission_id === submission &&
      JSON.stringify(stored.content) === JSON.stringify(packet.content),
    "encrypted pending packet survives endpoint restart",
  );
  await native.call("clearPending", { submissionId: submission });
  await native.call("clearPending", { submissionId: submission });
  const durable = await native.call<Json>("encryptAndStage", {
    conversationId: conversation,
    roomId: roster.room_id,
    rosterGeneration: roster.generation,
    submissionId: submission,
    eventType: "m.room.message",
    content: { msgtype: "m.text", body: cfg.sentinels[0] },
  });
  check(
    JSON.stringify(durable.content) === JSON.stringify(packet.content),
    "successful local acknowledgement does not permit UUID reencryption",
  );
  const tampered = structuredClone(sent.event);
  tampered.event_id = `$tampered-browser-${randomUUID()}`;
  const encoded = tampered.content.ciphertext as string;
  tampered.content.ciphertext =
    encoded.slice(0, -4) + (encoded.endsWith("AAAA") ? "BBBB" : "AAAA");
  await rejected(
    () => b.decrypt(tampered),
    "browser SDK rejects modified ciphertext",
  );
  const tamperedReply = structuredClone(returned.event);
  tamperedReply.event_id = `$tampered-native-${randomUUID()}`;
  const replyCiphertext = tamperedReply.content.ciphertext as string;
  tamperedReply.content.ciphertext =
    replyCiphertext.slice(0, -4) +
    (replyCiphertext.endsWith("AAAA") ? "BBBB" : "AAAA");
  await rejected(
    () => native.call("decryptEvent", { event: tamperedReply }),
    "native SDK also rejects modified reply ciphertext before exposing text",
  );
  const substituted = structuredClone(roster);
  const staffBundle = substituted.devices.find(
    (d) => d.user_id === b.identity.userId,
  )!;
  staffBundle.keys[`ed25519:${staffBundle.device_id}`] =
    alice.identityKeys.ed25519;
  await rejected(
    () => native.call("prepareRoom", { roster: substituted }),
    "native pins reject a malicious relay substituting a verified care identity",
  );
  charlie = await CareCryptoClient.open({
    actorId: cfg.other.id,
    deviceId: cr.device,
    transport: cr,
    storage: new MemoryState(),
    syntheticEphemeral: true,
  });
  await charlie.flush();
  await rejected(
    () => charlie!.decrypt(sent.event),
    "third actual SDK endpoint cannot decrypt copied ciphertext",
  );
  await rejectedHttp(
    () => cr.request("GET", path + "/events"),
    403,
    "different real account cannot retrieve care ciphertext",
  );
  await rejectedHttp(
    () =>
      ar.request("POST", path + "/events", {
        submission_id: randomUUID(),
        roster_generation: Math.max(1, roster.generation - 1),
        type: "m.room.encrypted",
        content: packet.content,
      }),
    409,
    "server rejects ciphertext encrypted for a stale room generation",
  );
  stage = "replacement enrollment and assignment revocation";
  const dr = new Relay(cfg.replacement.token, randomUUID());
  replacement = await CareCryptoClient.open({
    actorId: cfg.replacement.id,
    deviceId: dr.device,
    transport: dr,
    storage: new MemoryState(),
    syntheticEphemeral: true,
  });
  const d = replacement;
  await d.flush();
  check(
    (await dr.request<Json>("GET", "/identity")).enrolled === true,
    "replacement staff enrolls its own official SDK device without receiving care access",
  );
  await rejectedHttp(
    () => dr.request("GET", path + "/events"),
    403,
    "unassigned replacement staff cannot retrieve the original care ciphertext",
  );
  await control("replace_assignment");
  const leftSync = await syncNative();
  check(
    ((leftSync.device_lists as Json).left as string[]).includes(
      b.identity.userId,
    ),
    "native incremental sync reports the former care participant left after real assignment revocation",
  );
  const changed = await dr.request<{
    id: string;
    version: number;
    state: string;
  }>("GET", path);
  check(
    changed.state === "awaiting_staff" ||
      changed.state === "awaiting_assignment",
    "real assignment replacement removes the old claimed recipient before a new claim",
  );
  const newClaim = await dr.request<{ conversation: Json }>(
    "POST",
    path + "/claim",
    { submission_id: randomUUID(), expected_version: changed.version },
  );
  check(
    newClaim.conversation.assigned_to_id === cfg.replacement.id,
    "only the newly assigned staff account accepts the replacement request",
  );
  const newRoster = await ar.request<Roster>("GET", path + "/roster");
  check(
    newRoster.generation > roster.generation &&
      newRoster.staff_user_id === d.identity.userId &&
      !newRoster.devices.some((v) => v.user_id === b.identity.userId),
    "real reassignment advances generation and removes the former provider from recipient devices",
  );
  const changedSync = await syncNative();
  check(
    ((changedSync.device_lists as Json).changed as string[]).includes(
      d.identity.userId,
    ),
    "native incremental sync reports the new claimed care endpoint",
  );
  await rejectedHttp(
    () => br.request("GET", path + "/events"),
    403,
    "formerly assigned staff loses real HTTP ciphertext read access",
  );
  await rejectedHttp(
    () => br.request("POST", path + "/events", reply as unknown as Json),
    403,
    "formerly assigned staff cannot replay its old successful encrypted send receipt",
  );
  await rejectedHttp(
    () =>
      br.request("POST", "/keys/query", {
        conversation_id: conversation,
        request: { device_keys: { [alice.userId]: [] } },
      }),
    403,
    "formerly assigned staff cannot query current participant encryption keys",
  );
  const unverifiedReplacement = await native.call<{
    ready: boolean;
    unverifiedDeviceIds: string[];
  }>("prepareRoom", { roster: newRoster });
  check(
    !unverifiedReplacement.ready,
    "native endpoint does not automatically trust the replacement care device",
  );
  await drainNative();
  await d.discover(conversation, newRoster);
  await rejected(
    () => d.prepare(conversation, newRoster),
    "replacement staff endpoint requires a direct trusted comparison before reading new care text",
  );
  await native.call("verifyDeviceFingerprint", {
    userId: d.identity.userId,
    deviceId: d.identity.deviceId,
    ed25519: d.identity.identityKeys.ed25519,
  });
  await d.verifyFingerprint(
    alice.userId,
    alice.deviceId,
    alice.identityKeys.ed25519,
  );
  let replacementPrepared = false;
  for (let loop = 0; loop < 8; loop++) {
    const value = await native.call<{
      ready: boolean;
      unverifiedDeviceIds: string[];
    }>("prepareRoom", { roster: newRoster });
    if (value.ready) {
      replacementPrepared = true;
      break;
    }
    if (value.unverifiedDeviceIds.length)
      throw new Error("Replacement care fingerprint is not verified");
    await drainNative();
  }
  check(
    replacementPrepared,
    "native rotates the outbound session and shares a fresh key only with the verified replacement endpoint",
  );
  const priorCareReply = await native.call<Json>("decryptEvent", {
    event: returned.event,
  });
  check(
    (priorCareReply.content as Json).body === cfg.sentinels[1],
    "previously authenticated care reply remains readable from encrypted local evidence after provider revocation",
  );
  check(
    ((await b.decrypt(sent.event)).content as Json).body === cfg.sentinels[0],
    "former endpoint retains only the already authenticated message it previously received",
  );
  const changedEvidence = structuredClone(returned.event);
  changedEvidence.content.ciphertext = "changed";
  await rejected(
    () => native.call("decryptEvent", { event: changedEvidence }),
    "historical cache never releases plaintext for modified bytes under an old event ID",
  );
  await d.sync();
  await rejected(
    () => native.call("prepareRoom", { roster }),
    "native endpoint rejects rollback to the old provider roster generation",
  );
  const replacementSubmission = randomUUID();
  const newPacket = await native.call<Json>("encryptAndStage", {
    conversationId: conversation,
    roomId: newRoster.room_id,
    rosterGeneration: newRoster.generation,
    submissionId: replacementSubmission,
    eventType: "m.room.message",
    content: { msgtype: "m.text", body: cfg.sentinels[2] },
  });
  const deliveredNew = await ar.request<{ event: CipherEvent }>(
    "POST",
    path + "/events",
    {
      submission_id: newPacket.submission_id,
      roster_generation: newPacket.roster_generation,
      type: newPacket.type,
      content: newPacket.content,
    },
  );
  const replacementOpened = await d.decrypt(deliveredNew.event);
  check(
    (replacementOpened.content as Json).body === cfg.sentinels[2],
    "native member sends new private text to the explicitly verified replacement provider",
  );
  await rejected(
    () =>
      b.machine.decryptRoomEvent(
        JSON.stringify(deliveredNew.event),
        new RoomId(deliveredNew.event.room_id),
        new DecryptionSettings(TrustRequirement.Untrusted),
      ),
    "former provider actual SDK lacks the fresh post-revocation member session key",
  );
  const newReply = await d.encryptAndStage(
    conversation,
    newRoster,
    randomUUID(),
    { msgtype: "m.text", body: cfg.sentinels[3] },
  );
  const deliveredReply = await dr.request<{ event: CipherEvent }>(
    "POST",
    path + "/events",
    newReply as unknown as Json,
  );
  await d.acknowledge(newReply.submission_id);
  await syncNative();
  const nativeReplacementReply = await native.call<Json>("decryptEvent", {
    event: deliveredReply.event,
  });
  check(
    (nativeReplacementReply.content as Json).body === cfg.sentinels[3],
    "replacement provider sends an actual SDK encrypted reply back to the native member",
  );
  await rejected(
    () =>
      b.machine.decryptRoomEvent(
        JSON.stringify(deliveredReply.event),
        new RoomId(deliveredReply.event.room_id),
        new DecryptionSettings(TrustRequirement.Untrusted),
      ),
    "former provider actual SDK cannot decrypt copied replacement-provider ciphertext",
  );
  await rejectedHttp(
    () =>
      ar.request("POST", path + "/events", {
        submission_id: randomUUID(),
        roster_generation: roster.generation,
        type: "m.room.encrypted",
        content: packet.content,
      }),
    409,
    "old-generation ciphertext cannot be newly submitted after real reassignment",
  );
  await native.call("clearPending", { submissionId: replacementSubmission });

  stage = "actual SDK forwarded-key provenance";
  // A second, UNVERIFIED device on the currently claimed provider account is an
  // adversarial endpoint. It never receives approval from either receiver.
  const er = new Relay(cfg.replacement.token, randomUUID());
  adversary = await CareCryptoClient.open({
    actorId: cfg.replacement.id,
    deviceId: er.device,
    transport: er,
    storage: new MemoryState(),
    syntheticEphemeral: true,
  });
  const e = adversary;
  await e.flush();
  const probeRoster = await ar.request<Roster>("GET", path + "/roster");
  const unknownNative = await native.call<{
    ready: boolean;
    unverifiedDeviceIds: string[];
  }>("prepareRoom", { roster: probeRoster });
  check(
    !unknownNative.ready &&
      unknownNative.unverifiedDeviceIds.includes(e.identity.deviceId),
    "native refuses new health encryption when an unverified extra care device appears",
  );
  await rejected(
    () => d.prepare(conversation, probeRoster),
    "existing browser care endpoint also blocks an unverified extra device",
  );
  await e.discover(conversation, probeRoster);
  // The adversary knows recipients' public keys, but neither recipient approves
  // the adversarial device. Any key payload is exported only in endpoint RAM and
  // sent onward solely through the official SDK's Olm encryption method.
  await e.verifyFingerprint(
    alice.userId,
    alice.deviceId,
    alice.identityKeys.ed25519,
  );
  await e.verifyFingerprint(
    d.identity.userId,
    d.identity.deviceId,
    d.identity.identityKeys.ed25519,
  );
  const missing = await e.machine.getMissingSessions([
    new UserId(alice.userId),
    new UserId(d.identity.userId),
  ]);
  if (missing) {
    if (!missing.id) throw new Error("SDK claim descriptor missing");
    const response = await er.request("POST", "/keys/claim", {
      conversation_id: conversation,
      request_id: missing.id,
      request: JSON.parse(missing.body) as Json,
    });
    await e.machine.markRequestAsSent(
      missing.id,
      missing.type,
      JSON.stringify(response),
    );
  }
  await e.machine.invalidateGroupSession(new RoomId(probeRoster.room_id));
  const settings = new EncryptionSettings();
  settings.algorithm = EncryptionAlgorithm.MegolmV1AesSha2;
  settings.historyVisibility = HistoryVisibility.Joined;
  settings.rotationPeriod = 3_600_000_000n;
  settings.rotationPeriodMessages = 100n;
  settings.sharingStrategy = CollectStrategy.onlyTrustedDevices();
  // No returned direct share is delivered or falsely acknowledged. This keeps
  // both receivers from obtaining the fresh session via a trusted m.room_key.
  await e.machine.shareRoomKey(
    new RoomId(probeRoster.room_id),
    [new UserId(e.identity.userId)],
    settings,
  );
  const probeContents: Json[] = [];
  for (const marker of [cfg.sentinels[4], cfg.sentinels[5]])
    probeContents.push(
      JSON.parse(
        await e.machine.encryptRoomEvent(
          new RoomId(probeRoster.room_id),
          "m.room.message",
          JSON.stringify({ msgtype: "m.text", body: marker }),
        ),
      ) as Json,
    );
  const exports = JSON.parse(
    await e.machine.exportRoomKeys(
      (session) =>
        session.roomId.toString() === probeRoster.room_id &&
        session.sessionId === probeContents[0]!.session_id,
    ),
  ) as Json[];
  check(
    exports.length === 1 && typeof exports[0]!.session_key === "string",
    "forwarded-key negative uses a real SDK-generated fresh Megolm session",
  );
  const exported = exports[0]!;
  const forwarded: Json = {
    algorithm: "m.megolm.v1.aes-sha2",
    room_id: probeRoster.room_id,
    session_id: exported.session_id,
    session_key: exported.session_key,
    sender_key: d.identity.identityKeys.curve25519,
    sender_claimed_ed25519_key: d.identity.identityKeys.ed25519,
    forwarding_curve25519_key_chain: [],
  };
  const devicePackets: Record<string, Record<string, Json>> = {};
  for (const recipient of [
    { user: alice.userId, device: alice.deviceId },
    { user: d.identity.userId, device: d.identity.deviceId },
  ]) {
    const endpoint = await e.machine.getDevice(
      new UserId(recipient.user),
      new DeviceId(recipient.device),
      0,
    );
    if (!endpoint) throw new Error("Provenance recipient device missing");
    const encrypted = JSON.parse(
      await endpoint.encryptToDeviceEvent(
        "m.forwarded_room_key",
        forwarded,
        CollectStrategy.onlyTrustedDevices(),
      ),
    ) as Json;
    (devicePackets[recipient.user] ??= {})[recipient.device] = encrypted;
  }
  await er.request("PUT", `/to-device/m.room.encrypted/${randomUUID()}`, {
    conversation_id: conversation,
    roster_generation: probeRoster.generation,
    request: { messages: devicePackets },
  });
  const probeEvents: CipherEvent[] = [];
  for (const content of probeContents) {
    const result = await er.request<{ event: CipherEvent }>(
      "POST",
      path + "/events",
      {
        submission_id: randomUUID(),
        roster_generation: probeRoster.generation,
        type: "m.room.encrypted",
        content,
      },
    );
    probeEvents.push(result.event);
  }
  for (let i = 0; i < probeEvents.length; i++) {
    const valid = await e.machine.decryptRoomEvent(
      JSON.stringify(probeEvents[i]!),
      new RoomId(probeRoster.room_id),
      new DecryptionSettings(TrustRequirement.Untrusted),
    );
    check(
      (JSON.parse(valid.event).content as Json).body === cfg.sentinels[4 + i],
      "provenance probe ciphertext is valid in its actual SDK sender before metadata spoofing",
    );
  }
  await syncNative();
  await d.sync();
  const spoofed = probeEvents.map((event) => ({
    ...event,
    content: {
      ...event.content,
      sender_key: d.identity.identityKeys.curve25519,
      device_id: d.identity.deviceId,
    },
  }));
  await rejected(
    () => native.call("decryptEvent", { event: spoofed[0] }),
    "native rejects an Olm-forwarded room key falsely claiming an already trusted provider identity",
  );
  await rejected(
    () => d.decrypt(spoofed[1]!),
    "browser rejects forwarded or insecure-origin room material despite matching claimed trusted keys",
  );
  check(
    wire.every((value) => !value.includes(exported.session_key as string)),
    "exported private room key appears only inside SDK Olm ciphertext, never plaintext on HTTP",
  );
  await dr.request("POST", `/devices/${er.device}/revoke`, {
    submission_id: randomUUID(),
  });
  await rejectedHttp(
    () => er.request("GET", "/identity"),
    409,
    "explicitly revoked adversarial device cannot resume relay requests",
  );

  stage = "native member without a care assignment";
  const unassigned = await native.call<typeof alice>("initialize", {
    memberId: cfg.other.id,
  });
  const unassignedRelay = new Relay(cfg.other.token, unassigned.deviceId);
  for (let loop = 0; loop < 8; loop++) {
    const outgoing = await native.call<
      Array<{ id: string; type: string; body: Json }>
    >("outgoingRequests", { memberId: cfg.other.id });
    if (!outgoing.length) break;
    for (const request of outgoing) {
      let response: unknown;
      if (request.type === "keys_upload")
        response = await unassignedRelay.request(
          "POST",
          "/keys/upload",
          request.body,
        );
      else if (request.type === "keys_query")
        response = await unassignedRelay.request("POST", "/keys/query", {
          request: request.body,
        });
      else
        throw new GateFailure(
          "unassigned member attempted a private peer key exchange",
        );
      await native.call("markRequestAsSent", {
        memberId: cfg.other.id,
        id: request.id,
        type: request.type,
        response,
      });
    }
  }
  const ownIdentity = await unassignedRelay.request<Json>("GET", "/identity");
  check(
    ownIdentity.enrolled === true && ownIdentity.care_team_linked === false,
    "actual native member can enroll without an assigned care team",
  );
  const emptyInbox = await unassignedRelay.request<{ results: Json[] }>(
    "GET",
    "/conversations",
  );
  check(
    emptyInbox.results.length === 0,
    "unassigned member loads an honest empty inbox without gaining staff access",
  );
  const localStart = await unassignedRelay.request<{ conversation: Json }>(
    "POST",
    "/conversations",
    { submission_id: randomUUID() },
  );
  const localConversation = localStart.conversation.id as string;
  for (const [origin, body] of [
    ["member", cfg.sentinels[0]],
    ["automated_assistant", "Controlled endpoint-only automated welcome."],
  ])
    await native.call("appendLocalEvent", {
      memberId: cfg.other.id,
      conversationId: localConversation,
      event: {
        id: randomUUID(),
        origin,
        body,
        created_at: new Date().toISOString(),
      },
    });
  const helperHistory = await native.call<Json[]>("readLocalEvents", {
    memberId: cfg.other.id,
    conversationId: localConversation,
  });
  check(
    helperHistory.length === 2 &&
      helperHistory[1]!.origin === "automated_assistant",
    "unassigned native member retains first text and automated helper reply only in encrypted local history",
  );
  const pendingCare = await unassignedRelay.request<{ conversation: Json }>(
    "POST",
    `/conversations/${localConversation}/actions`,
    {
      submission_id: randomUUID(),
      expected_version: localStart.conversation.version,
      action: "request_care",
    },
  );
  check(
    pendingCare.conversation.state === "awaiting_assignment" &&
      pendingCare.conversation.assigned_to_id === null,
    "unassigned care request stays honestly pending without inventing a provider",
  );
  const noSharedText = await unassignedRelay.request<{ results: Json[] }>(
    "GET",
    `/conversations/${localConversation}/events`,
  );
  check(
    noSharedText.results.length === 0,
    "unassigned helper and first message never become relay text or ciphertext for a general staff queue",
  );
  await rejectedHttp(
    () => dr.request("GET", `/conversations/${localConversation}/events`),
    403,
    "staff assigned to another member cannot read the unassigned member request",
  );
  const restoredMember = await native.call<typeof alice>("initialize");
  check(
    restoredMember.deviceId === alice.deviceId &&
      restoredMember.identityKeys.ed25519 === alice.identityKeys.ed25519,
    "switching local accounts restores the original member crypto identity without regenerating keys",
  );

  stage = "real session expiry and revocation";
  check(
    (await cr.request<Json>("GET", "/identity")).actor_id === cfg.other.id,
    "third account has a real active session before expiry control",
  );
  await control("expire_other_session");
  await rejectedHttp(
    () => cr.request("GET", "/identity"),
    401,
    "actually expired third-account session is rejected by the real authorization bridge",
  );
  await control("revoke_member_session");
  await rejectedHttp(
    () => ar.request("GET", "/identity"),
    401,
    "actually revoked member session cannot resume encrypted relay access",
  );
  stage = "plaintext absence and final native journal loss";
  check(
    wire.every((value) =>
      cfg.sentinels.every((sentinel) => !value.includes(sentinel)),
    ),
    "no care plaintext appears in actual HTTP request or response bodies",
  );
  const journal = join(
    cfg.nativeDirectory,
    cfg.member.id.toLowerCase(),
    "endpoint-state.aes",
  );
  const sealedJournal = await readFile(journal);
  check(
    cfg.sentinels.every((value) => !sealedJournal.includes(Buffer.from(value))),
    "native trust/history/outbox journal is encrypted at rest",
  );
  await unlink(journal);
  await rejected(
    () => native.call("initialize"),
    "missing established journal fails recovery instead of silently resetting trust and receipts",
  );
  await rejected(
    () => native.call("outgoingRequests"),
    "failed recovery initialization leaves no active native crypto account",
  );
  console.log(JSON.stringify({ passed: checks.length, checks }));
} catch (error) {
  const reason =
    error instanceof GateFailure
      ? error.message
      : error instanceof CryptoBoundaryError
        ? error.code
        : error instanceof NativeFailure
          ? error.message
          : error instanceof RelayFailure
            ? `relay_${error.status}_${error.code}_${error.operation}_after_${checks.length}_checks`
            : `gate_rejected_after_${checks.length}_checks`;
  throw new Error(`Synthetic encryption gate failed at ${stage}: ${reason}`);
} finally {
  bob?.close();
  charlie?.close();
  replacement?.close();
  adversary?.close();
  await native.close();
  controlInput.close();
  process.stdin.pause();
}
