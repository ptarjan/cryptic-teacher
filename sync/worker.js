/* Cryptic Teacher sync — a Cloudflare Worker in front of one KV namespace.

   There is no login here on purpose. The sync code *is* the account: eight
   characters the browser generates, which you type on the other machine. There
   is no email to store, no password to reset, no session to expire, and nothing
   in KV but crossword letters — so the worst case for a guessed code is that a
   stranger sees how far along someone is on an Everyman.

   The Worker merges rather than overwrites (see merge.js). That matters even
   with one user: without it, an iPad that had been offline would push a stale
   save over the laptop's afternoon and silently eat it. With it, a push can
   only ever add. */
import { EventCounter, flushEvents, postEvent, getCounts } from "./counts.js";
import { postVote, getTally } from "./votes.js";
import { postReport } from "./reports.js";
import { putSubscription, announce } from "./push.js";
import { save } from "./saves.js";
import { DAY, json } from "./common.js";

// wrangler.toml binds the Durable Object to this name in this file.
export { EventCounter };

const ROUTES = {
  "POST /e": postEvent,
  "GET /e": getCounts,
  "POST /v": postVote,
  "GET /v": getTally,
  "POST /r": postReport,
  "PUT /n": putSubscription,
};

const notFound = () => json({ error: "not found" }, 404);

const cors = (origin) => ({
  "access-control-allow-origin": origin || "*",
  "access-control-allow-methods": "GET,POST,PUT,OPTIONS",
  "access-control-allow-headers": "content-type",
  "access-control-max-age": String(DAY),
  "access-control-expose-headers": "x-ct-internal",
});

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    // /s/<code> is one handler for every method: it answers a bad code before a bad method.
    const route = request.method === "OPTIONS" ? () => new Response(null, { status: 204 })
      : ROUTES[`${request.method} ${url.pathname}`] || (/^\/s\/[^/]+$/.test(url.pathname) ? save : notFound);
    const res = await route(request, env, url);
    for (const [k, v] of Object.entries(cors(request.headers.get("origin")))) res.headers.set(k, v);
    return res;
  },

  async scheduled(event, env) {
    // First and on its own: a bad index.json below must not stop the counts
    // being copied, and a counter hiccup must not stop the fan-out. Today's
    // counts go on the first run of each hour; a finished day goes at once.
    const at = (event && event.scheduledTime) || Date.now();
    try {
      await flushEvents(env, at, new Date(at).getUTCMinutes() < 20);
    } catch (e) {
      console.error("event flush failed:", e);
    }

    await announce(env);
  },
};
