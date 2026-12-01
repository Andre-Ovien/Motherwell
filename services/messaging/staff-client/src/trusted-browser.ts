import { CryptoBoundaryError } from "./crypto-client.js";

// One share stays in this browser as a non-exportable key. The other comes
// from the account service after staff MFA, session binding and assignment.
interface Envelope {
  key: CryptoKey;
  iv: Uint8Array<ArrayBuffer>;
  ciphertext: ArrayBuffer;
}

async function openVault(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open("motherwell-trusted-staff-browser-v1", 1);
    request.onupgradeneeded = () => request.result.createObjectStore("devices");
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(new CryptoBoundaryError("storage_unavailable"));
  });
}

async function wrappingKey(key: CryptoKey, id: string, serverShare: string): Promise<CryptoKey> {
  if (!/^[0-9a-f]{64}$/.test(serverShare)) throw new CryptoBoundaryError("storage_unavailable");
  const label = new TextEncoder().encode(`motherwell-staff-v1|${id}|${serverShare}`);
  const bytes = await crypto.subtle.sign("HMAC", key, label);
  try {
    return await crypto.subtle.importKey("raw", bytes, "AES-GCM", false, ["encrypt", "decrypt"]);
  } finally {
    new Uint8Array(bytes).fill(0);
  }
}

export async function recalledSecret(id: string, serverShare: string): Promise<string | null> {
  const db = await openVault();
  try {
    const item = await new Promise<Envelope | undefined>((resolve, reject) => {
      const request = db.transaction("devices").objectStore("devices").get(id);
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(new CryptoBoundaryError("storage_unavailable"));
    });
    if (!item) return null;
    const key = await wrappingKey(item.key, id, serverShare);
    const plain = await crypto.subtle.decrypt({name: "AES-GCM", iv: item.iv}, key, item.ciphertext);
    try { return new TextDecoder().decode(plain); } finally { new Uint8Array(plain).fill(0); }
  } catch {
    throw new CryptoBoundaryError("crypto_recovery_required");
  } finally {
    db.close();
  }
}

export async function rememberSecret(id: string, serverShare: string, secret: string): Promise<void> {
  const local = await crypto.subtle.generateKey({name: "HMAC", hash: "SHA-256", length: 256}, false, ["sign"]);
  const key = await wrappingKey(local, id, serverShare);
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const bytes = new TextEncoder().encode(secret);
  let ciphertext: ArrayBuffer;
  try { ciphertext = await crypto.subtle.encrypt({name: "AES-GCM", iv}, key, bytes); }
  finally { bytes.fill(0); }
  const db = await openVault();
  try {
    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction("devices", "readwrite");
      tx.objectStore("devices").put({key: local, iv, ciphertext}, id);
      tx.oncomplete = () => resolve();
      tx.onabort = tx.onerror = () => reject(new CryptoBoundaryError("storage_unavailable"));
    });
  } finally { db.close(); }
}
