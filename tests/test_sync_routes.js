/* Every route of the sync server, its refusals included, against recorded answers.

     node tests/test_sync_routes.js

   Each case is one call to sync/worker.js with a fake KV store and the real
   EventCounter over a fake Durable Object storage. What is compared with
   tests/fixtures/sync_routes.json is the status, every header, the body and
   every operation on either store in order (reads too: KV reads and writes are
   what the free plan counts). The clock and the random ids are fixed.

   A case that differs, or is not recorded, prints the line to put in the
   fixture. Copies of the app on phones call these routes, so a line changes
   only when the server's answer is meant to.

   The cron's push fan-out is tests/test_push_hold.js; the copy of the counts
   into KV is here. ESM because sync/worker.js is a Worker module. */
import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";
import CTMerge from "../sync/merge.js";
import worker, { EventCounter } from "../sync/worker.js";
import { noted, fails } from "./_check.js";

const FIXTURE = path.join(path.dirname(fileURLToPath(import.meta.url)), "fixtures/sync_routes.json");
const recorded = JSON.parse(fs.readFileSync(FIXTURE, "utf8"));

// --- a fixed clock and fixed ids ---
const T0 = Date.parse("2026-09-08T09:00:00Z");
const RealDate = Date;
let clock = T0, ids = 0;
globalThis.Date = class extends RealDate {
  constructor(...a) { super(...(a.length ? a : [clock])); }
  static now() { return clock; }
};
Object.defineProperty(crypto, "randomUUID", { value: () => `uuid-${++ids}` });
const logged = [];
console.error = (...a) => logged.push(a.map(String).join(" "));

// --- the two stores, writing down what is done to them ---
let ops = [];
function kvStore(seed) {
  const kv = new Map(Object.entries(seed).map(([k, v]) => [k, JSON.stringify(v)]));
  return {
    async get(key, type) {
      ops.push(["get", key]);
      return !kv.has(key) ? null : type === "json" ? JSON.parse(kv.get(key)) : kv.get(key);
    },
    async put(key, value, opts) { ops.push(["put", key, value, opts || null]); kv.set(key, value); },
    async delete(key) { ops.push(["delete", key]); kv.delete(key); },
    async list({ prefix }) {
      ops.push(["list", prefix]);
      return { keys: [...kv.keys()].filter((k) => k.startsWith(prefix)).map((name) => ({ name })) };
    },
  };
}
function counterStore(seed) {
  const kept = new Map(Object.entries(seed));
  return {
    async get(k) { return kept.get(k); },
    async put(k, v) { ops.push(["counter put", k, v]); kept.set(k, v); },
    async delete(keys) { ops.push(["counter delete", keys]); keys.forEach((k) => kept.delete(k)); },
    async list({ prefix }) {
      return new Map([...kept].filter(([k]) => k.startsWith(prefix)).sort(([a], [b]) => (a < b ? -1 : 1)));
    },
  };
}
function makeEnv({ kv = {}, counts = {}, ...rest } = {}) {
  const object = new EventCounter({ storage: counterStore(counts) });
  return {
    SITE: "https://example.com",
    SAVES: kvStore(kv),
    EVENTS: {
      idFromName: (name) => "id of " + name,
      get: (id) => ({ fetch: (url, init) => {
        ops.push(["counter", id, (init && init.method) || "GET", String(url), (init && init.body) || ""]);
        return object.fetch(new Request(url, init));
      } }),
    },
    ...rest,
  };
}

// --- compare with the recording ---
const seen = new Set();
function compare(name, got) {
  if (seen.has(name)) throw new Error("two cases are called " + name);
  seen.add(name);
  const line = JSON.stringify(got);
  const was = JSON.stringify(recorded[name]);
  if (noted(was === line, name)) return;
  if (was) console.log(`FAIL ${name}: was ${was}`);
  console.log(`RECORD ${JSON.stringify(name)}: ${line}`);
}

