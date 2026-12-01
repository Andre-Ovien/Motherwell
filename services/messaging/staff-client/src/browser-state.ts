import { CryptoBoundaryError, type ClientState, type EncryptedStateStore } from './crypto-client.js';

/** Endpoint storage only. The random unlock code is user-held, never uploaded. */
export class BrowserEncryptedState implements EncryptedStateStore {
  private constructor(private readonly database: IDBDatabase, private readonly key: CryptoKey, private readonly id: string) {}

  static newUnlockSecret(): string {
    const bytes = crypto.getRandomValues(new Uint8Array(32));
    return btoa(String.fromCharCode(...bytes));
  }

  static async open(actorId: string, deviceId: string, unlockSecret: string): Promise<BrowserEncryptedState> {
    let raw: Uint8Array;
    try { raw=Uint8Array.from(atob(unlockSecret),c=>c.charCodeAt(0)); } catch { throw new CryptoBoundaryError('storage_locked'); }
    if(raw.length!==32 || btoa(String.fromCharCode(...raw))!==unlockSecret)throw new CryptoBoundaryError('storage_locked');
    const id=`${actorId}|${deviceId}`;
    const material=await crypto.subtle.importKey('raw',raw as BufferSource,'HKDF',false,['deriveKey']);
    raw.fill(0);
    const key=await crypto.subtle.deriveKey({name:'HKDF',hash:'SHA-256',salt:new TextEncoder().encode(id),info:new TextEncoder().encode('motherwell-endpoint-app-state-v2')},material,{name:'AES-GCM',length:256},false,['encrypt','decrypt']);
    const database=await new Promise<IDBDatabase>((resolve,reject)=>{
      const request=indexedDB.open('motherwell-encrypted-care-client-v2',1);
      request.onupgradeneeded=()=>request.result.createObjectStore('sealed-state');
      request.onerror=()=>reject(new CryptoBoundaryError('storage_unavailable'));
      request.onsuccess=()=>resolve(request.result);
    });
    return new BrowserEncryptedState(database,key,id);
  }

  async load(): Promise<ClientState|null> {
    const sealed=await new Promise<{iv:Uint8Array;ciphertext:ArrayBuffer}|undefined>((resolve,reject)=>{
      const request=this.database.transaction('sealed-state','readonly').objectStore('sealed-state').get(this.id);
      request.onsuccess=()=>resolve(request.result as {iv:Uint8Array;ciphertext:ArrayBuffer}|undefined);
      request.onerror=()=>reject(new CryptoBoundaryError('storage_unavailable'));
    });
    if(!sealed)return null;
    try{
      const clear=await crypto.subtle.decrypt({name:'AES-GCM',iv:sealed.iv as BufferSource,additionalData:new TextEncoder().encode(this.id)},this.key,sealed.ciphertext);
      return JSON.parse(new TextDecoder().decode(clear)) as ClientState;
    }catch{throw new CryptoBoundaryError('storage_locked');}
  }

  async save(value: ClientState): Promise<void> {
    const iv=crypto.getRandomValues(new Uint8Array(12));
    const ciphertext=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:new TextEncoder().encode(this.id)},this.key,new TextEncoder().encode(JSON.stringify(value)));
    await new Promise<void>((resolve,reject)=>{
      const tx=this.database.transaction('sealed-state','readwrite');
      tx.objectStore('sealed-state').put({iv,ciphertext},this.id);
      tx.oncomplete=()=>resolve();
      tx.onerror=()=>reject(new CryptoBoundaryError('storage_unavailable'));
      tx.onabort=()=>reject(new CryptoBoundaryError('storage_unavailable'));
    });
  }
}
