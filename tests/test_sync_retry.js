// A sync push that fails must never lose a save, and must retry on its own.
//
//     node tests/test_sync_retry.js
//
// Drives web/app/sync.js, with the real sync/merge.js, on a stand-in page (_page.js) against a fake sync server
// and a fake clock. Checked: a 503 or a
// network error leaves the save in localStorage and schedules a retry that
// gets it to the server without the solver typing again; retries back off
// 30s, 60s, ... up to 15 minutes; coming back online retries at once; a
// failed join retries as a join, so a 404 never seeds a mistyped code; and
// pushes are at most one a minute, with a hidden tab flushing the one waiting.
"use strict";
const CTMerge = require("../sync/merge.js");
const { page } = require("./_page.js");
const { plain: assert, fails } = require("./_check.js");

const p = page();
const CODE = "ABCD2345";
let now = 1_700_000_000_000, timers = [], seq = 0, copies = 0, server;
Date.now = () => now;
global.setTimeout = (fn, ms) => { const id = ++seq; timers.push({ id, at: now + ms, fn }); return id; };
global.clearTimeout = (id) => { timers = timers.filter((t) => t.id !== id); };
// The Worker's side of /s/<code>, as sync/worker.js answers.
global.fetch = (url, { method, body }) => {
  server.asked++;
  if (!url.endsWith("/s/" + CODE)) return Promise.reject(new Error("not the sync address: " + url));
  const answer = (status, value) => Promise.resolve({ status, ok: status < 300, headers: new Headers(), json: () => Promise.resolve(value) });
  if (server.down) return server.kind === "network" ? Promise.reject(new TypeError("Failed to fetch")) : answer(Number(server.kind));
  if (method === "GET") { server.gets++; return server.stored ? answer(200, server.stored) : answer(404); }
  server.puts++;
  server.stored = CTMerge.mergeSaves(server.stored, JSON.parse(body));
  return answer(200, server.stored);
};

async function harness() {
  await p.clear({ "ct:sync": CODE });
  timers = [];
  server = { down: false, kind: "503", stored: null, asked: 0, gets: 0, puts: 0 };
  const api = await import("../web/app/sync.js?" + ++copies);
  const local = new Proxy({}, {   // the saves, by puzzle id
    get: (_, id) => p.data["ct:" + id],
    set: (_, id, v) => { p.data["ct:" + id] = v; return true; },
  });
  // Several turns: an answer passes through a few promises on its way to the store.
  const settle = async () => { for (let i = 0; i < 5; i++) await new Promise((r) => setImmediate(r)); };
  async function advance(ms) {
    const until = now + ms;
    for (;;) {
      await settle();
      timers.sort((a, b) => a.at - b.at);
      const t = timers[0];
      if (!t || t.at > until) break;
      timers.shift();
      now = t.at;
      t.fn();
    }
    now = until;
    await settle();
  }
  const type = (id, letter) => {
    local[id] = { letters: { "0,0": letter }, letterAt: { "0,0": now }, updated: now };
    api.syncPushSoon();
  };
  const onServer = (id) => !!(server.stored && server.stored.puzzles[id] &&
    JSON.stringify(server.stored.puzzles[id].letters) === JSON.stringify(local[id].letters));
  const pending = () => timers.map((t) => t.at - now).sort((a, b) => a - b);
  return { api, server, local, advance, type, onServer, pending,
    said: () => p.els["sync-status"].textContent, online: () => p.winListeners.online.forEach((fn) => fn()) };
}

