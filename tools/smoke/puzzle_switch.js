// Opening a second puzzle carries nothing over from the first one's hint panel.
// Part of tools/smoke_test.js: required in order, on the harness' shared object.
"use strict";
const T = require("./harness");
const { ROOT, assert, path } = T;
// --- a puzzle opened after another looks like one opened first ---
// The panel's memory is keyed by clue ("1-down"), which every puzzle has. The
// pair is frozen (tools/fixtures/format-puzzles), each cut to its 1 down: the
// first has two indicators and the second has one, so a question left standing
// on the first's second indicator names a step the second does not have.
{
  const fixtures = JSON.parse(require("child_process").execFileSync("python3", ["-c",
    "import json, fetch_puzzle as fp, puzzle_io, shims\n"
    + "from pathlib import Path\n"
    + "print(json.dumps([shims.browser_puzzle(puzzle_io.read_puzzle_file(Path('fixtures/format-puzzles/cryptic') / (i + '.json')))"
    + " for i in ('cryptic-30133', 'cryptic-30135')]))"],
    { cwd: path.join(ROOT, "tools"), encoding: "utf8", maxBuffer: 1 << 28 }));
  const pair = fixtures.map((p, i) => Object.assign({}, p, { id: "smoke-switch-" + (990001 + i), number: 990001 + i,
    entries: p.entries.filter((e) => e.number === 1 && e.direction === "down") }));
  const [A, B] = pair;
  const indicators = (p) => (p.entries[0].annotation.indicators || []).length;
  assert(indicators(A) === 2 && indicators(B) === 1, "switch: the fixtures' 1 downs have two indicators and one");
  const boot = (id) => require("../fake_dom.js").boot({
    query: "?p=" + id,
    storage: { "ct:seen": JSON.stringify({ last: "2000-01-01", days: 5 }) },
    index: (ix) => pair.forEach((p) => {
      ix.puzzles.push({ id: p.id, number: p.number, series: p.series, name: p.name, setter: p.setter,
                        date: p.date, file: p.id + ".js", hasSolutions: true, annotated: true });
      global.window.CRYPTIC_PUZZLES = Object.assign(global.window.CRYPTIC_PUZZLES || {}, { [p.id]: p });
    }),
  });
  const panel = (reg) => ["hint-clue", "hint-body", "hint-escape"].map((id) => reg[id].innerHTML)
    .concat(reg["hint-track"].children.map((c) => c.className + " " + c.textContent)).join("\n");
  const first = boot(B.id);
  const want = panel(first.registry);
  first.stop();

  // Each leaves 1 down of the first puzzle with something standing on it.
  const leave = {
    "a question on its second indicator": (reg) => {
      const word = /id="(gw-\d+)"[^>]*>about</.exec(reg["hint-clue"].innerHTML);
      if (!assert(word, "switch: the first indicator can be picked: " + reg["hint-clue"].innerHTML)) return;
      reg[word[1]].onclick();
      reg["guess-tell"].onclick();
      assert(/data-arm="indicators2-tell"/.test(reg["hint-body"].innerHTML),
        "switch: the second indicator is being asked for: " + reg["hint-body"].innerHTML);
    },
    "a word picked": (reg) => reg["gw-0"].onclick(),
    "a later step's question": (reg) => reg["hint-track"].children
      .find((c) => c.getAttribute("aria-label") === "Where is the definition?").onclick(),
  };
  for (const [what, act] of Object.entries(leave)) {
    const d = boot(A.id), reg = d.registry;
    act(reg);
    reg["btn-picker"].onclick();
    reg["picker-search"].value = String(B.number);
    reg["picker-search"].listeners.input[0]();
    const row = reg["picker-list"].children[0];
    if (assert(row && row.children[0], "switch: the picker finds the second puzzle")) {
      let threw = "";
      try { row.children[0].onclick(); } catch (err) { threw = String(err.stack || err); }
      assert(!threw, `switch: a puzzle opens over ${what}: ${threw}`);
      const got = panel(reg);
      assert(got === want, `switch: a puzzle opened over ${what} shows the panel it shows when opened first: ${got}\nwanted: ${want}`);
    }
    d.stop();
  }
}
