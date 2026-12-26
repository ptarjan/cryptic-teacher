// The page builder's source, for the tests that read it: tools/build_seo_pages.py and every
// tools/page_*.py it imports its names from. Those import lines are the list, so it cannot fall behind.
// Mirror: tools/builder_src.py.
const fs = require("fs");
const path = require("path");

function read(root) {
  const tool = (name) => fs.readFileSync(path.join(root, "tools", name), "utf8");
  const main = tool("build_seo_pages.py");
  return main + [...main.matchAll(/^from (page_\w+) import/gm)].map((m) => tool(`${m[1]}.py`)).join("");
}

module.exports = { read };
