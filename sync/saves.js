/* The sync server's /s/<code>. */
import CTMerge from "./merge.js";
import { DAY, json, readJson } from "./common.js";

// No 0/O/1/I/L — this gets read off one screen and typed into another, by hand.
const CODE_RE = /^[2-9A-HJ-KMNP-TV-Z]{8}$/;
const MAX_BODY = 512 * 1024;   // ~100 puzzles of letters is a few tens of KB
const MAX_PUZZLES = 2000;
const TTL = DAY * 365; // a code untouched for a year is abandoned

export async function save(request, env, url) {
  const code = decodeURIComponent(url.pathname.slice(3)).toUpperCase();
  // Validated before it is ever used as a key, so a code cannot be shaped into
  // a path or a prefix scan. There is deliberately no endpoint that lists keys.
  if (!CODE_RE.test(code)) return json({ error: "bad code" }, 400);

  /* The site owner's own solving, kept out of the analytics.

     INTERNAL_CODES is a secret (`wrangler secret put INTERNAL_CODES`, codes
     separated by commas or spaces), so which code is his is not in the repo.
     The answer rides on the sync response the page already fetches on every
     load, as a header beside the save rather than a field in it, and the page
     keeps it in localStorage: while it is set, app.js sends no /e beacons and
     analytics.js does not load GA. Nothing identifying is added to an event —
     the event is simply never sent. */
  const internal = String(env.INTERNAL_CODES || "").toUpperCase().split(/[\s,]+/).includes(code);
  const reply = (body, status) => {
    const res = json(body, status);
    if (internal) res.headers.set("x-ct-internal", "1");
    return res;
  };

  if (request.method === "GET") {
    const stored = await env.SAVES.get("s:" + code, "json");
    if (!stored) return reply({ error: "no such code" }, 404);
    return reply(stored, 200);
  }

  if (request.method !== "PUT") return json({ error: "method not allowed" }, 405);

  const { refused, body: incoming } = await readJson(request, MAX_BODY);
  if (refused) return refused;
  if (!incoming || typeof incoming !== "object" || Array.isArray(incoming) ||
      !incoming.puzzles || typeof incoming.puzzles !== "object")
    return json({ error: "bad save" }, 400);
  if (Object.keys(incoming.puzzles).length > MAX_PUZZLES)
    return json({ error: "too many puzzles" }, 413);

  const stored = await env.SAVES.get("s:" + code, "json");
  const merged = CTMerge.mergeSaves(stored, incoming);
  // Read-merge-write is not atomic, and KV is eventually consistent anyway.
  // It does not need to be: the merge is a union, so the loser of a race is
  // re-merged by the next push from either device, and no writing order can
  // remove something that was already in.
  // A push that added nothing (a page load re-asserting what is already
  // here) is not written: KV writes are the scarce thing on the free tier.
  // The year's TTL is then renewed by the next push that does change it.
  if (!stored || JSON.stringify(merged) !== JSON.stringify(stored))
    await env.SAVES.put("s:" + code, JSON.stringify(merged), { expirationTtl: TTL });
  return reply(merged, 200);
}
