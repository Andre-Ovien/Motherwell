import assert from "node:assert/strict";
import { test } from "node:test";
import { nextMemberProofCheck, type MemberProofCheck } from "../src/member-proof-retry.js";

test("missing phone proof backs off within this roster and checks a new roster immediately", () => {
  let prior: MemberProofCheck | null = null;
  let now = 0;
  for (const delay of [5000, 10000, 20000, 40000, 60000, 60000, 60000]) {
    prior = nextMemberProofCheck(prior, "first", now);
    assert.ok(prior);
    assert.equal(prior.retryAt, now + delay);
    assert.equal(nextMemberProofCheck(prior, "first", now + delay - 1), null);
    now += delay;
  }
  assert.ok(prior);
  prior.conflict = true;
  assert.equal(nextMemberProofCheck(prior, "first", now)?.conflict, true);
  const other = nextMemberProofCheck(prior, "replaced", now - 50000);
  assert.equal(other?.attempts, 1);
  assert.equal(other?.conflict, false);
});