// The headers every answer has are written as one word, when they are exactly these.
const everyAnswer = (origin) => ({
  "access-control-allow-headers": "content-type",
  "access-control-allow-methods": "GET,POST,PUT,OPTIONS",
  "access-control-allow-origin": origin,
  "access-control-expose-headers": "x-ct-internal",
  "access-control-max-age": "86400",
});
async function answer(res, origin) {
  const headers = Object.fromEntries(res.headers);
  const usual = everyAnswer(origin);
  if (Object.keys(usual).every((k) => headers[k] === usual[k])) {
    Object.keys(usual).forEach((k) => delete headers[k]);
    headers.cors = origin;
  }
  return { status: res.status, headers, body: await res.text() };
}

const PHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)";
const SITE = "https://example.com";
async function call(name, method, url, { body, headers = {}, env = makeEnv() } = {}) {
  ops = [];
  ids = 0;
  const all = { "user-agent": PHONE, origin: SITE, ...headers };
  Object.keys(all).forEach((k) => { if (all[k] === null) delete all[k]; });
  let got;
  try {
    const res = await worker.fetch(new Request("https://sync.example" + url, { method, headers: all, body }), env);
    got = await answer(res, all.origin || "*");
  } catch (e) {
    got = { throws: e.name };
  }
  compare(name, { ...got, ops });
}
const long = (n) => ({ headers: { "content-length": String(n) } });

// --- no route, and a method a route does not have ---
for (const url of ["/e", "/v", "/r", "/n", "/s/ABCD2345", "/nowhere"])
  await call(`OPTIONS ${url}`, "OPTIONS", url);
await call("OPTIONS with no origin", "OPTIONS", "/e", { headers: { origin: null } });
for (const url of ["/", "/nowhere", "/e/", "/v/x", "/s", "/s/", "/s/ABCD2345/x", "/r", "/n"])
  await call(`GET ${url}`, "GET", url);
for (const [method, url] of [["PUT", "/e"], ["HEAD", "/e"], ["PUT", "/v"], ["DELETE", "/v"], ["PUT", "/r"], ["POST", "/n"],
  ["DELETE", "/n"], ["POST", "/s/ABCD2345"], ["DELETE", "/s/ABCD2345"], ["HEAD", "/s/ABCD2345"], ["DELETE", "/s/short"]])
  await call(`${method} ${url}`, method, url);
await call("not found, no origin", "GET", "/nowhere", { headers: { origin: null } });

// --- /e, the counter ---
await call("event", "POST", "/e", { body: "open" });
await call("event, spaces round it", "POST", "/e", { body: " open\n", env: makeEnv({ counts: { "c:2026-09-08:open": 4 } }) });
await call("event, query string", "POST", "/e?x=1", { body: "done" });
await call("event not on the list", "POST", "/e", { body: "opened" });
await call("event, too long", "POST", "/e", { body: "open", ...long(33) });
await call("event, just short enough", "POST", "/e", { body: "open", ...long(32) });
await call("event from a bot", "POST", "/e", { body: "open", headers: { "user-agent": "Googlebot/2.1" } });
await call("event with no user agent", "POST", "/e", { body: "open", headers: { "user-agent": null } });
await call("event, no counter bound", "POST", "/e", { body: "open", env: makeEnv({ EVENTS: undefined }) });
const broken = { idFromName: () => "x", get: () => ({ fetch: async () => { throw new Error("counter is down"); } }) };
await call("event, counter down", "POST", "/e", { body: "open", env: makeEnv({ EVENTS: broken }) });
const counts = { "c:2026-09-07:open": 2, "c:2026-09-08:done": 1, "c:2026-09-08:open": 3 };
await call("counts today", "GET", "/e", { env: makeEnv({ counts }) });
await call("counts of a day", "GET", "/e?day=2026-09-07", { env: makeEnv({ counts }) });
await call("counts to a bot", "GET", "/e", { env: makeEnv({ counts }), headers: { "user-agent": "curl/8" } });
await call("counts, bad day", "GET", "/e?day=yesterday", { env: makeEnv({ counts }) });
await call("counts, no counter bound", "GET", "/e?day=yesterday", { env: makeEnv({ EVENTS: undefined }) });
await call("counts, counter down", "GET", "/e", { env: makeEnv({ EVENTS: broken }) });

