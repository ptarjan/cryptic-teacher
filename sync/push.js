/* The sync server's /n, and the cron's notifications of new puzzles. */
import CTNotify from "./notify.js";
import { send, GONE } from "./webpush.js";
import { DAY, json, readJson } from "./common.js";
import { ID_SERIES } from "./ids.js";

const SERIES_RE = new RegExp(`^${ID_SERIES}$`);

// Which push service a subscription belongs to, for the log; never the endpoint itself.
function pushService(sub) {
  const h = String((sub && sub.endpoint) || "");
  return /apple\.com/.test(h) ? "apple" : /googleapis\.com/.test(h) ? "fcm" : "other";
}
// A phone that has not opened the site in half a year has stopped solving. The
// page re-registers on every load, so a device still in use never reaches this.
const PUSH_TTL = DAY * 180;
const MAX_SUB = 4 * 1024;
const REFRESH_SLACK = DAY * 7;  // see putSubscription
const MAX_SERIES = 12;
// Only the four push services exist. Storing an arbitrary https URL here would
// make the cron a machine that POSTs to anywhere anyone asks it to.
const PUSH_HOSTS = [".googleapis.com", ".mozilla.com", ".apple.com", ".windows.com"];
// A puzzle waiting for the morning is held per subscriber, newest MAX_HELD kept,
// so a catch-up run that annotates many puzzles in one night cannot grow the
// record without bound.
const MAX_HELD = 20;

const sha256hex = async (s) =>
  [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s)))]
    .map((b) => b.toString(16).padStart(2, "0")).join("");

/* Why the request is not a subscription, or "" if it is.

   Series names are checked for SHAPE and not against a list of papers. The list
   lives in the site's own tables, and a second copy here would be a copy that
   goes stale; an unknown name simply never matches a puzzle, so the worst a
   made-up one can do is take up its own bytes. */
function badSubscription(sub) {
  if (!sub || typeof sub !== "object") return "not an object";
  if (typeof sub.endpoint !== "string") return "no endpoint";
  let host;
  try {
    const u = new URL(sub.endpoint);
    if (u.protocol !== "https:") return "endpoint is not https";
    host = u.hostname;
  } catch (e) {
    return "endpoint is not a url";
  }
  if (!PUSH_HOSTS.some((h) => host.endsWith(h))) return "not a push service";
  const k = sub.keys;
  if (!k || typeof k.p256dh !== "string" || typeof k.auth !== "string")
    return "no keys — p256dh and auth both come from the browser's subscription";
  if (!/^[\w-]{80,100}$/.test(k.p256dh) || !/^[\w-]{16,32}$/.test(k.auth))
    return "keys are not base64url of the right length";
  if (!Array.isArray(sub.series) || sub.series.length > MAX_SERIES)
    return "series must be an array of at most " + MAX_SERIES + " names";
  if (!sub.series.every((s) => typeof s === "string" && SERIES_RE.test(s)))
    return "a series name is not one lowercase word";
  // Both optional, and both are rejected rather than ignored when they are
  // malformed: a phone that thinks it asked for a quiet night and is woken at
  // three anyway has no way of finding out that the field never landed.
  if (sub.after && CTNotify.parseAfter(sub.after) === null)
    return "after must be a time of day like \"07:00\"";
  if (sub.tz && !CTNotify.zone(sub.tz))
    return "tz must be an IANA zone name this runtime knows, like \"America/Edmonton\"";
  return "";
}

/* Who to tell about a new puzzle.

   The subscription a browser hands out IS the address, and it is a
   capability: anyone holding it can push to that phone. So it is never
   listed back out, and the key is a hash of it — the key names on their own
   are not an address. Same posture as the sync codes: no account, no
   email, nothing here but which papers somebody reads.

   The chosen series are stored WITH the subscription because the fan-out
   has to know who wants an Everyman before it encrypts anything. A push is
   required to show a notification, so a phone woken for a paper its owner
   did not tick has nothing it can say and cannot stay silent either.

   PUT with an empty `series` is how it is turned off, so the page has one
   code path for "these are my papers" and no separate unsubscribe.

   `after` and `tz` are the quiet hours, and they travel together because
   neither means anything alone: "07:00" on a server in UTC is not seven in
   the morning anywhere the solver is. Stored as minutes past local midnight
   plus the zone, so the cron compares two numbers.

   Both are optional. A subscription without them is not held at all — see
   CTNotify.due() for why every unknown resolves that way. */
