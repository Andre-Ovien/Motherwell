import { fail } from "./types.js";

export const postImageBodyLimit = 360 * 1024;
const imageLimit = 256 * 1024;
const base64Limit = 4 * Math.ceil(imageLimit / 3);
const maximumSide = 2048;
const jfif = Buffer.from("ffd8ffe000104a46494600010100000100010000", "hex");

const invalid = () =>
  fail(400, "invalid_image", "Choose a JPEG photo up to 256 KiB.");

/** Accept the bounded baseline JPEG emitted by the mobile encoder and discard metadata. */
export function cleanPostImage(input: unknown): string {
  if (typeof input !== "string" || !input.length || input.length > base64Limit)
    return invalid();
  const image = Buffer.from(input, "base64");
  if (
    image.length < 4 ||
    image.length > imageLimit ||
    image.toString("base64") !== input ||
    image.readUInt16BE(0) !== 0xffd8
  )
    return invalid();

  const parts = [jfif];
  let offset = 2;
  let components = 0;
  let quantization = false;
  let huffman = false;
  while (offset + 4 <= image.length) {
    const start = offset;
    if (image[offset++] !== 0xff) return invalid();
    const marker = image[offset++]!;
    const length = image.readUInt16BE(offset);
    const end = offset + length;
    if (length < 2 || end > image.length) return invalid();
    if ((marker >= 0xe0 && marker <= 0xef) || marker === 0xfe) {
      offset = end;
      continue;
    }
    if (marker === 0xc0) {
      if (components || length < 11 || image[offset + 2] !== 8) return invalid();
      const height = image.readUInt16BE(offset + 3);
      const width = image.readUInt16BE(offset + 5);
      components = image[offset + 7]!;
      if (
        !height || height > maximumSide || !width || width > maximumSide ||
        (components !== 1 && components !== 3) || length !== 8 + 3 * components
      )
        return invalid();
    } else if (marker === 0xda) {
      if (
        !components || !quantization || !huffman ||
        length !== 6 + 2 * components || image[offset + 2] !== components ||
        image[end - 3] !== 0 || image[end - 2] !== 63 || image[end - 1] !== 0 ||
        !endsWithImageData(image, end)
      )
        return invalid();
      parts.push(image.subarray(start));
      const clean = Buffer.concat(parts);
      if (clean.length > imageLimit) return invalid();
      return clean.toString("base64");
    } else if (marker === 0xdb) {
      quantization = true;
    } else if (marker === 0xc4) {
      huffman = true;
    } else if (marker !== 0xdd || length !== 4) {
      return invalid();
    }
    parts.push(image.subarray(start, end));
    offset = end;
  }
  return invalid();
}

function endsWithImageData(image: Buffer, start: number) {
  for (let offset = start; offset < image.length; offset++) {
    if (image[offset] !== 0xff) continue;
    const markerAt = offset++;
    while (image[offset] === 0xff) offset++;
    const marker = image[offset]!;
    if (marker === 0 || (marker >= 0xd0 && marker <= 0xd7)) continue;
    return marker === 0xd9 && markerAt > start && offset === image.length - 1;
  }
  return false;
}
