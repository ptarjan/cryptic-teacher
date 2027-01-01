// Opening a puzzle: its address, its heading and the first draw.
import { S } from "./state.js";
import { $, isTouchPrimary } from "./dom.js";
import { esc, hasFlats, highFigures, puzzleDate, preambleHTML, preambleReportHTML, paperErrorNoteHTML, passageHTML, stepsHTML } from "./text.js";
import { beacon } from "./count.js";
import { store } from "./store.js";
import { loadHints } from "./hints.js";
import { slipNote, tag, taggedAs, walkOf } from "./entry.js";
import { BY_ID, displayNumber, hasPage, INDEX, REPRINTS_OF } from "./ids.js";
import { loadPuzzle, puzzleLoad } from "./index.js";
import { isJigsaw, linkedClue, restoreState, savedProgress } from "./progress.js";
import { nuxDraw, nuxFromHome, reportVisit } from "./newcomer.js";
import { forgetVotes } from "./votes.js";
import { paper, paperable, setOnPaper } from "./paper.js";
import { buildModel } from "./model.js";
import { refreshGrid, renderGrid } from "./grid.js";
import { refreshClues, renderClues } from "./clues.js";
import { preambleFigures, refreshFigures, renderFigures } from "./figures.js";
import { currentEntry, leadsThrough, rightOrDown } from "./select.js";
import { movePage, showKeys } from "./typing.js";
import { hasOwnKeys } from "./values.js";
import { canCheck, checkHalfFilled, sealArrivedProgress } from "./check.js";
import { forgetPanel } from "./help.js";
import { renderHintPanel } from "./panel.js";
import { renderScore } from "./score.js";
import { headingParts, hintsBadge, puzzleHas, sourceBadge, tagBadges, unverifiedNote } from "./badges.js";
import { burstState, celebrateParts, checkComplete } from "./celebrate.js";

  // ---------- puzzle lifecycle ----------
  // The address bar is what gets shared, so opening a puzzle rewrites it to name that puzzle. replaceState, not
  // push, so that the back button leaves the site in one press however many puzzles were opened.
  //
  // Only when the reader CHOSE the puzzle. A bare site root that rewrote itself to the remembered puzzle would
  // leave the homepage declaring a puzzle as its canonical, and de-index it.

  // Puts the solver on screen and takes down index.html's boot placeholder (html.ct-boot) in the same frame.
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
      // Kept on this page's own origin when that is http(s) (a test server, a preview): the service worker
      // registers only from its own origin, and a fetch to the production host would be cross-origin.
      const u = new URL(canonicalHome);
      if (/^https?:$/.test(location.protocol) && location.origin !== u.origin) canonicalHome = location.origin + u.pathname;
    }
    return canonicalHome;
  }

  // Every URL the app builds is resolved against the front door, never the address bar: with the bar at
  // /puzzles/<id>/, a relative "puzzles/..." would resolve one level too deep and 404.
  export function at(rel) { return new URL(rel, homeUrl()).href; }

  // The icons and manifest in <head> are written relative, so pin them now, before the bar changes.
  document.querySelectorAll('link[rel~="icon"], link[rel="apple-touch-icon"], link[rel="manifest"]').forEach((l) => {
    const h = l.getAttribute("href");
    if (h) l.setAttribute("href", at(h));
  });

  // The same rule for what goes in the address bar: a bare "?p=<b>" on /puzzles/<a>/ would still name a. Kept on
  // this page's own origin, because the canonical names the production host and replaceState throws on any other.
  export function addressUrl(rel) {
    const u = new URL(rel, homeUrl());
    return location.origin && location.origin !== u.origin
      ? location.origin + u.pathname + u.search : u.href;
  }
  // Safari throws once replaceState is called too often (browsers allow about 100 calls per 10 seconds), and that
  // must not take the puzzle switch down. So this is the one place the bar is written: the throw is caught here,
  // and after 80 writes in the window only the latest URL is kept, and written once the window frees up.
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

  // What the address bar should say. /puzzles/<id>/ carries that puzzle's own og:image, while ?p= gets the app
  // shell's, so ?p= is only for a puzzle with no page of its own (hasPage).
  export function shareUrl(id, ref) {
    const p = BY_ID[id];
    // A clue's label can be any sign the paper prints ("#"), which a bare link would lose.
    const c = ref ? encodeURIComponent(ref) : "";
    if (hasPage(p)) {
      return addressUrl(`puzzles/${p.id}/${c ? `?c=${c}` : ""}`);
    }
    return addressUrl(`?p=${encodeURIComponent(id)}${c ? `&c=${c}` : ""}`);
  }

  let urlNamesPuzzle = !!new URLSearchParams(location.search).get("p");
  export function pointUrlAtPuzzle(id) {
    const p = BY_ID[id];
    urlNamesPuzzle = true;
    setAddress(shareUrl(id, null));
    // A reload fetches the address bar's URL, which is the static write-up. This flag tells that page's <head>
    // that this tab was solving here, so it sends the reload back to the app (app_return in tools/page_puzzle.py).
    store.session.set(`ct:app:${id}`, 1); // no storage: a reload shows the write-up
    // The canonical is the write-up at /puzzles/<id>/ when there is one: declaring the homepage would fold every
    // link to a puzzle into the site root.
    //
    // Google can override a canonical and index ?p= in place of the write-up, so an app URL for a puzzle with a
    // write-up is noindex, as is any unlisted puzzle. robots.txt cannot do this: Google never fetches a blocked
    // URL, so it never sees the noindex.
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
    // Resolved against the ORIGINAL canonical: after the first switch link.href is itself a /puzzles/<id>/ URL.
    link.href = hasPage(p)
      ? new URL(`puzzles/${p.id}/`, homeUrl()).href : homeUrl();
  }

  // "The Globe and Mail printed this as No 3,146 on 10 July 2026: it is the Times quick cryptic crossword No
  // 3,146, from the Times of 22 May 2026." One sentence per reprint.
  const thePaper = (s, the) => { const name = (INDEX.papers || {})[s] || ""; return /^the /i.test(name) ? name : `${the} ${name}`; };
  function reprintNote(id) {
    const p = BY_ID[id];
    return (REPRINTS_OF[id] || []).map((r) => {
      const when = puzzleDate(p).words;
      // A book has no paper of its own (INDEX.papers says ""): it is named by its number.
      const lead = r.year !== undefined ? `Reprinted as ${displayNumber(r)} (${r.year})`
        : `${thePaper(r.series, "The")} printed this as ${displayNumber(r)} on ${puzzleDate(r).words}`;
      // A book has no paper and only a year.
      const from = !when ? "" : p.year !== undefined ? ` (${when})` : `, from ${thePaper(p.series, "the")} of ${when}`;
      return `${lead}: it is the ${p.name}${from}.`;
    }).join(" ");
  }

  export function openPuzzle(id, chosen = true) {
    const puzzle = window.CRYPTIC_PUZZLES[id];
    // Not fetched yet: fetch it, and come back only if it came. A failed fetch leaves the id free to be asked for
    // again, so coming back without it would ask for ever.
    if (!puzzle) {
      if (puzzleLoad[id] !== 1) loadPuzzle(id, () => { if (window.CRYPTIC_PUZZLES[id]) openPuzzle(id, chosen); });
      return;
    }
    S.P = puzzle;
    // A phone raises its number pad for a numerical puzzle, its letters otherwise.
    $("kbd").setAttribute("inputmode", S.P.numeric ? "numeric" : "text");
    if (highFigures()) $("kbd").setAttribute("inputmode", "text");   // the number pad has no A-F or X
    if (hasOwnKeys()) $("kbd").setAttribute("inputmode", "none");   // cards, terms and halves have keys of their own under the grid (showKeys)
    S.meta = BY_ID[id] || { annotated: false };
    rowFlags();
    S.pick = null;
    S.adding = false; S.typedAt = null;
    store.set("ct:last", id);
    if (chosen) pointUrlAtPuzzle(id);
    buildModel();
    loadHints(null);
    S.timing = {};
    // Forget the last puzzle's completeness, so the first render of this one only records where it stands: opening
    // a finished puzzle is not celebrated.
    S.wasComplete = null;
    S.tallyDrawn = false;
    forgetVotes();
    forgetPanel();
    // syncClueUrl compares refs, not puzzles: "1A" left from the last puzzle would read as no change here and
    // drop the clue from the new URL.
    urlClue = null;
    $("celebrate").classList.add("hidden");
    { const parts = celebrateParts(); if (parts) burstState(parts.burst, ""); }
    restoreState();
    // Started with the setting on: on paper from its first letter.
    if (paper.on && !savedProgress()[id] && paperable()) setOnPaper(id, true);
    sealArrivedProgress();
    beacon("open");
    reportVisit();
    // ?c=3D opens on that clue. Unknown or absent falls back to the first clue.
    const asked = S.linkedClueSpent ? "" : linkedClue;
    S.linkedClueSpent = true;
    // The view this tab left on this puzzle comes back, unless the link names another clue.
    const kept = keptView(id, asked);
    const named = asked && taggedAs(asked), first = named || S.entries[0];
    const start = S.P.startHidden ? walkOf(first)[0] : first.position;
    S.cur = kept ? kept.cur : { x: start.x, y: start.y, dir: first.direction };
    S.leadPick = kept ? kept.lead : null;
    showApp();
    drawHeading(id);
    renderGrid();
    renderClues();
    renderFigures();
    refreshAll();
    // A link that named a clue came for its hints: on a phone the panel is below the grid, so bring it up.
    const panel = named ? $("hint-panel") : null;
    if (kept) movePage(kept.y, { smooth: false });
    else if (panel && isTouchPrimary()) movePage(panel, { block: "center", smooth: false });
    nuxFromHome();
  }

  /* The view a tab leaves: the puzzle, the cell and direction under the cursor, and the scroll offset. A reload (the
     self-update's, or iOS dropping a Home Screen app's page) boots from the top, and the address may not say the
     clue. The browser's own scroll restoration cannot do this: it puts the offset back while the page is still the
     short boot placeholder, so the offset is clamped. index.html therefore sets history.scrollRestoration =
     "manual". Kept in sessionStorage, which belongs to the tab and outlives its reloads, and written whenever the
     page may be going away (pageLeaving). Read once, by the first puzzle the page opens; a link to a different
     puzzle or clue wins over it. */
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
    const e = c && ["across", "down", "through"].includes(v.cur.dir) ? S.byId[c[rightOrDown() ? "across" : v.cur.dir]] : null;
    if (!e || (asked && taggedAs(asked) !== e)) return null;
    const lead = v.lead && S.byId[v.lead] && leadsThrough(S.byId[v.lead], c[v.cur.dir]) ? v.lead : null;
    return { cur: { x: v.cur.x, y: v.cur.y, dir: v.cur.dir }, lead, y: Math.max(0, Number(v.y) || 0) };
  }

  // What the open puzzle's index row sets for the grid.
  function rowFlags() {
    S.jigsaw = isJigsaw(S.meta);
    S.gridNumbers = !(S.meta.tags || []).includes("jigsaw");
  }

  // The open puzzle's index row arrived after the puzzle was drawn from its own file: take it and redraw what the
  // row feeds. The solver's cell, direction and letters are not touched.
  export function adoptRow(row) {
    if (!row || row === S.meta) return;
    const grid = [S.jigsaw, S.gridNumbers];
    S.meta = row;
    rowFlags();
    drawHeading(row.id);
    nuxDraw();
    if (S.jigsaw !== grid[0] || S.gridNumbers !== grid[1]) { renderGrid(); renderFigures(); checkComplete(); }
  }

  // A setter's name, linking to /setters/<slug>/ when the index's `setterPages` (tools/setters.py table(), the
  // rule that builds the pages) has one. Only for use where the name is not inside a button.
  function setterLink(name) {
    const slug = (INDEX.setterPages || {})[name];
    return slug ? `<a href="${esc(at(`setters/${slug}/`))}">${esc(name)}</a>` : esc(name);
  }

  // The blog the open puzzle's hints are read off, if any clue has one of them.
  function openBlog() { return S.P.blog && S.entries.some((e) => e.blog) && S.P.blog.name; }
  // What the site has for the open puzzle.
  export const openHas = () => puzzleHas(S.meta.annotated, openBlog(), canCheck());

  // Everything on screen that reads S.meta: the title line and its badges, the notes and the reprint line.
  function drawHeading(id) {
    const when = puzzleDate(S.meta);
    const setter = S.P.setter || "";
    const heading = headingParts(S.P.name, S.meta);
    $("puzzle-title").innerHTML =
      esc(heading.name) +
      (setter ? ` — set by <em>${setterLink(setter)}</em>${S.P.setterNote ? ` ${esc(S.P.setterNote)}` : ""}` : "") +
      (when.words ? ` <span class="muted">· ${heading.date}</span>` : "") +
      " " + hintsBadge(openHas(), openBlog()) +
      // Some answers are this site's own solve (tools/apply_solution.py), and the checker marks letters against
      // them, so the solver is told, in the picker badge's words.
      (S.meta.solutionsUnofficial ? " " + sourceBadge(S.meta) : "") +
      " " + tagBadges(S.meta);
    // A themed puzzle's special instructions: some answers are defined by nothing else.
    $("puzzle-preamble").innerHTML = S.P.preambleReport && !S.P.preambleReport.beside ? preambleReportHTML(S.P.preambleReport) : preambleHTML(S.P, preambleFigures()) + (S.P.steps ? stepsHTML(S.P.steps) : "") + (S.P.passage ? passageHTML(S.P.passage) : "");
    // A page with no clue has it in the clue list's place (renderClues).
    $("puzzle-preamble").classList.toggle("hidden", !!S.P.noClueList || !(S.P.preamble || S.P.preambleReport));
    $("puzzle-paper-error").innerHTML = S.P.paperErrorNote ? paperErrorNoteHTML(S.P.paperErrorNote) : "";
    $("puzzle-paper-error").classList.toggle("hidden", !S.P.paperErrorNote);
    $("puzzle-slip").textContent = slipNote(S.P);
    $("puzzle-slip").classList.toggle("hidden", !slipNote(S.P));
    $("add-letter").classList.toggle("hidden", !S.P.fullSquares && !(S.P.marked || []).some((m) => m.split));
    S.barring = S.blocking = false;
    if ($("draw-blocks")) $("draw-blocks").classList.toggle("hidden", !S.P.blocksToAdd);
    if ($("draw-bars")) $("draw-bars").classList.toggle("hidden", !S.P.barsToAdd);  // a page cached from before it has none
    ["sharp-key", "flat-key"].forEach((id) => $(id).classList.toggle("hidden", !hasFlats()));
    showKeys();
    $("puzzle-unverified").textContent = unverifiedNote(S.meta, S.P);
    $("puzzle-unverified").classList.toggle("hidden", !S.meta.solutionsUnofficial);
    $("puzzle-style").classList.toggle("hidden", S.meta.style !== "straight");
    const reprinted = reprintNote(id);
    $("puzzle-reprint").textContent = reprinted;
    $("puzzle-reprint").classList.toggle("hidden", !reprinted);
  }

  export function refreshAll() {
    refreshGrid();
    $("add-letter").setAttribute("aria-pressed", String(S.adding));
    if ($("draw-bars")) $("draw-bars").setAttribute("aria-pressed", String(S.barring));
    if ($("draw-blocks")) $("draw-blocks").setAttribute("aria-pressed", String(S.blocking));
    refreshClues();
    refreshFigures();
    renderHintPanel();
    renderScore();
    nuxDraw();
    checkComplete();
    checkHalfFilled();
    syncClueUrl();
  }

  // The address bar follows the clue, so "look at 3 down" is a link.
  //
  // Driven from refreshAll because only the clue list goes through selectEntry; tapping a cell, the arrow keys and
  // tab do not. Guarded on the ref changing, because refreshAll runs on every keystroke and Safari rate-limits
  // replaceState.
  //
  // Only ever refines a URL that already names a puzzle: the bare site root stays as it is (see the top of this
  // file).
  let urlClue = null;
  function syncClueUrl() {
    const e = currentEntry();
    const ref = e && !S.jigsaw ? tag(e) : null;
    if (ref === urlClue) return;
    urlClue = ref;
    if (!urlNamesPuzzle || !ref || !S.meta || !S.meta.id) return;
    setAddress(shareUrl(S.meta.id, ref));
  }
