/* TEMPORARY: print where a node --cpu-prof profile spent its time. Usage: node tools/tmp_prof_summary.js DIR */
"use strict";
const fs = require("fs");
const path = require("path");

const dir = process.argv[2];
for (const f of fs.readdirSync(dir).filter((n) => n.endsWith(".cpuprofile"))) {
  const prof = JSON.parse(fs.readFileSync(path.join(dir, f), "utf8"));
  const byId = new Map(prof.nodes.map((n) => [n.id, n]));
  const parent = new Map();
  for (const n of prof.nodes) for (const c of n.children || []) parent.set(c, n.id);
  const key = (n) => {
    const c = n.callFrame;
    return `${c.functionName || "(anon)"} ${c.url.replace(/^.*cryptic-teacher\//, "").replace(/^file:\/\//, "")}:${c.lineNumber + 1}`;
  };
  const self = new Map(), incl = new Map(), file = new Map();
  let total = 0;
  prof.samples.forEach((id, i) => {
    const dt = (prof.timeDeltas[i] || 0) / 1000;   // ms
    total += dt;
    self.set(key(byId.get(id)), (self.get(key(byId.get(id))) || 0) + dt);
    const seen = new Set(), seenFile = new Set();
    for (let at = id; at !== undefined; at = parent.get(at)) {
      const n = byId.get(at), k = key(n);
      if (!seen.has(k)) { seen.add(k); incl.set(k, (incl.get(k) || 0) + dt); }
      const u = n.callFrame.url;
      if (!seenFile.has(u)) { seenFile.add(u); file.set(u, (file.get(u) || 0) + dt); }
    }
  });
  const top = (m, n) => [...m].sort((a, b) => b[1] - a[1]).slice(0, n).map(([k, v]) => `${(v / 1000).toFixed(1).padStart(7)} s  ${k}`).join("\n");
  console.log(`=== ${f}: ${(total / 1000).toFixed(1)} s sampled\n--- self time\n${top(self, 30)}\n--- inclusive by function\n${top(incl, 45)}\n--- inclusive by file\n${top(file, 25)}`);
}
