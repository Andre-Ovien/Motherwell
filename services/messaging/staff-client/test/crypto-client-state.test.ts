import { test } from "node:test";
import assert from "node:assert/strict";
import { createPublicKey, randomUUID, randomBytes, verify } from "node:crypto";
import {
  initAsync,
  RequestType,
  ShieldStateCode,
  ShieldColor,
  type OutgoingRequest,
} from "@matrix-org/matrix-sdk-crypto-wasm";
import {
  CareCryptoClient,
  CryptoBoundaryError,
  type ClientState,
  type EncryptedStateStore,
  type RelayTransport,
  type Json,
  type Roster,
  type CipherEvent,
  type ConversationDeviceProofs,
} from "../src/crypto-client.js";
await initAsync();
class StateStore implements EncryptedStateStore {
  saved: ClientState | null = null;
  rejectScopes = false;
  rejectVerified = false;
  async load() {
    return structuredClone(this.saved);
  }
  async save(value: ClientState) {
    if (this.rejectScopes && Object.keys(value.requestScopes ?? {}).length)
      throw new Error("Synthetic storage failure");
    if (this.rejectVerified && Object.keys(value.verifiedEvents ?? {}).length)
      throw new Error("Synthetic verified-history storage failure");
    this.saved = structuredClone(value);
  }
}
const key = () => randomBytes(32).toString("base64").replace(/=+$/, "");
function request(id: string, type: RequestType, body: Json): OutgoingRequest {
  return {
    id,
    type,
    body: JSON.stringify(body),
    event_type: "m.room.encrypted",
    txn_id: id,
  } as unknown as OutgoingRequest;
}
function setup() {
  const actor = randomUUID(),
    peer = randomUUID(),
    cid = randomUUID(),
    uid = `@${actor}:motherwell.local`,
    peerUser = `@${peer}:motherwell.local`,
    ownKeys = { ed25519: key(), curve25519: key() },
    peerKeys = { ed25519: key(), curve25519: key() },
    own = "STAFF",
    other = "MEMBER",
    store = new StateStore(),
    calls: { method: string; path: string; body: Json | undefined }[] = [],
    marks: string[] = [],
    invalidated: string[] = [];
  let shares = 0,
    failShare = false,
    failClaim = false;
  const device = {
    deviceId: { toString: () => other },
    ed25519Key: { toBase64: () => peerKeys.ed25519 },
    curve25519Key: { toBase64: () => peerKeys.curve25519 },
    setLocalTrust: async () => undefined,
    isLocallyTrusted: () => true,
    isBlacklisted: () => false,
    isDeleted: () => false,
  };
  const state: ClientState = {
    ownIdentity: ownKeys,
    pins: { [`${peerUser}|${other}`]: peerKeys },
    staged: {},
    pending: {},
    rooms: {},
    requestScopes: {},
    cancelledRequests: [],
  };
  const pending: OutgoingRequest[] = [],
    machine = {
      identityKeys: {
        ed25519: { toBase64: () => ownKeys.ed25519 },
        curve25519: { toBase64: () => ownKeys.curve25519 },
      },
      userId: { toString: () => uid },
      deviceId: { toString: () => own },
      outgoingRequests: async () => [...pending],
      markRequestAsSent: async (id: string) => {
        marks.push(id);
        const i = pending.findIndex((r) => r.id === id);
        if (i >= 0) pending.splice(i, 1);
      },
      updateTrackedUsers: async () => undefined,
      getUserDevices: async (u: { toString: () => string }) => ({
        devices: () => (u.toString() === uid ? [] : [device]),
        get: (id: { toString(): string }) => u.toString() === peerUser && id.toString() === other ? device : undefined,
      }),
      invalidateGroupSession: async (r: { toString: () => string }) => {
        invalidated.push(r.toString());
      },
      getMissingSessions: async (): Promise<OutgoingRequest | null> => null,
      shareRoomKey: async () => {
        const r = request(`share-${++shares}`, RequestType.ToDevice, {
          messages: { [peerUser]: { [other]: { opaque: "synthetic" } } },
        });
        pending.push(r);
        return [r];
      },
      decryptRoomEvent: async () => ({}),
    };
  const transport: RelayTransport = {
    async request<T>(method: string, path: string, body?: Json): Promise<T> {
      if (path.startsWith("/to-device/")) {
        assert.ok(
          store.saved?.requestScopes?.[path.split("/").at(-1)!],
          "binding must be durable before share",
        );
      }
      calls.push({
        method,
        path,
        body: body ? structuredClone(body) : undefined,
      });
      if (failClaim && path === "/keys/claim")
        throw new Error("Synthetic claim network failure");
      if (failShare && path.startsWith("/to-device/"))
        throw new Error("Synthetic network failure");
      return {} as T;
    },
  };
  const client = Reflect.construct(CareCryptoClient, [
    machine,
    transport,
    store,
    state,
  ]) as CareCryptoClient;
  const roster: Roster = {
    room_id: `!${cid}:motherwell.local`,
    generation: 1,
    member_user_id: peerUser,
    staff_user_id: uid,
    devices: [
      {
        user_id: uid,
        device_id: own,
        keys: {
          [`ed25519:${own}`]: ownKeys.ed25519,
          [`curve25519:${own}`]: ownKeys.curve25519,
        },
      },
      {
        user_id: peerUser,
        device_id: other,
        keys: {
          [`ed25519:${other}`]: peerKeys.ed25519,
          [`curve25519:${other}`]: peerKeys.curve25519,
        },
      },
    ],
  };
  return {
    client,
    machine,
    state,
    store,
    calls,
    marks,
    invalidated,
    pending,
    roster,
    cid,
    uid,
    peerUser,
    own,
    other,
    ownKeys,
    peerKeys,
    setFailShare: (value: boolean) => {
      failShare = value;
    },
    setFailClaim: (value: boolean) => {
      failClaim = value;
    },
  };
}
const code = (expected: string) => (e: unknown) =>
  e instanceof CryptoBoundaryError && e.code === expected;
