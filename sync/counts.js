/* The sync server's /e, and the counter behind it. */
import CTEvents from "./events.js";
import { DAY, isBot, json } from "./common.js";

const EVENT_TTL = DAY * 90; // a quarter, so this month has a month to compare against
const MAX_EVENT = 32;           // the longest name on the list, with room to spare

/* The one Durable Object every event goes to. One instance on purpose: a few
   thousand ticks a day is nothing for it, and one place is what makes a count
   exact and the hourly copy into KV a single write. */
const counter = (env) => env.EVENTS.get(env.EVENTS.idFromName("events"));

// Days of counts the counter keeps once copied to KV. Only today and yesterday
// can still change; the rest is slack for a missed cron.
const COUNTER_DAYS = 3;

/* Event counts in Durable Object storage, `c:<day>:<name>` -> n, plus
   `f:<day>` -> the counts as last copied into KV.

   Plain fetch() rather than RPC, so this file still imports under node, where
   tests/test_push_hold.js and tests/test_kv_writes.js drive it. */
export class EventCounter {
  constructor(state) { this.storage = state.storage; }

  async fetch(request) {
    const url = new URL(request.url);
    if (url.pathname === "/add") {
      const [day, name] = (await request.text()).split("|");
      const k = `c:${day}:${name}`;
      await this.storage.put(k, ((await this.storage.get(k)) || 0) + 1);
      return new Response(null, { status: 204 });
    }
    if (url.pathname === "/counts")
      return Response.json(await this.day(url.searchParams.get("day") || ""));
    /* Every day whose counts differ from the last copy that reached KV, as
       {day: {name: n}}. Today is left out unless asked for, which is how the
       cron copies it hourly yet still closes yesterday on the first run after
       midnight. Nothing is marked copied here: the cron says so with /flushed
       once its KV write went through, so a 429 is simply retried next run. */
    if (url.pathname === "/pending") {
      const today = url.searchParams.get("today") || "";
      const withToday = url.searchParams.get("include_today") === "1";
      const days = new Set([...(await this.storage.list({ prefix: "c:" })).keys()]
        .map((k) => k.split(":")[1]));
      const out = {};
      for (const d of [...days].sort()) {
        if (d === today && !withToday) continue;
        const counts = await this.day(d);
        if (JSON.stringify(counts) !== await this.storage.get("f:" + d)) out[d] = counts;
      }
      return Response.json(out);
    }
    if (url.pathname === "/flushed") {
      const done = await request.json();
      for (const [d, counts] of Object.entries(done))
        await this.storage.put("f:" + d, JSON.stringify(counts));
      const cutoff = new Date(Date.now() - COUNTER_DAYS * DAY * 1000).toISOString().slice(0, 10);
      const stale = [];
      for (const k of (await this.storage.list({ prefix: "c:" })).keys())
        if (k.split(":")[1] < cutoff) stale.push(k);
      for (const k of (await this.storage.list({ prefix: "f:" })).keys())
        if (k.slice(2) < cutoff) stale.push(k);
      for (let i = 0; i < stale.length; i += 128) await this.storage.delete(stale.slice(i, i + 128));
      return new Response(null, { status: 204 });
    }
    return new Response("not found", { status: 404 });
  }

  async day(d) {
    const out = {};
    for (const [k, n] of await this.storage.list({ prefix: `c:${d}:` })) out[k.split(":")[2]] = n;
    return out;
  }
}

/* Copy the event counts into KV: the one key `e:tally`, {day: {name: n}} for
   the last EVENT_TTL of days. At most one write an hour, and none in an hour
   nobody did anything, against one write per event before. */
export async function flushEvents(env, now, hourly) {
  if (!env.EVENTS) return;
  const today = new Date(now).toISOString().slice(0, 10);
  const stub = counter(env);
  const res = await stub.fetch(`https://counter/pending?today=${today}&include_today=${hourly ? 1 : 0}`);
  const pending = await res.json();
  if (!Object.keys(pending).length) return;
  const tally = (await env.SAVES.get("e:tally", "json")) || {};
  Object.assign(tally, pending);
  const oldest = new Date(now - EVENT_TTL * 1000).toISOString().slice(0, 10);
  for (const d of Object.keys(tally)) if (d < oldest) delete tally[d];
  await env.SAVES.put("e:tally", JSON.stringify(tally));
  await stub.fetch("https://counter/flushed", { method: "POST", body: JSON.stringify(pending) });
}

/* Counting solves, with no solver in the data.

   An event is a day and a name from the shared list, and nothing else: no
   address, no cookie, no id, no user agent, no puzzle, and no clock finer
   than the day. So there is nothing here to correlate two events into one
   visitor with, which is deliberate: the question is whether visitors solve
   anything, and that is an aggregate.

   It is a +1 on a counter in one Durable Object (EventCounter, above), NOT
   a KV write. It used to be one KV key per event (`e:<day>:<name>:<uuid>`),
   and the free tier allows 1,000 KV writes a day across the whole
   namespace: on busy days the beacons alone came close, and past the limit
   every save, vote and push record 429s until midnight UTC. A Durable
   Object is single-threaded, so the increment is a real one no race can
   lose, and its storage has its own, far larger, allowance. The cron copies
   the counts into the one KV key `e:tally` at most once an hour
   (flushEvents), which is what tools/usage_report.py reads.

   Always 204, whatever was sent. A validation failure told to the caller
   would describe the list to anyone who asked, and sendBeacon has nobody to
   report an error to in any case — the page that sent this has a solver
   typing into it and must never be handed a retry. */
export async function postEvent(request, env) {
  const ok = new Response(null, { status: 204 });
  if (Number(request.headers.get("content-length") || 0) > MAX_EVENT) return ok;
  // Bots: no UA at all, or one that names itself. Nothing
  // is stored about the caller, the request is just not counted.
  if (isBot(request.headers.get("user-agent"))) return ok;
  const name = (await request.text()).trim();
  if (CTEvents.indexOf(name) < 0 || !env.EVENTS) return ok;
  const day = new Date().toISOString().slice(0, 10);
  try {
    await counter(env).fetch("https://counter/add", { method: "POST", body: `${day}|${name}` });
  } catch (e) { /* a lost tick is a lost tick; the solver must never see it */ }
  return ok;
}

/* Today's counts so far, ahead of the hourly copy into KV. Aggregate
   numbers for names anyone can read in events.js, and nothing finer;
   tools/e2e_analytics.py reads this to see its own beacons arrive without
   waiting up to an hour for the cron. */
export async function getCounts(request, env, url) {
  if (!env.EVENTS) return json({}, 200);
  const day = url.searchParams.get("day") || new Date().toISOString().slice(0, 10);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) return json({ error: "day must be YYYY-MM-DD" }, 400);
  const res = await counter(env).fetch("https://counter/counts?day=" + day);
  return json(await res.json(), 200);
}
