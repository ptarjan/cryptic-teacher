// Where a clue's parts stand in its words, and a clue as HTML.
import { esc } from "./text.js";
import { S } from "./state.js";
import { annOf, cpToIdx } from "./entry.js";
import { blockPieces } from "./pieces.js";

  // Highlight exactly what has been revealed: the rungs may be taken in any order, so each marks its own words
  // whether or not the definition rung is up.
  //
  // The setter's italics and the solver's highlights are independent lists of ranges over the same plain string
  // (tools/puzzle_io.flatten_clue keeps the clue plain so that fragments can be found in it). They overlap
  // freely, so the clue is cut at every boundary either list has and each piece wrapped in whatever covers it.
  //
  // `edges` puts data-edge="start"/"end" on the pieces at the two ends of a mark, for a caller that marks one range
  // up in several pieces (pickableClueHTML): they paint as one band, and only its ends are rounded.
  //
  // `breaks` are where a clue set as verse ends its lines: a line break stands there in place of the space.
  export function markUp(text, marks, italics, edges, breaks = []) {
    // Curled whole, before it is cut, so each quote is read in context.
    text = CTQuotes.curl(text);
    const cuts = [0, text.length];
    marks.forEach((m) => cuts.push(m.i, m.i + m.len));
    italics.forEach((r) => cuts.push(r.at, r.at + r.length));
    cuts.push(...breaks);
    const pts = cuts.filter((p, i) => p >= 0 && p <= text.length && cuts.indexOf(p) === i)
                    .sort((a, b) => a - b);
    let out = "";
    for (let s = 0; s < pts.length - 1; s++) {
      const a = pts[s];
      const covers = (i, len) => i <= a && a < i + len;
      const m = marks.filter((k) => covers(k.i, k.len))[0];
      const ends = "<br>".repeat(breaks.filter((b) => b === a).length);
      let piece = ends + esc(text.slice(ends ? a + 1 : a, pts[s + 1]));
      if (italics.filter((r) => covers(r.at, r.length)).length) piece = "<i>" + piece + "</i>";
      // A mark cut short by its slice does not end here: the rest is in the next slice.
      const edge = m && edges
        ? `${a === m.i ? " start" : ""}${pts[s + 1] === m.i + m.len ? " end" : ""}`.trim()
        : "";
      out += m
        ? `<mark class="${m.cls}"${edge ? ` data-edge="${edge}"` : ""}>${piece}</mark>`
        : piece;
    }
    return out;
  }
  // The setter's italics, which show whether or not any hint is up. clue.italics are code-point ranges; markUp
  // cuts by string index.
  export const italicsOf = (e) => (e.clue.italics || []).map((r) => {
    const at = cpToIdx(clueText(e), r.at);
    return { at, length: cpToIdx(clueText(e), r.at + r.length) - at };
  });
  // The line ends of a clue set as verse, as string indexes.
  export const breaksOf = (e) => (e.clue.breaks || []).map((b) => cpToIdx(clueText(e), b));
  // The clue's words, without its enumeration; "" where the paper printed none.
  export function clueText(e) { return e.clue.text || ""; }
  // The enumeration as the paper prints it, " (5,4)", then the note on a clue whose lost words we rebuilt from the
  // wordplay (schema clue.reconstructed): it shows every time the clue is drawn, since the words are not the paper's.
  const reconstructedHTML = (e) => (e.clue.reconstructed
    ? ` <span class="clue-reconstructed" title="The source lost words of this clue and no other print was found: these words are rebuilt from the answer's wordplay, not printed">reconstructed</span>` : "");
  // The letters the print lost (schema clue.damaged), each a \u25af in the clue: said in words, as a phone has no
  // tooltip, and any restored letter with where it comes from, apart from the clue, which never prints it.
  const damagedHTML = (e) => {
    const places = e.clue.damaged || [];
    const count = e.clue.damagedCount ? ` <span class="clue-damaged">print damaged: count lost in part</span>` : "";
    if (!places.length) return count;
    const lost = places.reduce((n, p) => n + p.lost, 0);
    // Every place restored on one word (words lost in a row) is one short line, the words in order.
    const one = places.length > 1 && places.every((p) => p.restored && p.from === places[0].from);
    const restored = one ? [`; restored as ${esc(places.map((p) => p.restored).join(", "))}, not printed (from ${esc(places[0].from)})`]
      : places.map((p, k) => (p.restored
        ? `; ${places.length > 1 ? `place ${k + 1} ` : ""}restored as ${esc(p.restored)}, not printed (from ${esc(p.from)})` : ""));
    return count + ` <span class="clue-damaged">print damaged: ${lost} letter${lost > 1 ? "s" : ""} lost${restored.join("")}</span>`;
  };
  // In a numerical whose clues lead to words, the count is those words' and no light's, so it says so. The rule is
  // tools/source_rows.py WORDS_COUNTED.
  const WORDS_COUNTED = /\bwords?\s+of\s+the\s+(?:indicated|given|stated)\s+lengths?\b/i;
  export const wordsCounted = () => !!(S.P && S.P.numeric && WORDS_COUNTED.test(S.P.preamble || ""));
  // A count the print damaged (schema clue.damagedCount) shows as printed, never the light's length it stands for.
  export const enumHTML = (e) => (e.clue.enumeration
    ? `<span class="clue-enum">${clueText(e) ? " " : ""}(${wordsCounted() ? "clued words: " : ""}${esc(e.clue.damagedCount || e.clue.enumeration)})</span>` : "") + (e.clue.countNote ? ` <span class="clue-note">${esc(e.clue.countNote)}</span>` : "") + (e.otherCells ? ` <span class="clue-note">[Runs either of two ways: the page does not say which]</span>` : "") + reconstructedHTML(e) + damagedHTML(e);
  // The mark the page prints at the clue's number, saying which of the preamble's types of clue it is.
  export const typeMarkHTML = (e) => (e.clue.typeMark ? `<b class="type-mark">${esc(e.clue.typeMark)}</b> ` : "");
  // A clue the page prints in bold keeps it, whatever marks or buttons its words hold.
  export const boldHTML = (e, words) => (e.clue.bold ? `<b class="clue-bold">${words}</b>` : words);
  export const plainClueHTML = (e) => typeMarkHTML(e) + boldHTML(e, markUp(clueText(e), [], italicsOf(e), false, breaksOf(e))) + enumHTML(e);

  // Where a fragment sits in the clue. The first substring match is wrong two ways: it can fall mid-word (the
  // indicator 'in' inside "Concluding"), or on words another fragment already holds. So each fragment takes the
  // best occurrence still going, on word boundaries and not spoken for, and none that occurs is dropped.
  //
  // The highlighter and the grader of a solver's guess both use this: they must agree on which "in" is meant.
  const isLetter = (c) => !!c && /[A-Za-z]/.test(c);
  export function bestOccurrence(clue, text, taken) {
    const len = text.length;
    // Only an edge that is itself a letter can be mid-word: fragments may start or end on punctuation welded to the
    // neighbouring word ("’s gone out of" in "Pound’s gone…").
    const onBoundary = (i) =>
      !(isLetter(clue[i]) && isLetter(clue[i - 1])) &&
      !(isLetter(clue[i + len - 1]) && isLetter(clue[i + len]));
    const free = (i) => !taken.some((m) => i < m.i + m.len && m.i < i + len);
    // A whole word that is taken beats a free match inside a word, which is a coincidence of spelling. Ties go to
    // the earliest.
    const rank = (i) => {
      const b = onBoundary(i), f = free(i);
      return b && f ? 0 : b ? 2 : f ? 3 : 4;
    };
    let best = -1;
    for (let i = clue.indexOf(text); i >= 0; i = clue.indexOf(text, i + 1))
      if (best < 0 || rank(i) < rank(best)) best = i;
    return best;
  }

  // Every fragment the annotation names, with the position it claims, in annotation order. The highlighter and the
  // grader both read from here. Every fragment claims its position whether or not it has been bought, or buying the
  // indicators would move a link word to a different "in".
  //
  // A fragment with a stored offset (a definition's `at`, markAt for indicators and link words) claims exactly that
  // span first. The rest search, longest first, link words last. An indicator's or link word's offset that does not
  // hold its words is searched too.
  //
  // A preamble that swaps wordplay between clues quotes the wordplay from another entry's clue, so only the
  // definitions are this clue's to place: a short word both clues have would be lit in the wrong one.
  export const wordplayQuoted = (e) => { const a = annOf(e); return !!a && a.wordplayClue != null; };
  // The mirror: the definition is quoted from another entry's clue (`definitionSource`), so none of it is lit here.
  const definitionQuoted = (e) => { const a = annOf(e); return !!a && a.definitionClue != null; };
  // The located tree's own indicators and leaves, each with its stored code-point offset, in clue order.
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
  // The tree's offset for each of ann.indicators, for an annotation that has a located tree but no markAt: the nth
  // item of a text takes the nth tree indicator of that text, only when both lists hold the same number of it and
  // the clue really has the text there.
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
      // markAt (annotation.view) is keyed by index into `indicators` and `linkWords`; an annotation without it, such
      // as a blog's marks, is searched.
      const at = ann.markAt || {};
      const indAt = ann.markAt ? at.indicators || [] : treeIndicatorAts(e, ann);
      (ann.indicators || []).forEach((t, k) => add(t.text, "ind", indAt[k], k));
      (ann.linkWords || []).forEach((t, k) => add(t, "link", (at.linkWords || [])[k]));
    }
    // Stored positions are claimed before anything searches.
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

  // Where each building-block piece's clue words sit, by piece index. Placed around the definition, indicator and
  // link spans, and kept out of placedFragments, whose cut points are drawn for every fragment: a piece not yet
  // shown must not leave a seam in the clue.
  export function placedPieces(e) {
    const text = clueText(e), out = [];
    if (wordplayQuoted(e)) return out;
    const taken = placedFragments(e).map((f) => ({ i: f.i, len: f.text.length }));
    const ann = annOf(e);
    const leaves = ann && ann.wordplay ? treeSpans(ann).leaves : [];
    blockPieces(e).forEach((b, k) => {
      if (!b || !b.clueFragment) return;
      // A leaf of the tree that says these very words has the true position; the first free one. Else search.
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
