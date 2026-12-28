/* Taking markup out of the app's HTML, so a test can compare what is left. A character scan, not a pattern: a
   pattern that removes tags reads to CodeQL as a sanitiser with holes in it.

     const { stripTags, stripComments, scriptBody } = require("./_html.js"); */
"use strict";

// Drops every span from `open` to the next `close`. An `open` that is never closed stays as text.
function without(html, open, close) {
  const s = String(html);
  let out = "", at = 0;
  for (;;) {
    const from = s.indexOf(open, at);
    const to = from < 0 ? -1 : s.indexOf(close, from + open.length);
    if (to < 0) return out + s.slice(at);
    out += s.slice(at, from);
    at = to + close.length;
  }
}

const stripTags = (html) => without(html, "<", ">");
const stripComments = (html) => without(html, "<!--", "-->");

// The code of a page fragment that is one bare <script> element; anything else throws.
function scriptBody(html) {
  const s = String(html).trim(), open = "<script>", close = "</script>";
  const end = s.indexOf(close);
  if (!s.startsWith(open) || end < 0 || end + close.length !== s.length)
    throw new Error("not one <script> element: " + s);
  return s.slice(open.length, end);
}

module.exports = { stripTags, stripComments, scriptBody };
