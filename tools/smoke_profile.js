/* Where a smoke-test slice spends its time. .github/workflows/smoke-profile.yml
   runs it on CI (gh workflow run smoke-profile.yml).

     node -r ./tools/smoke_profile.js tools/smoke_test.js
       Counts and times every puzzle opened, puzzle reset and rung taken, and prints
       them at exit by the line that asked and by puzzle (`tools/smoke_run.js run
       --profile 1` adds this and a CPU profile per slice).
     node tools/smoke_profile.js FILE.cpuprofile...
       The functions that took longest: alone (self) and with what they called. */
"use strict";
const fs = require("fs");
const Module = require("module");

const TIMED = ["openFromPicker", "reopenForSweep", "pickerRowFor", "takeRung", "settleOpen"];
const TOP = 40;

function preload() {
  const by = { line: new Map(), puzzle: new Map() };
  const add = (map, key, s) => {
    const row = map.get(key) || [0, 0];
    row[0]++;
    row[1] += s;
    map.set(key, row);
  };
  const wrapped = new Set();
  const load = Module.prototype.require;
  // Each section takes its helpers off the shared object as it loads, so they are
  // wrapped just before the next section does.
  Module.prototype.require = function (name) {
    if (/^\.\/smoke\/(?!harness$|watchdog$)/.test(name)) {
      const T = load.call(this, "./smoke/harness");
      const watchdog = load.call(this, "./smoke/watchdog");
      for (const fn of TIMED) {
        const was = T[fn];
        if (!was || wrapped.has(fn)) continue;
        wrapped.add(fn);
        T[fn] = (...args) => {
          const at = (/smoke\/(\w+\.js:\d+)/.exec(new Error().stack.split("\n")[2]) || [])[1] || "?";
          const began = process.hrtime.bigint();
          try { return was(...args); } finally {
            const s = Number(process.hrtime.bigint() - began) / 1e9;
            add(by.line, `${fn} from ${at}`, s);
            add(by.puzzle, `${fn} ${watchdog.current()}`, s);
          }
        };
      }
    }
    return load.call(this, name);
  };
  process.on("exit", () => {
    for (const [what, map] of Object.entries(by)) {
      console.log(`== calls by ${what}: seconds, calls, ms each`);
      for (const [key, [n, s]] of [...map].sort((a, b) => b[1][1] - a[1][1]).slice(0, TOP)) {
        console.log(`${s.toFixed(1).padStart(8)} ${String(n).padStart(6)} ${(1000 * s / n).toFixed(1).padStart(8)}  ${key}`);
      }
    }
  });
}

function read(file) {
  const prof = JSON.parse(fs.readFileSync(file, "utf8"));
  const nodes = new Map(prof.nodes.map((n) => [n.id, n]));
  const own = new Map();
  prof.samples.forEach((id, i) => own.set(id, (own.get(id) || 0) + prof.timeDeltas[i] / 1e6));
  const self = new Map(), whole = new Map();
  const walk = (n, open) => {
    const f = n.callFrame;
    const key = `${f.functionName || "(anonymous)"} ${f.url.split("/").pop()}:${f.lineNumber + 1}`;
    let s = own.get(n.id) || 0;
    self.set(key, (self.get(key) || 0) + s);
    const outer = !open.has(key);   // a recursive call's time is already in the outer one's
    open.add(key);
    for (const c of n.children || []) s += walk(nodes.get(c), open);
    if (outer) {
      open.delete(key);
      whole.set(key, (whole.get(key) || 0) + s);
    }
    return s;
  };
  const total = walk(prof.nodes[0], new Set());
  for (const [what, map] of [["self", self], ["with callees", whole]]) {
    console.log(`== ${file.split("/").pop()}, ${total.toFixed(0)} s, ${what}`);
    for (const [key, s] of [...map].sort((a, b) => b[1] - a[1]).slice(0, TOP)) console.log(`${s.toFixed(1).padStart(8)}  ${key}`);
  }
}

if (require.main === module) process.argv.slice(2).forEach(read);
else preload();