export async function putSubscription(request, env) {
  const { refused, body: sub } = await readJson(request, MAX_SUB);
  if (refused) return refused;
  const bad = badSubscription(sub);
  if (bad) return json({ error: bad }, 400);

  const key = "n:s:" + (await sha256hex(sub.endpoint));
  const series = [...new Set(sub.series)];
  if (!series.length) {
    await env.SAVES.delete(key);
    return json({ ok: true, series: [] }, 200);
  }
  const after = CTNotify.parseAfter(sub.after);
  const tz = CTNotify.zone(sub.tz);
  const stored = await env.SAVES.get(key, "json");
  // `until` is this record's own retirement date, written down because KV
  // will not tell you how much of a TTL is left. The cron re-writes the
  // record when it starts or clears a hold, and without this that write
  // would silently renew the 180 days on a device nobody opens any more.
  const until = Math.floor(Date.now() / 1000) + PUSH_TTL;
  // The page re-registers on every load. When nothing but the clock
  // would change, the record is left alone unless its retirement date is
  // more than a week stale, so an everyday reader costs one write a week
  // rather than one per page view.
  if (stored && stored.endpoint === sub.endpoint && stored.keys &&
      stored.keys.p256dh === sub.keys.p256dh && stored.keys.auth === sub.keys.auth &&
      JSON.stringify(stored.series) === JSON.stringify(series) &&
      stored.after === after && stored.tz === tz &&
      Number(stored.until) > until - REFRESH_SLACK)
    return json({ ok: true, series, after, tz }, 200);
  await env.SAVES.put(key, JSON.stringify({
    endpoint: sub.endpoint,
    keys: { p256dh: sub.keys.p256dh, auth: sub.keys.auth },
    series, after, tz, until,
    // Anything already waiting for the morning stays waiting. This is the
    // same device asserting the same address, so dropping the queue here
    // would lose a puzzle to a page load.
    held: (stored && Array.isArray(stored.held)) ? stored.held : [],
  }), { expiration: until });
  return json({ ok: true, series, after, tz }, 200);
}

/* Every newly annotated puzzle, to everyone who ticked its paper.

   A cron rather than a call from the nightly job, because the site is a static
   deploy: "published" means the file is being served, and the only honest way
   to know that is to read the file. A puzzle annotated by hand, or a run that
   died after pushing, is then announced the same way as any other.

   The state is the set of annotated ids at the previous run, so a puzzle is
   announced the first time it becomes annotated and never again. It is written
   BEFORE anything is sent: a push service having a bad afternoon must not turn
   into the same notification every twenty minutes once it comes back.

   "Announced" is not "delivered", though, because n:seen is one global set
   while a quiet night is per subscriber. A puzzle that is news but out of
   hours for this device moves onto that device's own `held` list, and every
   run drains that list before it looks at tonight's. So n:seen answers "has
   the world been told about this puzzle" and `held` answers "does this phone
   still have it coming" — which is what stops a puzzle annotated at three in
   the morning from being marked seen and never sent.

   Delivery is AT MOST ONCE per subscriber, deliberately, and both pieces of
   state are written before the push that empties them. A run that dies
   mid-fan-out therefore loses a notification; the other ordering loses none
   and re-sends everything every twenty minutes until the push service
   recovers, which is the failure a phone actually notices. */
