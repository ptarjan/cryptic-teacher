// The entries of a puzzle: their ids, linked groups, annotations and squares.
import { S } from "./state.js";
import { wholeWord } from "./blocks.js";
import { boardOf } from "./board.js";
import { cubeNote, wayOf } from "./cube.js";
import { valueNote } from "./values.js";
import { signNote } from "./turned.js";

  // An entry's id, "<number>-<direction>": what `group` lists. Derived; the puzzle file stores none.
  // A virtual lead (expandEntries) carries its own id, "22-across~2".
  export const entryId = (e) => e.vid || (e.number + "-" + e.direction);
  // A light that starts more than one linked answer (`alsoLeads`) leads each further one as a virtual entry: the
  // light's geometry and solution, that answer's clue, group and annotation, and an id of its own that heads its
  // group. It owns no square: the grid's squares belong to the real entry (`base`).
  // On a light with a plain clue of its own (no `group`) the linked clue is its virtual entry's alone, so that entry
  // is the whole answer (wholeRun): the light's letters may be in, through the plain clue, with this one unsolved.
  // A light that holds the answers of several clues at once (`alsoClued`) has each further clue as a virtual entry
  // too, on the same squares and with no group. Which clues a light has is said here (tools/groups.py further).
  export const expandEntries = (list) => (list || []).flatMap((e) => [e, ...furtherClues(e).map((l, k) => {
    const vid = entryId(e) + "~" + (k + 2);
    const v = { number: e.number, direction: e.direction, position: e.position, length: e.length, cells: e.cells,
                label: l.label || e.label, route: e.route,
                solution: e.solution, clue: l.clue, vid, base: entryId(e),
                group: [vid, ...(l.group || []).slice(1)] };
    if (l.annotation) v.annotation = l.annotation;
    if (l.shares) { delete v.group; return { ...v, shares: true }; }
    if (l.selfClued) v.selfClued = l.selfClued;
    if (l.backwards) v.backwards = l.backwards;
    if (e.group) return v;
    // An answer that comes back to its first light does not make that light, a clue of its own, its continuation.
    v.group = v.group.filter((id) => id !== v.base);
    return { ...v, ...wholeRun(l.group.map((id) => readIn(l, list.find((g) => entryId(g) === id)))) };
  })]);
  const furtherClues = (e) => (e.alsoLeads || []).concat((e.alsoClued || []).map(({ annotation, annotationWithheld, ...clue }) =>
    ({ clue, annotation, shares: true })));
  // Whether the squares of `e` hold its clue's answer mixed with another clue's, so that no letter of the light says
  // which of the two it belongs to.
  export const sharesLight = (e) => !!(e.alsoClued || e.shares);
  // The letters `s` of light `g` as the linked answer of `h` reads them: from the far end back where `backwards` names it.
  const turnedIn = (h, g, s) => ((h.backwards || []).includes(entryId(g)) ? [...s].reverse().join("") : s);
  // The whole light so, squares and all (tools/groups.py read_in).
  const readIn = (h, g) => (!(h.backwards || []).includes(entryId(g)) ? g : {
    ...g, cells: Array.from({ length: g.length }, (_, i) => squareAt(g, g.length - 1 - i)),
    ...(g.solution ? { solution: turnedIn(h, g, g.solution) } : {}),
    ...(g.split ? { split: g.split.split("/").reverse().join("/") } : {}) });
  // The squares of an answer's `lights` as one entry's: `cells` in answer order, each naming its light, and the
  // solution they spell, where every light has one.
  const wholeRun = (lights) => {
    const cells = lights.flatMap((g) => Array.from({ length: g.length }, (_, i) =>
      ({ ...squareAt(g, i), light: entryId(g), direction: g.direction })));
    const run = { whole: true, cells, length: cells.length, solution: undefined };
    if (lights.every((g) => g.solution)) {
      run.solution = lights.map((g) => g.solution).join("");
      if (lights.some((g) => g.split)) run.split = lights.map((g) => g.split || [...g.solution].join("/")).join("/");
    }
    return run;
  };
  // An off-grid clue (`offGrid`) is an answer the preamble has entered somewhere other than a light. Item k (1-based)
  // is the virtual entry "<k>-offgrid": it owns no square, its length is its solution's or else its enumeration's,
  // and the letters typed for it are its own (`typed`).
  // In a `looseClues` puzzle these are clue lines tied to no light, and `lights` are the ids of those a line answers:
  // for the app to know, and to show only once they are right. A line with no answer of its own (`noAnswer`) is no
  // entry: clues.js draws its words alone.
  // A line whose whole clue leads to several answers (`alsoAnswers`) is an entry for each, "<k>~2-offgrid" the second:
  // the line's solution is the answers end to end, all of one length, and each is a light's.
  export const offGridEntries = (puz) => (puz.offGrid || []).flatMap((o, k) => {
    if (o.noAnswer) return [];
    const v = { number: k + 1, direction: "offgrid", offGrid: true, clue: o.clue, typed: "", revealed: false,
                length: o.solution ? o.solution.length
                  : (String(o.clue.enumeration || "").match(/\d+/g) || []).reduce((n, d) => n + Number(d), 0) };
    if (o.solution) v.solution = o.solution;
    if (o.annotation) v.annotation = o.annotation;
    if (o.alteration) v.alteration = o.alteration;   // what goes in the grid is not the word its clue gives and counts
    if (o.group) v.group = o.group;   // one answer split over lines, linked as lights are
    if (o.label) v.label = o.label;
    // The squares its label names by the names along the grid's edges, the first and the last.
    if (o.starts) v.ends = [o.starts, o.ends].filter(Boolean);
    // `named`: the line's printed label says which lights they are (`lights`), so nothing is kept back.
    const lights = o.lights ? o.lights.flat()
      : puz.looseClues ? puz.entries.filter((e) => (e.clue.lines || []).includes(k + 1)).map(entryId) : [];
    if (o.lights) v.named = o.lights;
    if (o.backwards) v.backwards = o.backwards;   // those of them the line reads from the far end
    if (o.among) v.among = o.among;
    // The squares its answer fills, which make no light of their own (tools/line_squares.py), `jumbled` in some other order.
    if (o.cells) Object.assign(v, { ownSquares: o.cells, length: v.length || o.cells.length + (o.unseen || 0), jumbled: o.jumbled, unseen: o.unseen });
    if (lights.length) v.lights = lights;
    if (!o.alsoAnswers) return [v];
    const answers = [o, ...o.alsoAnswers], size = o.solution ? o.solution.length / answers.length : v.length;
    return answers.map(({ annotation }, n) => {
      const solution = o.solution && o.solution.slice(n * size, (n + 1) * size);
      const own = lights.filter((id) => {
        const e = puz.entries.find((g) => entryId(g) === id);
        return wholeWord(clueAnswer(e)) === solution;
      });
      const one = { ...v, length: size, annotation, solution, lights: own.length ? own : undefined, nth: n + 1 };
      return n ? { ...one, vid: `${k + 1}~${n + 1}-offgrid` } : one;
    });
  });
  // The clue lines that name light `e` in their printed label (`lights`): the page's own words for it, or some of them.
  export const linesNaming = (e, puz) => (puz.offGrid || []).filter((o) => (o.lights || []).flat().includes(entryId(e)));
  // The light, and the place in it, that letter `at` of a line that names its lights goes in, as the line reads them.
  export const lineSquare = (e, at) => e.lights.flatMap((id) => {
    const light = S.byId[id], squares = Array.from({ length: light.length }, (_, k) => [light, k]);
    return (e.backwards || []).includes(id) ? squares.reverse() : squares;
  })[at];
  // The clue lines the page says light `e` answers one of (`among`): which one is the solver's to find.
  export const linesOffered = (e, puz) => (puz.offGrid || []).filter((o) => (o.among || []).includes(entryId(e)));
  // Whether a clue of the list already stands for light `e`: a looseClues line with an answer, which is what is counted.
  // The rows of an `openGrid` hold letters and have no clue at all.
  export const countedByLine = (e, puz) => (!!puz.openGrid && !e.offGrid) || (e.clue.lines || []).some((k) => !puz.offGrid[k - 1].noAnswer);
  export const buildLeaderOf = (list) => {
    const out = {};
    // A linked answer is one clue: only its leader carries `group` and the annotation, and a continuation belongs
    // to the first leader in entry order whose group lists it. The leader's own light need not come first in the
    // group (tools/groups.py). A light in `selfClued` is an answer of its own and keeps its own clue.
    list.forEach((e) => (e.group || []).forEach((id) => {
      if (id !== entryId(e) && !(id in out) && !(e.selfClued || []).includes(id)) out[id] = entryId(e);
    }));
    return out;
  };
  // The entries each clue's letters and price are read off, by the clue's id: one, or a linked answer's lights. A
  // whole run is all of its lights by itself, so its continuations would count their squares twice.
  export const legsByClue = (list, leaderOf) => {
    const byId = {}, legs = {};
    list.forEach((e) => { byId[entryId(e)] = e; });
    list.forEach((e) => {
      const key = leaderOf[entryId(e)] || entryId(e);
      if (key === entryId(e) || !(byId[key] || {}).whole) (legs[key] = legs[key] || []).push(e);
    });
    return legs;
  };
  // Kept for the open puzzle's entries (S.holders, set with byId): every redraw asks it of every clue, many times.
  export const holderOf = (e) => S.holders.get(e) || S.byId[S.leaderOf[entryId(e)]] || e;
  export const entryKey = (e) => entryId(holderOf(e));
  // The clues light `e` is part of: its own, its leader's, or on a light that ends two linked answers both leaders'.
  export const clueKeys = (e) => {
    const heads = S.entries.filter((h) => h !== e && (h.group || []).includes(entryId(e)) && !(h.selfClued || []).includes(entryId(e)));
    return heads.length > 1 ? heads.map(entryKey) : [entryKey(e)];
  };
  // An annotation explains the clue's own word. An entry altered before it goes in the grid (`alteration`) holds
  // other letters there, so the annotation carries the alteration and those letters for the last rung.
  const joinSteps = (all) => {
    const ops = (steps) => steps.map((s) => s.op).join();
    if (all.some((steps) => ops(steps) !== ops(all[0]))) {
      return [...new Set(all.flat().map((s) => s.op))].map((op) => ({ op }));
    }
    return all[0].map((s, n) => (all.every((steps) => steps[n].gives)
      ? { op: s.op, gives: all.map((steps) => steps[n].gives).join(" ") } : { op: s.op }));
  };
  export const annOf = (e) => {
    const h = holderOf(e);
    let ann = h.annotation || blogAnn(h);
    const legs = ann && h.offGrid && h.group && h.group.map((id) => S.byId[id]);
    if (legs && legs.some((l) => l.alteration)) {
      // Each line is altered by itself (groups._joined): the words they were made from and what goes in, side by side.
      const from = legs.map((l) => (l.alteration && l.alteration.from) || l.solution).join(" ");
      return { ...ann, alteration: { ...h.alteration, ...(legs.find((l) => l.alteration).alteration), from,
                                     steps: joinSteps(legs.map((l) => (l.alteration && l.alteration.steps) || [])) },
               entered: legs.map((l) => l.solution).join(" ") };
    }
    if (ann && h.alteration && !sharesLight(h)) ann = { ...ann, alteration: h.alteration, entered: h.solution };
    if (ann && sharesLight(h)) ann = { ...ann, shares: true, entered: h.solution };
    // A clue printed in code or in two places (`reads`): every word the hints quote is of what it reads as.
    const reads = ann && h.clue && h.clue.reads;
    if (reads) return { ...ann, clueReads: reads, wordplayClue: reads.text, definitionClue: reads.text };
    // A preamble that swaps wordplay between clues: the wordplay is quoted from another entry's clue.
    const src = ann && h.wordplaySource ? S.byId[h.wordplaySource] : null;
    // Both sources one entry: the whole clue is printed there.
    if (src && h.definitionSource === h.wordplaySource) {
      const text = (src.clue && src.clue.text) || "";
      return { ...ann, wordplaySource: h.wordplaySource, wordplayClue: text, definitionSource: h.definitionSource, definitionClue: text };
    }
    if (src) ann = { ...ann, wordplaySource: h.wordplaySource, wordplayClue: (src.clue && src.clue.text) || "" };
    // The mirror (`definitionSource`): the definitions' words (and their `at`) are another clue's, the wordplay
    // this clue's own, or a third clue's.
    const dsrc = ann && h.definitionSource ? S.byId[h.definitionSource] : null;
    return dsrc ? { ...ann, definitionSource: h.definitionSource, definitionClue: (dsrc.clue && dsrc.clue.text) || "" } : ann;
  };
  // What the clue itself solves to: `alteration.from` where the grid holds something else, else the solution.
  // "_": a space in a square.
  const clueAnswer = (e) => (e.alteration && e.alteration.from) || (e.solution || "").replace(/_/g, " ");
  // A definition's `at` counts code points (a Python str index); a JS string index counts UTF-16 units. This
  // converts one to the other.
  export const cpToIdx = (s, at) => {
    let i = 0;
    for (let n = at === undefined ? Infinity : at; n > 0 && i < s.length; n--) i += s.codePointAt(i) > 0xffff ? 2 : 1;
    return i;
  };

  // A clue we have not annotated may still carry what a blog's write-up marks about it (tools/blog_facts.py, merged
  // into the shim by tools/shims.py): definition, type, indicators and blocks. Held in the annotation's own shape, so
  // the ladder, the highlights and the questions read it the way they read ours.
  // A field named in `inferred` is not the blog's but tools/letter_facts.py's, read off the letters; `typeCore`
  // makes its type a lower bound: that, and perhaps a cut or a letter selection besides. A block with `inferred` is
  // one of the pieces letter_facts.py split the answer into.
  // Two definition spans are a pair only when the type says so. A block that gives the whole answer has its
  // letters held back (blockLetters), so it gets a note showing the run in its words (carrierNote).
  function blogAnn(e) {
    const b = e.blog;
    if (!b) return null;
    const defs = b.definitions || [];
    // A linked answer is built from all its lights, joined in group order.
    const lights = (e.group || []).map((id) => (id === entryId(e) ? e : S.byId[id]));
    const answer = lights.length > 1 && lights.every((l) => l && l.solution)
      ? lights.map((l) => turnedIn(e, l, l === e ? clueAnswer(l) : l.solution)).join("") : clueAnswer(e);
    const ann = { fromBlog: true, answer, type: b.type || [], indicators: b.indicators || [],
                  blocks: (b.blocks || []).map((block) => {
                    if (block.soundsLike) return block;
                    const note = wholeWord(block.gives) === wholeWord(answer) ? carrierNote(answer, block.clueFragment) : "";
                    return note ? { ...block, note } : block;
                  }),
                  inferred: b.inferred || [], typeCore: !!b.typeCore };
    const texts = defs.length === 2 && ann.type.includes("double_definition") ? defs : defs.slice(0, 1);
    if (texts.length) ann.definitions = texts;
    return ann;
  }
  // "hidden in saW HIZbollah": the words that carry `answer`, its run in capitals; "hidden backwards in" where the
  // run spells it reversed; "" where the words do not carry it or are nothing else. The same rule as carrier_note
  // in tools/shims.py, for the static pages.
  function carrierNote(answer, frag) {
    const want = wholeWord(answer);
    const at = [];
    for (let i = 0; i < (frag || "").length; i++) if (/[A-Za-z]/.test(frag[i])) at.push(i);
    const got = at.map((i) => frag[i].toUpperCase()).join("");
    if (want.length < 3 || got === want) return "";
    let from = got.indexOf(want);
    const back = from < 0;
    if (back) from = got.indexOf([...want].reverse().join(""));
    if (from < 0) return "";
    const lo = at[from], hi = at[from + want.length - 1] + 1;
    return (back ? "hidden backwards in " : "hidden in ")
      + frag.slice(0, lo) + frag.slice(lo, hi).toUpperCase() + frag.slice(hi);
  }
  // A light named by the letter its first square prints where others print a number (tools/lettered.py): its own number is
  // ours, and is shown nowhere. Where the letter starts a light each way, the direction tells them apart.
  export const lettered = (e) => !e.offGrid && !!(S.P && S.P.squareLabels && !S.P.numberedParts) && /^([A-Za-z]{1,2}|\d+½)$/.test(e.label || "");
  // So is one the page numbers with a half, "3½", which is named with its way as any number is: "3½A".
  export const halved = (e) => lettered(e) && e.label.endsWith("½");
  // Where a light stands in its list: by its number, or by the printed one that has a half.
  export const placeOf = (e) => (!e.offGrid && /^\d+½$/.test(e.label || "") ? parseInt(e.label, 10) + 0.5 : e.number);
  const twoLights = (e) => lettered(e) && S.entries.some((o) => o.label === e.label && !o.offGrid && o.direction !== e.direction);
  // The light's name in a sentence: "12 across", "k down", "9 up".
  export const spokenName = (e) => (wayOf(e) === "through" ? e.label.toLowerCase() : `${lettered(e) ? e.label : e.number} ${e.direction}`);
  // An off-grid clue has no grid reference, so no tag.
  export const tag = (e) => (e.offGrid ? null : halved(e) ? e.label + (e.direction === "across" ? "A" : "D") : twoLights(e) ? `${e.label}-${e.direction}`
    : e.label || e.number + (e.direction === "across" ? "A" : "D"));
  // The light an address names: by its tag, or by its number, which is all the static pages' links have.
  export const taggedAs = (asked) => S.entries.find((e) => tag(e) === asked)
    || S.entries.find((e) => !e.offGrid && !e.vid && e.number + (e.direction === "across" ? "A" : "D") === asked);
  // A puzzle of listed paths whose lights are all filed one way: the page numbers them with no A or D. `tag` still
  // says which, as it is the clue's address.
  export function oneWay() {
    return !!S.P.lightPaths && new Set(S.entries.filter((e) => !e.offGrid).map((e) => e.direction)).size < 2;
  }
  // Whether the page names no light Across or Down, so far as the file shows: its lights all run one way, or its clues
  // stand under no such heading, as lines tied to no light (`looseClues`, every light's clue its `lines`; Listener 950's
  // open with the light's name, "1D: ..."), as one text (`runningClues`) or as a single group with no heading (`clueGroups`).
  function plainNumbers() {
    if (oneWay()) return true;
    const groups = S.P.clueGroups && S.P.clueGroups.filter((g) => !g.across);
    if (groups) return groups.length === 1 && !groups[0].heading;
    if (S.P.runningClues) return true;
    return !!S.P.looseClues && S.P.entries.every((e) => !!(e.clue || {}).lines)
      && !(S.P.offGrid || []).some((o) => /\b(across|down)\b/i.test(o.heading || "")
        || /^\d+ ?[AD]\b/.test((o.clue || {}).text || ""));
  }
  // The light as the page names it, for reading only (`tag` is its address). A number that starts a light each way
  // still says which.
  export const shownName = (e) => (halved(e) ? tag(e) : twoLights(e) ? spokenName(e) : e.label) || (plainNumbers()
    && !S.entries.some((o) => !o.offGrid && o.number === e.number && o.direction !== e.direction) ? String(e.number) : tag(e));
  // A light the reader is shown no name for, in the clue list or the panel: a jigsaw withholds where its answers go, and
  // an `unnumbered` light's number is ours, printed nowhere on the page, but where a clue is printed under it.
  export const nameless = (e) => S.jigsaw || (!!e.unnumbered && !(e.clue || {}).text) || (!!S.P.openGrid && !e.offGrid);
  // The key a save's `letters` and `letterAt` hold square i of an entry under.
  export const squareOf = (e, i) => { const { x, y } = squareAt(e, i); return x + "," + y; };
  // Where letter i of a light goes: the i-th of its listed `cells` (a lightPaths puzzle), else along its plain run.
  export const squareAt = (e, i) => (e.cells ? e.cells[i] : {
    x: e.position.x + (e.direction === "across" ? i : 0), y: e.position.y + (e.direction === "down" ? i : 0) });
  // The squares of an entry in the order it is shown and typed along: its answer's, but where the solver has to find
  // which square each light starts in (`startHidden`), clockwise from the top left, which gives nothing away, and a square in
  // the middle of the others last. On a page whose lights go round squares of their own (`squares` "light") one in a single
  // row or column of the grid does not: its start is told. Nor does one whose start the page draws (`told`), or one with a
  // thick side across its way round (`open`), which is shown clockwise from one end to the other.
  const named = (e, key) => ((S.P.startHidden || {})[key] || []).includes(entryId(e));
  export const goesRound = (e) => !!S.P.startHidden && !!e.cells && !named(e, "told") && !named(e, "open")
    && (S.P.startHidden.squares !== "light" || (spotsOf(e).near ? e.cells.length > 2
      : e.cells.some((c) => c.x !== e.cells[0].x) && e.cells.some((c) => c.y !== e.cells[0].y)));
  // The widest turn about one place with none of the others in it.
  function widestGap(at, cells) {
    const turns = cells.filter((c) => c !== at).map((c) => Math.atan2(c.v - at.v, c.u - at.u)).sort((a, b) => a - b);
    return Math.max(...turns.map((a, i) => (i + 1 < turns.length ? turns[i + 1] : turns[0] + 2 * Math.PI) - a));
  }
  // Where the squares of a light lie, { x, y, u, v }: their columns and rows, or, on a board of `curves`, whose rows and columns
  // say nothing of which is beside which, their middles on the page. `mid` is the middle of them all, and one so `near` it is inside the others.
  function spotsOf(e) {
    const { middle } = boardOf(S.P) || {}, cells = e.cells.map(({ x, y }) => { const [u, v] = middle ? middle(x, y) : [x, y]; return { x, y, u, v }; });
    // On a board whose edges meet (`seam`), the place a whole board over or back that is nearest the first of them.
    const seam = middle && S.P.board.seam, near = (a, b, long) => a - long * Math.round((a - b) / long), [{ u, v }] = cells;
    if (seam) cells.forEach((c) => { c.u = near(c.u, u, seam[0]); c.v = near(c.v, v, seam[1]); });
    // Where lights of typed cells take their number's own (`centre`), the one with the rest all round it is the middle of an uneven ring.
    const inner = middle && S.P.startHidden.centre && cells.length > 3 ? cells.filter((c) => widestGap(c, cells) < Math.PI - 0.05) : [];
    if (inner.length === 1) return { cells, mid: [inner[0].u, inner[0].v], near: 0.1 };
    return { cells, mid: ["u", "v"].map((k) => cells.reduce((sum, c) => sum + c[k], 0) / cells.length), near: middle ? 0.1 : 0 };
  }
  // How many of its squares go round: a square in the middle is on no side of the others.
  export const squaresRound = (e) => {
    const { cells, mid: [u, v], near } = spotsOf(e);
    return e.length - (S.P.startHidden.centre && (S.P.startHidden.squares !== "light" || cells.some((c) => Math.hypot(c.u - u, c.v - v) <= near)) ? 1 : 0);
  };
  export const walkOf = (e) => {
    if (named(e, "open")) return arcOf(roundOf(e));
    return goesRound(e) ? roundOf(e) : Array.from({ length: e.length }, (_, i) => squareAt(e, i));
  };
  // From the square that does not touch the one before it, among hexagons.
  const arcOf = (cells) => {
    const at = cells.findIndex(({ x, y }, i) => {
      const last = cells.at(i - 1), dx = x - last.x, dy = y - last.y;
      return Math.max(Math.abs(dx), Math.abs(dy), Math.abs(dx + dy)) !== 1;
    });
    return at < 0 ? cells : [...cells.slice(at), ...cells.slice(0, at)];
  };
  const roundOf = (e) => {
    const { cells, mid: [mu, mv], near } = spotsOf(e);
    // Lights that follow a path the page draws, which may cross itself, go along it from the topmost square, and of those the leftmost.
    if (S.P.startHidden.way === "path") {
      const first = cells.reduce((best, c, i) => (c.y - cells[best].y || c.x - cells[best].x) < 0 ? i : best, 0);
      return [...cells.slice(first), ...cells.slice(0, first)].map(({ x, y }) => ({ x, y }));
    }
    // The top left is at -0.75 pi exactly, so it comes to 0; a whole turn added before the remainder would round it to the end.
    const place = ({ u, v }) => {
      const angle = Math.atan2(v - mv, u - mu) + 0.75 * Math.PI;
      return Math.hypot(u - mu, v - mv) <= near ? 9 : angle < 0 ? angle + 2 * Math.PI : angle;
    };
    return cells.sort((a, b) => place(a) - place(b)).map(({ x, y }) => ({ x, y }));
  };
  // ---------- squares that take several letters (`fullSquares`, docs/PUZZLE_FORMAT.md) ----------
  // The item for the square under save key k: { x, y, holds, slip? } or { x, y, empty }; undefined for any other square.
  export const fullAt = (puz, k) => (puz.fullSquares || []).find((f) => f.x + "," + f.y === k);
  // What an entry's answer puts in its square i: several letters, or none, where the answer is cut
  // (`split`). An unclued light is cut the same way.
  export const partOf = (e, i) => (e.split ? e.split.split("/")[i] : e.solution[i]);
  // Whether the letters typed in a square are right. A square the setter filled needs all of its letters, in any
  // order; one where the paper slipped takes either. `puz` is the puzzle: with `figuresAsLetters`, 1 is I and 0 is O.
  const asLetters = (s) => (s || "").replace(/1/g, "I").replace(/0/g, "O");
  export function fits(typed, want, full, puz) {
    if (!full) return typed === want || !!(puz && puz.figuresAsLetters) && !!typed && asLetters(typed) === asLetters(want);
    if (full.slip) return !!typed && [...typed].every((l) => full.holds.includes(l));
    return [...typed].sort().join("") === [...(full.holds || "")].sort().join("");
  }
  // A square as a save holds it: "A", "A!" revealed, { l: "AJ", r: revealed } for several letters.
  export const savedSquare = (v) => (v && typeof v === "object" ? v : { l: v ? v[0] : "", r: !!v && v.length > 1 });
  // Whether every answer is held and none has a stress mark or a hyphen in it.
  const markless = ({ entries }) => entries.length > 0 && entries.every((e) => e.solution && !/['-]/.test(e.solution));
  // The lines under the preamble about a square that takes either of two characters: the paper's own slips (each names
  // the lights, never the square), and a grid where a figure is also a letter.
  export function slipNote(puz) {
    return (puz.figuresAsLetters ? ["In this grid 1 is also the letter I, and 0 the letter O; either is accepted."] : [])
      .concat(puz.respelt && !markless(puz) ? ["A stress mark or a hyphen has a square of its own here: type an apostrophe or a hyphen. Leave out the accent over a letter, and type E for a schwa (ə)."] : [])
      .concat(puz.sharedSigns ? ["Some squares take a printed sign, such as * or &. The signs few keyboards have are keys under the grid."] : [])
      .concat((puz.alphabet || {}).some ? ["Some squares take a letter that is not in English: its key is under the grid. One that looks like an English letter is typed as that letter."] : []).concat((puz.fullSquares || []).filter((f) => f.slip).map((f) => {
      const at = puz.entries.filter((e) => Array.from({ length: e.length }, (_, i) => squareOf(e, i)).includes(f.x + "," + f.y))
        .sort((a, b) => placeOf(a) - placeOf(b)).map(spokenName);
      return `The paper's answers at ${at.join(" and ")} disagree in one square; either letter is accepted.`;
    })).concat(cubeNote(puz)).concat(barredNote(puz)).concat(builtNote(puz)).concat(shadeNote(puz)).concat(valueNote()).concat(signNote(puz)).join(" ");
  }
  // What is said of a grid that prints its bars and no number (openGrid `barred`), of what the page leaves the solver to find.
  const barredNote = ({ openGrid: open }) => (!open || !open.barred ? [] : ["The page prints no numbers in this grid.",
    open.wraps ? "A light goes on over an edge that has no thick bar, to the other end of its row or column; so does typing here." : "",
    open.spareTwos ? "A light of two squares may or may not have a clue." : ""].filter(Boolean));
  // A page that prints no grid and has the solver build one (openGrid `built`): what is drawn is paper to work on, its size ours.
  const builtNote = ({ openGrid: open }) => (!open || !open.built ? [] : ["The page prints no grid: you build it. " +
    "This is a blank sheet to work on, sized by the number of clues. The grid’s own size and shape are for you to find."]);
  // Squares whose shading our copy of the page does not settle (`marked`, "shaded": "unsure").
  const shadeNote = ({ marked }) => ((marked || []).some((m) => m.shaded === "unsure")
    ? ["A striped square may be shaded in the paper: our copy is too poor to be sure."] : []);
  // The squares that hold a number, on a page where some lights, it does not say which, have a letter there too
  // (`startHidden` `centreIn`): each can be typed in, and nothing told of it, whatever the grid's answer leaves empty.
  export const spareHubs = (puz) => (puz.startHidden && puz.startHidden.centreIn
    ? puz.squareLabels.flatMap((row, y) => row.flatMap((name, x) => (name ? [{ x, y }] : []))) : []);
  // Every square a solver can fill, as save keys: the lights, clued or not.
  function lightSquares(puz) {
    const sq = {};
    (puz.entries || []).forEach((e) => { for (let i = 0; i < e.length; i++) sq[squareOf(e, i)] = 1; });
    (puz.unclued || []).forEach((u) => u.cells.forEach(({ x, y }) => { sq[x + "," + y] = 1; }));
    spareHubs(puz).forEach(({ x, y }) => { sq[x + "," + y] = 1; });
    return sq;
  }
  // A save is keyed by puzzle id, and an id can come to name a different grid (a book renumbered, a grid rebuilt),
  // so each save carries the fingerprint of the grid it was typed into and loads only into that grid.
  export function gridPrint(puz) {
    const d = puz.dimensions || {};
    const s = d.cols + "x" + d.rows + "|" + Object.keys(lightSquares(puz)).sort().join(";");
    let h = 0x811c9dc5;
    for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 0x01000193);
    return (h >>> 0).toString(36);
  }
  // A save with no fingerprint has only its squares to go on: every one must be a light of this grid.
  export function fitsGrid(save, puz) {
    if (!save || typeof save !== "object") return true;
    if (save.grid) return save.grid === gridPrint(puz);
    const sq = lightSquares(puz);
    return Object.keys(Object.assign({}, save.letters, save.letterAt)).every((k) => sq[k] || k.endsWith("-offgrid"));
  }
  // A light whose clue was printed but is not held (clue.unsourced), so its answer is not either. Nothing checks,
  // reveals or marks it; its crossing squares are checked by the clues that cross it.
  export const unheld = (e) => !e.solution && !!(e.clue && e.clue.unsourced);
  // A light whose every square the setter leaves empty (`fullSquares` `empty`): it has no answer, and is right with nothing in it.
  export const leftBare = (e, puz = S.P) => !e.solution && !e.offGrid && !!puz.fullSquares &&
    Array.from({ length: e.length }, (_, i) => fullAt(puz, squareOf(e, i))).every((f) => f && f.empty);
  // Whether there is an answer to check every other light against.
  export const hasSolutions = () => S.entries.every((e) => e.solution || unheld(e) || leftBare(e)) && S.entries.some((e) => e.solution);
