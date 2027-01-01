/* A light with a plain clue of its own that also starts a linked answer (alsoLeads, and no `group` on the light).

     node tests/test_plain_clue_leader.js

   Both clues are listed under the light. The plain one is that light and no more; the linked one is its whole run of
   lights, to light up, type, reveal, price and count. A light whose own clue is itself linked keeps the older way: each
   clue picked off the list is worked on at the light alone. */
"use strict";
const { app, element } = require("./_app.js");
const { main, plain: check } = require("./_check.js");
const FIXTURE = require("./fixtures/plain-clue-leader.json");

main(async () => {
  const { S } = await app("state"), { buildModel } = await app("model"), { renderClues } = await app("clues");
  const select = await app("select"), { entryId, entryKey, squareOf, partOf, legsByClue, buildLeaderOf, expandEntries } = await app("entry");
  const { checkSolvedEntries, entryCells, gridDone, groupSolved, isEntrySolved, noHintsSolve } = await app("check");
  const { clueLetters, chargeLetter, letterTargets } = await app("ledger"), { patternHTML } = await app("guess");
  const { hintsCharged } = await app("score"), { showHint, isShown } = await app("steps"), { panelView } = await app("panelview");
  const { ladderFor } = await app("ladder");
  const open = (puz) => {
    S.P = JSON.parse(JSON.stringify(puz));
    S.meta = { id: puz.id };
    Object.assign(S, { pick: null, leadPick: null, cur: { x: 0, y: 0, dir: "across" } });
    buildModel();
    ["across", "down", "offgrid"].forEach((d) => { element("clues-" + d).children = []; });
    renderClues();
  };
  // Picking a row redraws the whole page, which this bare one has not got; the cursor and the pick are set before that.
  const pick = (id) => { try { select.selectEntry(S.byId[id], true); } catch (err) { console.log("redraw skipped: " + err.message); } };
  const here = () => `${S.cur.x},${S.cur.y}`;
  const squares = (e) => entryCells(e).map((c) => `${c.x},${c.y}`).join(" ");
  const type = (word) => [...word].forEach((ch) => {
    S.cells[S.cur.y][S.cur.x].letter = ch;
    checkSolvedEntries();
    select.advanceToGap(false);
  });

  open(FIXTURE);
  const LINKED = "1-across~2", RUN = "0,0 1,0 2,0 4,0 4,1 4,2 2,2 2,3 2,4";
  const rows = element("clues-across").children.map((li) => li.id).join();
  check(rows === "clue-1-across,clue-1-across~2,clue-3-across", "both clues are listed, the plain one first: " + rows);
  const plain = S.byId["1-across"], linked = S.byId[LINKED];
  check(entryKey(plain) === "1-across" && entryKey(S.byId["2-down"]) === LINKED && entryKey(S.byId["3-down"]) === LINKED,
    "the other lights continue the linked clue, and the plain clue is its own");
  const total = S.entries.filter((e) => !S.leaderOf[entryId(e)]).length;
  check(total === 4, "five lights and two clues on one are four clues: " + total);
  check(linked.solution === "SPATULATE" && linked.length === 9 && squares(linked) === RUN, "the linked clue is its whole run: " + squares(linked));
  check(squareOf(linked, 5) === "4,2" && partOf(linked, 5) === "L", "and its letters fall in its lights' squares");

  pick("1-across");
  check(select.gridEntry() === plain && !select.cellInEntry(4, 0, plain), "the plain clue takes the one light");
  pick(LINKED);
  check(select.gridEntry() === linked && RUN.split(" ").every((s) => select.cellInEntry(...s.split(",").map(Number), linked)),
    "the linked clue takes every light of its run");
  check((patternHTML(linked).match(/data-i=/g) || []).length === 9, "the letter strip has all its squares");
  const counted = linked.clue.enumeration, strip = (said) => { linked.clue.enumeration = said; return patternHTML(linked); };
  check(strip("6,-3") === strip("6,3") && strip("6,-3").includes("brk-space"), "a dash after a comma, (6,-3), is one word break");
  check(!strip("6--3").includes("brk-"), "any other doubled mark draws none");
  linked.clue.enumeration = counted;

  type("SPA");
  check(isEntrySolved(plain) && noHintsSolve(plain), "its letters in, the plain clue is solved");
  check(!isEntrySolved(linked) && !groupSolved(linked), "and the linked one is not");
  check(here() === "4,0" && select.gridEntry() === linked, "typing runs on into the next light: " + here());
  type("TUL");
  check(here() === "2,2" && S.cur.dir === "down" && select.gridEntry() === linked, "and the one after, facing along it: " + here() + " " + S.cur.dir);
  select.moveInEntry(-1);
  check(here() === "4,2", "a step back returns to the light before: " + here());
  check(letterTargets(linked).join() === "6,7,8", "only its empty squares are for sale: " + letterTargets(linked));

  // A hint is the clue's own, and a letter counts once though its light is listed too.
  showHint(linked, "definition");
  check(isShown(linked, "definition") && !isShown(plain, "definition"), "a hint on one clue is not on the other");
  check(isShown(S.byId["3-down"], "definition"), "the lights of the run share it");
  chargeLetter(squareOf(linked, 7));
  check(clueLetters(linked) === 1 && clueLetters(plain) === 0, "a revealed letter is charged once: " + clueLetters(linked));
  const view = panelView(linked, ladderFor(linked), null);
  check(!view.solved && !view.finished, "the panel still works on it");

  pick(LINKED);
  check(here() === "2,2", "picked again, it opens at the first gap of the run: " + here());
  type("ATE");
  check(isEntrySolved(linked) && groupSolved(linked) && !noHintsSolve(linked), "the last light solves it, with its hints counted");
  check(hintsCharged(plain) === 0 && noHintsSolve(plain), "none of them against the plain clue");
  check(!gridDone(), "the rest of the grid is still to do");
  ["3-across", "1-down"].forEach((id) => entryCells(S.byId[id]).forEach((c, i) => { c.letter = S.byId[id].solution[i]; }));
  check(gridDone(), "and then the grid is done");

  const all = expandEntries(FIXTURE.entries), legs = legsByClue(all, buildLeaderOf(all));
  check(Object.keys(legs).length === 4 && legs[LINKED].length === 1, "the stats page counts the same four clues");

  // An answer that comes back to its first light leaves that light's own clue alone.
  const again = JSON.parse(JSON.stringify(FIXTURE));
  again.entries[0].alsoLeads[0].group.push("1-across");
  open(again);
  check(entryKey(S.byId["1-across"]) === "1-across" && S.byId[LINKED].length === 12, "a repeated first light keeps its clue");

  // An answer may read one of its lights from the far end (`backwards`), the grid and the plain clue as they were.
  const turned = JSON.parse(JSON.stringify(FIXTURE));
  turned.entries[0].alsoLeads[0].backwards = ["1-across"];
  open(turned);
  check(S.byId[LINKED].solution === "APSTULATE" && squares(S.byId[LINKED]).startsWith("2,0 1,0 0,0 4,0"),
    "a light read backwards runs from its far end: " + S.byId[LINKED].solution + " " + squares(S.byId[LINKED]));
  check(S.byId["1-across"].solution === "SPA" && squares(S.byId["1-across"]) === "0,0 1,0 2,0", "and its own clue reads it forward");

  // A light whose own clue is linked: as before.
  const shared = JSON.parse(JSON.stringify(FIXTURE));
  shared.entries[0].group = ["1-across", "2-down"];
  shared.entries[0].alsoLeads[0].group = ["1-across", "3-down"];
  open(shared);
  const second = S.byId[LINKED];
  check(!second.whole && second.length === 3 && second.solution === "SPA", "a shared head's further clue is worked on at the light");
  pick(LINKED);
  check(select.gridEntry() === second && !select.cellInEntry(2, 2, second), "and takes that light alone");
  check(S.legs[LINKED].map(entryId).join() === "1-across~2,3-down", "its lights are priced together: " + S.legs[LINKED].map(entryId));
});
