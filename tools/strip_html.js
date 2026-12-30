/* Taking markup out of HTML, for the tools and tests that read a page or the app's own markup: what is left is compared,
   or laid out again as a test's page. A character scan, not a pattern: a pattern that removes tags reads to CodeQL as a
   sanitiser with holes in it, and one for <script> misses `</script >`.

     const { stripTags, stripComments, dropElements, scriptBody } = require("../tools/strip_html.js"); */
"use strict";

// Puts `rep` for every span from `open` to the next `close`. An `open` that is never closed stays as text.
function without(html, open, close, rep) {
  const s = String(html);
  let out = "", at = 0;
  for (;;) {
    const from = s.indexOf(open, at);
    const to = from < 0 ? -1 : s.indexOf(close, from + open.length);
    if (to < 0) return out + s.slice(at);
    out += s.slice(at, from) + rep;
    at = to + close.length;
  }
}

const stripTags = (html, rep = "") => without(html, "<", ">", rep);
const stripComments = (html) => without(html, "<!--", "-->", "");

// Whether the tag that starts at `at` is one of `name`: the name in either case, then its end and not more of a word.
const isTag = (s, at, open, name) => s.startsWith(open, at)
  && s.slice(at + open.length, at + open.length + name.length).toLowerCase() === name
  && " \t\n\f\r/>".includes(s.charAt(at + open.length + name.length) || ">");

// Just past the tag that starts at `at`. A ">" in a quoted attribute does not end it.
function pastTag(s, at) {
  let quote = "";
  for (let i = at; i < s.length; i++) {
    const c = s[i];
    if (quote) { if (c === quote) quote = ""; }
    else if (c === '"' || c === "'") quote = c;
    else if (c === ">") return i + 1;
  }
  return s.length;
}

// The page without its elements of these names, tags and content, for elements that do not nest (script, style, p). As in a browser,
// one that is never closed runs to the end. A comment or another tag is kept whole, whatever it holds.
function dropElements(html, ...names) {
  const s = String(html);
  let out = "", at = 0;
  for (;;) {
    const from = s.indexOf("<", at);
    if (from < 0) return out + s.slice(at);
    out += s.slice(at, from);
    const name = names.find((n) => isTag(s, from, "<", n));
    if (name) {
      let end = s.indexOf("</", pastTag(s, from));
      while (end >= 0 && !isTag(s, end, "</", name)) end = s.indexOf("</", end + 2);
      if (end < 0) return out;
      at = pastTag(s, end);
    } else {
      const comment = s.startsWith("<!--", from) ? s.indexOf("-->", from + 4) : -1;
      at = comment >= 0 ? comment + 3 : /[a-z/]/i.test(s.charAt(from + 1)) ? pastTag(s, from) : from + 1;
      out += s.slice(from, at);
    }
  }
}

// The code of a page fragment that is one bare <script> element; anything else throws.
function scriptBody(html) {
  const s = String(html).trim(), open = "<script>", close = "</script>";
  const end = s.indexOf(close);
  if (!s.startsWith(open) || end < 0 || end + close.length !== s.length)
    throw new Error("not one <script> element: " + s);
  return s.slice(open.length, end);
}

module.exports = { stripTags, stripComments, dropElements, scriptBody };