test("global SDK key queries never inherit an active conversation scope", async () => {
  const f = setup(),
    roomB = randomUUID();
  f.pending.push(
    request("query", RequestType.KeysQuery, {
      device_keys: {
        [f.peerUser]: [],
        [`@${randomUUID()}:motherwell.local`]: [],
      },
    }),
  );
  await f.client.flush(roomB, 9);
  assert.equal(f.calls.length, 1);
  assert.equal(f.calls[0]!.path, "/keys/query");
  assert.deepEqual(Object.keys(f.calls[0]!.body!), ["request"]);
  assert.deepEqual(f.marks, ["query"]);
});
test("failed room share remains bound to original room during another room flush", async () => {
  const f = setup();
  f.setFailShare(true);
  await assert.rejects(f.client.prepare(f.cid, f.roster));
  assert.equal(f.calls[0]!.body!.conversation_id, f.cid);
  f.setFailShare(false);
  await f.client.flush(randomUUID(), 99);
  assert.equal(f.calls[1]!.body!.conversation_id, f.cid);
  assert.equal(f.calls[1]!.body!.roster_generation, 1);
  assert.deepEqual(f.marks, ["share-1"]);
});
test("failed OTK claim keeps its original room when a different room is active", async () => {
  const f = setup();
  let issued = false;
  f.machine.getMissingSessions = async () => {
    if (issued) return null;
    issued = true;
    const claim = request("claim-original", RequestType.KeysClaim, {
      one_time_keys: { [f.peerUser]: { MEMBER: "signed_curve25519" } },
    });
    f.pending.push(claim);
    return claim;
  };
  f.setFailClaim(true);
  await assert.rejects(f.client.prepare(f.cid, f.roster));
  assert.equal(f.calls[0]!.body!.conversation_id, f.cid);
  f.setFailClaim(false);
  await f.client.flush(randomUUID(), 42);
  assert.equal(f.calls[1]!.body!.conversation_id, f.cid);
  assert.deepEqual(f.marks, ["claim-original"]);
});
test("roster advance cancels an old share without fake acknowledgement and generates a new one", async () => {
  const f = setup();
  f.setFailShare(true);
  await assert.rejects(f.client.prepare(f.cid, f.roster));
  f.setFailShare(false);
  await f.client.prepare(f.cid, { ...f.roster, generation: 2 });
  assert.ok(f.state.cancelledRequests!.includes("share-1"));
  assert.deepEqual(f.marks, ["share-2"]);
  assert.equal(f.calls.filter((c) => c.path.endsWith("share-1")).length, 1);
  assert.equal(
    f.calls.find((c) => c.path.endsWith("share-2"))!.body!.roster_generation,
    2,
  );
  assert.deepEqual(f.invalidated, [f.roster.room_id]);
});
test("unknown unbound device messages fail closed with no HTTP or fake SDK success", async () => {
  const f = setup();
  f.pending.push(request("unknown", RequestType.ToDevice, { messages: {} }));
  await assert.rejects(f.client.flush(f.cid, 1), code("crypto_scope_missing"));
  assert.equal(f.calls.length, 0);
  assert.equal(f.marks.length, 0);
});
test("failed binding checkpoint cannot leak a merely in-memory share on retry", async () => {
  const f = setup();
  f.store.rejectScopes = true;
  await assert.rejects(f.client.prepare(f.cid, f.roster));
  assert.equal(f.calls.length, 0);
  await assert.rejects(f.client.flush(f.cid, 1));
  assert.equal(f.calls.length, 0);
  f.store.rejectScopes = false;
  await f.client.flush(f.cid, 1);
  assert.equal(f.calls.length, 1);
  assert.ok(f.store.saved?.requestScopes?.["share-1"]);
});
test("generation rollback is rejected before any key traffic", async () => {
  const f = setup();
  await f.client.prepare(f.cid, { ...f.roster, generation: 4 });
  f.calls.length = 0;
  await assert.rejects(
    f.client.prepare(f.cid, { ...f.roster, generation: 3 }),
    code("roster_changed"),
  );
  assert.equal(f.calls.length, 0);
});
test("SDK authenticity failures and forwarded origin are rejected before releasing pinned plaintext", async () => {
  const f = setup(),
    event: CipherEvent = {
      event_id: "$synthetic",
      room_id: f.roster.room_id,
      sender: f.peerUser,
      type: "m.room.encrypted",
      content: {},
      origin_server_ts: 1,
    };
  let currentCode: ShieldStateCode | undefined = ShieldStateCode.UnsignedDevice,
    forwarder: undefined | object;
  f.machine.decryptRoomEvent = async () => ({
    sender: { toString: () => f.peerUser },
    senderDevice: { toString: () => f.other },
    senderCurve25519Key: f.peerKeys.curve25519,
    senderClaimedEd25519Key: f.peerKeys.ed25519,
    event: JSON.stringify({
      sender: f.peerUser,
      type: "m.room.message",
      content: { msgtype: "m.text", body: "Synthetic verified text" },
    }),
    forwarder,
    forwarderDevice: undefined,
    forwardingCurve25519KeyChain: [],
    shieldState: () => ({
      code: currentCode,
      color: currentCode === undefined ? ShieldColor.None : ShieldColor.Red,
    }),
  });
  for (const blocked of [
    ShieldStateCode.AuthenticityNotGuaranteed,
    ShieldStateCode.MismatchedSender,
    ShieldStateCode.UnknownDevice,
    ShieldStateCode.VerificationViolation,
  ]) {
    currentCode = blocked;
    await assert.rejects(f.client.decrypt(event), code("unverified_device"));
  }
  currentCode = ShieldStateCode.UnsignedDevice;
  assert.equal((await f.client.decrypt(event)).sender, f.peerUser);
  event.event_id = "$second-verified-event";
  currentCode = ShieldStateCode.UnverifiedIdentity;
  assert.equal((await f.client.decrypt(event)).sender, f.peerUser);
  event.event_id = "$new-forwarded-event";
  forwarder = {};
  await assert.rejects(f.client.decrypt(event), code("unverified_device"));
  // Already verified evidence remains readable, but never supplies plaintext
  // for changed bytes under an old event ID or an unseen insecure packet.
  event.event_id = "$synthetic";
  f.store.rejectVerified = true;
  await assert.rejects(f.client.decrypt(event));
  f.store.rejectVerified = false;
  assert.equal((await f.client.decrypt(event)).sender, f.peerUser);
  await assert.rejects(
    f.client.decrypt({ ...event, content: { ciphertext: "changed" } }),
    code("identity_changed"),
  );
});