// --- /v, votes and the tally kept in memory for five minutes ---
await call("vote on a clue", "POST", "/v", { body: "c:cryptic-101:1-across|up" });
await call("vote is in memory", "GET", "/v?p=cryptic-101");
await call("vote on a puzzle", "POST", "/v", { body: " p:cryptic-102|down\n",
  env: makeEnv({ kv: { "t:cryptic-102": { "p:cryptic-102": { up: 2, down: 1 }, "c:cryptic-102:3-down": { up: 1, down: 0 } } } }) });
await call("vote on a bad target", "POST", "/v", { body: "c:cryptic-103:1-sideways|up" });
await call("vote with a bad verdict", "POST", "/v", { body: "p:cryptic-103|maybe" });
await call("vote with no verdict", "POST", "/v", { body: "p:cryptic-103" });
await call("empty vote", "POST", "/v", { body: "" });
await call("vote, too long", "POST", "/v", { body: "p:cryptic-103|up", ...long(65) });
await call("vote, just short enough", "POST", "/v", { body: "p:cryptic-103|up", ...long(64) });
await call("vote from a bot", "POST", "/v", { body: "p:cryptic-104|up", headers: { "user-agent": "Googlebot/2.1" } });
await call("vote, no store bound", "POST", "/v", { body: "p:cryptic-105|up", env: makeEnv({ SAVES: undefined }) });
const tally = () => makeEnv({ kv: { "t:cryptic-106": { "p:cryptic-106": { up: 5, down: 0 } } } });
await call("tally to a bot", "GET", "/v?p=cryptic-106", { env: tally(), headers: { "user-agent": "Googlebot/2.1" } });
await call("tally", "GET", "/v?p=cryptic-106", { env: tally() });
clock = T0 + 5 * 60 * 1000;
await call("tally at five minutes, from memory", "GET", "/v?p=cryptic-106", { env: tally() });
clock++;
await call("tally past five minutes, read again", "GET", "/v?p=cryptic-106", { env: tally() });
clock = T0;
await call("tally of a puzzle with no votes", "GET", "/v?p=cryptic-107");
await call("tally, no puzzle", "GET", "/v");
await call("tally, bad puzzle", "GET", "/v?p=s:ABCD2345", { headers: { "user-agent": "Googlebot/2.1" } });
await call("tally, no store bound", "GET", "/v?p=cryptic-108", { env: makeEnv({ SAVES: undefined }) });
{
  // The memory holds some 500 puzzles and is then emptied, not grown.
  const env = makeEnv();
  const reads = async (n) => {
    ops = [];
    await worker.fetch(new Request(`https://sync.example/v?p=many-${n}`, { headers: { "user-agent": PHONE } }), env);
    return ops.length;
  };
  const first = await reads(1), again = await reads(1);
  for (let n = 2; n <= 502; n++) await reads(n);
  compare("tally memory is emptied", { first, again, afterMany: await reads(1), newest: await reads(502) });
}

// --- /r, reports ---
const report = (name, r, more) => call(name, "POST", "/r", { body: typeof r === "string" ? r : JSON.stringify(r), ...more });
await report("report", { puzzle: "cryptic-1", clue: "1-across", rung: "type", note: "  wrong type ", who: "me" });
await report("report, only a note", { puzzle: 7, note: "n" });
await report("report, long fields cut", { puzzle: "p".repeat(50), clue: "c".repeat(30), rung: "r".repeat(30), note: "n".repeat(401) });
await report("report, empty note", { puzzle: "cryptic-1", note: "  " });
await report("report, null", "null");
await report("report, no body", undefined, { body: undefined });
await report("report, bad json", "{");
await report("report, said to be too big", { note: "n" }, long(2049));
await report("report, too big", { note: "n".repeat(2048) });
await report("report, just small enough", JSON.stringify({ note: "n" }).padEnd(2048), long(2048));
await report("report, no store bound", { note: "n" }, { env: makeEnv({ SAVES: undefined }) });

