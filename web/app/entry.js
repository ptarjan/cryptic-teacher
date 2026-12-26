// The entries of a puzzle: their ids, linked groups, annotations and squares.
import { S } from "./state.js";
import { wholeWord } from "./blocks.js";

  // A linked answer is one clue: only its leader carries `group` (itself first)
  // and the annotation, and each continuation belongs to the first leader in
  // the puzzle's entry order whose group lists it.
  // An entry's id, "<number>-<direction>": what `group` lists. Derived; the
  // puzzle file stores none.
  // A virtual lead (expandEntries) carries its own id, "22-across~2".
  export const entryId = (e) => e.vid || (e.number + "-" + e.direction);
  // A light that starts more than one linked answer (`alsoLeads`) leads each
  // further one as a virtual entry: the light's geometry and solution, that
  // answer's clue, group and annotation, and an id of its own that heads its
  // group, so its continuations' holder is it. It owns no square: the grid's
  // squares belong to the real entry (`base`).
  export const expandEntries = (list) => (list || []).flatMap((e) => [e, ...(e.alsoLeads || []).map((l, k) => {
    const vid = entryId(e) + "~" + (k + 2);
    const v = { number: e.number, direction: e.direction, position: e.position, length: e.length,
                solution: e.solution, clue: l.clue, vid, base: entryId(e),
                group: [vid, ...(l.group || []).slice(1)] };
    if (l.annotation) v.annotation = l.annotation;
    if (l.selfClued) v.selfClued = l.selfClued;
    return v;
  })]);
  // An off-grid clue (`offGrid`) is an answer the preamble has entered
  // somewhere other than a light. Item k (1-based) is the virtual entry
  // "<k>-offgrid": it owns no square, its length is its solution's or else its
  // enumeration's, and the letters typed for it are its own (`typed`).
  export const offGridEntries = (puz) => (puz.offGrid || []).map((o, k) => {
    const v = { number: k + 1, direction: "offgrid", offGrid: true, clue: o.clue, typed: "", revealed: false,
                length: o.solution ? o.solution.length
                  : (String(o.clue.enumeration || "").match(/\d+/g) || []).reduce((n, d) => n + Number(d), 0) };
    if (o.solution) v.solution = o.solution;
    if (o.annotation) v.annotation = o.annotation;
    return v;
  });
  export const buildLeaderOf = (list) => {
    const out = {};
    // A light named in `selfClued` is an answer of its own that this one also
    // runs through (cryptic-21893's THERE): it keeps its own clue.
    // A leader may print its clue on a later light of its answer, so every
    // light of the group but its own is a continuation (tools/groups.py).
    list.forEach((e) => (e.group || []).forEach((id) => {
      if (id !== entryId(e) && !(id in out) && !(e.selfClued || []).includes(id)) out[id] = entryId(e);
    }));
    return out;
  };
  // Kept for the open puzzle's entries (holders, set with byId): every redraw asks it of every clue, many times over.
  export const holderOf = (e) => S.holders.get(e) || S.byId[S.leaderOf[entryId(e)]] || e;
  export const entryKey = (e) => entryId(holderOf(e));
  // An annotation explains the clue's own word; an entry the preamble or clue
  // alters before entry (`alteration`) holds other letters in the grid, so the
  // annotation carries the alteration and those letters for the last rung.
  export const annOf = (e) => {
    const h = holderOf(e);
    let ann = h.annotation || blogAnn(h);
    if (ann && h.alteration) ann = { ...ann, alteration: h.alteration, entered: h.solution };
    // A preamble that swaps wordplay between clues: the wordplay is quoted from another entry's clue.
    const src = ann && h.wordplaySource ? S.byId[h.wordplaySource] : null;
    // Both sources one entry: the whole clue is printed there (a preamble that says clues are wrongly numbered).
    if (src && h.definitionSource === h.wordplaySource) {
      const text = (src.clue && src.clue.text) || "";
      return { ...ann, wordplaySource: h.wordplaySource, wordplayClue: text, definitionSource: h.definitionSource, definitionClue: text };
    }
    if (src) return { ...ann, wordplaySource: h.wordplaySource, wordplayClue: (src.clue && src.clue.text) || "" };
    // The mirror: a preamble that prints this clue's definition in another clue (`definitionSource`), the wordplay
    // staying in its own: the definitions' words (and their `at`) are that clue's.
    const dsrc = ann && h.definitionSource ? S.byId[h.definitionSource] : null;
    return dsrc ? { ...ann, definitionSource: h.definitionSource, definitionClue: (dsrc.clue && dsrc.clue.text) || "" } : ann;
  };
  // What the clue itself solves to: `alteration.from` where the grid holds
  // something else, else the solution.
  const clueAnswer = (e) => (e.alteration && e.alteration.from) || e.solution || "";
  // A clue we have not annotated may still carry what a blog's write-up marks
  // about it (tools/blog_facts.py, merged into the shim by fetch_puzzle): the
  // underlined definition, a clue type the blogger named outright or spelled
  // out in letters that check, marked indicators, and the building blocks it
  // writes as WORD (clue words). Held in the annotation's own shape
  // (definitions [{text, at}], blocks [{clueFragment, gives, soundsLike}]),
  // so the ladder, the highlights and the questions all read it the way they
  // read ours. Two spans are a definition pair only when the type says so;
  // the extractor ships no other multi-span definition.
  // A field named in `inferred` (definitions, type, indicators) is not the blog's
  // but tools/letter_facts.py's, read off the letters; `typeCore` makes its type a lower bound, the clue
  // that and perhaps a cut or a letter selection besides. A block with
  // `inferred` is one of the pieces letter_facts.py split the answer into.
  // The answer is the solution, so blockLetters holds back a block that is the
  // whole of it exactly as it does for ours; a hidden word's carrier then shows
  // the note ours write, the run capitalised in its words (carrierNote).
  // A definition's `at` counts code points (a Python str index); a JS string
  // index counts UTF-16 units. This converts one to the other.
  export const cpToIdx = (s, at) => {
    let i = 0;
    for (let n = at === undefined ? Infinity : at; n > 0 && i < s.length; n--) i += s.codePointAt(i) > 0xffff ? 2 : 1;
    return i;
  };

  function blogAnn(e) {
    const b = e.blog;
    if (!b) return null;
    const defs = b.definitions || [];
    // A linked answer is built from all its lights, joined in group order.
    const lights = (e.group || []).map((id) => (id === entryId(e) ? e : S.byId[id]));
    const answer = lights.length > 1 && lights.every((l) => l && l.solution)
      ? lights.map((l) => (l === e ? clueAnswer(l) : l.solution)).join("") : clueAnswer(e);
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
  // "hidden in saW HIZbollah": the words that carry `answer`, its run in
  // capitals; "hidden backwards in" where the run spells it reversed; "" where
  // the words do not carry it or are nothing else. tools/fetch_puzzle.py's
  // carrier_note is the same rule for the static pages.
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
  // An off-grid clue has no grid reference, so no tag.
  export const tag = (e) => (e.offGrid ? null : e.number + (e.direction === "across" ? "A" : "D"));
  // The key a save's `letters` and `letterAt` hold square i of an entry under.
  export const squareOf = (e, i) => (e.position.x + (e.direction === "across" ? i : 0)) + ","
    + (e.position.y + (e.direction === "across" ? 0 : i));
  // Every square a solver can fill, as save keys: the lights, clued or not.
  function lightSquares(puz) {
    const sq = {};
    (puz.entries || []).forEach((e) => { for (let i = 0; i < e.length; i++) sq[squareOf(e, i)] = 1; });
    (puz.unclued || []).forEach((u) => u.cells.forEach(({ x, y }) => { sq[x + "," + y] = 1; }));
    return sq;
  }
  // A save is keyed by puzzle id, and an id can come to name a different grid
  // (a book renumbered, a grid rebuilt). Each save carries the fingerprint of
  // the grid it was typed into, and loads only into that grid.
  export function gridPrint(puz) {
    const d = puz.dimensions || {};
    const s = d.cols + "x" + d.rows + "|" + Object.keys(lightSquares(puz)).sort().join(";");
    let h = 0x811c9dc5;
    for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 0x01000193);
    return (h >>> 0).toString(36);
  }
  // A save from before fingerprints has only its squares to go on: every one
  // of them must be a light of this grid.
  export function fitsGrid(save, puz) {
    if (!save || typeof save !== "object") return true;
    if (save.grid) return save.grid === gridPrint(puz);
    const sq = lightSquares(puz);
    return Object.keys(Object.assign({}, save.letters, save.letterAt)).every((k) => sq[k] || k.endsWith("-offgrid"));
  }
  export const hasSolutions = () => S.entries.every((e) => e.solution);
