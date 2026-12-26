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

  // Every series says what it is: INDEX.series, {key: {name, blurb}}, from tools/series.py and
  // tools/data/series_blurbs.json. The name is not the key: keys are storage ("indysunday"), not
  // English. There is no default: a row with no chip reads as a row we forgot to label, so a
  // series this index does not describe (one older than the app) shows its key.
  export const seriesName = (series) => ((INDEX.series || {})[series] || {}).name || series;
  // Every series that can be named, in the table's order; the papers of an index with no table.
  export const seriesKeys = () => Object.keys(INDEX.series || INDEX.papers || {});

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
    const name = seriesName(series), blurb = ((INDEX.series || {})[series] || {}).blurb;
    const title = blurb ? ` title="${esc(blurb)}"` : "";
    if (!setter || setter.toLowerCase() === name.toLowerCase()) {
      return `<span class="badge series"${title}>${esc(name)}</span>`;
    }
    return `<span class="badge series has-setter"${title}><span class="series-name">${esc(name)}</span>`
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