// --- /n, push subscriptions ---
const keys = { p256dh: "B".repeat(87), auth: "a".repeat(22) };
const sub = { endpoint: "https://web.push.apple.com/one", keys, series: ["cryptic", "everyman", "cryptic"], after: "07:00", tz: "America/Edmonton" };
const subscribe = (name, s, more) => call(name, "PUT", "/n", { body: typeof s === "string" ? s : JSON.stringify(s), ...more });
await subscribe("subscribe", sub);
await subscribe("subscribe, no quiet hours", { endpoint: "https://fcm.googleapis.com/x", keys, series: ["cryptic"], other: 1 });
const SUB_KEY = "n:s:" + Buffer.from(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(sub.endpoint))).toString("hex");
const DAY = 60 * 60 * 24, UNTIL = T0 / 1000 + 180 * DAY;
const stored = (more) => makeEnv({ kv: { [SUB_KEY]: { endpoint: sub.endpoint, keys, series: ["cryptic", "everyman"], after: 420,
  tz: "America/Edmonton", until: UNTIL - 7 * DAY + 1, held: ["cryptic-9"], ...more } } });
await subscribe("subscribe again, nothing new", sub, { env: stored() });
await subscribe("subscribe again, a week on", sub, { env: stored({ until: UNTIL - 7 * DAY }) });
await subscribe("subscribe again, other papers", { ...sub, series: ["times"] }, { env: stored() });
await subscribe("subscribe again, other hour", { ...sub, after: "08:30" }, { env: stored() });
await subscribe("subscribe again, other zone", { ...sub, tz: "Europe/London" }, { env: stored() });
await subscribe("subscribe again, other keys", { ...sub, keys: { ...keys, auth: "b".repeat(22) } }, { env: stored() });
await subscribe("subscribe again, held is no list", sub, { env: stored({ held: 3, until: 0 }) });
await subscribe("unsubscribe", { ...sub, series: [] }, { env: stored() });
await subscribe("subscribe, bad json", "{");
await subscribe("subscribe, null", "null");
await subscribe("subscribe, a string", '"x"');
await subscribe("subscribe, no endpoint", { ...sub, endpoint: undefined });
await subscribe("subscribe, not https", { ...sub, endpoint: "http://web.push.apple.com/one" });
await subscribe("subscribe, not a url", { ...sub, endpoint: "one" });
await subscribe("subscribe, not a push service", { ...sub, endpoint: "https://apple.com.example.com/one" });
await subscribe("subscribe, no keys", { ...sub, keys: undefined });
await subscribe("subscribe, one key", { ...sub, keys: { auth: keys.auth } });
await subscribe("subscribe, bad keys", { ...sub, keys: { ...keys, p256dh: "short" } });
await subscribe("subscribe, series is no list", { ...sub, series: "cryptic" });
await subscribe("subscribe, too many series", { ...sub, series: Array(13).fill("cryptic") });
await subscribe("subscribe, bad series", { ...sub, series: ["Not One"] });
await subscribe("subscribe, bad hour", { ...sub, after: "7am" });
await subscribe("subscribe, bad zone", { ...sub, tz: "Mars/Olympus" });
await subscribe("subscribe, said to be too big", sub, long(4097));
await subscribe("subscribe, too big", { ...sub, pad: "x".repeat(4096) });
await subscribe("subscribe, no store bound", sub, { env: makeEnv({ SAVES: undefined }) });

// --- /s/<code>, saves ---
const save = { v: 1, puzzles: { "cryptic-1": { letters: { "0,0": "A" }, updated: 100 } }, last: { id: "cryptic-1", updated: 100 } };
const later = { v: 1, puzzles: { "cryptic-1": { letters: { "1,0": "B" }, updated: 200 } }, last: { id: "cryptic-1", updated: 200 } };
const saved = (more) => makeEnv({ kv: { "s:ABCD2345": CTMerge.mergeSaves(null, save) }, ...more });
const read = (name, code, more) => call(name, "GET", "/s/" + code, more);
const push = (name, s, more) => call(name, "PUT", "/s/ABCD2345", { body: typeof s === "string" ? s : JSON.stringify(s), ...more });
await read("save read", "ABCD2345", { env: saved() });
await read("save read, small letters", "abcd2345", { env: saved() });
await read("save read, escaped", "%41BCD2345?x=1", { env: saved() });
await read("save read, badly escaped", "%zz");
await read("save read, none there", "ABCD2345");
await read("save read, bad code", "ABCD0000", { env: saved() });
await read("save read, no store bound", "ABCD2345", { env: makeEnv({ SAVES: undefined }) });
await read("save read, the owner's", "ABCD2345", { env: saved({ INTERNAL_CODES: "ZZZZ2222, abcd2345" }) });
await read("save read, none there, the owner's", "ABCD2345", { env: makeEnv({ INTERNAL_CODES: "ABCD2345" }) });
await read("save read, another is the owner's", "ABCD2345", { env: saved({ INTERNAL_CODES: "ZZZZ2222" }) });
await push("save, first", save);
await push("save, merged", later, { env: saved() });
await push("save, nothing new", save, { env: saved() });
await push("save, the owner's", save, { env: makeEnv({ INTERNAL_CODES: "ABCD2345" }) });
await call("save, bad code", "PUT", "/s/ABC", { body: JSON.stringify(save) });
await push("save, bad json, the owner's", "{", { env: saved({ INTERNAL_CODES: "ABCD2345" }) });
for (const [what, bad] of [["null", "null"], ["a list", "[]"], ["a number", "3"], ["no puzzles", "{}"], ["puzzles is a string", '{"puzzles":"x"}']])
  await push("save, bad: " + what, bad);
