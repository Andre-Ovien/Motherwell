import {
  createCipheriv,
  createDecipheriv,
  createHmac,
  randomBytes,
} from "node:crypto";
export class Vault {
  constructor(
    private readonly key: Buffer,
    private readonly fingerprintKey: Buffer,
    private readonly keyId = "v1",
    private readonly previousKeys: ReadonlyMap<string, Buffer> = new Map(),
  ) {
    if (
      key.length !== 32 ||
      fingerprintKey.length !== 32 ||
      key.equals(fingerprintKey) ||
      !/^[A-Za-z0-9_-]{1,32}$/.test(keyId)
    )
      throw new Error("Invalid messaging keys");
    for (const [id, value] of previousKeys)
      if (
        !/^[A-Za-z0-9_-]{1,32}$/.test(id) ||
        value.length !== 32 ||
        id === keyId
      )
        throw new Error("Invalid previous messaging key");
  }
  seal(value: unknown, context: string): string {
    const iv = randomBytes(12),
      cipher = createCipheriv("aes-256-gcm", this.key, iv);
    cipher.setAAD(Buffer.from(`v1:${this.keyId}:${context}`));
    const body = Buffer.concat([
      cipher.update(JSON.stringify(value), "utf8"),
      cipher.final(),
    ]);
    return `v1:${this.keyId}:${Buffer.concat([iv, cipher.getAuthTag(), body]).toString("base64")}`;
  }
  open<T>(value: string, context: string): T {
    const parts = value.split(":");
    if (parts.length !== 3 || parts[0] !== "v1")
      throw new Error("Invalid encrypted record");
    const id = parts[1]!,
      encoded = parts[2]!;
    const key = id === this.keyId ? this.key : this.previousKeys.get(id);
    if (!key) throw new Error("Unknown encryption key");
    const raw = Buffer.from(encoded, "base64");
    if (raw.length < 29 || raw.toString("base64") !== encoded)
      throw new Error("Invalid encrypted record");
    const cipher = createDecipheriv("aes-256-gcm", key, raw.subarray(0, 12));
    cipher.setAAD(Buffer.from(`v1:${id}:${context}`));
    cipher.setAuthTag(raw.subarray(12, 28));
    return JSON.parse(
      Buffer.concat([cipher.update(raw.subarray(28)), cipher.final()]).toString(
        "utf8",
      ),
    ) as T;
  }
  fingerprint(value: unknown): string {
    return createHmac("sha256", this.fingerprintKey)
      .update(JSON.stringify(value))
      .digest("hex");
  }
}
