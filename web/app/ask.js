// The question each step asks before it is given, and whether an answer to it is right.
import { S } from "./state.js";
import { escClue } from "./text.js";
import { blockLetters, letterCount, wholeWord } from "./blocks.js";
import { annOf } from "./entry.js";
import { blockAskAt, blockPieces, lastPiece, nextPiece, pieceSold } from "./pieces.js";
import {
  bestOccurrence, boldHTML, clueText, enumHTML, italicsOf, markUp, placedFragments, placedPieces, typeMarkHTML, wordplayQuoted
} from "./marks.js";
import { nuxPointsWord } from "./newcomer.js";
import { clueMarks } from "./clues.js";
import { scrollToHintPanel } from "./select.js";
import {
  familiesOf, FAMILY_CHIPS, indicatorKeys, indicatorUnit, isShown, pickerOf, rungBase, shownRungs, SPOTTING,
  typePrinted
} from "./steps.js";

  // The piece the question is for: the first one on sale that can be asked
  // about (one whose words are all the clue has left cannot lead), else the
  // first one on sale.
  export const leadPiece = (e) => {
    const pieces = blockPieces(e);
    const ask = pieces.findIndex((_, i) => pieceSold(e, i) && guessAsk(e, "blocks", i));
    return ask >= 0 ? ask : nextPiece(e);
  };

  // ---------- naming the words before the rung names them ----------
  //
  // Each of these steps asks before it tells: pointing at the words (or naming the family) first is recall, which
  // sticks where being handed them does not. A right answer opens the step free.
  // The words can be asked for because the annotations store definitions, indicators and fragments as literal
  // spans of the clue. The type step's answer is a family, so it offers a list of choices instead.
  export const GUESSABLE = { type: 1, definition: 1, indicators: 1, blocks: 1 };

  // The clue's words split into things you can put a finger on. Split at whitespace, so punctuation welded to a
  // word rides along with it. A count in words, "(11, two words)", stays in the text as printed
  // (tools/enumeration.py WORDED) and is cut off here.
  // A hyphenated or en-dashed compound is ONE word, unless an annotation fragment starts or ends at its hyphen
  // ("free" the indicator in "Drug-free"). `cuts` lists those fragment edges (clueCuts), so the chips split where
  // the highlights do.
  function clueTokens(clue, cuts) {
    const body = String(clue || "")
      .replace(/\(\s*\d{1,2}\s*,\s*(two|three|four|five|six|seven|eight|[2-8])\s+words\s*\)\s*$/i, "");
    const out = [];
    const re = /\S+/g;
    let m;
    while ((m = re.exec(body))) {
      let from = 0;
      const dash = /[-\u2010-\u2015](?=[^\s-\u2010-\u2015])/g;
      let d;
      while (cuts && cuts.length && (d = dash.exec(m[0]))) {
        const h = m.index + d.index;
        // An edge at the dash itself splits only when something of the word stands before it: at the word's start
        // (a printed blank, "—— ——") it is a word boundary already.
        if (cuts.some((b) => (b === h && d.index > from) || b === h + 1)) {
          out.push({ i: m.index + from, text: m[0].slice(from, d.index + 1) });
          from = d.index + 1;
        }
      }
      out.push({ i: m.index + from, text: m[0].slice(from) });
    }
    return out;
  }

  // The edges of every fragment the heading can light: where clueTokens may have to split a compound.
  function clueCuts(e) {
    const cuts = [];
    placedFragments(e).forEach((f) => { cuts.push(f.i, f.i + f.text.length); });
    return cuts;
  }
  export const tokensOfClue = (e) => clueTokens(clueText(e), clueCuts(e));

  // Which words of the clue a step names: one entry per span, each with its token indices, in the order the step
  // names them. Spans are kept apart because where one ends decides which of its words are optional (rungEdges).
  // Kept apart from guessAsk because a step that cannot be asked has still named its words, and they are settled
  // for the next question.
  // `step` is which PIECE of the blocks step; every other step ignores it.
  function rungSpans(e, rung, step) {
    const ann = annOf(e);
    if (!ann) return [];
    const tokens = tokensOfClue(e);
    const spans = [];
    const add = (t, i) => {
      const span = [];
      tokens.forEach((tok, n) => {
        if (tok.i < i + t.length && i < tok.i + tok.text.length) span.push(n);
      });
      if (span.length) spans.push({ text: t, tokens: span });
    };
    // An indicator's step names that indicator's words and no other's.
    const base = rungBase(rung);
    const kinds = { definition: ["def", "def2"], indicators: ["ind"], link: ["link"] }[base];
    if (kinds) {
      placedFragments(e).filter((f) => kinds.includes(f.kind) && (base !== "indicators" || f.unit === indicatorUnit(rung)))
        .forEach((f) => add(f.text, f.i));
    } else if (rung === "blocks" && !wordplayQuoted(e)) {
      const b = blockAskAt(e, step);
      // The position the highlighter gives this piece (`k` is the index into blockPieces, as for blockAskAt); a
      // search only where it has none.
      const placed = b ? placedPieces(e).filter((p) => p.k === (step || 0))[0] : null;
      const i = placed ? placed.i : b && b.clueFragment ? bestOccurrence(clueText(e), b.clueFragment, []) : -1;
      if (i >= 0) add(b.clueFragment, i);
    }
    return spans;
  }

  function rungTokens(e, rung, step) {
    return rungSpans(e, rung, step).reduce((a, s) => a.concat(s.tokens), []);
  }

  // Where a definition ends is a judgement call: with or without a trailing "by this" it is the same claim about
  // the answer, so these words are optional at its ends.
  // Only at the ENDS of a span, and only for a DEFINITION: in wordplay every word is letters or an instruction
  // ("a" may be a letter of the fodder), so dropping one there is a real mistake.
  const EDGE_WORDS = ("a an the this these those it its one such by of for from " +
                      "with in on at to and that as so s").split(" ");

  // A token carries the punctuation around it. An apostrophe inside a word is part of it ("it's" is not "its");
  // one at either end is a quote mark, curly or straight, and is not.
  function edgeTokens(span, tokens) {
    const bare = (n) => tokens[n].text.toLowerCase().replace(/[‘’]/g, "'")
      .replace(/[^a-z']/g, "").replace(/^'+|'+$/g, "");
    const out = [];
    const run = (order) => {
      for (let k = 0; k < order.length; k++) {
        if (EDGE_WORDS.indexOf(bare(order[k])) < 0) return;
        out.push(order[k]);
      }
    };
    run(span);
    run(span.slice().reverse());
    return out;
  }

  // The optional words of this question: the ends of each of its spans that is a definition. That includes a piece
  // that is also a definition (the sounded half of a double definition + homophone).
  function rungEdges(e, rung, step) {
    const ann = annOf(e);
    if (!ann || rungBase(rung) === "indicators") return [];
    const defs = (ann.definitions || []).map((d) => d.text);
    const tokens = tokensOfClue(e);
    return rungSpans(e, rung, step)
      .filter((s) => rung === "definition" || defs.indexOf(s.text) >= 0)
      .reduce((a, s) => a.concat(edgeTokens(s.tokens, tokens)), []);
  }

  // The type step's question. It has `choices` where the others have `tokens`, and every reader branches on that.
  // Every family is always offered, in the same order: the list is the vocabulary being taught.
  function familyAsk(ann) {
    // Empty for a type no rule claims: with no right answer to pick there is no question. A core type
    // (ann.typeCore) is a lower bound: the clue may also cut a word or select letters from one, so those families
    // are right answers too.
    const right = familiesOf((ann.type || []).concat(ann.typeCore ? ["deletion", "letter_selection"] : [])).map((f) => pickerOf(f).label);
    if (!right.length) return null;
    // A family's name can itself be the answer (ANAGRAM). The question must never print it, so such a clue is
    // told, not asked.
    const bare = (t) => String(t || "").replace(/[^A-Za-z]/g, "").toUpperCase();
    if (FAMILY_CHIPS.some((c) => bare(c) === bare(ann.answer))) return null;
    return { prompt: "Which kind of clue is it? Each kind is explained once you answer.", choices: FAMILY_CHIPS,
             answer: right[0], answers: right, step: 0 };
  }

  // What a step asks, which tokens answer it, and which are already settled. Null when the clue cannot pose the
  // question, and the step is then simply handed over.
  // A word an earlier step already named is shown greyed and inert (`known`): left tappable, the definition could
  // be offered back as the indicator and marked wrong.
  // A step with anything to point at asks, even when that is the whole clue: nothing is charged for without being
  // offered first. The exceptions, all pieces, are explained where they return null below.
  // The blocks step asks for each piece in turn; `step` says which. A piece already placed is settled for the next
  // question.
  export function guessAsk(e, rung, step) {
    const ann = annOf(e);
    if (!ann) return null;
    const at = step || 0;
    if (at && rung !== "blocks") return null;
    // A clue with no letter in it ("36000", Listener 4023) is told, not asked: no kind on offer describes a bare number.
    if (rung === "type") return typePrinted(e) || !/\p{L}/u.test(clueText(e)) ? null : familyAsk(ann);
    const tokens = tokensOfClue(e);
    // The indicators are asked together: the question is every indicator not yet shown, and the words pointed at
    // prove whichever of them they name (gradeGuess), each as its own unit.
    const asking = rungBase(rung) === "indicators" ? indicatorKeys(ann).filter((k) => !isShown(e, k)) : [rung];
    const askSpans = asking.reduce((a, k) => a.concat(rungSpans(e, k, at).map((s) => ({ tokens: s.tokens, key: k }))), []);
    const target = askSpans.reduce((a, s) => a.concat(s.tokens), []);
    if (!target.length) return null;
    let prompt = "", gives = "";
    if (rung === "definition") {
      prompt = "Which words define the answer?";
    } else if (rungBase(rung) === "indicators") {
      prompt = "Which words tell you what to do with the rest?";
    } else if (rung === "blocks") {
      const b = blockAskAt(e, at);
      // The piece held back for the Solution is not asked: a right answer would put it on the Pieces tab.
      if (!b || at === lastPiece(e)) return null;
      const n = blockPieces(e).length;
      const of = n > 1 ? ` <span class="muted">(${at + 1} of ${n})</span>` : "";
      // blockLetters alone decides what a piece may show, here as in the step's body: a prompt read straight off
      // the annotation would print what the body holds back, and a piece can BE the answer.
      gives = blockLetters(annOf(e), b);
      if (gives) {
        // Its length, never its letters: a prompt that spells the piece sells it unpaid.
        const n = letterCount(b.gives);
        prompt = `Which words give the ${n}-letter piece?${of}`;
      } else if (wholeWord(b.gives) === wholeWord(ann.answer)) {
        // Held-back letters are not a missing question: which words carry the whole answer is still worth asking,
        // and on a hidden word it is the only question there is.
        prompt = `Which words give the answer?${of}`;
      } else {
        // A fragment that is its own letters ("which words give CIA?" with CIA in the clue) is not a question, so
        // the piece is handed over.
        return null;
      }
    }
    // Everything already named and not part of this answer: the spotting steps that are open, plus this charade's
    // earlier pieces.
    const named = shownRungs(e).filter((k) => SPOTTING.indexOf(rungBase(k)) >= 0 && asking.indexOf(k) < 0)
      .reduce((a, k) => a.concat(rungTokens(e, k)), []);
    for (let n = 0; n < at; n++) named.push.apply(named, rungTokens(e, rung, n));
    const known = named.filter((n) => target.indexOf(n) < 0);
    // A piece whose words are all the clue has left is no question: it is found by elimination, so it is handed
    // over. "Left" means unlit as the solver sees it, so it is read off clueMarks, the only place the link words
    // are placed. Bare punctuation does not count as a word.
    if (rung === "blocks") {
      const lit = clueMarks(e);
      // A word is lit by a mark on its letters. A link word that is punctuation lights the comma welded to
      // "muses,", not the word.
      const wordStart = (tok) => tok.i + tok.text.search(/[A-Za-z0-9]/);
      const wordEnd = (tok) => tok.i + tok.text.length - tok.text.split("").reverse().join("").search(/[A-Za-z0-9]/);
      const open = tokens.filter((tok, n) => target.indexOf(n) < 0 && known.indexOf(n) < 0 &&
        /[A-Za-z0-9]/.test(tok.text) && !lit.some((m) => m.i < wordEnd(tok) && wordStart(tok) < m.i + m.len));
      if (!open.length) return null;
    }
    // The spans, not just their union: a pick is graded phrase by phrase.
    return { prompt, target, tokens, known, gives, step: at,
             edge: rungEdges(e, rung, at),
             free: rung === "definition" ? rungTokens(e, "link").filter((n) => target.indexOf(n) < 0) : [],
             spans: askSpans.map((s) => s.tokens), units: askSpans.map((s) => s.key) };
  }

  // A guess in progress (S.guessing) and the verdict on the last one (S.lastGuess) are not persisted. A reload keeps
  // only what changed the score: hintsEarned and hintsMissed.
  // S.hintFocus is the block of the panel the last tap produced: a step's key, or "guess" for a question or a chosen
  // step's card. panel.js marks it as #hint-focus, and it is scrolled into view.
  export function focusHint(key) { S.hintFocus = key; scrollToHintPanel("hint-focus"); }

  // The clue's words with whatever is known about them: buttons while the question is open, the same markup as
  // plain spans once graded (`mk`, a verdict). Nothing here is on a timer, so the graded words stay to be read.
  export function guessWordsHTML(tokens, mk, picked, known, rung, target) {
    const settled = known || [];
    const cls = (i) => {
      if (!mk) return picked.indexOf(i) >= 0 ? " on" : "";
      if (mk.hit.indexOf(i) >= 0) return " on hit";
      if (mk.spare.indexOf(i) >= 0) return " on spare";
      return mk.missed.indexOf(i) >= 0 ? " missed" : "";
    };
    // Each word has its own id, so a test can point at it by name. A settled word gets no id and no button: it
    // cannot be picked, so it must not answer to a tap.
    const words = tokens.map((t, i) => (mk || settled.indexOf(i) >= 0)
      ? `<span class="gw${settled.indexOf(i) >= 0 ? " known" : cls(i)}">${escClue(t.text)}</span>`
      : `<button type="button" id="gw-${i}" class="gw${cls(i)}${
          nuxPointsWord({ target: target }, i, picked) ? " walk-point" : ""}">${escClue(t.text)}</button>`);
    // "ask" while it is the question, "mk" once graded: flipCapture and flipPlay (guess.js) find the two by these
    // classes. The `pick-` class gives a picked word the colour its kind of word has everywhere else on the site.
    return `<p class="guess-clue ${mk ? "mk" : "ask"} pick-${rungBase(rung || "indicators")}">${
      words.join(" ")}</p>`;
  }

  // The question, asked on the clue itself: a second, pickable copy would leave the reader deciding which is the
  // clue.
  // Marks and words are ranges over the same string, so each word is marked up from its own slice and the gaps
  // between are marked up as themselves. Every mark already bought stays lit inside the word being pointed at. A
  // mark therefore arrives in pieces that must paint as ONE band: markUp's `edges` says which pieces are the run's
  // ends, and `.guess-clue mark` in web/app.css does the rest.
  // With no `ask` each word still gets the same .gw box, only inert: a plain sentence has a different box model,
  // so starting to pick would reflow the line under the solver's eye.
  export function pickableClueHTML(e, ask, picked, rung, wheel) {
    const marks = clueMarks(e);
    const italics = italicsOf(e);
    // markUp clips its cut points to the slice, so a mark that crosses the slice's edge needs shifting and nothing
    // else. Curled before it is sliced, so a quote at a slice's edge keeps its context.
    const shown = CTQuotes.curl(clueText(e));
    const slice = (a, b) => markUp(shown.slice(a, b),
      marks.map((m) => ({ i: m.i - a, len: m.len, cls: m.cls })),
      italics.map((r) => ({ at: r.at - a, length: r.length })), true);
    const tokens = ask ? ask.tokens : tokensOfClue(e);
    let out = "", at = 0;
    tokens.forEach((t, i) => {
      const settled = ask && ask.known.indexOf(i) >= 0;
      const inner = slice(t.i, t.i + t.text.length);
      // While the wheel is open the clue's words are its picker: a word in the ring is drawn selected (.on), and a
      // tap toggles it.
      const lit = wheel && wheel[i] ? " on" : "";
      out += slice(at, t.i) + (!ask
        ? (wheel && t.text.replace(/[^A-Za-z]/g, "")
          ? `<button type="button" class="gw${lit}" data-aw="${i}" aria-pressed="${lit ? "true" : "false"}">${inner}</button>`
          : `<span class="gw still">${inner}</span>`)
        : settled
        ? `<span class="gw known">${inner}</span>`
        : `<button type="button" id="gw-${i}" class="gw${
            picked.indexOf(i) >= 0 ? " on" : ""}${
            nuxPointsWord(ask, i, picked) ? " walk-point" : ""}">${inner}</button>`);
      at = t.i + t.text.length;
    });
    return `<span class="guess-clue ${ask || wheel ? "ask" : "still"} pick-${rungBase(rung || (wheel ? "letters" : "indicators"))}">${
      typeMarkHTML(e) + boldHTML(e, out + slice(at, clueText(e).length)) + enumHTML(e)}</span>`;
  }

  // The verdict on a picked family. A compound clue has several right families and the step goes on to name only
  // the main one, so a solver who named another is told theirs is in there too; otherwise the step would read as a
  // correction. The family is not named here, since the step names it directly below, and a long label would run
  // to three lines on a phone. A wrong pick gets no `said`: carriedResultHTML words the miss.
  export function gradeChoice(ask, picked) {
    const right = ask.answers || [ask.answer];
    if (picked === right[0]) return { choice: picked, right: true, said: "Yes — that’s the one." };
    if (right.indexOf(picked) >= 0) {
      return { choice: picked, right: true, said: "Yes — that\u2019s one of them." };
    }
    return { choice: picked, right: false };
  }

  // The verdict on the picked words. Right is the whole set, or one of the allowances below. A wrong one has no
  // `said`: carriedResultHTML words the miss.
  export function gradeGuess(ask) {
    // A link word picked along with the definition is no mistake: it only joins the definition to the wordplay.
    const free = ask.free || [];
    const picked = S.guessing.picked.filter((x) => free.indexOf(x) < 0).sort((a, b) => a - b);
    const target = ask.target.slice().sort((a, b) => a - b);
    // The three sets, not just their sizes: guessWordsHTML paints them onto the words.
    const hit = picked.filter((x) => target.indexOf(x) >= 0);
    const spare = picked.filter((x) => target.indexOf(x) < 0);
    const missed = target.filter((x) => picked.indexOf(x) < 0);
    const n = target.length;
    const v = { hit, spare, missed };
    if (hit.length === n && !spare.length) {
      return { ...v, right: true, units: ask.units, said: "Yes — that’s exactly it." };
    }
    // Short by nothing but the optional ends of a definition: right, and the whole span is painted to show where
    // the annotation drew it.
    const edge = ask.edge || [];
    if (!spare.length && hit.length && missed.every((x) => edge.indexOf(x) >= 0)) {
      const words = missed.map((x) => ask.tokens[x].text).join(" ");
      return { hit: target, spare, missed: [], right: true,
               said: `Yes — solvers disagree on whether “${words}” is part of the definition, so either way counts.` };
    }
    // Either half of a double definition defines the answer on its own, so one of them, whole and alone, is right.
    // The other half is painted in with the verdict.
    if (S.guessing.rung === "definition" && !spare.length && hit.length && ask.spans && ask.spans.length > 1) {
      const one = ask.spans.find((sp) => picked.every((x) => sp.indexOf(x) >= 0)
        && sp.every((x) => picked.indexOf(x) >= 0 || edge.indexOf(x) >= 0));
      if (one) {
        const rest = ask.spans.filter((sp) => sp !== one)
          .map((sp) => sp.map((x) => ask.tokens[x].text).join(" "));
        return { hit: target, spare, missed: [], right: true,
                 said: `Yes — that’s one definition, and “${rest.join("” and “")}” is the other.` };
      }
    }
    // Which words of an indicator carry the instruction is not the lesson ("according to Spooner" or just
    // "Spooner"). So any pick of only indicators' words is right, and proves each indicator it touches as its own
    // unit. The ones not touched stay to find.
    if (rungBase(S.guessing.rung) === "indicators" && !spare.length && picked.length && ask.spans && ask.units) {
      const proved = ask.spans.map((sp, k) => k).filter((k) => ask.spans[k].some((x) => picked.indexOf(x) >= 0));
      const words = proved.map((k) => ask.spans[k].map((x) => ask.tokens[x].text).join(" "));
      const whole = proved.reduce((a, k) => a.concat(ask.spans[k]), []);
      return { hit: whole, spare, missed: [], right: true, units: proved.map((k) => ask.units[k]),
               said: whole.some((x) => picked.indexOf(x) < 0)
                 ? `Yes — in full it’s “${words.join("” and “")}”.`
                 : "Yes — that’s exactly it." };
    }
    return { ...v, right: false };
  }
