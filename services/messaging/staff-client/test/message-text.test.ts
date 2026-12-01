import { test } from "node:test";
import assert from "node:assert/strict";
import { messageTextWithinLimit } from "../src/message-text.js";

test("staff rendering accepts the same 4000 Unicode runes as the member app", () => {
  assert.equal(messageTextWithinLimit("🙂".repeat(4000)), true);
  assert.equal(messageTextWithinLimit("🙂".repeat(4001)), false);
  assert.equal(messageTextWithinLimit("a".repeat(4000)), true);
  assert.equal(messageTextWithinLimit("a".repeat(4001)), false);
  assert.equal(messageTextWithinLimit("e\u0301".repeat(2000)), true);
  assert.equal(messageTextWithinLimit("e\u0301".repeat(2001)), false);
  assert.equal(messageTextWithinLimit(null), false);
});
