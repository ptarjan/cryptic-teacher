/* The sync server's /v. */
import { DAY, isBot, json } from "./common.js";
import { PUZZLE_ID_RE, VOTE_TARGET_RE } from "./ids.js";

// What a solver thought of a clue or a puzzle. A year, because the aggregate is
// the point — a page that says "nobody has rated this" about a puzzle eleven
// people rated last spring is worse than saying nothing.
const VOTE_TTL = DAY * 365;
const MAX_VOTE = 64;
// c:<puzzle>:<clue> or p:<puzzle>, and nothing else can be voted on. The shapes
// are tools/series.py's grammar, generated into ids.js. Checked for shape
// rather than against the index, for the same reason series names are: an id
// that matches nothing simply counts toward nothing, and a second copy of the
// catalogue here is a copy that goes stale.
const VOTE_VERDICTS = ["up", "down"];
// GET /v was a KV read per page view, and a headless crawler walking the clue
// pages made that 100k reads a day. Crawlers are told "no votes" for free, and a
// puzzle's tally is remembered per isolate for a few minutes.
const TALLY_MEMO = new Map();
const TALLY_MEMO_MS = 5 * 60 * 1000;

/* What solvers thought of a clue, and of the puzzle.

   Each vote is a raw key — THE KEY NAME IS THE RECORD, value empty —
   carrying what was rated, which way, and the day, and nothing about who. So one device can be stopped from voting
   twice only by that device remembering it already did. That is the trade:
   a ballot box that cannot identify a voter cannot spot a second ballot.

   GET answers with the tally for a whole puzzle in one request — every
   clue, plus the puzzle itself — because the page needs all of it the
   moment a grid opens. It reads ONE key, `t:<puzzle>`, and never lists:
   a list is 1,000 a day on the free tier against 100,000 reads, and every
   grid opened spends one of these. POST keeps that key up to date with a
   read-modify-write, which can lose a vote to a concurrent one. That is
   accepted: the raw v: keys are the source of truth, and
   tools/vote_tally_backfill.py rebuilds every t: key from them.

   POST always answers 204, whatever it thought of the body, for the same
   reason /e does: there is a solver typing into the page that sent it. */
export async function postVote(request, env) {
  const ok = new Response(null, { status: 204 });
  if (Number(request.headers.get("content-length") || 0) > MAX_VOTE) return ok;
  const [target, verdict] = (await request.text()).trim().split("|");
  if (!VOTE_TARGET_RE.test(target || "")) return ok;
  if (VOTE_VERDICTS.indexOf(verdict) < 0) return ok;
  const day = new Date().toISOString().slice(0, 10);
  await env.SAVES.put(`v:${target}:${verdict}:${day}:${crypto.randomUUID()}`, "",
                      { expirationTtl: VOTE_TTL });
  const tallyKey = "t:" + target.split(":")[1];
  const tally = (await env.SAVES.get(tallyKey, "json")) || {};
  (tally[target] = tally[target] || { up: 0, down: 0 })[verdict]++;
  await env.SAVES.put(tallyKey, JSON.stringify(tally), { expirationTtl: VOTE_TTL });
  TALLY_MEMO.set(target.split(":")[1], { at: Date.now(), tally });
  return ok;
}

export async function getTally(request, env, url) {
  const puzzle = url.searchParams.get("p") || "";
  if (!PUZZLE_ID_RE.test(puzzle))
    return json({ error: "p must be a puzzle id" }, 400);
  // A tally is a nicety, and every read is billed: crawlers get an empty
  // one without a KV read, and a puzzle read in the last few minutes is
  // answered from this isolate's memory. A minute-stale count is fine.
  if (isBot(request.headers.get("user-agent")))
    return json({}, 200);
  const now = Date.now();
  let hit = TALLY_MEMO.get(puzzle);
  if (!hit || now - hit.at > TALLY_MEMO_MS) {
    hit = { at: now, tally: (await env.SAVES.get("t:" + puzzle, "json")) || {} };
    if (TALLY_MEMO.size > 500) TALLY_MEMO.clear();
    TALLY_MEMO.set(puzzle, hit);
  }
  const res = json(hit.tally, 200);
  res.headers.set("cache-control", "public, max-age=300");
  return res;
}
