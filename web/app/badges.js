// The badges and headings a puzzle is listed under.
import { esc, MONTHS, puzzleDate, WEEKDAYS } from "./text.js";
import { INDEX } from "./ids.js";

  // ---------- picker ----------
  // tools/difficulty.py rates a puzzle against the rest of the collection, not in the abstract, and the tooltip
  // has to say so. The badge opens the band's page under /difficulty/ (pickerRow).
  export function difficultyBadge(p) {
    const d = p.difficulty;
    // A hinted puzzle with no band says why there (tools/puzzle_style.py UNRATED), as unrated_badge() in
    // tools/page_badges.py does.
    if (!d) {
      const [label, said] = (INDEX.unrated || {})[p.unrated] || [];
      return label ? `<span class="badge auto unrated" title="${esc(said)}">not rated: ${esc(label)}</span>` : "";
    }
    const pct = d.percentile === null || d.percentile === undefined ? "" :
      ` — harder than ${d.percentile}% of rated puzzles here`;
    const basis = (d.basis || []).join(", ");
    // The index carries the interquartile NITCH of each band's rated puzzles per series, only for bands with
    // enough.
    const nitch = ((INDEX.snitchRanges || {})[p.series] || {})[d.band];
    const snitch = nitch ? ` ${d.band} puzzles in this series typically score SNITCH ${nitch.q1}–${nitch.q3}.` : "";
    return bandPill(d.band, d.band.toLowerCase() + pct + ". Based on " + basis
      + ", compared with the other puzzles on this site." + snitch
      + " Tap the badge for the puzzles with this rating.");
  }
  // A rating label: a difficulty band (kind "diff") or an enjoyment word ("joy"). tools/page_badges.py
  // rating_badge() draws the same pill on the archive pages, and web/shared.css gives each label its colour. A
  // span, because it sits inside the picker's row button.
  function ratingBadge(kind, word, title) {
    const w = esc(String(word).toLowerCase());
    return `<span class="badge ${kind} ${kind}-${w}"${title ? ` title="${esc(title)}"` : ""}>${w}</span>`;
  }
  const bandPill = (band, title) => ratingBadge("diff", band, title);

  // How much solvers enjoyed it, in their own words (tools/enjoyment.py): the index's `joy`, which only a puzzle
  // they said enough about has. tools/page_badges.py joy_badge() draws the same pill. The keys are in the menu's
  // order.
  export const JOY = { loved: "much more than most", liked: "more than most", average: "about as much as most", mixed: "less than most" };
  export function joyBadge(p) {
    if (!JOY[p.joy]) return "";
    return ratingBadge("joy", p.joy, `Solvers enjoyed this ${JOY[p.joy]} rated puzzles, going by what they said about it online. Tap the badge for the puzzles with this rating.`);
  }

  // A puzzle nobody rated, whose setter's other puzzles solvers mostly loved or liked: the index's `setterFans`
  // [loved or liked, rated] (tools/enjoyment.py setter_fans). tools/page_badges.py setter_fans_said() says the
  // same words.
  export function setterFansBadge(p) {
    if (p.joy || !p.setterFans) return "";
    const [liked, rated] = p.setterFans;
    return `<span class="badge setter-fans" title="${esc(`Nobody has rated this puzzle. Solvers loved or liked ${liked} of the ${rated} puzzles by this setter that they rated. That is a forecast from who set it, not a rating.`)}">setter usually liked</span>`;
  }

  // What is unusual about a puzzle (pangram, barred grid, special rules…), from tools/puzzle_tags.py. Labels and
  // blurbs come from the index. The space between two is where a line of them breaks on a phone.
  export function tagBadges(p) {
    const info = INDEX.tags || {};
    return (p.tags || []).filter((k) => info[k]).map((k) =>
      `<span class="badge feature" title="${esc(info[k].blurb)}">${esc(info[k].label)}</span>`).join(" ");
  }
  // A tag includes the weaker one it `implies`: a double pangram is a pangram.
  // tools/puzzle_tags.has_tag is the same test, which /showcase/ picks by.
  export function hasTag(p, t) {
    const info = INDEX.tags || {};
    return (p.tags || []).some((k) => k === t || (info[k] && info[k].implies === t));
  }
  // Only the exception is badged: the default list is mostly annotated puzzles, so "full hints" on every row would
  // say nothing. The archive pages (tools/page_lists.py hub_row) badge both, because they list every puzzle.
  //
  // `blog` names the blog whose write-up some clues' hints are read off (has_blog_hints in tools/shims.py, the
  // index's `blog`).
  //
  // What the site has for a puzzle, decided here and nowhere else: "hints" of ours, a "blog"'s, "answers" to check and
  // reveal with no hints, or "none" of these. `checkable`: canCheck() of the open puzzle, rowCheckable() of a listed one.
  export const puzzleHas = (annotated, blog, checkable) => (annotated ? "hints" : blog ? "blog" : checkable ? "answers" : "none");
  // canCheck() as a row says it: `unsourced` is a puzzle whose only blanks are clues we do not hold (unheld in entry.js).
  export const rowCheckable = (p) => !!(p.hasSolutions || p.unsourced);
  export function hintsBadge(has, blog) {
    if (has === "hints") return "";
    if (has === "none") return `<span class="badge auto" title="We don't have the answers to this puzzle yet, so there are no hints, and nothing to check your letters against or reveal">no answers yet</span>`;
    if (has === "blog") return `<span class="badge auto blog" title="We haven't written our own hints for this puzzle yet. Its hints come from the ${esc(blog)} write-up: the definitions, clue types and pieces it marked, with some of what it left out worked out from the letters. Each clue links to the full explanation there, and a clue it marked nothing on has no hints yet.">hints via ${esc(blog)}</span>`;
    return `<span class="badge auto" title="No hints for this puzzle yet: you can check your letters and reveal answers, but nothing is explained">answers only</span>`;
  }

  // The same neutral colour as the hints badge on purpose: both say what this site has for the puzzle, and
  // web/shared.css has one colour per axis, not per badge.
  //
  // solutionsUnofficial says which kind of unverified: true (an older puzzle whose printed solution we haven't
  // found), "prize" (a recent puzzle whose paper prints its key later) or "few" (one or two answers ours beside a
  // printed rest); see tools/provenance.py unverified(). unverifiedNote below and unverified_note in
  // tools/page_puzzle.py must say the same.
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
  // The same, as a line under the puzzle's title, because a hover title is invisible on a phone. The counts are
  // the shim's (tools/provenance.py shim_facts): printedAnswers the paper's own, writeupAnswers and writeupFrom a
  // write-up's, each counted apart.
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

  // INDEX.series is {key: {name, blurb}}, from tools/series.py and tools/data/series_blurbs.json. A series this
  // index does not describe (one older than the app) shows its key.
  export const seriesName = (series) => ((INDEX.series || {})[series] || {}).name || series;
  // Every series that can be named, in the table's order; the papers of an index with no table.
  export const seriesKeys = () => Object.keys(INDEX.series || INDEX.papers || {});

  export function seriesBadge(p) {
    return seriesChip(p.series || "cryptic", p.setter);
  }

  // The pill for one series key, the same in the picker rows and the notify list.
  //
  // A setter, when the puzzle has one, is the chip's second segment: [GUARDIAN | Dice]. The "set by" is for screen
  // readers only. A setter who is the paper's own name (Everyman by Everyman) is left off.
  export function seriesChip(series, setter) {
    const name = seriesName(series), blurb = ((INDEX.series || {})[series] || {}).blurb;
    const title = blurb ? ` title="${esc(blurb)}"` : "";
    if (!setter || setter.toLowerCase() === name.toLowerCase()) {
      return `<span class="badge series"${title}>${esc(name)}</span>`;
    }
    return `<span class="badge series has-setter"${title}><span class="series-name">${esc(name)}</span>`
      + `<span class="series-setter"><span class="sr-only">, set by </span>${esc(setter)}</span></span>`;
  }
  // The puzzle heading's name and date. A date-keyed paper's name already holds the day ("Canberra Times cryptic
  // crossword, Monday 6 January 1992 (English cryptic)"), so it is taken out and shown once, short, as the date:
  // "Mon 6 Jan 1992". Any other name keeps the day in full.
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