export async function announce(env) {
  const res = await fetch(`${env.SITE}/puzzles/index.json`, { headers: { "cache-control": "no-cache" } });
  if (!res.ok) throw new Error(`index.json: HTTP ${res.status}`);
  const index = await res.json();
  // Which paper each series belongs to, put in the index by
  // tools/fetch_puzzle.py out of tools/series.py. Absent from an index
  // deployed before that existed, and CTNotify.title() then leaves the
  // puzzle's own name alone rather than inventing a paper for it.
  const papers = index.papers || {};
  const puzzles = index.puzzles.filter((p) => p.annotated);
  const byId = new Map(puzzles.map((p) => [p.id, p]));

  const seen = await env.SAVES.get("n:seen", "json");
  const now = Date.now();
  const known = new Set(seen || []);
  // A puzzle is announced when the build first stamped it `annotatedOn`
  // (tools/fetch_puzzle.py stamp_annotated), which only a puzzle that is news
  // gets: the annotation backfill works backwards through the archive and
  // stamps none of what it fills, so an unstamped puzzle is never a candidate
  // however old or new it is.
  const stamped = puzzles.filter((p) => p.annotatedOn);
  const fresh = stamped.filter((p) => !known.has(p.id));
  /* Written only when there is news: it holds the stamped ids of the current
     index, and the stamp never moves, so the set only ever grows when there
     is something fresh to add. */
  if (!seen || fresh.length)
    await env.SAVES.put("n:seen", JSON.stringify(stamped.map((p) => p.id)));
  if (!seen) return;   // First run of a fresh namespace: the corpus is not news.

  // No early return on an empty `fresh`: the run that delivers a held puzzle
  // at seven in the morning is by definition a run with no news of its own.
  const { keys } = await env.SAVES.list({ prefix: "n:s:" });
  if (!keys.length) return;

  const vapid = {
    jwk: JSON.parse(env.VAPID_PRIVATE_JWK),
    publicKey: env.VAPID_PUBLIC_KEY,
    subject: `${env.SITE}/`,
  };
  for (const k of keys) {
    const sub = await env.SAVES.get(k.name, "json");
    if (!sub) continue;

    /* Everything this device has coming: what was held, oldest first, then
       what is new tonight. Both are re-read out of the index and re-checked
       against the CURRENT tickboxes, so a paper un-ticked while one of its
       puzzles was waiting does not arrive anyway — a push must show a
       notification, and one for a paper nobody wants has nothing to say. */
    const queue = (Array.isArray(sub.held) ? sub.held : []).concat(fresh.map((p) => p.id));
    const want = new Set(sub.series);
    const owed = [];
    for (const id of queue) {
      const p = byId.get(id);
      if (p && want.has(p.series) && owed.indexOf(id) < 0) owed.push(id);
    }

    const sendNow = CTNotify.due(sub.after, sub.tz, now);
    const held = sendNow ? [] : owed.slice(-MAX_HELD);
    // Written only when the queue actually changes, which in the ordinary
    // case — nothing held, nothing to hold — is never. Rewriting every
    // record every twenty minutes would be a write per subscriber per run
    // that changes nothing.
    if (JSON.stringify(held) !== JSON.stringify(sub.held || [])) {
      // The record's own retirement date, kept rather than renewed: KV will
      // not say how much TTL is left, so without this a device nobody opens
      // any more would have its 180 days pushed back by every hold.
      const until = Number(sub.until) || Math.floor(now / 1000) + PUSH_TTL;
      await env.SAVES.put(k.name, JSON.stringify(Object.assign({}, sub, { held, until })),
                          { expiration: until });
    }
    if (!sendNow) continue;

    for (const id of owed) {
      const p = byId.get(id);
      // One bad subscriber must not skip the rest: the puzzle is already in
      // n:seen, so anyone skipped here would never get it.
      let status;
      try {
        status = await send(sub, JSON.stringify({
          title: CTNotify.title(p, papers),
          body: [p.setter && `Set by ${p.setter}`,
                 p.difficulty && p.difficulty.band].filter(Boolean).join(" \u00b7 "),
          url: `${env.SITE}/?p=${p.id}`,
          tag: p.id,
        }), vapid);
      } catch (err) {
        status = null;
        console.log(`push ${p.series} ${p.id} ${pushService(sub)} error ${(err && err.name) || "Error"}`);
        continue;
      }
      console.log(`push ${p.series} ${p.id} ${pushService(sub)} ${status}`);
      // The subscription is gone — app deleted, or the browser rotated it.
      // Nothing else in this run can reach it either.
      if (GONE(status)) { await env.SAVES.delete(k.name); break; }
    }
  }
}
