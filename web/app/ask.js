// The question each step asks before it is given, and whether an answer to it is right.
import { S } from "./state.js";
import { escClue } from "./text.js";
import { blockLetters, letterCount, wholeWord } from "./blocks.js";
import { annOf } from "./entry.js";
import { blockAskAt, blockPieces, lastPiece, nextPiece, pieceSold } from "./pieces.js";
import {
  bestOccurrence, clueText, enumHTML, italicsOf, markUp, placedFragments, placedPieces, wordplayQuoted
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
  // Three rungs are questions whose answer is already written down: which words
  // are the definition, which are the indicator, which give this piece. Handing
  // that over is recognition — you nod, and nothing sticks. Being made to point
  // first is recall, which is the only part that survives to the next puzzle.
  //
  // It costs no new screen: the same rung, in the same panel, one beat before
  // the same text, with "Just tell me" in the question so nobody is ever stuck behind
  // a quiz. Guess right and the rung is free, which is the score finally saying
  // what it always meant — a hint you did not need is not a hint you took.
  //
  // Buildable at all only because the annotations already store these as
  // literal spans of the clue (every definition and indicator, nearly every
  // fragment).
  //
  // The type rung is the exception to "literal spans": its answer is a family,
  // not words in the clue, so it asks by offering the seven. It belongs here all
  // the same — a ladder that asks about every other part and hands this one over
  // is a ladder that answers one of its own questions.
  export const GUESSABLE = { type: 1, definition: 1, indicators: 1, blocks: 1 };

  // The clue's words split into things you can put a finger on.
  // Whitespace-delimited, so the punctuation welded to a word rides along with
  // it. The enumeration is never a pickable word: it is not in the text, except
  // for a count in words ("(11, two words)", tools/enumeration.py WORDED), which
  // stays in the text as printed and is cut off here.
  //
  // A hyphenated or en-dashed compound is ONE word ("Drug-free", 255 of the
  // corpus's 265 annotated compounds are named whole), unless an annotation
  // fragment starts or ends at its hyphen: then the highlight in the clue
  // heading covers only half of it ("free" the indicator in "Drug-free"), and a
  // chip for the whole compound would disagree with the heading about which
  // words are lit. `cuts` is the list of such fragment edges (clueCuts); the
  // compound is split after the hyphen there, so the chips and the highlights
  // are always cut at the same places.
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
        // A fragment edge at the dash itself splits only when something of the
        // word stands before it: at the word's own start (a definition that
        // opens on a printed blank, "—— ——") it is a word boundary already.
        if (cuts.some((b) => (b === h && d.index > from) || b === h + 1)) {
          out.push({ i: m.index + from, text: m[0].slice(from, d.index + 1) });
          from = d.index + 1;
        }
      }
      out.push({ i: m.index + from, text: m[0].slice(from) });
    }
    return out;
  }

  // The edges of every fragment the heading can light (placedFragments): where
  // clueTokens may have to split a compound.
  function clueCuts(e) {
    const cuts = [];
    placedFragments(e).forEach((f) => { cuts.push(f.i, f.i + f.text.length); });
    return cuts;
  }
  export const tokensOfClue = (e) => clueTokens(clueText(e), clueCuts(e));

  // Which words of the clue a rung names. Kept apart from guessAsk because a
  // rung can be unaskable and still have named its words — a piece that is all
  // the clue has left has no question in it, and every word of it is
  // nonetheless settled for the rung asked next.
  //
  // The blocks rung names one PIECE at a time: step is which. Every other rung
  // has one step and ignores it.
  //
  // One entry per span the rung names, each a list of token indices, in the
  // order the rung names them. Kept apart because where one span ends and the
  // next begins is what decides which of its words are optional, and a flat
  // list of the union cannot say.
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
      // The position the highlighter gives this piece (placedPieces' k is the
      // index into blockPieces, as blockAskAt's is); a search only where it has none.
      const placed = b ? placedPieces(e).filter((p) => p.k === (step || 0))[0] : null;
      const i = placed ? placed.i : b && b.clueFragment ? bestOccurrence(clueText(e), b.clueFragment, []) : -1;
      if (i >= 0) add(b.clueFragment, i);
    }
    return spans;
  }

  function rungTokens(e, rung, step) {
    return rungSpans(e, rung, step).reduce((a, s) => a.concat(s.tokens), []);
  }

  // Where a definition ends is a judgement call, not a fact. "Communication made
  // meaningless by this" and "Communication made meaningless" are the same claim
  // about the same answer; one leaves in the pointer back at it. A solver who
  // draws that line one word short of where the annotation drew it has named the
  // definition, and telling them they are wrong teaches them nothing except that
  // the app is fussy.
  //
  // Only at the ENDS of a span, and only for a DEFINITION. In wordplay every
  // word is either letters or an instruction — "a" is a letter of the fodder —
  // so there dropping one is a real mistake and stays one.
  const EDGE_WORDS = ("a an the this these those it its one such by of for from " +
                      "with in on at to and that as so s").split(" ");

  // A token is the clue's text split on spaces, so it carries the punctuation
  // around it: the "in'" that closes "'It's right to tuck in'" (azed-2344 25d).
  // An apostrophe inside a word is part of it ("it's" is not "its"), but one at
  // either end is a quote mark, curly or straight, and is not.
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

  // The optional words of this rung's question: the ends of every span of it
  // that is a definition. A piece that is also a definition — the sounded half
  // of a double definition + homophone — inherits the same latitude.
  function rungEdges(e, rung, step) {
    const ann = annOf(e);
    if (!ann || rungBase(rung) === "indicators") return [];
    const defs = (ann.definitions || []).map((d) => d.text);
    const tokens = tokensOfClue(e);
    return rungSpans(e, rung, step)
      .filter((s) => rung === "definition" || defs.indexOf(s.text) >= 0)
      .reduce((a, s) => a.concat(edgeTokens(s.tokens, tokens)), []);
  }

  // The type rung's question. Its answer is a family rather than a run of words,
  // so what comes back has `choices` where the others have `tokens`, and every
  // reader downstream branches on that one field.
  //
  // All seven are always offered, commonest first and never shuffled: the list
  // IS the vocabulary this site is trying to teach, and seeing the same seven in
  // the same order under every clue is most of how it gets learned. Narrowing it
  // to plausible ones would make the question easier and the lesson smaller.
  function familyAsk(ann) {
    // Empty for a type no rule claims: there would be no right answer to pick, so
    // there is no question and the rung is simply handed over.
    // A core type (ann.typeCore) is a lower bound: the clue may also cut a word
    // or select letters from one, so those families are right answers too.
    const right = familiesOf((ann.type || []).concat(ann.typeCore ? ["deletion", "letter_selection"] : [])).map((f) => pickerOf(f).label);
    if (!right.length) return null;
    // The families are named for the devices themselves, which means a chip can
    // be a word that is somewhere an answer — 30103 28A is a cryptic definition
    // whose answer is ANAGRAM. The rung must never print one, so a clue whose
    // answer is the name of a family is told rather than asked, the same as any
    // other clue with no question in it.
    const bare = (t) => String(t || "").replace(/[^A-Za-z]/g, "").toUpperCase();
    if (FAMILY_CHIPS.some((c) => bare(c) === bare(ann.answer))) return null;
    return { prompt: "Which kind of clue is it? Each kind is explained once you answer.", choices: FAMILY_CHIPS,
             answer: right[0], answers: right, step: 0 };
  }

  // What a rung asks, which tokens answer it, and which are no longer anybody's
  // to pick. Null when this clue cannot pose the question at all — a type with
  // no indicators, a block rung with nothing that yields letters — and the rung
  // is then simply handed over.
  //
  // A word an earlier rung already named is not a choice. Leaving it tappable
  // invites a solver who has the definition to offer it back as the indicator,
  // and marks them wrong for a thing the screen had already told them.
  // They are shown, greyed and inert: the scaffolding is the point, since
  // knowing where the definition ends is most of knowing where the wordplay
  // starts.
  //
  // Nothing is charged for without being offered first: if a rung has anything
  // to point at, it asks, even when what is left to point at IS the whole answer.
  // An easy question is a free rung; a rung handed over
  // unasked is a rung the solver paid for and was never given the chance to
  // win. The only rung that cannot ask is one with nothing to point at at all,
  // and the only piece that cannot is one that is all the clue has left. A
  // definition that is the whole clue is still asked: nothing is settled yet,
  // so seeing that every word defines is the judgement being tested. A piece
  // is asked once everything else is named, and there it is only arithmetic.
  // A charade has more than one piece, and "it isn't knowing it is a charade
  // that is hard, it is DOING the charade" — so the blocks rung asks for
  // each piece in turn rather than one and done. step says which piece; a piece
  // already placed is settled scaffolding for the next question, by the same
  // rule that settles the definition when the indicators are asked for.
  export function guessAsk(e, rung, step) {
    const ann = annOf(e);
    if (!ann) return null;
    const at = step || 0;
    if (at && rung !== "blocks") return null;
    if (rung === "type") return typePrinted(e) ? null : familyAsk(ann);
    const tokens = tokensOfClue(e);
    // The indicators are asked together: the question is every indicator not
    // yet shown, and the words pointed at prove whichever of them they name
    // (gradeGuess), each as its own unit.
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
      // The piece held back for the Solution is not asked either: a right
      // answer would put it on the Pieces tab.
      if (!b || at === lastPiece(e)) return null;
      const n = blockPieces(e).length;
      const of = n > 1 ? ` <span class="muted">(${at + 1} of ${n})</span>` : "";
      // What a piece may show is decided in ONE place, and the question in
      // front of the rung is bound by it exactly as the rung's body is. A
      // prompt that reads its letters straight off the annotation prints on the
      // way in what the body was careful not to print once it was open, and on
      // the clues where a piece IS the answer that prompt is the whole solve.
      gives = blockLetters(annOf(e), b);
      if (gives) {
        // Its shape, never its letters: a prompt that spells the piece sells it
        // unpaid. The letters come with the piece, once proved or paid.
        const n = letterCount(b.gives);
        prompt = `Which words give the ${n}-letter piece?${of}`;
      } else if (wholeWord(b.gives) === wholeWord(ann.answer)) {
        // Held back letters are not a missing question. Which words carry the
        // whole answer is still a real thing to point at, and on a hidden word
        // it is the only question there is. Asked unnamed, it keeps the free way
        // off a rung that would otherwise have to be bought.
        prompt = `Which words give the answer?${of}`;
      } else {
        // A fragment that is its own letters has nothing to point at: "which
        // words give CIA?" with CIA sitting in the clue is not a question but a
        // tap. The rung is handed over like any other.
        return null;
      }
    }
    // Everything already named and not part of this answer: the tier-0 rungs
    // that are up, plus the pieces of this charade already placed.
    const named = shownRungs(e).filter((k) => SPOTTING.indexOf(rungBase(k)) >= 0 && asking.indexOf(k) < 0)
      .reduce((a, k) => a.concat(rungTokens(e, k)), []);
    for (let n = 0; n < at; n++) named.push.apply(named, rungTokens(e, rung, n));
    const known = named.filter((n) => target.indexOf(n) < 0);
    // A piece whose words are all the clue has left is a tap with one answer:
    // the definition, the indicators, the link words and the pieces before it
    // are on screen, so what remains is this piece by elimination. That is not
    // a question, so the piece is handed over like one with nothing to point at.
    // Unlit means what the solver sees, so it is read off clueMarks, which is
    // also the only place the link words are placed. Bare punctuation is no
    // word anyone would pick.
    if (rung === "blocks") {
      const lit = clueMarks(e);
      // A word is lit by a mark on its letters. A punctuation link word ("muses,")
      // lights the comma welded to the word, not the word.
      const wordStart = (tok) => tok.i + tok.text.search(/[A-Za-z0-9]/);
      const wordEnd = (tok) => tok.i + tok.text.length - tok.text.split("").reverse().join("").search(/[A-Za-z0-9]/);
      const open = tokens.filter((tok, n) => target.indexOf(n) < 0 && known.indexOf(n) < 0 &&
        /[A-Za-z0-9]/.test(tok.text) && !lit.some((m) => m.i < wordEnd(tok) && wordStart(tok) < m.i + m.len));
      if (!open.length) return null;
    }
    // The spans, not just their union: which words belong to which indicator is
    // what lets a pick be graded phrase by phrase.
    return { prompt, target, tokens, known, gives, step: at,
             edge: rungEdges(e, rung, at),
             free: rung === "definition" ? rungTokens(e, "link").filter((n) => target.indexOf(n) < 0) : [],
             spans: askSpans.map((s) => s.tokens), units: askSpans.map((s) => s.key) };
  }


  // A guess in progress (S.guessing), and the verdict on the one just made
  // (S.lastGuess). Neither is
  // persisted: what survives a reload is what changed the score, a step worked
  // out (hintsEarned) or missed (hintsMissed). A half-made guess is not progress.

  // S.hintFocus is which block of the panel the last tap on the ladder produced: a rung key
  // for a rung that opened, "guess" for a question that was asked. The panel
  // only ever grows, so what a tap made is always at the bottom and is the one
  // thing that has to be in front of you afterwards. Marked in the body as
  // #hint-focus and handed to scrollToHintPanel as the thing to place.
  export function focusHint(key) { S.hintFocus = key; scrollToHintPanel("hint-focus"); }
  // A single clue coming out gets no announcement of its own beyond the tint
  // (and a small burst when it was solved cold, celebrateSolve): 28 messages
  // would be 28 interruptions. The whole grid is the finish — see celebrate().

  // The clue's words, wearing whatever is known about them. Buttons while the
  // question is open, the identical markup as plain spans once it has been
  // answered — because the marked-up clue IS the answer, and it stays on screen
  // underneath the verdict for as long as the solver is on this clue.
  //
  // Nothing here is on a timer: a reading deadline on the one part of this that
  // teaches anything would defeat it. The animations are entrances — they say a
  // thing has arrived, they do not say how long you have with it.
  export function guessWordsHTML(tokens, mk, picked, known, rung, target) {
    const settled = known || [];
    const cls = (i) => {
      if (!mk) return picked.indexOf(i) >= 0 ? " on" : "";
      if (mk.hit.indexOf(i) >= 0) return " on hit";
      if (mk.spare.indexOf(i) >= 0) return " on spare";
      return mk.missed.indexOf(i) >= 0 ? " missed" : "";
    };
    // Each word its own id rather than a delegated handler: it is the same
    // pattern as every other button here, and it means a word can be pointed at
    // by name from a test. A settled word gets no id and no button: it cannot be
    // picked, so it must not look pickable and must not answer to a tap.
    const words = tokens.map((t, i) => (mk || settled.indexOf(i) >= 0)
      ? `<span class="gw${settled.indexOf(i) >= 0 ? " known" : cls(i)}">${escClue(t.text)}</span>`
      : `<button type="button" id="gw-${i}" class="gw${cls(i)}${
          nuxPointsWord({ target: target }, i, picked) ? " walk-point" : ""}">${escClue(t.text)}</button>`);
    // "ask" while it is the question, "mk" once it has been graded. The two are
    // the same words in two places, and flipCapture/flipPlay use the pair to
    // measure the journey between them.
    //
    // The rung rides along because the colour of a picked word is the colour that
    // KIND of word wears everywhere else on the site: green for a definition,
    // pink for an indicator, so the solver does not learn one colour for
    // "I chose this" and another for the thing they correctly chose.
    return `<p class="guess-clue ${mk ? "mk" : "ask"} pick-${rungBase(rung || "indicators")}">${
      words.join(" ")}</p>`;
  }

  // The question, asked of the clue itself rather than of a second copy of it:
  // two copies of the same sentence, one lit and unpickable and one pickable and
  // unlit, would have the reader deciding which is the clue before they can start.
  //
  // Marks are ranges over the clue string and words are ranges over that same
  // string, so each word is marked up from its own slice and the gaps between
  // them — the spaces and trailing punctuation — are marked up as themselves,
  // and the enumeration follows the words. Every mark already bought therefore stays lit,
  // inside the word you are pointing at.
  //
  // One mark therefore arrives as a piece per word and a piece per space, and
  // the pieces have to paint as ONE band across the run: a pill's padding and
  // rounding on each piece would draw a bead per word. The pieces say which of
  // them are the run's two ends (markUp's `edges`) and web/app.css does the rest —
  // see `.guess-clue mark`.
  //
  // Called with no ask (rung not being asked right now) it still wraps every
  // word in the same .gw box, just an inert one: a plain sentence and a row of
  // picking buttons do not share a box model, so reading the clue and then
  // starting to tap it would reflow the whole line under the solver's eye.
  // The box is always there; only its border's colour and its element's
  // interactivity change with the state.
  export function pickableClueHTML(e, ask, picked, rung, wheel) {
    const marks = clueMarks(e);
    const italics = italicsOf(e);
    // markUp clips its own cut points to the slice and asks only whether a range
    // covers a position, so a mark that starts before this slice or ends after it
    // needs shifting and nothing else.
    // Curled before it is sliced, so a quote at a slice's edge keeps its context.
    const shown = CTQuotes.curl(clueText(e));
    const slice = (a, b) => markUp(shown.slice(a, b),
      marks.map((m) => ({ i: m.i - a, len: m.len, cls: m.cls })),
      italics.map((r) => ({ at: r.at - a, length: r.length })), true);
    const tokens = ask ? ask.tokens : tokensOfClue(e);
    let out = "", at = 0;
    tokens.forEach((t, i) => {
      const settled = ask && ask.known.indexOf(i) >= 0;
      const inner = slice(t.i, t.i + t.text.length);
      // While the free wheel is open the resting clue's words are its picker:
      // a word in the ring is drawn selected (.on), a tap toggles it.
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
      out + slice(at, clueText(e).length) + enumHTML(e)}</span>`;
  }

  // Right, and which one you said — never what the right one was. The rung
  // opens directly underneath and names it, with the paragraph explaining what
  // that family means, and saying it twice in two voices two lines apart reads
  // as the page arguing with itself. A wrong family says nothing at all: the
  // step simply opens, as "Show me" would open it (Paul 11-20, nothing says
  // "wrong").
  // A compound clue has every family it is made of, and each of them is a right
  // answer. The one the rung goes on to name is the dominant one, so a solver who
  // named a different true one is told that theirs is in there too — otherwise
  // the paragraph underneath, which names only the main family, reads as a
  // correction of an answer that was correct. One line either way:
  // a family label can be three words long ("container, reversal or deletion"),
  // and a verdict that quotes it back and then explains itself would run to
  // three lines on a phone.
  export function gradeChoice(ask, picked) {
    const right = ask.answers || [ask.answer];
    if (picked === right[0]) return { choice: picked, right: true, said: "Yes — that’s the one." };
    if (right.indexOf(picked) >= 0) {
      return { choice: picked, right: true, said: "Yes — that\u2019s one of them." };
    }
    return { choice: picked, right: false };
  }

  // Right is the whole set and nothing else. Anything short of that opens the
  // rung too — the point was never to withhold it — with no verdict: the step
  // is simply shown, its words highlighted in the clue, the same as "Show me"
  // shows it (Paul 11-20: no red, no "wrong", nothing cleared). Only a right
  // answer carries a sentence.
  export function gradeGuess(ask) {
    // A link word picked along with the definition is no mistake: it only joins
    // the definition to the wordplay, and the rung shows it either way.
    const free = ask.free || [];
    const picked = S.guessing.picked.filter((x) => free.indexOf(x) < 0).sort((a, b) => a - b);
    const target = ask.target.slice().sort((a, b) => a - b);
    // The three sets, not just their sizes: guessHTML paints them onto the words.
    const hit = picked.filter((x) => target.indexOf(x) >= 0);
    const spare = picked.filter((x) => target.indexOf(x) < 0);
    const missed = target.filter((x) => picked.indexOf(x) < 0);
    const n = target.length;
    const v = { hit, spare, missed };
    if (hit.length === n && !spare.length) {
      return { ...v, right: true, units: ask.units, said: "Yes — that’s exactly it." };
    }
    // Short by nothing but the optional ends of a definition: right, and the
    // whole span is painted so the line the annotation drew is still shown.
    const edge = ask.edge || [];
    if (!spare.length && hit.length && missed.every((x) => edge.indexOf(x) >= 0)) {
      const words = missed.map((x) => ask.tokens[x].text).join(" ");
      return { hit: target, spare, missed: [], right: true,
               said: `Yes — solvers disagree on whether “${words}” is part of the definition, so either way counts.` };
    }
    // Either half of a double definition defines the answer on its own, so
    // pointing at one of them, whole and nothing else, answers the question.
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
    // An indicator is a phrase, and which of its words carry the instruction is
    // not the lesson: "according to Spooner", "for Spooner" and "Spooner" all
    // point at the same thing, and marking a solver down for the linking words
    // teaches them nothing except that the app is fussy.
    // Pointing at nothing but indicators' words is right, and proves each
    // indicator it touches, as its own unit: a word of its own is all it takes
    // ("in" is often an entire indicator). The ones not touched stay to find.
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
