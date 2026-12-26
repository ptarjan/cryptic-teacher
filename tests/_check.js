/* The JavaScript tests' pass/fail helpers, as tests/_check.py has them for Python. Take the one that suits, under the
   name the script calls:

     const { plain: check, fails } = require("./_check.js");
     check(thing(), "a thing holds");
     process.exit(fails.length ? 1 : 0);

   In an ES module: import { plain as check, fails } from "./_check.js";

   `fails` holds the message of each failed call. All but gotWant return whether the call passed. */
const fails = [];

// Notes a failure and prints nothing, for a script that prints `fails` at its end.
const noted = (ok, msg) => { if (!ok) fails.push(msg); return !!ok; };

const plain = (ok, msg) => { console.log((ok ? "ok   " : "FAIL ") + msg); return noted(ok, msg); };

// Prints nothing for a call that passes.
const quiet = (ok, msg) => { if (!ok) console.error("FAIL:", msg); return noted(ok, msg); };

const gotWant = (msg, got, want) => {
  const ok = noted(got === want, msg);
  console.log(ok ? `ok   ${msg}` : `FAIL ${msg}\n  got  ${got}\n  want ${want}`);
};

module.exports = { fails, noted, plain, quiet, gotWant };
