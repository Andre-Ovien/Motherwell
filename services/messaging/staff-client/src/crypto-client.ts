import {
  initAsync,
  OlmMachine,
  UserId,
  DeviceId,
  RoomId,
  RequestType,
  LocalTrust,
  DeviceLists,
  EncryptionSettings,
  EncryptionAlgorithm,
  HistoryVisibility,
  CollectStrategy,
  DecryptionSettings,
  TrustRequirement,
  ShieldStateCode,
  ShieldColor,
  type OutgoingRequest,
  type ToDeviceRequest,
  type Device,
} from "@matrix-org/matrix-sdk-crypto-wasm";

export type Json = Record<string, unknown>;
export interface DeviceBundle {
  user_id: string;
  device_id: string;
  keys: Record<string, string>;
}
export interface Roster {
  room_id: string;
  generation: number;
  member_user_id: string;
  staff_user_id: string | null;
  devices: DeviceBundle[];
}
interface DeviceKeyProof {
  device_id: string;
  ed25519: string;
  curve25519: string;
}
export interface MemberDeviceProofs {
  member_id: string;
  conversation_id: string;
  generation: number;
  devices: DeviceKeyProof[];
}
export interface ConversationDeviceProofs extends MemberDeviceProofs {
  staff_id: string;
  staff_devices: DeviceKeyProof[];
}
export interface CipherPacket {
  submission_id: string;
  roster_generation: number;
  type: "m.room.encrypted";
  content: Json;
}
export interface CipherEvent {
  event_id: string;
  room_id: string;
  sender: string;
  type: "m.room.encrypted";
  content: Json;
  origin_server_ts: number;
}
export interface CryptoRequestScope {
  conversation: string;
  generation: number;
  kind: "claim" | "to_device";
  requestHash: string;
}
export interface ClientState {
  verifiedEvents?: Record<string, { digest: string; plaintext: Json }>;
  requestScopes?: Record<string, CryptoRequestScope>;
  cancelledRequests?: string[];
  ownIdentity?: { ed25519: string; curve25519: string };
  pins: Record<string, { ed25519: string; curve25519: string }>;
  staged: Record<
    string,
    { input: string; packet: CipherPacket; conversation: string }
  >;
  pending: Record<string, string>;
  rooms: Record<string, number>;
  syncToken?: string;
  /** Independent mailbox cursors for member-bound staff browser delegations. */
  scopedSyncTokens?: Record<string, string>;
}
export interface EncryptedStateStore {
  load(): Promise<ClientState | null>;
  save(value: ClientState): Promise<void>;
}
export interface RelayTransport {
  request<T>(method: string, path: string, body?: Json): Promise<T>;
}
const emptyState = (): ClientState => ({
  pins: {},
  staged: {},
  pending: {},
  rooms: {},
});
const canonical = (value: unknown): string => {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`;
  if (value && typeof value === "object")
    return `{${Object.keys(value)
      .sort()
      .map((k) => `${JSON.stringify(k)}:${canonical((value as Json)[k])}`)
      .join(",")}}`;
  return JSON.stringify(value);
};
export class CryptoBoundaryError extends Error {
  constructor(readonly code: string) {
    super("Encrypted messaging needs attention before continuing.");
  }
}

/** Actual endpoint crypto. Never instantiate this class in Node relay/SSR code. */
export class CareCryptoClient {
  private constructor(
    readonly machine: OlmMachine,
    readonly transport: RelayTransport,
    private readonly storage: EncryptedStateStore,
    private state: ClientState,
    private readonly syncScope?: string,
  ) {}

  static async open(options: {
    actorId: string;
    deviceId: string;
    storeName?: string;
    unlockSecret?: string;
    storage: EncryptedStateStore;
    transport: RelayTransport;
    syntheticEphemeral?: boolean;
    expectedIdentity?: { ed25519: string; curve25519: string };
    syncScope?: string;
  }): Promise<CareCryptoClient> {
    if (
      !options.syntheticEphemeral &&
      (!options.storeName || !options.unlockSecret)
    )
      throw new CryptoBoundaryError("secure_storage_required");
    const stored = await options.storage.load();
    if (options.expectedIdentity && !stored)
      throw new CryptoBoundaryError("crypto_recovery_required");
    await initAsync();
    const machine = await OlmMachine.initialize(
      new UserId(`@${options.actorId.toLowerCase()}:motherwell.local`),
      new DeviceId(options.deviceId),
      options.storeName,
      options.unlockSecret,
    );
    // Automatic key forwarding and missing-secret recovery are deliberately
    // unavailable until a reviewed verified-device recovery flow exists.
    machine.roomKeyForwardingEnabled = false;
    machine.roomKeyRequestsEnabled = false;
    const actual = {
      ed25519: machine.identityKeys.ed25519.toBase64(),
      curve25519: machine.identityKeys.curve25519.toBase64(),
    };
    for (const expected of [options.expectedIdentity, stored?.ownIdentity])
      if (
        expected &&
        (expected.ed25519 !== actual.ed25519 ||
          expected.curve25519 !== actual.curve25519)
      ) {
        machine.close();
        throw new CryptoBoundaryError("crypto_recovery_required");
      }
    const state = stored ?? emptyState();
    state.ownIdentity = actual;
    state.requestScopes ??= {};
    state.cancelledRequests ??= [];
    try {
      await options.storage.save(state);
    } catch (error) {
      machine.close();
      throw error;
    }
    return new CareCryptoClient(
      machine,
      options.transport,
      options.storage,
      state,
      options.syncScope,
    );
  }

  get identity() {
    const keys = this.machine.identityKeys;
    return {
      userId: this.machine.userId.toString(),
      deviceId: this.machine.deviceId.toString(),
      identityKeys: {
        curve25519: keys.curve25519.toBase64(),
        ed25519: keys.ed25519.toBase64(),
      },
    };
  }
  async staffDeviceProof() {
    const {userId, deviceId, identityKeys: {ed25519, curve25519}} = this.identity;
    const actor = userId.slice(1, userId.indexOf(":"));
    const statement = ["motherwell/staff-messaging-device/v1", actor, deviceId, ed25519, curve25519].join("\n");
    const signatures = await this.machine.sign(statement);
    try {
      const signature = JSON.parse(signatures.asJSON())[userId]?.[`ed25519:${deviceId}`];
      if (typeof signature !== "string") throw new CryptoBoundaryError("identity_mismatch");
      return {device_id: deviceId, ed25519, curve25519, signature};
    } finally {
      signatures.free();
    }
  }

  close(): void {
    this.machine.close();
  }

  private async requestHash(request: OutgoingRequest): Promise<string> {
    const device =
      request.type === RequestType.ToDevice
        ? (request as ToDeviceRequest)
        : null;
    const input = canonical({
      type: request.type,
      body: JSON.parse(request.body),
      ...(device
        ? { eventType: device.event_type, transaction: device.txn_id }
        : {}),
    });
    const digest = await crypto.subtle.digest(
      "SHA-256",
      new TextEncoder().encode(input),
    );
    return Array.from(new Uint8Array(digest), (b) =>
      b.toString(16).padStart(2, "0"),
    ).join("");
  }
  private async bindRequests(
    requests: OutgoingRequest[],
    conversation: string,
    generation: number,
  ): Promise<void> {
    const scopes = (this.state.requestScopes ??= {});
    for (const request of requests) {
      if (
        !request.id ||
        ![RequestType.KeysClaim, RequestType.ToDevice].includes(request.type)
      )
        throw new CryptoBoundaryError("unsupported_crypto_request");
      const hash = await this.requestHash(request),
        old = scopes[request.id];
      if (old) {
        if (old.requestHash !== hash)
          throw new CryptoBoundaryError("submission_conflict");
        continue;
      }
      if (Object.keys(scopes).length >= 10000)
        throw new CryptoBoundaryError("crypto_recovery_required");
      scopes[request.id] = {
        conversation,
        generation,
        kind: request.type === RequestType.ToDevice ? "to_device" : "claim",
        requestHash: hash,
      };
    }
    await this.storage.save(this.state);
  }
  private async cancelStaleShares(
    conversation: string,
    generation: number,
  ): Promise<void> {
    const cancelled = new Set(this.state.cancelledRequests ?? []);
    for (const [id, scope] of Object.entries(this.state.requestScopes ?? {}))
      if (
        scope.kind === "to_device" &&
        scope.conversation === conversation &&
        scope.generation !== generation
      )
        cancelled.add(id);
    this.state.cancelledRequests = [...cancelled].sort();
    await this.storage.save(this.state);
  }
  async flush(_conversation?: string, _generation?: number): Promise<void> {
    for (let iteration = 0; iteration < 8; iteration++) {
      const cancelled = new Set(this.state.cancelledRequests ?? []),
        requests = (await this.machine.outgoingRequests()).filter(
          (r) => !r.id || !cancelled.has(r.id),
        );
      if (!requests.length) return;
      for (const request of requests) await this.dispatch(request);
    }
    throw new CryptoBoundaryError("key_exchange_incomplete");
  }
  private async dispatch(request: OutgoingRequest): Promise<void> {
    if (!request.id)
      throw new CryptoBoundaryError("unsupported_crypto_request");
    if ((this.state.cancelledRequests ?? []).includes(request.id)) return;
    const body = JSON.parse(request.body) as Json;
    let response: unknown;
    switch (request.type) {
      case RequestType.KeysUpload:
        response = await this.transport.request("POST", "/keys/upload", body);
        break;
      case RequestType.KeysQuery:
        response = await this.transport.request("POST", "/keys/query", {
          request: body,
        });
        break;
      case RequestType.KeysClaim:
      case RequestType.ToDevice: {
        const scope = this.state.requestScopes?.[request.id];
        if (!scope || scope.requestHash !== (await this.requestHash(request)))
          throw new CryptoBoundaryError("crypto_scope_missing");
        if (
          request.type === RequestType.ToDevice &&
          this.state.rooms[
            `!${scope.conversation.toLowerCase()}:motherwell.local`
          ] !== scope.generation
        ) {
          await this.cancelStaleShares(
            scope.conversation,
            this.state.rooms[
              `!${scope.conversation.toLowerCase()}:motherwell.local`
            ] ?? -1,
          );
          throw new CryptoBoundaryError("roster_changed");
        }
        await this.storage.save(this.state);
        if (request.type === RequestType.KeysClaim)
          response = await this.transport.request("POST", "/keys/claim", {
            conversation_id: scope.conversation,
            request_id: request.id,
            request: body,
          });
        else {
          const packet = request as ToDeviceRequest;
          response = await this.transport.request(
            "PUT",
            `/to-device/${encodeURIComponent(packet.event_type)}/${encodeURIComponent(packet.txn_id)}`,
            {
              conversation_id: scope.conversation,
              roster_generation: scope.generation,
              request: body,
            },
          );
        }
        break;
      }
      default:
        throw new CryptoBoundaryError("unsupported_crypto_request");
    }
    await this.machine.markRequestAsSent(
      request.id,
      request.type,
      JSON.stringify(response),
    );
  }

  async sync(): Promise<void> {
    const since = this.syncScope
      ? this.state.scopedSyncTokens?.[this.syncScope]
      : this.state.syncToken;
    const response = await this.transport.request<Json>(
      "GET",
      `/sync${since ? `?since=${encodeURIComponent(since)}` : ""}`,
    );
    const lists = response.device_lists as {
      changed?: string[];
      left?: string[];
    };
    const events = (response.to_device as { events: unknown[] }).events;
    await this.machine.receiveSyncChanges(
      JSON.stringify(events),
      new DeviceLists(
        (lists.changed ?? []).map((v) => new UserId(v)),
        (lists.left ?? []).map((v) => new UserId(v)),
      ),
      new Map(
        Object.entries(
          response.device_one_time_keys_count as Record<string, number>,
        ),
      ),
      new Set(response.device_unused_fallback_key_types as string[]),
      new DecryptionSettings(TrustRequirement.Untrusted),
    );
    // Acknowledgement follows durable SDK state; never acknowledge on receipt.
    if (this.syncScope) (this.state.scopedSyncTokens ??= {})[this.syncScope] = response.next_batch as string;
    else this.state.syncToken = response.next_batch as string;
    await this.storage.save(this.state);
  }

  async discover(conversation: string, roster: Roster): Promise<void> {
    const users = [
      roster.member_user_id,
      ...(roster.staff_user_id ? [roster.staff_user_id] : []),
    ];
    await this.machine.updateTrackedUsers(users.map((v) => new UserId(v)));
    await this.flush(conversation, roster.generation);
    // A restricted member pane can retire another pane's cached directory
    // entries. Re-query this exact authorized pair when it becomes active;
    // durable fingerprint pins still make the trust decision independently.
    if (this.syncScope) {
      await this.dispatch(this.machine.queryKeysForUsers(users.map((v) => new UserId(v))));
      // A restricted directory query may forget the SDK's local flag for a
      // former pane. Restore only a previously verified, encrypted pin,
      // with both keys independently matching this current authorized roster.
      for (const user of users) {
        const known = (await this.machine.getUserDevices(new UserId(user), 0)).devices();
        for (const device of known) {
          const id = device.deviceId.toString();
          const pin = this.state.pins[`${user}|${id}`];
          const bundle = roster.devices.find((entry) => entry.user_id === user && entry.device_id === id);
          if (pin && bundle && !device.isBlacklisted() && !device.isDeleted()
            && pin.ed25519 === device.ed25519Key?.toBase64()
            && pin.curve25519 === device.curve25519Key?.toBase64()
            && pin.ed25519 === bundle.keys[`ed25519:${id}`]
            && pin.curve25519 === bundle.keys[`curve25519:${id}`]) {
            await device.setLocalTrust(LocalTrust.Verified);
          }
        }
      }
    }
  }

  private matchesOwnDevice(bundle: DeviceBundle): boolean {
    const deviceId = bundle.device_id;
    if (
      bundle.user_id !== this.machine.userId.toString() ||
      deviceId !== this.machine.deviceId.toString()
    ) return false;
    const { identityKeys } = this.identity;
    if (
      bundle.keys[`ed25519:${deviceId}`] !== identityKeys.ed25519 ||
      bundle.keys[`curve25519:${deviceId}`] !== identityKeys.curve25519
    ) throw new CryptoBoundaryError("identity_changed");
    return true;
  }

  private needsPin(device: DeviceBundle): boolean {
    const pin = this.state.pins[`${device.user_id}|${device.device_id}`];
    if (!pin) return true;
    if (
      pin.ed25519 !== device.keys[`ed25519:${device.device_id}`] ||
      pin.curve25519 !== device.keys[`curve25519:${device.device_id}`]
    ) throw new CryptoBoundaryError("identity_changed");
    return false;
  }

  unpinnedMemberDevices(roster: Roster): DeviceBundle[] {
    return roster.devices.filter((device) =>
      device.user_id === roster.member_user_id && this.needsPin(device)
    );
  }

  unpinnedDevices(roster: Roster): DeviceBundle[] {
    return roster.devices.filter((device) =>
      (device.user_id === roster.member_user_id || device.user_id === roster.staff_user_id) &&
      !this.matchesOwnDevice(device) && this.needsPin(device)
    );
  }

  private requireMemberProofScope(roster: Roster, proofs: MemberDeviceProofs): void {
    if (
      roster.staff_user_id !== this.identity.userId ||
      roster.room_id !== `!${proofs.conversation_id}:motherwell.local` ||
      roster.member_user_id !== `@${proofs.member_id}:motherwell.local` ||
      !Number.isSafeInteger(roster.generation) || roster.generation < 1 ||
      roster.generation !== proofs.generation || !Array.isArray(proofs.devices)
    ) throw new CryptoBoundaryError("roster_changed");
  }

  private async verifyDeviceProof(
    device: DeviceBundle, proofs: DeviceKeyProof[], current: () => boolean,
  ): Promise<void> {
    if (!current()) throw new CryptoBoundaryError("account_changed");
    const matches = proofs.filter((item) => item.device_id === device.device_id);
    const proof = matches[0];
    if (!proof) return;
    if (
      matches.length > 1 || !proof.ed25519 || !proof.curve25519 ||
      proof.ed25519 !== device.keys[`ed25519:${device.device_id}`] ||
      proof.curve25519 !== device.keys[`curve25519:${device.device_id}`]
    ) throw new CryptoBoundaryError("identity_changed");
    await this.verifyFingerprint(device.user_id, device.device_id, proof.ed25519, proof.curve25519, current);
  }

  /** Independently established proofs for the two accounts in this conversation. */
  async verifyAttestedDevices(
    roster: Roster, proofs: ConversationDeviceProofs, current: () => boolean,
  ): Promise<void> {
    this.requireMemberProofScope(roster, proofs);
    if (
      roster.staff_user_id !== `@${proofs.staff_id}:motherwell.local` ||
      !Array.isArray(proofs.staff_devices)
    ) throw new CryptoBoundaryError("roster_changed");
    for (const device of this.unpinnedDevices(roster)) {
      const accountProofs = device.user_id === roster.staff_user_id ? proofs.staff_devices : proofs.devices;
      await this.verifyDeviceProof(device, accountProofs, current);
    }
  }

  /** Preserve member-only verification for callers using the original proof response. */
  async verifyAttestedMember(
    roster: Roster, proofs: MemberDeviceProofs, current: () => boolean,
  ): Promise<void> {
    this.requireMemberProofScope(roster, proofs);
    for (const device of this.unpinnedMemberDevices(roster)) {
      await this.verifyDeviceProof(device, proofs.devices, current);
    }
  }

  /** Only pass a fingerprint established independently of the relay. */
  async verifyFingerprint(
    user: string,
    deviceId: string,
    ed25519: string,
    expectedCurve?: string,
    current: () => boolean = () => true,
  ): Promise<void> {
    const device = (await this.machine.getUserDevices(new UserId(user), 0)).get(
      new DeviceId(deviceId),
    );
    if (
      !device ||
      device.ed25519Key?.toBase64() !== ed25519 ||
      !device.curve25519Key ||
      device.isBlacklisted() || device.isDeleted() ||
      (expectedCurve !== undefined && device.curve25519Key.toBase64() !== expectedCurve)
    )
      throw new CryptoBoundaryError("identity_changed");
    const key = `${user}|${deviceId}`,
      curve = device.curve25519Key.toBase64(),
      old = this.state.pins[key];
    if (old && (old.ed25519 !== ed25519 || old.curve25519 !== curve))
      throw new CryptoBoundaryError("identity_changed");
    if (!current()) throw new CryptoBoundaryError("account_changed");
    await device.setLocalTrust(LocalTrust.Verified);
    if (!current()) throw new CryptoBoundaryError("account_changed");
    this.state.pins[key] = { ed25519, curve25519: curve };
    await this.storage.save(this.state);
  }

  private trusted(device: Device, user: string): boolean {
    const pin = this.state.pins[`${user}|${device.deviceId.toString()}`];
    return (
      !!pin &&
      device.isLocallyTrusted() &&
      !device.isBlacklisted() &&
      !device.isDeleted() &&
      pin.ed25519 === device.ed25519Key?.toBase64() &&
      pin.curve25519 === device.curve25519Key?.toBase64()
    );
  }

  async prepare(conversation: string, roster: Roster): Promise<void> {
    if (!roster.staff_user_id)
      throw new CryptoBoundaryError("awaiting_care_device");
    const users = [roster.member_user_id, roster.staff_user_id];
    if (!users.includes(this.identity.userId))
      throw new CryptoBoundaryError("account_changed");
    if (
      roster.room_id !== `!${conversation.toLowerCase()}:motherwell.local` ||
      !Number.isSafeInteger(roster.generation) ||
      roster.generation < 1
    )
      throw new CryptoBoundaryError("roster_changed");
    const previous = this.state.rooms[roster.room_id];
    if (previous !== undefined && previous > roster.generation)
      throw new CryptoBoundaryError("roster_changed");
    if (previous !== undefined && previous !== roster.generation)
      await this.machine.invalidateGroupSession(new RoomId(roster.room_id));
    await this.cancelStaleShares(conversation, roster.generation);
    this.state.rooms[roster.room_id] = roster.generation;
    await this.storage.save(this.state);
    await this.discover(conversation, roster);
    for (const user of users) {
      const known = (
        await this.machine.getUserDevices(new UserId(user), 0)
      ).devices();
      const expected = roster.devices.filter((d) => d.user_id === user);
      if (!expected.length) throw new CryptoBoundaryError("unverified_device");
      for (const bundle of expected) {
        if (this.matchesOwnDevice(bundle)) continue;
        const device = known.find(
          (d) => d.deviceId.toString() === bundle.device_id,
        );
        if (!device || !this.trusted(device, user))
          throw new CryptoBoundaryError("unverified_device");
        const pin = this.state.pins[`${user}|${bundle.device_id}`]!;
        if (
          bundle.keys[`ed25519:${bundle.device_id}`] !== pin.ed25519 ||
          bundle.keys[`curve25519:${bundle.device_id}`] !== pin.curve25519
        )
          throw new CryptoBoundaryError("identity_changed");
      }
      if (
        known.some(
          (d) =>
            !d.isBlacklisted() &&
            !d.isDeleted() &&
            !expected.some((e) => e.device_id === d.deviceId.toString()),
        )
      )
        throw new CryptoBoundaryError("unverified_device");
    }
    const missing = await this.machine.getMissingSessions(
      users.map((v) => new UserId(v)),
    );
    if (missing) {
      await this.bindRequests([missing], conversation, roster.generation);
      await this.dispatch(missing);
    }
    const settings = new EncryptionSettings();
    settings.algorithm = EncryptionAlgorithm.MegolmV1AesSha2;
    settings.historyVisibility = HistoryVisibility.Joined;
    settings.rotationPeriod = 3_600_000_000n;
    settings.rotationPeriodMessages = 100n;
    settings.sharingStrategy = CollectStrategy.onlyTrustedDevices();
    const shares = await this.machine.shareRoomKey(
      new RoomId(roster.room_id),
      users.map((v) => new UserId(v)),
      settings,
    );
    await this.bindRequests(shares, conversation, roster.generation);
    for (const share of shares) await this.dispatch(share);
    this.state.rooms[roster.room_id] = roster.generation;
    await this.storage.save(this.state);
  }

  async encryptAndStage(
    conversation: string,
    roster: Roster,
    submission: string,
    content: Json,
  ): Promise<CipherPacket> {
    await this.prepare(conversation, roster);
    const input = canonical({
      conversation,
      room: roster.room_id,
      generation: roster.generation,
      content,
    });
    const old = this.state.staged[submission];
    if (old) {
      if (old.input !== input)
        throw new CryptoBoundaryError("submission_conflict");
      await this.storage.save(this.state);
      return structuredClone(old.packet);
    }
    if (this.state.pending[conversation])
      throw new CryptoBoundaryError("pending_message");
    const encrypted = await this.machine.encryptRoomEvent(
      new RoomId(roster.room_id),
      "m.room.message",
      JSON.stringify(content),
    );
    const packet: CipherPacket = {
      submission_id: submission,
      roster_generation: roster.generation,
      type: "m.room.encrypted",
      content: JSON.parse(encrypted) as Json,
    };
    this.state.staged[submission] = { input, packet, conversation };
    this.state.pending[conversation] = submission;
    await this.storage.save(this.state);
    return structuredClone(packet);
  }

  async acknowledge(submission: string): Promise<void> {
    const previous = { ...this.state.pending };
    for (const [conversation, id] of Object.entries(this.state.pending))
      if (id === submission) delete this.state.pending[conversation];
    try {
      await this.storage.save(this.state);
    } catch (error) {
      this.state.pending = previous;
      throw error;
    }
  }

  /** Explicitly stop local retries; this cannot unsend a possibly saved packet. */
  async discardPending(submission: string): Promise<void> {
    await this.acknowledge(submission);
  }

  async pendingPacket(conversation: string): Promise<CipherPacket | null> {
    await this.storage.save(this.state);
    const id = this.state.pending[conversation];
    return id ? structuredClone(this.state.staged[id]?.packet ?? null) : null;
  }

  async decrypt(event: CipherEvent): Promise<Json> {
    const hash = await crypto.subtle.digest(
      "SHA-256",
      new TextEncoder().encode(canonical(event)),
    );
    const digest = Array.from(new Uint8Array(hash), (b) =>
      b.toString(16).padStart(2, "0"),
    ).join("");
    const verified = (this.state.verifiedEvents ??= {});
    const prior = verified[event.event_id];
    if (prior) {
      if (prior.digest !== digest)
        throw new CryptoBoundaryError("identity_changed");
      // Only evidence authenticated before its device left is retained. New or
      // altered packets still pass the complete SDK/pin/provenance gate below.
      await this.storage.save(this.state);
      return structuredClone(prior.plaintext);
    }
    const result = await this.machine.decryptRoomEvent(
      JSON.stringify(event),
      new RoomId(event.room_id),
      new DecryptionSettings(TrustRequirement.Untrusted),
    );
    const shield = result.shieldState(true),
      code = shield.code;
    if (
      (code === undefined
        ? shield.color !== ShieldColor.None
        : ![
            ShieldStateCode.UnsignedDevice,
            ShieldStateCode.UnverifiedIdentity,
          ].includes(code)) ||
      result.forwarder !== undefined ||
      result.forwarderDevice !== undefined ||
      result.forwardingCurve25519KeyChain.length > 0
    )
      throw new CryptoBoundaryError("unverified_device");
    const sender = result.sender.toString(),
      deviceId = result.senderDevice?.toString();
    if (sender !== event.sender || !deviceId)
      throw new CryptoBoundaryError("identity_changed");
    if (sender === this.identity.userId) {
      if (
        deviceId !== this.identity.deviceId ||
        result.senderCurve25519Key !== this.identity.identityKeys.curve25519 ||
        result.senderClaimedEd25519Key !== this.identity.identityKeys.ed25519
      )
        throw new CryptoBoundaryError("unverified_device");
    } else {
      const devices = (
        await this.machine.getUserDevices(new UserId(sender), 0)
      ).devices();
      if (
        !devices.some(
          (d) =>
            d.deviceId.toString() === deviceId &&
            this.trusted(d, sender) &&
            d.curve25519Key?.toBase64() === result.senderCurve25519Key &&
            d.ed25519Key?.toBase64() === result.senderClaimedEd25519Key,
        )
      )
        throw new CryptoBoundaryError("unverified_device");
    }
    const clear = JSON.parse(result.event) as Json;
    if (
      clear.sender !== event.sender ||
      (clear.room_id !== undefined && clear.room_id !== event.room_id) ||
      (clear.event_id !== undefined && clear.event_id !== event.event_id)
    )
      throw new CryptoBoundaryError("identity_changed");
    if (Object.keys(verified).length >= 10000)
      throw new CryptoBoundaryError("crypto_recovery_required");
    clear.room_id = event.room_id;
    clear.event_id = event.event_id;
    verified[event.event_id] = { digest, plaintext: structuredClone(clear) };
    await this.storage.save(this.state);
    return clear;
  }
}
