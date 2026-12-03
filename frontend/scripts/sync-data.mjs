// Pull the console's data from the Sakshyam backend into src/lib/live-data.json.
//
//   npm run sync-data                         # once, MOCK dataset, 26 weeks
//   npm run sync-data -- --dataset replayed_news --weeks 52 --end 2021-12-31
//   npm run sync-data -- --watch 300          # refresh every 5 minutes during the demo
//
// The saved file is also the offline backup: if the API or Wi-Fi fails, the console keeps working from it.
// Env: SAKSHYAM_API (default http://localhost:8000).
import { writeFileSync, renameSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const args = Object.fromEntries(
  process.argv.slice(2).reduce((acc, a, i, all) => (a.startsWith("--") ? [...acc, [a.slice(2), all[i + 1]]] : acc), []),
);
const api = (process.env.SAKSHYAM_API ?? "http://localhost:8000").replace(/\/$/, "");
const params = new URLSearchParams({ dataset: args.dataset ?? "MOCK", weeks: args.weeks ?? "26" });
if (args.end) params.set("end", args.end);
const out = join(dirname(fileURLToPath(import.meta.url)), "..", "src", "lib", "live-data.json");

async function syncOnce() {
  const url = `${api}/ui/data?${params}`;
  const r = await fetch(url, { signal: AbortSignal.timeout(30_000) });
  if (!r.ok) throw new Error(`${url} -> HTTP ${r.status}`);
  const data = await r.json();
  if (!Array.isArray(data.EVENTS)) throw new Error("unexpected response: no EVENTS");
  writeFileSync(out + ".tmp", JSON.stringify(data));
  renameSync(out + ".tmp", out); // atomic: the dev server never sees a half-written file
  console.log(`[sync-data] ${new Date().toLocaleTimeString()} ${data.meta.dataset}: ${data.EVENTS.length} events, `
    + `${data.ALERTS.length} alerts, ${Object.keys(data.REVIEWS).length} reviews -> src/lib/live-data.json`);
}

const every = Number(args.watch ?? 0);
try {
  await syncOnce();
} catch (e) {
  console.error(`[sync-data] failed: ${e.message}. Keeping the previous live-data.json (offline backup).`);
  if (!every) process.exit(1);
}
if (every > 0) {
  setInterval(() => syncOnce().catch((e) => console.error(`[sync-data] failed: ${e.message}; keeping previous data`)), every * 1000);
}
