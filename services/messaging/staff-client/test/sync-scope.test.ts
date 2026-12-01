import { test } from "node:test";
import assert from "node:assert/strict";
import { initAsync, RequestType, LocalTrust } from "@matrix-org/matrix-sdk-crypto-wasm";
import { CareCryptoClient, type ClientState, type EncryptedStateStore, type RelayTransport, type Roster } from "../src/crypto-client.js";

await initAsync();

test("member-bound browser cursors survive persistence without consuming another member mailbox", async () => {
  const initial: ClientState = { pins: {}, staged: {}, pending: {}, rooms: {}, syncToken: "unrestricted-old-token" };
  let saved = structuredClone(initial);
  const storage: EncryptedStateStore = {
    async load() { return structuredClone(saved); },
    async save(state) { saved = structuredClone(state); },
  };
  const machine = { async receiveSyncChanges() {} };
  const received: string[] = [];
  const open = (state: ClientState, scope: string | undefined) => {
    const transport: RelayTransport = {
      async request<T>(_method: string, path: string): Promise<T> {
        received.push(path);
        return { next_batch: `next-${scope ?? "unrestricted"}`, device_lists: {}, to_device: { events: [] }, device_one_time_keys_count: {}, device_unused_fallback_key_types: [] } as T;
      },
    };
    return Reflect.construct(CareCryptoClient, [machine, transport, storage, state, scope]) as CareCryptoClient;
  };
  await open(initial, "member-a").sync();
  assert.equal(received.at(-1), "/sync", "a scoped endpoint must not reuse a prior unrestricted cursor");
  await open(saved, "member-b").sync();
  assert.equal(received.at(-1), "/sync", "member B must start before queued B room keys, even after A advanced");
  const reloaded = structuredClone(saved);
  await open(reloaded, "member-a").sync();
  assert.equal(received.at(-1), "/sync?since=next-member-a");
  await open(structuredClone(saved), "member-b").sync();
  assert.equal(received.at(-1), "/sync?since=next-member-b");
  assert.equal(saved.syncToken, "unrestricted-old-token");
  await open(structuredClone(saved), undefined).sync();
  assert.equal(received.at(-1), "/sync?since=unrestricted-old-token");
  assert.deepEqual(saved.scopedSyncTokens, { "member-a": "next-member-a", "member-b": "next-member-b" });
});

test("a rejected SDK sync never acknowledges a scoped mailbox cursor", async () => {
  const state: ClientState = { pins: {}, staged: {}, pending: {}, rooms: {}, scopedSyncTokens: { "member-a": "last-durable" } };
  let writes = 0;
  const client = Reflect.construct(CareCryptoClient, [
    { async receiveSyncChanges() { throw new Error("Synthetic SDK persistence failure"); } },
    { async request() { return { next_batch: "not-acknowledged", device_lists: {}, to_device: { events: [] }, device_one_time_keys_count: {}, device_unused_fallback_key_types: [] }; } },
    { async load() { return state; }, async save() { writes++; } },
    state, "member-a",
  ]) as CareCryptoClient;
  await assert.rejects(client.sync(), /Synthetic SDK persistence failure/);
  assert.equal(state.scopedSyncTokens?.["member-a"], "last-durable");
  assert.equal(writes, 0);
});

for (const scenario of ["same-pin", "ed25519-changed", "curve25519-changed", "roster-ed25519-changed", "roster-curve25519-changed", "no-pin", "blacklisted", "deleted"] as const) {
  test(`scoped directory rediscovery restores only an earlier exact manual pin: ${scenario}`, async () => {
    const user = "@00000000-0000-4000-8000-000000000001:motherwell.local";
    let verified = false;
    const pin = { ed25519: "manually-compared-signing-key", curve25519: "manually-compared-identity-key" };
    const state: ClientState = { pins: scenario === "no-pin" ? {} : { [`${user}|PEER`]: { ...pin } }, staged: {}, pending: {}, rooms: {} };
    const device = {
      deviceId: { toString: () => "PEER" },
      ed25519Key: { toBase64: () => scenario === "ed25519-changed" ? "replacement-signing-key" : pin.ed25519 },
      curve25519Key: { toBase64: () => scenario === "curve25519-changed" ? "replacement-identity-key" : pin.curve25519 },
      isBlacklisted: () => scenario === "blacklisted", isDeleted: () => scenario === "deleted",
      async setLocalTrust(value: LocalTrust) { assert.equal(value, LocalTrust.Verified); verified = true; },
    };
    const machine = {
      async updateTrackedUsers() {}, async outgoingRequests() { return []; },
      queryKeysForUsers() { return { id: "current-pair-query", type: RequestType.KeysQuery, body: JSON.stringify({ device_keys: { [user]: [] } }) }; },
      async markRequestAsSent() {}, async getUserDevices() { return { devices: () => [device] }; },
    };
    const roster: Roster = { room_id: "!synthetic:motherwell.local", generation: 1, member_user_id: user, staff_user_id: null, devices: [{ user_id: user, device_id: "PEER", keys: {
      "ed25519:PEER": scenario === "roster-ed25519-changed" ? "replacement-roster-key" : pin.ed25519,
      "curve25519:PEER": scenario === "roster-curve25519-changed" ? "replacement-roster-key" : pin.curve25519,
    } }] };
    const before = structuredClone(state.pins);
    const client = Reflect.construct(CareCryptoClient, [machine, { async request() { return {}; } }, { async load() { return state; }, async save() {} }, state, "member-scope"]) as CareCryptoClient;
    await client.discover("synthetic", roster);
    assert.equal(verified, scenario === "same-pin");
    assert.deepEqual(state.pins, before, "server directory rediscovery must never create or replace manual pins");
  });
}
