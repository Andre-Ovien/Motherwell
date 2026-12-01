import {test} from 'node:test';
import assert from 'node:assert/strict';
import {randomUUID} from 'node:crypto';
import {CareCryptoClient,CryptoBoundaryError,type ClientState,type EncryptedStateStore,type RelayTransport} from '../src/crypto-client.js';
import {BrowserEncryptedState} from '../src/browser-state.js';

class MemoryState implements EncryptedStateStore {
  value:ClientState|null=null;
  async load(){return this.value?structuredClone(this.value):null;}
  async save(value:ClientState){this.value=structuredClone(value);}
}
const transport:RelayTransport={async request(){throw new Error('No network request is expected before endpoint initialization.');}};
const recovery=(error:unknown)=>error instanceof CryptoBoundaryError&&error.code==='crypto_recovery_required';

test('normal browser client refuses an unencrypted or ephemeral crypto store',async()=>{
  await assert.rejects(CareCryptoClient.open({actorId:randomUUID(),deviceId:randomUUID(),storage:new MemoryState(),transport}),error=>error instanceof CryptoBoundaryError&&error.code==='secure_storage_required');
});
test('local identity continuity rejects a replacement private identity under a known device id',async()=>{
  const storage=new MemoryState(),actorId=randomUUID(),deviceId=randomUUID();
  const first=await CareCryptoClient.open({actorId,deviceId,storage,transport,syntheticEphemeral:true});
  const publicIdentity=first.identity.identityKeys;
  assert.deepEqual(Object.keys(publicIdentity).sort(),['curve25519','ed25519']);
  assert.equal(storage.value?.ownIdentity?.ed25519,publicIdentity.ed25519);
  first.close();
  // An in-memory SDK store deliberately loses private state here. It must not
  // silently reuse the persisted public device descriptor with fresh keys.
  await assert.rejects(CareCryptoClient.open({actorId,deviceId,storage,transport,syntheticEphemeral:true,expectedIdentity:publicIdentity}),recovery);
});
test('known public device with missing encrypted endpoint state requires explicit recovery',async()=>{
  await assert.rejects(CareCryptoClient.open({actorId:randomUUID(),deviceId:randomUUID(),storage:new MemoryState(),transport,syntheticEphemeral:true,expectedIdentity:{ed25519:'known-public-key',curve25519:'known-public-key'}}),recovery);
});
test('browser recovery codes are independent random 256-bit endpoint secrets',()=>{
  const first=BrowserEncryptedState.newUnlockSecret(),second=BrowserEncryptedState.newUnlockSecret();
  assert.equal(Buffer.from(first,'base64').length,32);
  assert.equal(Buffer.from(first,'base64').toString('base64'),first);
  assert.notEqual(first,second);
});
