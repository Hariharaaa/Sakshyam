// Self-check for the surge statistics, using the worked examples in SAKSHYAM_CONTEXT.md.
// Run: node scripts/check-stats.mjs
import assert from "node:assert/strict";
import { poissonTail, ewmaBaselines } from "../src/lib/stats.ts";

// "normal about 2 per week, this week 7 -> P(X>=7 | 2) ~ 0.45%"
assert.ok(Math.abs(poissonTail(7, 2) - 0.0045) < 0.0002);
// break-the-alert example: "P(X>=5 | 2) ~ 5%"
assert.ok(Math.abs(poissonTail(5, 2) - 0.0527) < 0.001);
assert.equal(poissonTail(0, 3), 1);

const b = ewmaBaselines([1, 1, 1, 1, 1, 9], 0.3, 0.5, 4);
assert.deepEqual(b.slice(0, 4), [null, null, null, null]);
assert.equal(b[4], 1);
assert.equal(b[5], 1); // a surge week never raises its own baseline

console.log("stats ok");
