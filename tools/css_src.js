// The stylesheets' sources and what each built one is made of. tools/web_build.js builds from this list, and a
// check that reads the styles reads them here.
"use strict";
const fs = require("fs");
const path = require("path");

const SHEETS = {
  "app.css": ["web/shared.css", "web/app.css"],
  "site.css": ["web/shared.css", "web/site.css"],
};
const ALL = ["web/shared.css", "web/app.css", "web/site.css"];

/* The source text of `files` (ALL unless said), joined in order. */
const read = (root, files = ALL) => files.map((f) => fs.readFileSync(path.join(root, f), "utf8")).join("\n");

module.exports = { ALL, SHEETS, read };