(async () => {
  await new Promise(() => {});
  for (const kind of ["503", "429", "network"]) {
    const h = await harness();
    h.server.down = true; h.server.kind = kind;
    h.type("guardian-1", "A");
    await h.advance(2000);
    assert(h.local["guardian-1"] && h.local["guardian-1"].letters["0,0"] === "A",
      `${kind}: the save is still in localStorage after the failed push`);
    assert(h.server.stored === null, `${kind}: nothing reached the server while it was down`);
    assert(h.pending().length === 1, `${kind}: a failed push schedules a retry by itself (pending: ${h.pending()})`);
    h.server.down = false;
    await h.advance(30 * 1000);
    assert(h.onServer("guardian-1"), `${kind}: the retry, with no further typing, got the save to the server`);
    assert(h.said() === "Synced", `${kind}: the status line says Synced once the retry lands`);
    assert(h.pending().length === 0, `${kind}: nothing is left scheduled after a successful retry`);
  }

  {
    // Backoff: 30s, 60s, 120s, ... capped at 15 minutes.
    const h = await harness();
    h.server.down = true;
    h.type("times-1", "B");
    await h.advance(2000);
    const waits = [];
    for (let i = 0; i < 8; i++) {
      const w = h.pending()[0];
      waits.push(w / 1000);
      await h.advance(w);
    }
    assert(JSON.stringify(waits) === JSON.stringify([30, 60, 120, 240, 480, 900, 900, 900]),
      "retries back off 30, 60, 120, 240, 480 then hold at 900 seconds: got " + waits);
    assert(h.server.puts === 0 && h.local["times-1"].letters["0,0"] === "B",
      "an hour of failures later the save is still local, intact");
    // Coming back online retries straight away, not at the next backoff.
    h.server.down = false;
    h.online();
    await h.advance(0);
    assert(h.onServer("times-1"), "the online event retries at once and the save lands");
  }

  {
    // A retry after a push that did land costs a read, not a write.
    const h = await harness();
    h.type("fifteen-1", "C");
    await h.advance(2000);
    assert(h.server.puts === 1, "the first push went up");
    h.server.down = true;
    h.api.syncPull();
    await h.advance(0);
    h.server.down = false;
    const puts = h.server.puts;
    await h.advance(30 * 1000);
    assert(h.server.gets >= 1 && h.server.puts === puts,
      "a retry that finds the server already has everything does not write again");
  }

  {
    // A failed join retries as a join: its 404 goes to `missing`, never a PUT.
    const h = await harness();
    h.local["azed-1"] = { letters: { "0,0": "D" }, updated: 1 };
    let missing = 0;
    h.server.down = true;
    h.api.syncPull(() => { missing++; });
    await h.advance(0);
    h.server.down = false;
    await h.advance(30 * 1000);
    assert(missing === 1 && h.server.puts === 0,
      `a failed join's retry hits the 404 as a join (missing=${missing}, puts=${h.server.puts})`);
  }

  {
    // At most one push a minute while typing; hiding the tab flushes it.
    const h = await harness();
    h.type("everyman-1", "E");
    await h.advance(2000);
    assert(h.server.puts === 1, "the first change pushes after two seconds of quiet");
    h.type("everyman-1", "F");
    await h.advance(2000);
    assert(h.server.puts === 1, "a second change inside the minute waits");
    await h.advance(60 * 1000);
    assert(h.server.puts === 2 && h.onServer("everyman-1"), "and goes up a minute after the last push");
    h.type("everyman-1", "G");
    await h.api.pageLeaving();
    assert(h.server.puts === 3 && h.onServer("everyman-1"), "a hidden tab pushes the waiting change at once, and the flush promise settles with the push");
    await h.advance(5 * 60 * 1000);
    assert(h.server.puts === 3 && h.pending().length === 0, "and leaves no push behind to go again");
  }

  {
    // Off means off: with no code, nothing is asked or sent.
    const h = await harness();
    delete p.data["ct:sync"];
    h.type("azed-2", "H");
    h.api.syncPull();
    h.api.syncPush();
    await h.advance(5 * 60 * 1000);
    assert(h.server.asked === 0, `with sync off nothing leaves the device: ${h.server.asked} requests`);
  }

  process.exit(fails.length ? 1 : 0);
})();
