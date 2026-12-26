// The badges and headings a puzzle is listed under.
import { esc, MONTHS, puzzleDate, WEEKDAYS } from "./text.js";
import { INDEX } from "./ids.js";

  // ---------- picker ----------
  // Difficulty comes from tools/difficulty.py, which rates a puzzle against the
  // rest of the collection rather than in the abstract — see its header for why
  // an absolute rating is not something the data supports. The tooltip carries
  // that caveat, because a bare word like "Brutal" reads as a fact, and the
  // badge itself opens /difficulty/, which explains the rest (pickerRow()).
  export const DIFFICULTY_PAGE = "difficulty/";
  export function difficultyBadge(p) {
    const d = p.difficulty;
    if (!d) return "";
    const pct = d.percentile === null || d.percentile === undefined ? "" :
      ` — harder than ${d.percentile}% of rated puzzles here`;
    const basis = (d.basis || []).join(", ");
    // The SNITCH rates the Times: the index carries the interquartile NITCH of
    // each band's rated puzzles per series, and only bands with enough of them.
    const nitch = ((INDEX.snitchRanges || {})[p.series] || {})[d.band];
    const snitch = nitch ? ` ${d.band} puzzles in this series typically score SNITCH ${nitch.q1}–${nitch.q3}.` : "";
    return bandPill(d.band, d.band.toLowerCase() + pct + ". Based on " + basis
      + ", compared with the other puzzles on this site." + snitch
      + " Tap the badge for the puzzles with this rating.");
  }
  // A rating label, the ONE way the app draws one: a difficulty band (kind "diff") or an
  // enjoyment word ("joy"). build_seo_pages.py rating_badge() draws the same pill on the
  // archive pages; web/shared.css gives each label its one colour. It is a span here because
  // it sits inside the picker's row button; a tap on it opens the page for that label.
  function ratingBadge(kind, word, title) {
    const w = esc(String(word).toLowerCase());
    return `<span class="badge ${kind} ${kind}-${w}"${title ? ` title="${esc(title)}"` : ""}>${w}</span>`;
  }
  const bandPill = (band, title) => ratingBadge("diff", band, title);

  // How much solvers enjoyed it, in their own words (tools/enjoyment.py): the
  // index's `joy`, which only a puzzle they said enough about has. Nothing is
  // worked out for the rest, so they show nothing. build_seo_pages.py
  // joy_badge() draws the same pill; these are its words, and the menu's order.
  export const JOY = { loved: "much more than most", liked: "more than most", average: "about as much as most", mixed: "less than most" };
  export function joyBadge(p) {
    if (!JOY[p.joy]) return "";
    return ratingBadge("joy", p.joy, `Solvers enjoyed this ${JOY[p.joy]} rated puzzles, going by what they said about it online. Tap the badge for the puzzles with this rating.`);
  }

  // A puzzle nobody rated, whose setter's other puzzles solvers mostly loved or liked: the index's
  // `setterFans` [loved or liked, rated] (tools/enjoyment.py setter_fans). A dashed pill, since it
  // is a forecast from who set it. build_seo_pages.py setter_fans_said() says the same words.
  export function setterFansBadge(p) {
    if (p.joy || !p.setterFans) return "";
    const [liked, rated] = p.setterFans;
    return `<span class="badge setter-fans" title="${esc(`Nobody has rated this puzzle. Solvers loved or liked ${liked} of the ${rated} puzzles by this setter that they rated. That is a forecast from who set it, not a rating.`)}">setter usually liked</span>`;
  }

  // What is unusual about a puzzle (pangram, barred grid, special rules…), as
  // tools/puzzle_tags.py read it off the file. Labels and blurbs come from the
  // index, so a tag added there is named and explained here with no table to
  // keep in step.
  export function tagBadges(p) {
    const info = INDEX.tags || {};
    return (p.tags || []).filter((k) => info[k]).map((k) =>
      `<span class="badge feature" title="${esc(info[k].blurb)}">${esc(info[k].label)}</span>`).join("");
  }
  // A tag includes the weaker one it `implies`: a double pangram is a pangram.
  // tools/puzzle_tags.has_tag is the same test, which /showcase/ picks by.
  export function hasTag(p, t) {
    const info = INDEX.tags || {};
    return (p.tags || []).some((k) => k === t || (info[k] && info[k].implies === t));
  }
  // Badge the exception, never the norm: a "full hints" badge on every row
  // would say the same thing about every row, which is saying nothing. Annotated
  // is what a listed puzzle IS, so there is no full-hints badge in the app; the
  // badge exists only to warn you when the one in front of you isn't. The
  // archive page (tools/build_seo_pages.py) badges both, correctly — it lists
  // every puzzle, so there the two states are a real distinction.
  //
  // Not ours comes in two kinds. `blog` names the blog whose write-up some
  // clues' hints are read off (has_blog_hints in tools/fetch_puzzle.py, the
  // index's `blog`), and then the puzzle has hints, just not ours; only with
  // no blog either is it "answers only".
  export function hintsBadge(annotated, blog) {
    if (annotated) return "";
    if (blog) return `<span class="badge auto blog" title="We haven't written our own hints for this puzzle yet. Its hints come from the ${esc(blog)} write-up: the definitions, clue types and pieces it marked, with some of what it left out worked out from the letters. Each clue links to the full explanation there, and a clue it marked nothing on has no hints yet.">hints via ${esc(blog)}</span>`;
    return `<span class="badge auto" title="No hints for this puzzle yet: you can check your letters and reveal answers, but nothing is explained">answers only</span>`;
  }

  // Shares the coverage axis (neutral) with the hints badge on purpose: both
  // answer "what has this site actually got for this puzzle", and the badge
  // colour rule in web/shared.css is one colour per axis, not per badge.
  //
  // The index says which kind of unverified in solutionsUnofficial: true (an
  // older puzzle whose printed solution we haven't found), "prize" (a recent
  // puzzle whose paper prints its key later) or "few" (one or two answers
  // ours beside a printed rest; tools/provenance.py unverified()). The page's
  // own note (unverifiedNote) says the same in full where a phone can read it,
  // and tools/build_seo_pages.py words the crawlable page's note alike.
  function unverifiedWords(kind) {
    if (kind === "prize") return "This is a recent prize puzzle: the paper publishes its answers about a week after the puzzle. These are our own answers until then. They fit every crossing, but the paper hasn't confirmed them.";
    if (kind === "few") return "Nearly every answer comes from a published solution. The last one or two are our own: they fit the crossings, but nothing confirms them.";
    return "We haven't found this paper's printed solution, so these answers are our own solve. They fit every crossing, but aren't confirmed.";
  }
  export function sourceBadge(p) {
    return p.solutionsUnofficial
      ? `<span class="badge auto" title="${esc(unverifiedWords(p.solutionsUnofficial))}">${p.solutionsUnofficial === "few" ? "a few unverified answers" : "unverified answers"}</span>`
      : "";
  }
  // The same, as a line under the puzzle's title, which a tap or a glance reads
  // (a hover title is invisible on a phone). The counts are the shim's
  // (tools/provenance.py shim_facts): printedAnswers the paper's own,
  // writeupAnswers and writeupFrom a write-up's, each counted apart.
  export function unverifiedNote(meta, puzzle) {
    const kind = meta.solutionsUnofficial;
    if (!kind) return "";
    const total = (puzzle.entries || []).filter((e) => e.solution).length;
    const printed = puzzle.printedAnswers || 0;
    const writeup = puzzle.writeupAnswers || 0;
    if (kind === "prize") return unverifiedWords("prize") + " When its answers come out, this page switches to them.";
    if (printed || writeup) {
      const blogs = puzzle.writeupFrom || [];
      const gave = writeup && (blogs.length > 1 ? `the ${blogs.join(" and ")} write-ups give` : `${blogs[0]}'s write-up gives`);
      const who = !writeup ? `The paper's own answers confirm ${printed} of ${total}`
        : !printed ? `${gave[0].toUpperCase() + gave.slice(1)} ${writeup} of ${total}`
        : `The paper's own answers confirm ${printed} of ${total} and ${gave} ${writeup} more`;
      const ours = total - printed - writeup;
      return `${who}; the other ${ours} ${ours === 1 ? "is" : "are"} our own solve. ${ours === 1 ? "It fits" : "They fit"} the crossings but ${ours === 1 ? "isn't" : "aren't"} confirmed.`;
    }
    return unverifiedWords(true);
  }

  // Every series says what it is. There is no default: a row with no chip reads
  // as a row we forgot to label, not as "the usual one", and the smoke test
  // fails on a series in the index with no entry here — that is what keeps this
  // table complete as papers are added.
  //
  // This text is prose for a human choosing what to attempt next, which is why
  // it lives here and not in tools/series.py with the machine-readable facts.
  // [what the chip says, why]. The label is not the series key: keys are
  // storage ("indysunday"), not English.
  // The why says what the series is known for, never a count or a puzzle
  // number: we hold part of each archive. tools/app_tables.py refuses one.
  export const SERIES_BADGE = {
    cryptic: ["guardian", `The Guardian's daily cryptic, Monday to Saturday, known for its
      named setters and their personalities: one day a gentle Vulcan, the next a
      Paul full of puns or a fiendish Enigmatist. It is the most liberal of the
      big dailies: themes, jokes and words hidden in the grid are common, and the rules bend for a
      good surface, so learning a setter's habits pays off.`],
    quiptic: ["quiptic", `Guardian Quiptic — the Guardian's puzzle for newcomers,
      published Mondays. The same kinds of clue as the daily cryptic, without the
      tricks: plain definitions, familiar words, standard indicators that are easy
      to spot, and few of the daily's themes or in-jokes.`],
    everyman: ["everyman", `Everyman — the Observer's Sunday cryptic, set under one
      house name. Known for consistency and strict fairness: classic clues with
      the definition at one end, smooth surfaces and no obscure words, which makes
      it a favourite step up from beginner puzzles to the dailies.`],
    independent: ["independent", `The Independent's daily cryptic, Monday to
      Saturday, known for its adventurous streak: themes and messages hidden in the
      grid turn up often. About as hard as the Guardian, with a regular team
      of named setters — Phi, Quince, Eccles, Hippogryph — so if you like one,
      their habits are worth learning.`],
    ipaper: ["i paper", `The i Paper's daily cryptic, Monday to Saturday, set by
      the Independent's former team of setters after that paper's cryptic ended.
      The same adventurous streak: themes and messages hidden in the grid turn up
      often, and it is about as hard.`],
    cyclops: ["cyclops", `Cyclops — Private Eye's cryptic, every two weeks, and the
      only one here that swears. The wordplay is strictly fair, but the clues read
      as jokes about whoever is in the news, so solving leans on the last two
      weeks' headlines as much as on the dictionary.`],
    nation: ["nation", `The Nation's weekly cryptic, the oldest in the United
      States: British-style clues with American spelling and a political
      magazine's sense of humour, by Frank W. Lewis and later Joshua Kosman and
      Henri Picciotto. The clues come from the magazine's own pages; the grid
      is rebuilt from them.`],
    metro: ["metro", `Metro's daily cryptic — the free London paper's commuter
      puzzle, on a small 13x13 grid and much easier than the big papers: short
      clues, everyday words, and a solve that fits a train ride. A good place to
      start if the Guardian's daily still feels impossible.`],
    globeandmail: ["globe & mail", `The Globe and Mail's daily cryptic — reprinted
      from the Times of London's smaller 13x13 puzzles rather than its 15x15 ones:
      neat, precise clues in the Times style, no obscure words, and a solve you
      can finish over a coffee.`],
    times: ["times", `The Times's daily cryptic, Monday to Saturday: the benchmark
      other papers are measured against. Setters are anonymous and the house
      style is strict and precise: exact definitions, sound grammar, nothing in
      poor taste and nothing unfair, with the odd less familiar word that the
      wordplay always pins down. The Times doesn't put its grid or answers
      online, so the grid here is rebuilt from the write-up on the “Times for the
      Times” blog, and the answers are that blog's.`],
    timesquick: ["times quick", `The Times Quick Cryptic, weekdays: a 13x13 grid made
      as a way in to the daily, with short clues, everyday words and the daily's
      standards of fairness. Grid rebuilt and answers taken from the “Times for
      the Times” blog. The newest ones are listed under the Globe and Mail, which
      reprints it.`],
    timesjumbo: ["times jumbo", `The Times Jumbo Cryptic, Saturdays: a big 23x23 grid
      with about sixty clues in the daily's precise style, for a long weekend
      solve and a test of stamina. Grid rebuilt and answers
      taken from the “Times for the Times” blog.`],
    sundaytimes: ["sunday times", `The Sunday Times cryptic — a separate paper with
      its own weekly puzzle. Unlike the daily its setters are named, and the
      clues are a little more playful and inventive while keeping the Times's
      fairness. Grid rebuilt and answers taken from the “Times for the Times”
      blog.`],
    timesclub: ["times club", `The Times Crossword Club's Monthly Special: a
      15x15 cryptic made for club members, tougher than the daily, with rarer
      words and longer, more intricate wordplay that still plays fair. Grid
      rebuilt and answers taken from the “Times for the Times” blog.`],
    tls: ["TLS", `The Times Literary Supplement's weekly crossword, by named
      setters: a cryptic steeped in books, with authors, characters and
      quotations in the answers and clues that reward a well-read solver.
      Grid rebuilt and answers taken from the “Times for the Times” blog.`],
    mephisto: ["mephisto", `The Sunday Times Mephisto: the Times's hardest
      cryptic, on a 12x12 barred grid where thick bars end the answers instead
      of black squares, and every cell holds a letter. Its answers are the rare
      and old words of the Chambers dictionary, so each clue's wordplay has to
      spell out a word you may never have met, letter by letter. Setters are
      named. The bars are rebuilt and the answers taken from the “Times for the
      Times” blog.`],
    azed: ["azed", `The Observer's Azed: a barred puzzle on a 12x12 grid
      where thick bars end the answers instead of black squares and every cell
      holds a letter, all set by one man under the name Azed. Its answers come
      from the Chambers dictionary, rare and old words among them, and its
      clues are famously sound: the wordplay always spells the word out
      fairly. The bars are rebuilt and the answers taken from fifteensquared.`],
    genius: ["genius", `The Guardian's Genius: a monthly prize puzzle on an
      ordinary blocked grid, but every one has a trick its preamble explains,
      such as answers left undefined, letters dropped from the clues or a
      theme the solver must find. Its setters are the paper's hardest. The
      clues and grid come from the Guardian's printable copy, the answers
      from fifteensquared.`],
    listener: ["listener", `The Listener crossword, the oldest of the thematic
      puzzles: a barred grid with a preamble that sets a trick, printed first by
      the BBC's magazine it is named for and, since that closed, by the Times
      on Saturdays. The
      earliest ones are general-knowledge puzzles rather than cryptics. Grid,
      bars and answers come from the Listener Team's archive at
      listenercrossword.com, and only puzzles whose answers go into the grid
      unchanged are here.`],
    canberra: ["canberra times", `The Canberra Times's daily cryptic, which
      reprinted the London Times's puzzle, so these are older Times cryptics as
      Australians solved them. Clues and grid are read off
      the newspaper's page scans in the National Library of Australia's Trove
      archive; the answers are worked out here.`],
    ftcryptic: ["FT", `The Financial Times cryptic, Monday to Saturday, from a
      stable of named setters — Io, Mudd, Julius, Jason — many of them familiar
      from other papers under other names (Mudd is the Guardian's Paul). Pitched
      about where the Guardian is, with witty surfaces and the odd financial
      theme. The FT doesn't put its grid online, so the grid here is rebuilt from
      the fifteensquared blog's write-up, and the answers are that blog's.`],
    telegraph: ["telegraph", `The Daily Telegraph's back-page cryptic, Monday to
      Saturday, known for smooth, approachable clues and a steady difficulty:
      setters are not named, and many solvers learn on it. The Telegraph keeps
      its archive behind a paywall, so the grid here is rebuilt from the
      write-up on the Big Dave blog, and the answers are that blog's.`],
    toughie: ["toughie", `The Telegraph Toughie, weekdays: the paper's harder
      puzzle, from named setters such as Elgar and Dada, with more obscure words,
      bolder wordplay and long, intricate clues; Elgar's are among the hardest in
      any daily paper. Grid rebuilt and answers taken from the Big Dave blog.`],
    sundaytel: ["sunday telegraph", `The Sunday Telegraph cryptic — a separate paper's
      weekly puzzle in the back-pager's smooth, approachable style, and about as
      hard. Grid rebuilt and answers taken from the Big Dave blog.`],
    sundaytough: ["sunday toughie", `The Sunday Telegraph's Toughie, weekly: a
      harder Sunday puzzle from a small team of named setters, with the
      weekday Toughie's bolder wordplay. Grid rebuilt and answers taken from the
      Big Dave blog.`],
    indysunday: ["indy sunday", `The Independent on Sunday's cryptic, with its own
      weekly numbering: the daily's setters and its adventurous style, themes and
      hidden grid messages included, and about as hard.`],
    beelzebub: ["beelzebub", `The Independent on Sunday's Beelzebub: a barred
      12x12 puzzle where thick bars end the answers instead of black squares,
      with its own run of numbers beside the paper's Prize cryptic. Read from
      the printed pages.`],
    iosconcise: ["ios concise", `The Independent on Sunday's Concise: a straight
      puzzle of plain definitions, not a cryptic. Read from the printed pages.`],
    book: ["book", `Puzzles from printed crossword books, most of them now
      out of print. Each is named by its book and its number in that book,
      and dated by the year the book came out. Books print their solutions
      only as pictures of filled grids, so the answers here are our own solve.`],
  };


  export function seriesBadge(p) {
    return seriesChip(p.series || "cryptic", p.setter);
  }

  // The pill for one series key. The picker rows and the notify list both name
  // papers, and a paper a solver has learnt to recognise in one of them has to
  // look the same in the other.
  //
  // A setter, when the puzzle has one, is the chip's second segment:
  // [GUARDIAN | Dice]. A paper that prints no setter gets the plain chip, so
  // nothing in the row reads as missing. The "set by" is for screen readers
  // only; sighted readers get the divider. A setter who is the paper's own
  // name (Everyman by Everyman) would just say it twice, so is left off.
  export function seriesChip(series, setter) {
    const badge = SERIES_BADGE[series];
    if (!badge) return "";  // guarded by the smoke test; never the normal path
    if (!setter || setter.toLowerCase() === badge[0].toLowerCase()) {
      return `<span class="badge series" title="${badge[1]}">${badge[0]}</span>`;
    }
    return `<span class="badge series has-setter" title="${badge[1]}"><span class="series-name">${badge[0]}</span>`
      + `<span class="series-setter"><span class="sr-only">, set by </span>${esc(setter)}</span></span>`;
  }
  // The puzzle heading's name and date. A date-keyed paper (the Canberra
  // Times) prints no number, so the file's name already holds the day
  // ("Canberra Times cryptic crossword, Monday 6 January 1992 (English
  // cryptic)") and the heading appended it a second time. Where the name
  // carries the puzzle's own day, take it out of the name and show it once,
  // short, after the " · ": "Canberra Times cryptic crossword (English
  // cryptic) · Mon 6 Jan 1992". Any other name keeps the day in full.
  export function headingParts(name, p) {
    const when = puzzleDate(p);
    const full = when.day ? when.day + " " + when.words : when.words;
    if (!when.iso || p.year !== undefined) return { name, date: full };
    const t = new Date(p.date);
    const [y, m, d] = [t.getUTCFullYear(), t.getUTCMonth(), t.getUTCDate()];
    const re = new RegExp(`,?\\s*(?:(?:${WEEKDAYS.join("|")}),?\\s+)?${d} ${MONTHS[m]} ${y}`, "i");
    if (!re.test(name)) return { name, date: full };
    return { name: name.replace(re, "").replace(/\s+/g, " ").trim(),
             date: when.short + " " + when.shortWords };
  }
