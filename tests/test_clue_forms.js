// Clues set as one running text or as verse (runningClues, clue.breaks), and what is printed beside the grid (figures).
"use strict";
const { app, element } = require("./_app.js");
const { main, plain: check } = require("./_check.js");

const light = (number, direction, x, y, clue) => ({ number, direction, position: { x, y }, length: 3, clue });
const PUZZLE = { id: "test-1", dimensions: { rows: 3, cols: 3 }, runningClues: true,
  clueGroups: [{ lights: ["1-down", "1-across", "3-across"] }],
  entries: [light(1, "across", 0, 0, { text: "Sat by the lake", enumeration: "3", breaks: [6] }),
            light(3, "across", 0, 2, { text: "all alone" }),
            light(1, "down", 0, 0, { text: "The owl", enumeration: "3", breaks: [7, 7] })],
  figures: [{ kind: "code", name: "CODE", edges: { left: ["A", "B"] }, rows: [["P", ""], ["", "Z"]] },
            { kind: "piece", rows: [["", "-"], ["", "7"]] }] };

main(async () => {
  const { S } = await app("state"), { buildModel } = await app("model"), { renderClues, refreshClues } = await app("clues");
  const { passageHTML, preambleHTML, stepsHTML } = await app("text");
  const { markUp, plainClueHTML } = await app("marks"), { figureKeys, preambleFigures, renderFigures } = await app("figures");
  const open = (puz) => {
    S.P = JSON.parse(JSON.stringify(puz));
    S.meta = { id: puz.id };
    buildModel();
    ["across", "down", "offgrid"].forEach((d) => { element("clues-" + d).children = []; });
    renderClues();
    renderFigures();
  };
  const rows = () => element("clues-across").children;

  check(markUp("The cat sat", [], [], false, [3, 7]) === "The<br>cat<br>sat", "a line break stands in place of the space");
  check(markUp("The cat sat", [{ i: 4, len: 7, cls: "def" }], [], false, [7])
    === 'The <mark class="def">cat</mark><mark class="def"><br>sat</mark>', "a mark runs on over it");
  check(/^a<br>b<span.*\(3\)/.test(plainClueHTML({ clue: { text: "a b", enumeration: "3", breaks: [1, 3] } })),
    "the count stays on the last line");

  open(PUZZLE);
  check(rows().map((li) => li.id).join() === "clue-1-down,clue-1-across,clue-3-across", "running clues are one list in the page's order");
  check(element("clues-down-section").classList.contains("hidden") && element("clues-across-section").classList.contains("running"),
    "with no second column");
  check(element("clues-across-h").textContent === "Clues", "a page with no heading heads them Clues");
  check(/<br><br>$/.test(rows()[0].innerHTML) && !/<br>$/.test(rows()[1].innerHTML),
    "a clue that ends its line breaks after it, twice for an empty line");
  open({ ...PUZZLE, clueGroups: undefined });
  check(rows().map((li) => li.id).join() === "clue-1-across,clue-3-across,clue-1-down", "with no order told, by number");
  open({ ...PUZZLE, runningClues: undefined });
  check(!element("clues-across-section").classList.contains("running") && !/<br>$/.test(rows()[0].innerHTML), "a plain list is as ever");

  const [one, ...others] = PUZZLE.entries;
  open({ ...PUZZLE, entries: [{ ...one, alsoClued: [{ text: "Fish & chips" }] }, ...others] });
  refreshClues();
  const said = (id) => element("clue-" + id).querySelector(".clue-text").innerHTML;
  check(/Fish &amp; chips$/.test(said("1-across~2")) && !/Fish/.test(said("1-across") + said("3-across")),
    "a light's further clue has a row of its own");
  check(preambleHTML({ preamble: "On <4> bells: ring.", preambleTable: { after: "bells:", rows: [["1 2", "3"], ["2 1"]] } })
    === "On &lt;4&gt; bells:<table><tr><td>1 2</td><td>3</td></tr><tr><td>2 1</td></tr></table>ring.",
    "a table stands under its words of the preamble");
  check(/^Key:<table class="boxed"><tr><td>P</.test(preambleHTML({ preamble: "Key: go", preambleTable: { after: "Key:", boxed: true, rows: [["P"], ["Q"]] } })),
    "a table the page rules in boxes says so");
  check(stepsHTML({ list: ["Court.", "**1 <Back>."], marks: { "**": "Two transposed" }, notes: [{ steps: [1, 2], text: "_Salt_!" }] })
    === '<ol class="steps"><li>Court.</li><li>**1 &lt;Back&gt;.</li></ol><div>** Two transposed</div><div>1, 2. <i>Salt</i>!</div>',
    "the steps a page's clues are, with the footnote and the notes");
  check(passageHTML([{ text: "5;8\u2605<4", underlined: [{ at: 1, length: 2 }, { at: 3, length: 2 }] }, { text: "46" }])
    === '<div class="passage"><div>5<u>;8</u><u>\u2605&lt;</u>4</div><div>46</div></div>', "a passage underlines the portions that are its clues");
  check(stepsHTML({ list: ["Court.", "1A.", "Court."], table: false, numbers: { 1: 9, 3: 1 } })
    === '<ol class="steps"><li value="9">Court.</li><li value="2">1A.</li><li value="1">Court.</li></ol>',
    "a step under an odd printed number shows it, and the next goes back to its own");
  check(preambleHTML({ preamble: "Title: \u2013 \u2013  \u2013 \u2013" }) === "Title: \u2013 \u2013\u00a0 \u2013 \u2013", "a wide gap between dashes to write on is kept");
  check(preambleHTML({ preamble: "A & B" }) === "A &amp; B" && preambleHTML({}) === "", "a preamble with none is as printed");
  open(PUZZLE);

  // A label printed across both clue columns.
  const lit = (id) => element(id).classList;
  const heads = [{ heading: "ACROSS", lights: ["1-across", "3-across"] }, { heading: "DOWN", lights: ["1-down"] }];
  const labelled = (clueGroups) => { element("clues-both").children = []; open({ ...PUZZLE, runningClues: undefined, clueGroups }); };
  labelled([...heads, { heading: "Anag. 21", across: true }]);
  check(!lit("both-section").contains("hidden") && !lit("both-section").contains("above") && element("clues-both-h").textContent === "Anag. 21"
    && !element("clues-both").children.length, "a label across both columns stands below the lists, over no clue");
  check(rows().length === 2 && element("clues-down").children.length === 1 && element("clues-down-h").textContent === "DOWN",
    "which are as without it");
  labelled([{ heading: "Anag. 21", across: true, lights: ["1-down"] }, heads[0]]);
  check(lit("both-section").contains("above") && element("clues-both").children.map((li) => li.id).join() === "clue-1-down" && rows().length === 2,
    "or above them, with the clue printed under it");
  open(PUZZLE);
  check(lit("both-section").contains("hidden"), "a page with none shows none");

  // Letters the print lost.
  const hurt = (damaged) => plainClueHTML({ clue: { text: "Every d\u25AFg", enumeration: "3", damaged } });
  check(/^Every d\u25AFg<.*\(3\)<\/span> <span class="clue-damaged">print damaged: 1 letter lost<\/span>$/.test(hurt([{ lost: 1 }])),
    "a damaged clue shows its mark and says so: " + hurt([{ lost: 1 }]));
  const mended = hurt([{ lost: 1, restored: "o", from: "the <proverb>" }]);
  check(/^Every d\u25AFg</.test(mended) && /restored as o, not printed \(from the &lt;proverb&gt;\)/.test(mended),
    "a restored letter is told beside the clue, with where it is from: " + mended);
  const both = plainClueHTML({ clue: { text: "the \u25AF\u25AF\u25AF \u25AF\u25AF\u25AF\u25AF\u25AF dog", damaged: ["old", "black"].map((w) => ({ lost: w.length, restored: w, from: "the answer" })) } });
  check(/restored as old, black, not printed \(from the answer\)/.test(both), "words restored from one source share one line: " + both);

  // Sets of clues a space alone parts (Listener 3224) stay one list, under no heading.
  element("clues-both").children = [];
  open({ ...PUZZLE, runningClues: undefined, clueGroups: [{ lights: ["3-across"] }, { gap: true, lights: ["1-across"] }, { gap: true, lights: ["1-down"] }] });
  check(rows().map((li) => li.className || li.id).join() === "clue-3-across,line-only line-gap,clue-1-across,line-only line-gap,clue-1-down"
    && rows()[1].innerHTML === "", "a space stands between two sets, and a last set of down clues stays with them: " + rows().map((li) => li.className || li.id));

  // A line under a group, letters in code before a clue, a misprinted number, and a box to write in.
  element("clues-both").children = [];
  const [a1, a3, d1] = PUZZLE.entries;
  open({ ...PUZZLE, runningClues: undefined, clueGroups: [{ ...heads[0], foot: "Coded <word> QR" }, { ...heads[1], foot: "Coded word ST" }],
    entries: [{ ...a1, clue: { ...a1.clue, coded: "MN" } }, { ...a3, printedNumber: 1 }, d1],
    figures: [{ kind: "lines", name: "KEY WORDS", rows: [["A", ""], ["", ""]] }] });
  refreshClues();
  check(rows().length === 3 && /line-only/.test(rows()[2].className) && /Coded &lt;word&gt; QR/.test(rows()[2].innerHTML)
    && /ST/.test(element("clues-down").children[1].innerHTML), "each group's line stands under its last clue");
  check(/^<label class="coded"><input[^>]*maxlength="2"[^>]*>=MN<\/label><span class="clue-num">1</.test(rows()[0].innerHTML),
    "letters in code stand before the number, with a box for the plain ones: " + rows()[0].innerHTML);
  check(/clue-num">1</.test(rows()[1].innerHTML) && /this clue is for 3 across/.test(said("3-across")) && !/misprint/.test(said("1-across")),
    "a misprinted number is shown as printed, and says whose clue it is");
  open({ ...PUZZLE, runningClues: undefined, clueGroups: undefined, entries: [a1, { ...a3, label: "*3", printedNumber: 4 }, d1] });
  refreshClues();
  check(/clue-num">\*4</.test(rows()[1].innerHTML), "a starred clue under a misprinted number is shown with both as printed");
  open({ ...PUZZLE, runningClues: undefined, clueGroups: [{ ...heads[0], foot: "Coded <word> QR" }, { ...heads[1], foot: "Coded word ST" }],
    entries: [{ ...a1, clue: { ...a1.clue, coded: "MN" } }, { ...a3, printedNumber: 1 }, d1],
    figures: [{ kind: "lines", name: "KEY WORDS", rows: [["A", ""], ["", ""]] }] });
  refreshClues();
  check(figureKeys().join() === "figure1.1.0-offgrid,figure1.1.1-offgrid,coded1-across-offgrid", "what is written in them is kept: " + figureKeys());
  check(/<b>A<\/b><input/.test(element("figures").innerHTML), "a box has its lines, with what is printed at their starts");
  open({ ...PUZZLE, figures: [{ kind: "lines", rows: [["TITLE:", "", "<BACK>"]] }] });
  check(/<b>TITLE:<\/b><input[^>]*><b>&lt;BACK&gt;<\/b><\/label>/.test(element("figures").innerHTML), "and what is printed at their ends");
  check(figureKeys().join() === "figure1.1.0-offgrid", "only the line between them is written on: " + figureKeys());
  open(PUZZLE);

  const drawn = element("figures").innerHTML;
  check(!element("figures-section").classList.contains("hidden") && /CODE/.test(drawn), "the figures are shown with their names");
  check((drawn.match(/<input/g) || []).length === 2 && /<span class="fig-square">P</.test(drawn),
    "a code's empty squares take letters, its printed ones do not");
  check(/<span class="fig-square">7</.test(drawn) && /<span><\/span>/.test(drawn), "a piece has its number and its shape");
  check(figureKeys().join() === "figure1.1.0-offgrid,figure1.0.1-offgrid",
    "the squares' keys are ones an older app takes for no square: " + figureKeys());
  open({ ...PUZZLE, figures: [{ kind: "stave", clef: "treble", notes: ["A3", "G#4", "Eb4"] }] });
  const music = element("figures").innerHTML;
  check((music.match(/<ellipse/g) || []).length === 3 && /treble clef: A, G sharp, E flat"/.test(music) && !figureKeys().length,
    "a stave shows its notes, says them, and takes no letters");
  check(/cy="64"/.test(music) && /cy="40"/.test(music) && /cy="48"/.test(music), "each note stands at its own height");
  // Small grids and drawings, beside the grid or inside the preamble.
  const small = { kind: "diagram", rows: [["C", "A"], ["", "#"]], numbers: [["1", ""], ["", ""]], circled: [[1, 0]], bars: ["r.", ".."] };
  const sketch = { kind: "sketch", after: "thus:", size: [4, 3], lines: [{ points: [[0, 0], [4, 3]], dashed: true, arrow: true }, { points: [[0, 0], [1, 0], [1, 1], [0, 0]], shaded: true }],
    circles: [[2, 1, 1]], words: [{ at: [2, 1], text: "<FOLD>" }] };
  open({ ...PUZZLE, preamble: "As here: or thus: go", figures: [{ ...small, name: "SECOND", fill: true }, { ...small, after: "here:" }, sketch] });
  const beside = element("figures").innerHTML;
  check((beside.match(/<figure/g) || []).length === 1 && (beside.match(/<input/g) || []).length === 1
    && figureKeys().join() === "figure1.0.1-offgrid", "a diagram to fill stands beside the grid and takes letters: " + beside);
  check(/class="fig-square thick-r"><small>1<\/small>C</.test(beside) && /<i><\/i>A</.test(beside) && /fig-square black"><\/span>/.test(beside),
    "with its number, bar, circle and black square");
  open({ ...PUZZLE, figures: [{ kind: "diagram", rows: [["-", ""], ["", ""]], bars: ["+.", ".."] }] });
  check(/class="fig-gap thick-r thick-b"><\/span>/.test(element("figures").innerHTML), "a thick line on the outline is drawn where there is no square");
  open({ ...PUZZLE, preamble: "As here: or thus: go", figures: [{ ...small, name: "SECOND", fill: true }, { ...small, after: "here:" }, sketch] });
  const within = preambleHTML(S.P, preambleFigures());
  check(/^As here:<div class="fig-row"><figure class="fig diagram">.*<\/figure><\/div>or thus:<div class="fig-row"><figure class="fig sketch">.*<\/figure><\/div>go$/.test(within) && !/<input/.test(within),
    "examples stand after their words of the preamble, with nothing to fill: " + within);
  check((within.match(/<path class="shaded"/g) || []).length === 1, "a sketch's shaded shape is filled, and its other lines are not");
  check(/class="dashed"/.test(within) && /<circle cx="2"/.test(within) && /&lt;FOLD&gt;/.test(within), "a sketch has its lines, circles and words");
  check(!/<figure/.test(preambleHTML({ preamble: "As here: or thus: go" })), "and a preamble alone none");
  element("grid").innerHTML = "";
  open({ ...PUZZLE, figures: [{ kind: "box", rows: [["", "Q", ""]], at: 1.5 }] });
  const box = element("grid").innerHTML;
  check((box.match(/<input/g) || []).length === 2 && /<span class="box-print">Q</.test(box) && /calc\(50% /.test(box),
    "the box under the grid has its print where the page has it, and room either side: " + box);
  check(element("figures-section").classList.contains("hidden") && figureKeys().join() === "figure1.0.0-offgrid,figure1.2.0-offgrid",
    "and nothing stands beside the grid for it");
  element("grid").innerHTML = "";
  open({ ...PUZZLE, figures: [{ kind: "box", rows: [["Title:", "", "Setter:", ""]] }] });
  const labels = element("grid").innerHTML;
  check((labels.match(/<label class="box-part"><span class="box-label">(Title|Setter):<\/span><input [^>]*aria-label="\1"[^>]*><\/label>/g) || []).length === 2
    && figureKeys().join() === "figure1.1.0-offgrid,figure1.3.0-offgrid", "a box of two labels has room after each: " + labels);
  element("grid").innerHTML = "";
  open({ ...PUZZLE, figures: [{ kind: "box", rows: [["WRITER:", "", "(2,7)"]] }] });
  const counted = element("grid").innerHTML;
  check(/<span class="box-label">WRITER:<\/span><input [^>]*><\/label><span class="box-print">\(2,7\)<\/span><\/div>/.test(counted)
    && figureKeys().join() === "figure1.1.0-offgrid", "a box with a label and a count has room between them: " + counted);
  open({ ...PUZZLE, figures: undefined });
  check(element("figures-section").classList.contains("hidden") && !figureKeys().length, "a page with none shows nothing");
});
