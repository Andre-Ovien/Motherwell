// A synthetic 16×10 solid-color baseline JPEG, with no personal content.
export const photo = "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAAKABADASIAAhEBAxEB/8QAFAABAAAAAAAAAAAAAAAAAAAAAP/EABQQAQAAAAAAAAAAAAAAAAAAAAD/xAAVAQEBAAAAAAAAAAAAAAAAAAAEBf/EABQRAQAAAAAAAAAAAAAAAAAAAAD/2gAMAwEAAhEDEQA/AAC0c//Z";

export function photoWithMetadata(size = 60_000) {
  const bytes = Buffer.from(photo, "base64");
  const header = Buffer.from([0xff, 0xe1, 0, 0]);
  header.writeUInt16BE(size + 2, 2);
  return Buffer.concat([
    bytes.subarray(0, 2), header, Buffer.alloc(size, 65), bytes.subarray(2),
  ]).toString("base64");
}
