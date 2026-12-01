import {
  createCipheriv,
  createDecipheriv,
  createHmac,
  randomBytes,
  timingSafeEqual,
} from "node:crypto";
import { canonical, fail } from "./types.js";

export const fingerprint = (key: Buffer | string, value: unknown) =>
  createHmac("sha256", key).update(canonical(value)).digest("hex");
export const equal = (first: string, second: string) => {
  const left = Buffer.from(first),
    right = Buffer.from(second);
  return left.byteLength === right.byteLength && timingSafeEqual(left, right);
};
export class ContentCipher {
  constructor(
    readonly active: string,
    readonly keys: ReadonlyMap<string, Buffer>,
  ) {
    if (
      !/^[A-Za-z0-9_-]{1,40}$/.test(active) ||
      !keys.has(active) ||
      [...keys].some(
        ([id, key]) => !/^[A-Za-z0-9_-]{1,40}$/.test(id) || key.length !== 32,
      )
    )
      throw new Error("Invalid Community content key configuration");
  }
  seal(value: unknown, purpose: string): string {
    const iv = randomBytes(12),
      cipher = createCipheriv("aes-256-gcm", this.keys.get(this.active)!, iv);
    cipher.setAAD(Buffer.from(`motherwell.community.content.v1\0${purpose}`));
    const ciphertext = Buffer.concat([
      cipher.update(canonical(value), "utf8"),
      cipher.final(),
    ]);
    return [
      "v1",
      this.active,
      iv.toString("base64url"),
      ciphertext.toString("base64url"),
      cipher.getAuthTag().toString("base64url"),
    ].join(":");
  }
  open(value: unknown, purpose: string): unknown {
    try {
      if (typeof value !== "string") throw new Error();
      const [protocol, id, nonce, data, tag, ...extra] = value.split(":");
      const key = this.keys.get(id ?? "");
      if (protocol !== "v1" || !key || !nonce || !data || !tag || extra.length)
        throw new Error();
      const decipher = createDecipheriv(
        "aes-256-gcm",
        key,
        Buffer.from(nonce, "base64url"),
      );
      decipher.setAAD(
        Buffer.from(`motherwell.community.content.v1\0${purpose}`),
      );
      decipher.setAuthTag(Buffer.from(tag, "base64url"));
      return JSON.parse(
        Buffer.concat([
          decipher.update(Buffer.from(data, "base64url")),
          decipher.final(),
        ]).toString("utf8"),
      );
    } catch {
      return fail(
        503,
        "content_unavailable",
        "This Community record is temporarily unavailable.",
      );
    }
  }
}
