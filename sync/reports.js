/* The sync server's /r. */
import { DAY, json, readJson } from "./common.js";

const MAX_REPORT = 2 * 1024;    // a sentence about a hint, with room for a long clue id
const MAX_NOTE = 400;           // what fits in the one-line box on the page
const REPORT_TTL = DAY * 365;

/* A hint that is wrong, reported from the clue it is wrong on.

   Unlike /e this one ANSWERS: a reader who took the trouble to type a
   sentence is owed either a thank-you or an error, and a page that says
   "logged" over a request that failed has taught them the report goes
   nowhere. So it validates, and it says which part it did not like.

   The record is what the reporter chose to send plus the day. No address, no
   code, no clock finer than the date — the same posture as the event
   counts, for the same reason: there is nothing here to join two of these
   into one person with. */
export async function postReport(request, env) {
  const { refused, body: r } = await readJson(request, MAX_REPORT);
  if (refused) return refused;
  const str = (v, n) => (typeof v === "string" ? v.trim().slice(0, n) : "");
  const note = str(r && r.note, MAX_NOTE);
  if (!note) return json({ error: "empty report" }, 400);
  const record = {
    puzzle: str(r.puzzle, 40), clue: str(r.clue, 24), rung: str(r.rung, 24),
    day: new Date().toISOString().slice(0, 10), note,
  };
  await env.SAVES.put(`r:${record.day}:${crypto.randomUUID()}`, JSON.stringify(record),
                      { expirationTtl: REPORT_TTL });
  return json({ ok: true }, 200);
}