test("dashboard verifies exact independent phone keys and can immediately prepare a reply", async () => {
  const f = setup();
  const pin = `${f.peerUser}|${f.other}`;
  delete f.state.pins[pin];
  const proofs = {member_id: f.peerUser.slice(1).split(":")[0]!, conversation_id: f.cid,
    generation: f.roster.generation, devices: [{ device_id: f.other, ...f.peerKeys }]};
  await f.client.verifyAttestedMember(f.roster, {...proofs, devices: []}, () => true);
  assert.equal(f.state.pins[pin], undefined);
  await f.client.verifyAttestedMember(f.roster, proofs, () => true);
  assert.deepEqual(f.state.pins[pin], f.peerKeys);
  assert.equal(f.client.unpinnedMemberDevices(f.roster).length, 0);
  await f.client.prepare(f.cid, f.roster);
});

test("dashboard never pins a mismatch, a different conversation or a stale browser", async () => {
  const f = setup();
  const pin = `${f.peerUser}|${f.other}`;
  delete f.state.pins[pin];
  const device = {device_id:f.other, ...f.peerKeys};
  const proofs = {member_id: f.peerUser.slice(1).split(":")[0]!, conversation_id:f.cid,
    generation:f.roster.generation, devices:[device]};
  for (const field of ["ed25519","curve25519"] as const) {
    await assert.rejects(f.client.verifyAttestedMember(f.roster,
      {...proofs,devices:[{...device,[field]:key()}]}, () => true), code("identity_changed"));
  }
  for (const replacement of [{member_id: randomUUID()}, {conversation_id: randomUUID()}, {generation: 999}]) {
    await assert.rejects(f.client.verifyAttestedMember(f.roster, {...proofs,...replacement}, () => true), code("roster_changed"));
  }
  await assert.rejects(f.client.verifyAttestedMember(f.roster, proofs, () => false), code("account_changed"));
  assert.equal(f.state.pins[pin], undefined);
  // Even a matching proof and relay roster cannot override a conflicting SDK directory.
  const bundle = f.roster.devices.find(d => d.device_id === f.other)!;
  const changedCurve = key();
  bundle.keys[`curve25519:${f.other}`] = changedCurve;
  await assert.rejects(f.client.verifyAttestedMember(f.roster, {...proofs, devices:[{...device, curve25519:changedCurve}]}, () => true), code("identity_changed"));
  assert.equal(f.state.pins[pin], undefined);
  bundle.keys[`curve25519:${f.other}`] = device.curve25519;
  const formerPin = {ed25519:key(), curve25519:key()};
  f.state.pins[pin] = formerPin;
  await assert.rejects(f.client.verifyAttestedMember(f.roster, proofs, () => true), code("identity_changed"));
  assert.deepEqual(f.state.pins[pin], formerPin);
});