await push("save, said to be too big", save, long(512 * 1024 + 1));
await push("save, too big", JSON.stringify(save).padEnd(512 * 1024 + 1));
await push("save, just small enough", JSON.stringify(save).padEnd(512 * 1024));
await push("save, too many puzzles", { puzzles: Object.fromEntries(Array.from({ length: 2001 }, (_, i) => ["x-" + i, {}])) });
await push("save, no store bound", save, { env: makeEnv({ SAVES: undefined }) });

// --- the counter's own paths, and its copy into KV by the cron ---
async function onCounter(name, url, seed, body) {
  ops = [];
  const object = new EventCounter({ storage: counterStore(seed) });
  const res = await object.fetch(new Request("https://counter" + url, body === undefined ? {} : { method: "POST", body }));
  compare(name, { ...await answer(res, "*"), ops });
}
const older = { ...counts, "c:2026-09-04:open": 9, "f:2026-09-04": "{}", "c:2026-09-05:open": 8, "f:2026-09-07": '{"open":2}' };
await onCounter("counter: add", "/add", counts, "2026-09-08|open");
await onCounter("counter: counts", "/counts?day=2026-09-08", counts);
await onCounter("counter: counts, no day", "/counts", counts);
await onCounter("counter: pending", "/pending?today=2026-09-08&include_today=0", older);
await onCounter("counter: pending, with today", "/pending?today=2026-09-08&include_today=1", older);
await onCounter("counter: flushed", "/flushed", older, '{"2026-09-08":{"open":3}}');
await onCounter("counter: no such path", "/other", counts);

async function cron(name, env, { at, index = { puzzles: [] }, status = 200 } = {}) {
  ops = [];
  logged.length = 0;
  let threw = "";
  globalThis.fetch = async (url) => {
    ops.push(["fetch", String(url)]);
    return new Response(JSON.stringify(index), { status });
  };
  try { await worker.scheduled(at ? { scheduledTime: at } : {}, env); } catch (e) { threw = `${e.name}: ${e.message}`; }
  compare(name, { threw, logged: [...logged], ops });
}
const night = (more) => makeEnv({ counts, kv: { "n:seen": [], "e:tally": { "2026-06-09": { open: 1 }, "2026-06-10": { open: 1 } } }, ...more });
await cron("cron on the hour", night());
await cron("cron at twenty past", night(), { at: T0 + 20 * 60 * 1000 });
await cron("cron, nothing counted", night({ counts: {} }));
await cron("cron, no counter bound", night({ EVENTS: undefined }));
await cron("cron, counter down", night({ EVENTS: broken }));
await cron("cron, no index", night({ counts: {} }), { status: 503 });
await cron("cron, first run", makeEnv(), { index: { puzzles: [{ id: "cryptic-1", annotated: true, annotatedOn: "2026-09-08" }, { id: "cryptic-2", annotated: true }] } });

for (const name of Object.keys(recorded))
  if (!noted(seen.has(name), name)) console.log(`FAIL recorded, but no case is called ${name}`);
console.log(fails.length ? `\n${fails.length} FAILURE(S)` : `\nSYNC ROUTES TEST PASSED (${seen.size} cases)`);
process.exit(fails.length ? 1 : 0);
