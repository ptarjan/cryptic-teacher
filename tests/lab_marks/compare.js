// stdin: a line a puzzle {id, kind, old, new}; argv: small tree. Runs the app's own functions on both copies.
const fs = require("fs"), path = require("path"), readline = require("readline");
const root = process.argv[2];
const src = require(path.join(root, "tools/app_src.js")).read(root);
const end = src.lastIndexOf("})();");
const names = "S buildModel placedFragments blogAnn carrierNote unverifiedNote unverifiedWords annOf holderOf entryId entryCells enumBreaks clueText wholeWord cpToIdx treeIndicatorAts clueAnswer ENUM_SEPS";
const patched = path.join(root, "app-exposed.js");
fs.writeFileSync(patched, src.slice(0, end) + `window.__t = { ${names.split(" ").join(", ")} };\n` + src.slice(end));
global.CTQuotes = global.CTQuotes || require(path.join(root, "quotes.js"));
const log = console.log; 
require(path.join(root, "tools/fake_dom.js")).boot({ appPath: patched });
const t = global.window.__t, S = t.S;
const N = {}, bump = (k, n = 1) => { N[k] = (N[k] || 0) + n; };
const diffs = {}; const diff = (k, line) => { bump("DIFF " + k); (diffs[k] = diffs[k] || []).push(line); };
const cp = (s, i) => [...s.slice(0, i)].length;
const sorted = (v) => Array.isArray(v) ? v.map(sorted) : v && typeof v === "object" ? Object.fromEntries(Object.keys(v).sort().map((k) => [k, sorted(v[k])])) : v;
const J = (v) => JSON.stringify(sorted(v));
function open(p, kind) { S.P = p; S.meta = { solutionsUnofficial: kind, tags: [] }; t.buildModel(); }
function read(p, kind) {
  open(p, kind);
  return { note: t.unverifiedNote(S.meta, p), ents: S.entries.map((e) => {
    const h = t.holderOf(e), ann = t.annOf(e);
    return { e, h, ann, frags: ann ? t.placedFragments(e) : [], text: t.clueText(e) };
  }) };
}
readline.createInterface({ input: process.stdin }).on("line", (line) => {
  const { id, kind, old, new: nu } = JSON.parse(line);
  bump("puzzles");
  try {
    const a = read(old, kind);
    const b = read(nu, kind);
    // the sentence
    bump(a.note ? "sentences compared" : "puzzles with no sentence, compared");
    if (a.note !== (nu.solveNote || "")) diff("sentence", `${id}: app ${JSON.stringify(a.note)} shipped ${JSON.stringify(nu.solveNote || "")} kind ${kind}`);
    if (a.note !== b.note) diff("app's sentence moved", id);
    bump("sentence kind " + kind);
    // today's app on the new file
    a.ents.forEach((x, k) => {
      const y = b.ents[k], who = `${id} ${t.entryId(x.e)}`;
      bump("entries");
      if (J(x.ann) !== J(y.ann)) diff("annotation the app makes moved", who);
      if (J(x.frags) !== J(y.frags)) diff("placed fragments moved", who);
    });
    // blog clues: on the entries that carry the facts
    for (const { e, h, ann, frags, text } of a.ents) {
      const who = `${id} ${t.entryId(e)}`;
      const quoted = !!ann && ann.wordplayClue != null;
      if (e.blog && !e.annotation) {
        const own = nu.entries.find((x) => t.entryId(x) === t.entryId(e)).blog;
        bump("blog clues");
        if (h !== e) bump("blog clues on a later light (the app shows the leader's)");
        const made = t.blogAnn(e);
        (made.blocks || []).forEach((bl, k) => {
          bump("blog blocks compared");
          if (bl.note) bump("carrier notes the app writes");
          if ((own.blocks[k].note || "") !== (bl.note || "")) diff("carrier note", `${who}: app ${JSON.stringify(bl.note)} shipped ${JSON.stringify(own.blocks[k].note)}`);
        });
        (made.definitions || []).forEach((d) => { bump(typeof d.at === "number" ? "blog definitions with a stored place" : "blog definitions WITHOUT a place"); });
        const n = (e.blog.indicators || []).length;
        if (!n !== !own.markAt) diff("markAt present", who);
        if (n && h === e && !quoted) {
          const at = [];
          frags.filter((f) => f.kind === "ind").forEach((f) => { at[f.unit] = cp(text, f.i); });
          bump("blog clues with marks compared"); bump("blog indicators compared", n);
          for (let i = 0; i < n; i++) {
            const got = own.markAt.indicators[i], want = at[i] === undefined ? -1 : at[i];
            if (got === -1) bump("blog indicators placed nowhere");
            if (got !== want) diff("blog markAt", `${who}: ${JSON.stringify(e.blog.indicators[i].text)} app ${want} shipped ${got} | ${text}`);
          }
        } else if (n) bump("blog clues with marks the app never lights");
      }
      // our own hints, for 5b
      if (ann && !ann.fromBlog && h === e && !quoted) {
        const inds = ann.indicators || [], links = ann.linkWords || [];
        if (!inds.length && !links.length) continue;
        if (!ann.markAt) { diff("ours: no markAt", `${who} inds ${inds.length} links ${links.length} wordplay ${!!ann.wordplay}`); continue; }
        bump("our clues with marks compared"); bump("our indicators and link words compared", inds.length + links.length);
        const at = { ind: [], link: [] }; let li = 0;
        frags.forEach((f) => { if (f.kind === "ind") at.ind[f.unit] = cp(text, f.i); });
        const lk = frags.filter((f) => f.kind === "link").map((f) => cp(text, f.i));
        const m = ann.markAt;
        inds.forEach((x, k) => { if (at.ind[k] !== (m.indicators || [])[k]) diff("ours: indicator", `${who} ${x.text}: app ${at.ind[k]} shipped ${(m.indicators || [])[k]} | ${text}`); });
        if (JSON.stringify(lk) !== JSON.stringify(m.linkWords || [])) diff("ours: link words", `${who}: app ${lk} shipped ${m.linkWords} | ${text}`);
      }
    }
    // separators against enumBreaks, on every entry
    for (const { e } of a.ents) {
      const cells = e.offGrid ? 0 : t.entryCells(e).length;
      const br = t.enumBreaks(e.clue.enumeration, cells) || {};
      const inside = {}, outside = [];
      (e.clue.separators || []).forEach((s) => { if (s.at > 0 && s.at < cells) inside[s.at] = (t.ENUM_SEPS[s.mark] || "?" + s.mark); else outside.push(s.at); });
      const brk = Object.fromEntries(Object.entries(br).filter(([k]) => +k > 0 && +k < cells));
      const has = Object.keys(brk).length, sep = Object.keys(inside).length;
      const linked = (e.group || []).length > 1 ? "linked" : "single";
      const why = !has && sep ? (e.clue.enumeration ? " (enumeration does not add up or is worded)" : " (no enumeration)") : "";
      const c = !has && !sep ? "neither" : J(brk) === J(inside) ? "same" : !sep ? "only enumBreaks" : !has ? "only separators" + why
        : J(Object.keys(brk).sort()) === J(Object.keys(inside).sort()) ? "same places, other mark" : "other places";
      bump(`sep ${c}, ${linked}`);
      if (outside.length) bump("sep entries with a separator outside the light");
      if (c !== "neither" && c !== "same") { const key = `sep ${c}, ${linked}`; (diffs[key] = diffs[key] || []).push(`${id} ${t.entryId(e)} cells ${cells} enum ${JSON.stringify(e.clue.enumeration)} seps ${JSON.stringify(e.clue.separators)}`); }
    }
  } catch (err) { diff("CRASH", `${id}: ${err.stack.split("\n").slice(0, 3).join(" ")}`); }
}).on("close", () => {
  for (const k of Object.keys(N).sort()) log(`COUNT\t${k}\t${N[k]}`);
  for (const k of Object.keys(diffs).sort()) diffs[k].slice(0, k.startsWith("sep ") ? 4 : 40).forEach((l) => log(`LIST\t${k}\t${l}`));
  process.exit(0);
});