function withStaffSibling() {
  const f = setup();
  // Device IDs are scoped to the account and may coincide across accounts.
  const siblingId = f.other;
  const siblingKeys = { ed25519: key(), curve25519: key() };
  const sdkKeys = { ...siblingKeys };
  const availability = { blacklisted: false, deleted: false };
  const originalDirectory = f.machine.getUserDevices;
  let trusted = false;
  const sibling = {
    deviceId: { toString: () => siblingId },
    ed25519Key: { toBase64: () => sdkKeys.ed25519 },
    curve25519Key: { toBase64: () => sdkKeys.curve25519 },
    setLocalTrust: async (): Promise<undefined> => {
      trusted = true;
      return undefined;
    },
    isLocallyTrusted: () => trusted,
    isBlacklisted: () => availability.blacklisted,
    isDeleted: () => availability.deleted,
  };
  f.machine.getUserDevices = async (user) => user.toString() === f.uid ? {
    devices: () => [sibling],
    get: (id) => id.toString() === siblingId ? sibling : undefined,
  } : originalDirectory(user);
  f.roster.devices.push({
    user_id: f.uid,
    device_id: siblingId,
    keys: {
      [`ed25519:${siblingId}`]: siblingKeys.ed25519,
      [`curve25519:${siblingId}`]: siblingKeys.curve25519,
    },
  });
  const proofs: ConversationDeviceProofs = {
    conversation_id: f.cid,
    generation: f.roster.generation,
    member_id: f.peerUser.slice(1).split(":")[0]!,
    devices: [{ device_id: f.other, ...f.peerKeys }],
    staff_id: f.uid.slice(1).split(":")[0]!,
    staff_devices: [{ device_id: siblingId, ...siblingKeys }],
  };
  return { ...f, proofs, siblingId, siblingKeys, sdkKeys, availability };
}

