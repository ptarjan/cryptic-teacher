/* A long test script cut in slices that run on different runners, every section in exactly one:

     const part = require("./_slices.js").parts(3);
     if (part()) { ...a section that shares nothing with the others... }

   CI_SLICE=i/3 (dealt out by SLICED in tools/ci_shards.js) runs the sections whose turn is i; with
   no CI_SLICE every section runs. tests/_slices.py does it for Python; tests/test_slices.py
   holds both to it. */
"use strict";
function parts(n, spec = process.env.CI_SLICE || "") {
  if (!spec) return () => true;
  const [i, of] = spec.split("/").map(Number);
  if (of !== n || !(i >= 0 && i < n)) throw new Error(`CI_SLICE=${spec}, and this script cuts itself in ${n}`);
  let turn = 0;
  return () => turn++ % n === i;
}
module.exports = { parts };
