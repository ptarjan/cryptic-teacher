// Where a clue's parts stand in its words, and a clue as HTML.
import { esc } from "./text.js";
import { annOf, cpToIdx } from "./entry.js";
import { blockPieces } from "./pieces.js";

  // Every rung marks up its OWN words, independently of the others.
  //
  // Markup is not gated on the definition rung. Tier 0 lets you take the rungs
  // in any order — asking for the indicators first is a legitimate route
  // because working out where the definition sits is most of the skill — so a
  // clue with only the indicator rung up must still show them.
  // Rule: highlight exactly what has been revealed, and
  // never anything that hasn't.
  // The setter's italics and the solver's highlights are two independent lists
  // of ranges over the same plain string (tools/fetch_puzzle.flatten_clue keeps
  // the clue plain so that annotation fragments can still be found in it by
  // indexOf). They overlap freely — an italicised title can BE the definition —
  // so instead of nesting one inside the other the clue is cut at every
  // boundary either list has and each piece wrapped in whatever covers it.
  // Adjacent pieces of one italic render as one italic; nothing shows the seam.
  // `edges` asks for data-edge="start"/"end" on the pieces that sit at the two
  // ends of a mark. A caller that marks up a whole string gets one <mark> per
  // range and has no use for it; a caller that marks the same range up in
  // pieces — pickableClueHTML, a piece per word and a piece per space — needs
  // to know which pieces are the ends, because the pieces paint as one band and
  // only a band's ends are rounded.
  export function markUp(text, marks, italics, edges) {
    // Curled whole, before it is cut, so each quote is read in context.
    text = CTQuotes.curl(text);
    const cuts = [0, text.length];
    marks.forEach((m) => cuts.push(m.i, m.i + m.len));
    italics.forEach((r) => cuts.push(r.at, r.at + r.length));
    const pts = cuts.filter((p, i) => p >= 0 && p <= text.length && cuts.indexOf(p) === i)
                    .sort((a, b) => a - b);
    let out = "";
    for (let s = 0; s < pts.length - 1; s++) {
      const a = pts[s];
      const covers = (i, len) => i <= a && a < i + len;
      const m = marks.filter((k) => covers(k.i, k.len))[0];
      let piece = esc(text.slice(a, pts[s + 1]));
      if (italics.filter((r) => covers(r.at, r.length)).length) piece = "<i>" + piece + "</i>";
      // A mark cut short by the slice it was asked about is not ending here: the
      // rest of it is in the next slice, so it opens or closes nothing.
      const edge = m && edges
        ? `${a === m.i ? " start" : ""}${pts[s + 1] === m.i + m.len ? " end" : ""}`.trim()
        : "";
      out += m
        ? `<mark class="${m.cls}"${edge ? ` data-edge="${edge}"` : ""}>${piece}</mark>`
        : piece;
    }
    return out;
  }
  // Italics are the setter's, so they show whether or not any hint is up.
  // clue.italics are code-point ranges; markUp cuts by string index.
  export const italicsOf = (e) => (e.clue.italics || []).map((r) => {
    const at = cpToIdx(clueText(e), r.at);
    return { at, length: cpToIdx(clueText(e), r.at + r.length) - at };
  });
  // The clue's words, without its enumeration; "" where the paper printed none.
  export function clueText(e) { return e.clue.text || ""; }
  // The enumeration printed after the words, as the paper prints it: " (5,4)".
  // A clue whose words the source lost and we rebuilt from the wordplay
  // (schema clue.reconstructed) says so after its enumeration, every time it
  // is drawn: the words are ours, not the paper's.
  const reconstructedHTML = (e) => (e.clue.reconstructed
    ? ` <span class="clue-reconstructed" title="The source lost words of this clue and no other print was found: these words are rebuilt from the answer's wordplay, not printed">reconstructed</span>` : "");
  export const enumHTML = (e) => (e.clue.enumeration
    ? `<span class="clue-enum">${clueText(e) ? " " : ""}(${esc(e.clue.enumeration)})</span>` : "") + reconstructedHTML(e);
  export const plainClueHTML = (e) => markUp(clueText(e), [], italicsOf(e)) + enumHTML(e);

  // Where a fragment goes is a placement, not a search. indexOf() takes the
  // first substring that matches, and that goes wrong two ways:
  //
  //   mid-word  the indicator 'in' matches inside "Conclud(in)g", "island",
  //             "confusion", marking a syllable of an innocent word instead of
  //             the instruction;
  //   dropped   because the wrong position usually lands under the definition,
  //             the overlap rule below would throw the indicator away
  //             entirely — and always the indicator, because indicators are
  //             pushed last and the loser is whoever comes second. Buying the
  //             definition would make an earlier hint vanish.
  //
  // So each fragment takes the best occurrence still going: on word
  // boundaries, and not already spoken for. Nothing is ever dropped — a rung
  // that has been bought stays on the screen, which is the whole contract.
  //
  // One spelling of "where does this fragment sit", because the highlighter and
  // the grader for a solver's guess have to agree about it exactly: marking one
  // "in" and grading a different one would tell someone they were wrong about a
  // word the clue had just underlined for them.
  const isLetter = (c) => !!c && /[A-Za-z]/.test(c);
  export function bestOccurrence(clue, text, taken) {
    const len = text.length;
    // Only an edge that is itself a letter can be mid-word. Fragments routinely
    // start or end on punctuation that is welded to the neighbouring word —
    // "’s gone out of" in "Pound’s gone…", "half-" in "half-dark" — and those
    // are the setter's own joins, not accidents of spelling.
    const onBoundary = (i) =>
      !(isLetter(clue[i]) && isLetter(clue[i - 1])) &&
      !(isLetter(clue[i + len - 1]) && isLetter(clue[i + len]));
    const free = (i) => !taken.some((m) => i < m.i + m.len && m.i < i + len);
    // A whole word somewhere else beats a syllable of the right word: the
    // fragment is a word of the clue, so a match that is not one is a
    // coincidence of spelling. Ties go to the earliest.
    const rank = (i) => {
      const b = onBoundary(i), f = free(i);
      return b && f ? 0 : b ? 2 : f ? 3 : 4;
    };
    let best = -1;
    for (let i = clue.indexOf(text); i >= 0; i = clue.indexOf(text, i + 1))
      if (best < 0 || rank(i) < rank(best)) best = i;
    return best;
  }

  // Every fragment the annotation names, with the position it claims, in
  // annotation order. Every fragment claims its position whether or not it has
  // been bought, and the highlighter and the grader both read from here. A
  // position that depended on what had been paid for would move the link word
  // to a different "in" as soon as the indicators were bought.
  //
  // A definition carries its offset (`at`), so it claims exactly that span
  // first. So does every indicator and link word the page build located
  // (markAt): a word the clue uses twice has one true place, and the stored
  // one is it ("Either end of a carton of cereal?" has one "of" inside the
  // wordplay and one linking; "Wears underwear twisted in the middle in
  // drinking spots" one "in" inside the indicator and one linking).
  // Only a fragment with no offset searches, longest first, link words last,
  // so a search never takes a word from a hint the solver has bought. A
  // stored offset that does not hold the fragment's words is searched too.
  //
  // A preamble that swaps wordplay between clues quotes the wordplay (its
  // indicators, link words and pieces) from ANOTHER entry's clue, so only the
  // definitions are this clue's to place: a short word the two clues share
  // would otherwise be lit, and asked about, in the wrong one.
  export const wordplayQuoted = (e) => { const a = annOf(e); return !!a && a.wordplayClue != null; };
  // The mirror: the definition is quoted from another entry's clue (`definitionSource`), so none of its words
  // belongs to this clue's text and none is lit here.
  const definitionQuoted = (e) => { const a = annOf(e); return !!a && a.definitionClue != null; };
  // The located tree's own leaves, each with the code-point offset the
  // annotation stored, in clue order. A word the clue uses twice has one true
  // position here, where a search can only guess.
  function treeSpans(ann) {
    const inds = [], leaves = [];
    const visit = (n) => {
      if (!n || typeof n !== "object") return;
      if (typeof n.words === "string" && typeof n.at === "number") leaves.push({ text: n.words, at: n.at });
      (n.indicators || []).forEach((i) => { if (i && typeof i.text === "string" && typeof i.at === "number") inds.push({ text: i.text, at: i.at }); });
      (n.parts || []).forEach(visit);
    };
    visit(ann.wordplay);
    const byAt = (a, b) => a.at - b.at;
    return { inds: inds.sort(byAt), leaves: leaves.sort(byAt) };
  }
  // The tree's offset for each of ann.indicators, for an annotation that has a
  // located tree but no markAt (a page built before markAt existed): the nth
  // item of a text takes the nth tree indicator of that text, only when both
  // lists hold the same number of it and the clue really has the text there.
  function treeIndicatorAts(e, ann) {
    const out = [], list = ann.indicators || [];
    if (!ann.wordplay) return out;
    const { inds } = treeSpans(ann), text = clueText(e), seen = {};
    list.forEach((t, k) => {
      const mine = inds.filter((x) => x.text === t.text);
      const n = seen[t.text] = (seen[t.text] || 0) + 1;
      if (mine.length !== list.filter((x) => x.text === t.text).length) return;
      const i = cpToIdx(text, mine[n - 1].at);
      if (i >= 0 && text.slice(i, i + t.text.length) === t.text) out[k] = mine[n - 1].at;
    });
    return out;
  }
  export function placedFragments(e) {
    const ann = annOf(e);
    if (!ann) return [];
    const frags = [];
    const add = (text, kind, at, unit) => { if (text) frags.push({ text, kind, n: frags.length, at, unit }); };
    if (!definitionQuoted(e)) (ann.definitions || []).forEach((d, k) => add(d.text, k ? "def2" : "def", d.at));
    if (!wordplayQuoted(e)) {
      // annotation.view() says where each indicator and link word sits (markAt,
      // by index into `indicators` and `linkWords`); an annotation without it
      // (a blog's marks) is searched.
      const at = ann.markAt || {};
      const indAt = ann.markAt ? at.indicators || [] : treeIndicatorAts(e, ann);
      (ann.indicators || []).forEach((t, k) => add(t.text, "ind", indAt[k], k));
      (ann.linkWords || []).forEach((t, k) => add(t, "link", (at.linkWords || [])[k]));
    }
    // A definition's position is stored, so it claims that span before anything
    // searches; the rest are placed around it.
    const taken = [];
    for (const f of frags) {
      if (f.at === undefined) continue;
      const i = f.at >= 0 ? cpToIdx(clueText(e), f.at) : -1;
      f.i = i >= 0 && clueText(e).slice(i, i + f.text.length) === f.text ? i : -1;
      if (f.i >= 0) taken.push({ i: f.i, len: f.text.length });
      else if (f.kind === "ind" || f.kind === "link") f.at = undefined;    // a stale offset: search instead
    }
    const order = frags.filter((f) => f.at === undefined).sort((a, b) =>
      (a.kind === "link") - (b.kind === "link") || b.text.length - a.text.length || a.n - b.n);
    for (const f of order) {
      f.i = bestOccurrence(clueText(e), f.text, taken);
      if (f.i >= 0) taken.push({ i: f.i, len: f.text.length });
    }
    return frags.filter((f) => f.i >= 0);
  }

  // Where each building-block piece's clue words sit, by piece index. Placed
  // around the definition, indicator and link spans (a word the clue uses twice
  // goes to the one nothing else claims) and kept out of placedFragments, whose
  // cut points are drawn for EVERY fragment: a piece not yet shown must not
  // leave a seam in the clue.
  export function placedPieces(e) {
    const text = clueText(e), out = [];
    if (wordplayQuoted(e)) return out;
    const taken = placedFragments(e).map((f) => ({ i: f.i, len: f.text.length }));
    const ann = annOf(e);
    const leaves = ann && ann.wordplay ? treeSpans(ann).leaves : [];
    blockPieces(e).forEach((b, k) => {
      if (!b || !b.clueFragment) return;
      // A leaf of the tree that says these very words has the true position;
      // the first one nothing else holds. Without one, search.
      const free = (i) => !taken.some((m) => i < m.i + m.len && m.i < i + b.clueFragment.length);
      const own = leaves.map((l) => l.text === b.clueFragment ? cpToIdx(text, l.at) : -1)
        .filter((i) => i >= 0 && text.slice(i, i + b.clueFragment.length) === b.clueFragment && free(i))[0];
      const i = own !== undefined ? own : bestOccurrence(text, b.clueFragment, taken);
      if (i < 0) return;
      taken.push({ i, len: b.clueFragment.length });
      out.push({ k, i, len: b.clueFragment.length });
    });
    return out;
  }
