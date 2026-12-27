// Opening a puzzle: its address, its heading and the first draw.
import { S } from "./state.js";
import { $, isTouchPrimary } from "./dom.js";
import { esc, puzzleDate, preambleReportHTML } from "./text.js";
import { beacon } from "./count.js";
import { store } from "./store.js";
import { loadHints } from "./hints.js";
import { tag } from "./entry.js";
import { BY_ID, displayNumber, hasPage, INDEX, REPRINTS_OF } from "./ids.js";
import { loadPuzzle, puzzleLoad } from "./index.js";
import { isJigsaw, linkedClue, restoreState, savedProgress } from "./progress.js";
import { nuxDraw, reportVisit } from "./newcomer.js";
import { forgetVotes } from "./votes.js";
import { paper, paperable, setOnPaper } from "./paper.js";
import { buildModel } from "./model.js";
import { refreshGrid, renderGrid } from "./grid.js";
import { refreshClues, renderClues } from "./clues.js";
import { currentEntry } from "./select.js";
import { movePage } from "./typing.js";
import { checkHalfFilled, sealArrivedProgress } from "./check.js";
import { forgetPanel } from "./help.js";
import { renderHintPanel } from "./panel.js";
import { renderScore } from "./score.js";
import { headingParts, hintsBadge, sourceBadge, tagBadges, unverifiedNote } from "./badges.js";
import { burstState, celebrateParts, checkComplete } from "./celebrate.js";

  // ---------- puzzle lifecycle ----------
  // The address bar is what gets copied. Whichever puzzle is on the screen is
  // the one a share has to hand over, so opening one rewrites the URL — otherwise
  // the bar would say the site root, which drops the reader on last night's
  // puzzle, or a stale ?p= from the link they arrived by, which is worse
  // because it looks deliberate.
  //
  // replaceState, not push: switching puzzles is choosing what to look at, not
  // navigating, and a back button that walked the picker backwards would make
  // leaving the site take one press per puzzle browsed.
  //
  // Only when the reader CHOSE this puzzle, though. Booting on the remembered
  // one is not a choice, and a bare site root that rewrites itself
  // would leave the homepage declaring a puzzle as its canonical, de-indexing
  // it. The front door stays the front door until somebody picks.
  // The solver goes on screen, and the boot placeholder index.html put up
  // (html.ct-boot: a grid-shaped box, crawler links and footer held back)
  // comes down in the same frame.
  export function showApp() {
    $("app").classList.remove("hidden");
    const root = document.documentElement;
    if (root && root.classList) root.classList.remove("ct-boot");
  }

  let canonicalHome = null;
  export function homeUrl() {
    if (canonicalHome === null) {
      const link = document.querySelector('link[rel="canonical"]');
      canonicalHome = link ? link.href : location.origin + "/";
      // Kept on this page's own origin when that is http(s) (a test server, a
      // preview): the service worker registers only from its own origin, and
      // a fetch to the production host would be cross-origin there.
      const u = new URL(canonicalHome);
      if (/^https?:$/.test(location.protocol) && location.origin !== u.origin) canonicalHome = location.origin + u.pathname;
    }
    return canonicalHome;
  }

  // Every URL the app builds is resolved against the front door, never against
  // the address bar. Opening a puzzle rewrites the bar to /puzzles/<id>/, so a
  // relative "puzzles/..." then resolves one level deeper —
  // /puzzles/<id>/puzzles/... — and 404s, for the archive link at the foot of
  // the picker and for the script tag of the NEXT puzzle opened.
  export function at(rel) { return new URL(rel, homeUrl()).href; }

  // The same goes for the icons and manifest linked in <head>: index.html writes
  // them relative, and once the bar is /puzzles/<id>/ the browser asks for
  // /puzzles/<id>/favicon.svg and 404s. Pin them to the front door now.
  document.querySelectorAll('link[rel~="icon"], link[rel="apple-touch-icon"], link[rel="manifest"]').forEach((l) => {
    const h = l.getAttribute("href");
    if (h) l.setAttribute("href", at(h));
  });

  // The same rule for what goes in the address bar, every form of it: a bare
  // "?p=<b>" resolves against the bar too, and with the bar at /puzzles/<a>/
  // gives /puzzles/<a>/?p=<b> — a bar still naming a, which reloads and shares
  // as a. Kept on this page's own origin, because the canonical
  // names the production host and replaceState throws on any other.
  export function addressUrl(rel) {
    const u = new URL(rel, homeUrl());
    return location.origin && location.origin !== u.origin
      ? location.origin + u.pathname + u.search : u.href;
  }
  // Safari throws once replaceState is called too often. A URL that did not
  // update must not take the puzzle switch down with it, so the throw is
  // caught here, the one place the bar is written, and reported.
  // Browsers allow about 100 calls per 10 seconds. Normal use never gets near
  // that, so writes go straight through until 80 have landed in the window;
  // after that only the latest URL is kept and written once the window frees up.
  const addressWrites = [];
  let addressPending = null;
  let addressTimer = null;
  export function setAddress(url) {
    if (!window.history || !window.history.replaceState) return;
    const now = Date.now();
    while (addressWrites.length && now - addressWrites[0] > 10000) addressWrites.shift();
    if (addressWrites.length >= 80) {
      addressPending = url;
      if (!addressTimer) {
        addressTimer = setTimeout(() => {
          addressTimer = null;
          const u = addressPending;
          addressPending = null;
          if (u) setAddress(u);
        }, 1000);
      }
      return;
    }
    addressWrites.push(now);
    try { window.history.replaceState(null, "", url); }
    catch (e) { console.warn("address bar not updated to " + url + ": " + ((e && e.message) || e)); }
  }

  // What the address bar should say, which is what gets pasted. A crawler
  // fetching ?p=30114 gets the app shell and the shell's single og:image, so
  // every link anyone has ever shared previewed as the same card; /puzzles/30114/
  // is a real page carrying that puzzle's own. Only for a puzzle that HAS one —
  // an unannotated puzzle has no static page, and ?p= is then the only address
  // that opens anything.
  export function shareUrl(id, ref) {
    const p = BY_ID[id];
    if (hasPage(p)) {
      return addressUrl(`puzzles/${p.id}/${ref ? `?c=${ref}` : ""}`);
    }
    return addressUrl(`?p=${encodeURIComponent(id)}${ref ? `&c=${ref}` : ""}`);
  }

  let urlNamesPuzzle = !!new URLSearchParams(location.search).get("p");
  export function pointUrlAtPuzzle(id) {
    const p = BY_ID[id];
    urlNamesPuzzle = true;
    setAddress(shareUrl(id, null));
    // A reload fetches whatever the address bar now says, which is the static
    // write-up. This flag tells that page's <head> this tab was solving here, so
    // it sends the reload back to the app (app_return in tools/build_seo_pages.py).
    store.session.set(`ct:app:${id}`, 1); // no storage: a reload shows the write-up
    // ?p=30054 is one app URL among thousands, and declaring the homepage as its
    // canonical would fold every share and every link to a specific puzzle into
    // the site root. The page that
    // deserves that credit is the write-up at /puzzles/30054/, which says the same
    // things without needing JavaScript. Point at it, but only when it exists:
    // an unannotated puzzle has no static page, and the homepage is then honest.
    //
    // The canonical alone is a hint Google overrides: it indexes ?p= as a
    // duplicate of the write-up and can pick it over the write-up. So an app
    // URL for a puzzle with a write-up is noindex, as is any unlisted puzzle.
    // robots.txt cannot do this: a URL blocked from crawling is never fetched,
    // so Google never sees the noindex and keeps it indexed.
    const noindex = !!(p && (p.unlisted || hasPage(p)));
    let robots = document.querySelector('meta[name="robots"]');
    if (noindex && !robots) {
      robots = document.createElement("meta");
      robots.name = "robots";
      robots.content = "noindex";
      document.head.appendChild(robots);
    } else if (robots && !noindex) {
      robots.remove();
    }
    const link = document.querySelector('link[rel="canonical"]');
    if (!link) return;
    // Resolved against the ORIGINAL canonical, captured once: after the first
    // switch link.href is itself a /puzzles/<n>/ URL, and resolving the next
    // puzzle against that nests one inside the other.
    link.href = hasPage(p)
      ? new URL(`puzzles/${p.id}/`, homeUrl()).href : homeUrl();
  }

  // "The Globe and Mail printed this as No 3,146 on 10 July 2026: it is the
  // Times quick cryptic crossword No 3,146, from the Times of 22 May 2026."
  // One sentence per paper that reprinted the puzzle, all from the index.
  const thePaper = (s, the) => { const name = (INDEX.papers || {})[s] || ""; return /^the /i.test(name) ? name : `${the} ${name}`; };
  function reprintNote(id) {
    const p = BY_ID[id];
    return (REPRINTS_OF[id] || []).map((r) => {
      const when = puzzleDate(p).words;
      // A book has no paper of its own (INDEX.papers says ""): it is named by its number.
      const lead = r.year !== undefined ? `Reprinted as ${displayNumber(r)} (${r.year})`
        : `${thePaper(r.series, "The")} printed this as ${displayNumber(r)} on ${puzzleDate(r).words}`;
      return `${lead}: it is the ${p.name}${when ? `, from ${thePaper(p.series, "the")} of ${when}` : ""}.`;
    }).join(" ");
  }

  export function openPuzzle(id, chosen = true) {
    const puzzle = window.CRYPTIC_PUZZLES[id];
    // Not fetched yet: fetch it and come back. Once. If it still isn't here the
    // file is gone, and every caller can go on treating this as "open it".
    if (!puzzle) {
      if (puzzleLoad[id] !== 1) loadPuzzle(id, () => openPuzzle(id, chosen));
      return;
    }
    S.P = puzzle;
    // A phone raises its number pad for a numerical puzzle, its letters otherwise.
    $("kbd").setAttribute("inputmode", S.P.numeric ? "numeric" : "text");
    S.meta = BY_ID[id] || { annotated: false };
    rowFlags();
    S.pick = null;
    store.set("ct:last", id);
    if (chosen) pointUrlAtPuzzle(id);
    buildModel();
    loadHints(null);
    S.timing = {};
    // Forget the last puzzle's completeness, so the first render of this one
    // only records where it stands. Opening a puzzle you finished last week is
    // not something to celebrate.
    S.wasComplete = null;
    S.tallyDrawn = false;
    forgetVotes();
    forgetPanel();
    // Forget the last puzzle's clue too, so syncClueUrl always writes the new
    // one. It compares refs, not puzzles, and "1A" left over from the puzzle
    // just closed reads as no change if the new one also opens on "1A" —
    // silently dropping &c= from the new puzzle's URL.
    urlClue = null;
    $("celebrate").classList.add("hidden");
    // Nothing in the air belongs to a grid that is no longer open.
    { const parts = celebrateParts(); if (parts) burstState(parts.burst, ""); }
    restoreState();
    // Started with the setting on: on paper from its first letter.
    if (paper.on && !savedProgress()[id] && paperable()) setOnPaper(id, true);
    sealArrivedProgress();
    beacon("open");
    reportVisit();
    // ?c=3D opens on that clue. A whole 15x15 is a lot to hand someone who has
    // never solved a cryptic, and it is also just what sharing wants: the answer
    // to "which one are you stuck on" should be a link, not a number to hunt for.
    // Unknown or absent falls back to the first clue rather than erroring — a
    // link that has outlived its puzzle should still open the puzzle.
    const asked = S.linkedClueSpent ? "" : linkedClue;
    S.linkedClueSpent = true;
    // The view this tab left on this puzzle (keptView) comes back as it was,
    // unless the link that opened the page names another clue.
    const kept = keptView(id, asked);
    const first = S.entries.find((e) => tag(e) === asked) || S.entries[0];
    S.cur = kept ? kept.cur : { x: first.position.x, y: first.position.y, dir: first.direction };
    S.leadPick = kept ? kept.lead : null;
    showApp();
    // The day spelled out in full here, where there is room for it, and where a
    // solver about to start wants to know whether they picked a Monday or a
    // Saturday prize before they wonder why it is fighting back.
    drawHeading(id);
    renderGrid();
    renderClues();
    refreshAll();
    // A link that named a clue came for its hints: on a phone the panel is below
    // the grid, so bring it up with the rungs in reach.
    const panel = asked && tag(first) === asked ? $("hint-panel") : null;
    if (kept) movePage(kept.y, { smooth: false });
    else if (panel && isTouchPrimary()) movePage(panel, { block: "center", smooth: false });
  }

  /* The view a tab leaves: which puzzle, the cell and direction under the
     cursor, and how far down the page it was. A reload (the self-update's, or
     iOS bringing back a Home Screen app whose page it dropped while away)
     boots the page again from the top, and the address may not say the clue:
     the app opened from the Home Screen keeps the site root in the bar.
     The browser's own scroll restoration cannot do this job. It puts the
     old offset back while the page is still the boot placeholder, a screen
     tall, so the offset is clamped to the bottom of that short page; index.html
     therefore turns it off (history.scrollRestoration = "manual") and this
     record is the one place a returning page gets its place from.
     Written to sessionStorage, which belongs to the tab and outlives its
     reloads, every time the page may be going away (pageLeaving). Read once,
     by the first puzzle the page opens: the same puzzle comes back where it
     was left; a link to a different puzzle, or one naming a different clue,
     is a request for that instead and wins. */
  const VIEW_KEY = "ct:view";
  export function keepView() {
    if (!S.P || !S.P.id) return;
    store.session.set(VIEW_KEY, { id: String(S.P.id), cur: { x: S.cur.x, y: S.cur.y, dir: S.cur.dir },
                                  lead: S.leadPick || null, y: Math.round(window.pageYOffset || 0) });
  }
  let viewSpent = false;
  function keptView(id, asked) {
    if (viewSpent) return null;
    viewSpent = true;
    const v = store.session.get(VIEW_KEY, null);
    if (!v || v.id !== String(id) || !v.cur) return null;
    const c = S.cells[v.cur.y] && S.cells[v.cur.y][v.cur.x];
    const e = c && (v.cur.dir === "across" || v.cur.dir === "down") ? S.byId[c[v.cur.dir]] : null;
    if (!e || (asked && tag(e) !== asked)) return null;
    const lead = v.lead && S.byId[v.lead] && S.byId[v.lead].base === c[v.cur.dir] ? v.lead : null;
    return { cur: { x: v.cur.x, y: v.cur.y, dir: v.cur.dir }, lead, y: Math.max(0, Number(v.y) || 0) };
  }

  // What the open puzzle's index row sets for the grid.
  function rowFlags() {
    S.jigsaw = isJigsaw(S.meta);
    S.gridNumbers = !(S.meta.tags || []).includes("jigsaw");
  }

  // The open puzzle's index row arrived after the puzzle was drawn (from its
  // own file, before the shards): take it and redraw what the row feeds. The
  // solver's cell, direction and letters are not touched.
  export function adoptRow(row) {
    if (!row || row === S.meta) return;
    const grid = [S.jigsaw, S.gridNumbers];
    S.meta = row;
    rowFlags();
    drawHeading(row.id);
    if (S.jigsaw !== grid[0] || S.gridNumbers !== grid[1]) renderGrid();
  }

  // A setter's name, linking to their page (/setters/<slug>/) when the index's
  // `setterPages` (tools/setters.py table(), the same rule that builds the pages)
  // says they have one. Only where the name is not inside a button.
  function setterLink(name) {
    const slug = (INDEX.setterPages || {})[name];
    return slug ? `<a href="${esc(at(`setters/${slug}/`))}">${esc(name)}</a>` : esc(name);
  }

  // Everything on screen that reads `meta`: the title line and its badges, the
  // style note and the reprint line.
  function drawHeading(id) {
    const when = puzzleDate(S.meta);
    const setter = S.P.setter || "";
    const heading = headingParts(S.P.name, S.meta);
    $("puzzle-title").innerHTML =
      esc(heading.name) +
      (setter ? ` — set by <em>${setterLink(setter)}</em>` : "") +
      (when.words ? ` <span class="muted">· ${heading.date}</span>` : "") +
      (S.meta.annotated ? "" : " " + hintsBadge(false, S.P.blog && S.entries.some((e) => e.blog) && S.P.blog.name)) +
      // Prize puzzles publish their answers about a week late, and this site
      // solves them in the meantime rather than leaving its newest puzzle
      // hintless (tools/apply_solution.py). Every letter the checker marks wrong
      // is then measured against a machine's answer, not the paper's, and
      // someone being told they are wrong deserves to know who is telling them
      // — which the picker's own badge already says, in the same words.
      (S.meta.solutionsUnofficial ? " " + sourceBadge(S.meta) : "") +
      (S.meta.tags ? " " + tagBadges(S.meta) : "");
    // A themed puzzle's special instructions, printed above the clues as the
    // paper prints them: some answers are defined by nothing else.
    if (S.P.preambleReport) $("puzzle-preamble").innerHTML = preambleReportHTML(S.P.preambleReport);
    else $("puzzle-preamble").textContent = S.P.preamble || "";
    $("puzzle-preamble").classList.toggle("hidden", !(S.P.preamble || S.P.preambleReport));
    $("puzzle-unverified").textContent = unverifiedNote(S.meta, S.P);
    $("puzzle-unverified").classList.toggle("hidden", !S.meta.solutionsUnofficial);
    $("puzzle-style").classList.toggle("hidden", S.meta.style !== "straight");
    const reprinted = reprintNote(id);
    $("puzzle-reprint").textContent = reprinted;
    $("puzzle-reprint").classList.toggle("hidden", !reprinted);
  }

  export function refreshAll() {
    refreshGrid();
    refreshClues();
    renderHintPanel();
    renderScore();
    nuxDraw();
    checkComplete();
    checkHalfFilled();
    syncClueUrl();
  }

  // The address bar follows the clue, so "look at 3 down" is a link.
  //
  // Driven from refreshAll rather than from selectEntry because a clue gets
  // chosen half a dozen ways — tapping a cell, the arrow keys, tab, the clue
  // list — and only one of them goes through selectEntry. Guarded on the ref
  // actually changing, because refreshAll also runs on every keystroke and
  // Safari rate-limits replaceState hard enough that a fast solver would hit
  // the ceiling and lose the lot.
  //
  // Only ever a refinement of a URL that already names a puzzle: the bare
  // site root has to stay the front door, for the reason spelled out
  // at the top of this section.
  let urlClue = null;
  function syncClueUrl() {
    const e = currentEntry();
    const ref = e && !S.jigsaw ? tag(e) : null;
    if (ref === urlClue) return;
    urlClue = ref;
    if (!urlNamesPuzzle || !ref || !S.meta || !S.meta.id) return;
    setAddress(shareUrl(S.meta.id, ref));
  }
