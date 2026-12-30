/* tools/strip_html.js: the one place a tool or a test takes tags, comments or whole elements out of HTML.

     node tests/test_strip_html.js */
"use strict";
const { stripTags, stripComments, dropElements } = require("../tools/strip_html.js");
const { plain: check, fails } = require("./_check.js");

const is = (got, want, why) => check(got === want, `${why}: ${JSON.stringify(got)}`);
is(stripTags("a <b>c</b> d"), "a c d", "tags go and their text stays");
is(stripTags("a<br>b", " "), "a b", "what stands for a tag is the caller's");
is(stripTags("<scr<b>ipt>x"), "ipt>x", "nothing left can join up as a tag");
is(stripTags("3 < 4"), "3 < 4", "a < that no > follows is text");
is(stripComments("a<!-- <b> -->c"), "ac", "a comment goes with what is in it");

const drop = (html) => dropElements(html, "script", "style");
is(drop("a<script>1</script>b<style>2</style>c"), "abc", "an element goes with its content");
is(drop('a<script src="x" data-y="1>0">1</script>b'), "ab", "a > in an attribute does not end the tag");
["</script >", "</SCRIPT>", "</script\n>", '</script x="1">'].forEach((end) =>
  is(drop(`a<Script>"</scripts>"${end}b`), "ab", `${JSON.stringify(end)} ends a script, as in a browser`));
is(drop("a<script>1"), "a", "one never closed runs to the end");
is(drop("a<scripts>1</scripts>b"), "a<scripts>1</scripts>b", "another element whose name starts the same stays");
is(drop("a<!-- <script> -->b<script>1</script>c"), "a<!-- <script> -->bc", "a script named in a comment is not one");
is(drop('<p title="<script>">a</p>'), '<p title="<script>">a</p>', "nor is one named in an attribute");
is(drop("<scr<script>1</script>ipt>2</script>"), "<scr<script>1</script>ipt>2</script>", "nothing is taken out that would join a script up");
process.exit(fails.length ? 1 : 0);