test("conversation proofs independently verify staff browsers alongside members", async () => {
  const f = withStaffSibling();
  const staffPin = `${f.uid}|${f.siblingId}`;
  const memberPin = `${f.peerUser}|${f.other}`;
  delete f.state.pins[memberPin];
  assert.deepEqual(f.client.unpinnedDevices(f.roster).map((device) => device.user_id), [f.peerUser, f.uid]);

  await f.client.verifyAttestedMember(f.roster, f.proofs, () => true);
  assert.deepEqual(f.state.pins[memberPin], f.peerKeys);
  assert.equal(f.state.pins[staffPin], undefined);
  await f.client.verifyAttestedDevices(f.roster, { ...f.proofs, staff_devices: [] }, () => true);
  assert.equal(f.state.pins[staffPin], undefined);
  await assert.rejects(f.client.prepare(f.cid, f.roster), code("unverified_device"));

  await f.client.verifyAttestedDevices(f.roster, {
    ...f.proofs,
    staff_devices: [...f.proofs.staff_devices, { device_id: f.own, ...f.ownKeys }],
  }, () => true);
  assert.deepEqual(f.store.saved?.pins[staffPin], f.siblingKeys);
  assert.equal(f.state.pins[`${f.uid}|${f.own}`], undefined);
  assert.deepEqual(f.client.unpinnedDevices(f.roster), []);
  await f.client.prepare(f.cid, f.roster);
});

test("staff proofs never pin another account, conflicting SDK keys or revoked devices", async () => {
  const f = withStaffSibling();
  const staffPin = `${f.uid}|${f.siblingId}`;
  for (const replacement of [
    { staff_id: randomUUID() },
    { member_id: randomUUID() },
    { conversation_id: randomUUID() },
    { generation: 9 },
  ]) {
    await assert.rejects(f.client.verifyAttestedDevices(f.roster, { ...f.proofs, ...replacement }, () => true), code("roster_changed"));
  }
  await assert.rejects(f.client.verifyAttestedDevices({ ...f.roster, staff_user_id: f.peerUser }, f.proofs, () => true), code("roster_changed"));
  await assert.rejects(f.client.verifyAttestedDevices(f.roster, { ...f.proofs, staff_devices: f.proofs.devices }, () => true), code("identity_changed"));
  await assert.rejects(f.client.verifyAttestedDevices(f.roster, {
    ...f.proofs, staff_devices: [...f.proofs.staff_devices, ...f.proofs.devices],
  }, () => true), code("identity_changed"));
  await assert.rejects(f.client.verifyAttestedDevices(f.roster, f.proofs, () => false), code("account_changed"));

  f.sdkKeys.curve25519 = key();
  await assert.rejects(f.client.verifyAttestedDevices(f.roster, f.proofs, () => true), code("identity_changed"));
  f.sdkKeys.curve25519 = f.siblingKeys.curve25519;
  for (const status of ["blacklisted", "deleted"] as const) {
    f.availability[status] = true;
    await assert.rejects(f.client.verifyAttestedDevices(f.roster, f.proofs, () => true), code("identity_changed"));
    f.availability[status] = false;
  }
  const own = f.roster.devices.find((device) => device.user_id === f.uid && device.device_id === f.own)!;
  own.keys[`ed25519:${f.own}`] = key();
  await assert.rejects(f.client.verifyAttestedDevices(f.roster, f.proofs, () => true), code("identity_changed"));
  own.keys[`ed25519:${f.own}`] = f.ownKeys.ed25519;
  assert.equal(f.state.pins[staffPin], undefined);

  const formerPin = { ed25519: key(), curve25519: key() };
  f.state.pins[staffPin] = formerPin;
  await assert.rejects(f.client.verifyAttestedDevices(f.roster, f.proofs, () => true), code("identity_changed"));
  assert.deepEqual(f.state.pins[staffPin], formerPin);
});

test("a staff browser signs its actor and both messaging keys with its actual SDK identity", async () => {
  const actor = randomUUID();
  const client = await CareCryptoClient.open({
    actorId: actor, deviceId: "STAFF_DEVICE_123456", syntheticEphemeral: true,
    storage: new StateStore(), transport: {async request() { throw Error("unexpected network request"); }},
  });
  try {
    const {device_id, ed25519, curve25519, signature} = await client.staffDeviceProof();
    const key = createPublicKey({key: {kty: "OKP", crv: "Ed25519", x: Buffer.from(ed25519, "base64").toString("base64url")}, format: "jwk"});
    const statement = ["motherwell/staff-messaging-device/v1", actor, device_id, ed25519, curve25519].join("\n");
    assert.equal(verify(null, Buffer.from(statement), key, Buffer.from(signature, "base64")), true);
  } finally { client.close(); }
});
