/* The JavaScript tests' pass/fail helpers, as tests/_check.py has them for Python. Take the one that suits, under the
   name the script calls:

     const { plain: check, fails } = require("./_check.js");
     check(thing(), "a thing holds");
     process.exit(fails.length ? 1 : 0);

   A script that awaits something does all of it in main(async () => { ... }), which exits: red too when nothing
   was checked, or when it stopped before its end.

   In an ES module: import { plain as check, fails } from "./_check.js";

   `fails` holds the message of each failed call. All but gotWant return whether the call passed. */
const fails = [];
let made = 0;

// Notes a failure and prints nothing, for a script that prints `fails` at its end.
const noted = (ok, msg) => { made++; if (!ok) fails.push(msg); return !!ok; };

const plain = (ok, msg) => { console.log((ok ? "ok   " : "FAIL ") + msg); return noted(ok, msg); };

// Prints nothing for a call that passes.
const quiet = (ok, msg) => { if (!ok) console.error("FAIL:", msg); return noted(ok, msg); };

const gotWant = (msg, got, want) => {
  const ok = noted(got === want, msg);
  console.log(ok ? `ok   ${msg}` : `FAIL ${msg}\n  got  ${got}\n  want ${want}`);
};

function main(body) {
  process.exitCode = 1;   // what a script that never settles leaves with
  body().then(() => {
    console.log(fails.length ? `${fails.length} of ${made} checks failed` : made ? `all ${made} checks passed` : "nothing was checked");
    process.exit(fails.length || !made ? 1 : 0);
  }, (err) => { console.error(err); process.exit(1); });
}

module.exports = { fails, main, noted, plain, quiet, gotWant };
