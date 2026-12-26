"""The test scripts' pass/fail helpers. Import the one whose FAIL line suits, under the name the script calls:

    from _check import indented as check, fails
    ...
    check("a thing holds", thing())
    sys.exit(1 if fails else 0)

`fails` holds one entry for each failed call, so it is true when anything failed and len(fails) counts them. It is
one list for the process: a script reads it, and never binds the name again.

A script of self-tests instead puts each case's condition of failure through `wrong` and ends with `report`, which
counts the cases as they are asked:

    if wrong(got != want):
        print(f"FAIL ...", file=sys.stderr)
    ...
    sys.exit(report("what", globals()))

The helpers differ in the order they take what was got and what was wanted, and in what they print. In the names,
`got_want` and `want_got` are the order of the arguments after the label; `quiet` prints nothing for a call that passes;
`noted` puts the whole line in `fails`, for a script that prints them at its end.
"""
import sys

fails = []
cases = 0


def wrong(failed):
    """One case: whether it failed, counted. The caller says how."""
    global cases
    cases += 1
    if failed:
        fails.append(cases)
    return failed


def fail(what):
    print(f"FAIL {what}", file=sys.stderr)


def report(what, names):
    """Run every `self_test` and `*_self_test` of `names` (a script's globals()) in the order they stand; the exit status."""
    for name, test in list(names.items()):
        if name == "self_test" or name.endswith("_self_test"):
            test()
    print(f"{what} self-test FAILED: {len(fails)} of {cases}" if fails else f"{what} self-test: {cases} cases pass")
    return 1 if fails else 0


def _judge(ok, note):
    if not ok:
        fails.append(note)
    return ok


# (label, ok)

def indented(name, ok):
    print(("  ok: " if _judge(ok, name) else "  FAIL: ") + name)


def plain(name, ok):
    print(("ok   " if _judge(ok, name) else "FAIL ") + name)


def quiet(name, ok):
    if not _judge(ok, name):
        print("FAIL " + name)


# (label, ok, detail)

def detailed(name, ok, detail=""):
    _judge(ok, name)
    print("ok  " if ok else "FAIL", name, "" if ok else detail)


def detailed_got(name, ok, got=""):
    _judge(ok, name)
    print("ok  " if ok else "FAIL", name, "" if ok else got)


def detailed_repr(name, ok, got=""):
    _judge(ok, name)
    print("ok  " if ok else "FAIL", name, "" if ok else repr(got))


def detailed_tail(name, ok, detail=""):
    _judge(ok, name)
    print(("ok   " if ok else "FAIL ") + name + (f" {detail}" if detail and not ok else ""))


def detailed_below(name, ok, detail=""):
    if _judge(ok, name):
        print(f"  ok: {name}")
    else:
        print(f"  FAIL: {name}\n    {detail}")


def quiet_args(name, ok, *detail):
    if not _judge(ok, name):
        print("FAIL", name, *detail)


# (ok, label)

def plain_label_last(ok, name):
    plain(name, ok)


# (label, want, got)

def want_got_expected(what, want, got):
    if _judge(want == got, what):
        print(f"ok   {what}")
    else:
        print(f"FAIL {what}: expected {want!r}, got {got!r}")


def want_got_expected_brackets(what, want, got):
    if _judge(want == got, what):
        print(f"ok   {what}")
    else:
        print(f"FAIL {what}: expected [{want}], got [{got}]")


def want_got_expected_str(what, want, got):
    ok = _judge(want == got, what)
    print(("ok   " if ok else "FAIL ") + what + ("" if ok else f": expected {want}, got {got}"))


def want_got_expected_short(what, want, got):
    ok = _judge(want == got, what)
    print(("ok   " if ok else "FAIL ") + what + ("" if ok else f": expected {str(want)[:60]!r}, got {str(got)[:60]!r}"))


def want_got_wanted(what, want, got):
    if _judge(want == got, what):
        print(f"ok   {what}")
    else:
        print(f"FAIL {what}: wanted {want!r}, got {got!r}")


def want_got_brackets(what, want, got):
    if _judge(want == got, what):
        print(f"ok   {what}")
    else:
        print(f"FAIL {what}: want [{want}] got [{got}]")


def want_got_args(name, want, got):
    ok = _judge(want == got, name)
    print("ok  " if ok else "FAIL", name, "" if ok else f"want {want!r}, got {got!r}")


def want_got_parens(name, want, got):
    ok = _judge(want == got, name)
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok else f" (want {want!r}, got {got!r})"))


def want_got_parens_short(name, want, got):
    ok = _judge(want == got, name)
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok else f" (want {want!r:.200}, got {got!r:.200})"))


def want_got_below(name, want, got):
    if _judge(want == got, name):
        print(f"  ok: {name}")
    else:
        print(f"  FAIL: {name}\n    want {want}\n    got  {got}")


def want_got_colon(name, want, got):
    ok = _judge(want == got, name)
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f": want {want!r}, got {got!r}"))


# `want` says whether `got`, a list of complaints or the like, should hold anything
def want_any_got(name, want, got):
    detailed(name, bool(got) == want, got)


def quiet_want_got(name, want, got):
    if not _judge(want == got, name):
        print(f"FAIL {name}: want {want!r}, got {got!r}")


def quiet_want_got_args(name, want, got):
    if not _judge(want == got, name):
        print("FAIL", name, "want", want, "got", got)


# (label, got, want)

def got_want_below(name, got, want=True):
    if _judge(got == want, name):
        print(f"  ok: {name}")
    else:
        print(f"  FAIL: {name}\n    want {want}\n    got  {got}")


def got_want_below_repr(name, got, want):
    if _judge(got == want, name):
        print(f"  ok: {name}")
    else:
        print(f"  FAIL: {name}\n    want {want!r}\n    got  {got!r}")


def got_want_colon(name, got, want):
    if _judge(got == want, name):
        print(f"  ok: {name}")
    else:
        print(f"FAIL: {name}: got {got!r}, want {want!r}")


def got_want_line(what, got, want):
    ok = _judge(got == want, what)
    print(("ok   " if ok else "FAIL ") + what + ("" if ok else f": got {got!r}, want {want!r}"))


def got_want_expected(what, got, want):
    ok = _judge(got == want, what)
    print(("ok   " if ok else "FAIL ") + what + ("" if ok else f": expected {want!r}, got {got!r}"))


def got_want_expected_brackets(what, got, want):
    if _judge(got == want, what):
        print(f"ok   {what}")
    else:
        print(f"FAIL {what}: expected [{want}], got [{got}]")


def got_want_wanted_line(what, got, want):
    ok = _judge(got == want, what)
    print(("ok   " if ok else "FAIL ") + what + ("" if ok else f": want {want!r}, got {got!r}"))


def quiet_got_want(name, got, want):
    if not _judge(got == want, name):
        print(f"FAIL {name}: got {got!r}, want {want!r}")


def quiet_got_wanted(name, got, want):
    if not _judge(got == want, name):
        print(f"FAIL {name}: got {got!r}, wanted {want!r}")


def quiet_got_want_stderr(name, got, want):
    if not _judge(got == want, name):
        print(f"FAIL {name}: got {got!r}, want {want!r}", file=sys.stderr)


def silent_noted_want_got(name, want, got):
    _judge(want == got, f"{name}: want {want!r}, got {got!r}")


def silent_noted_got_want(name, got, want):
    _judge(got == want, f"{name}: got {got!r}, want {want!r}")


def silent_noted_what_got_want(what, got, want):
    _judge(got == want, f"{what}: got {got!r}, want {want!r}")


# (got, want, label)

def label_last(got, want, what):
    if not _judge(got == want, what):
        print(f"FAIL {what}: got {got!r}, want {want!r}")


def label_last_indented(got, want, what):
    ok = _judge(got == want, what)
    print(f"  {'ok' if ok else 'FAIL'}: {what}" + ("" if ok else f"\n    got {got!r}, wanted {want!r}"))


# (text, part, label): the text holds the part, or does not

def contains(text, part, name):
    if _judge(part in text, name):
        print(f"  ok: {name}")
    else:
        print(f"  FAIL: {name}\n    wanted to find: {part}\n    in: {text}")


def absent(text, part, name):
    if _judge(part not in text, name):
        print(f"  ok: {name}")
    else:
        print(f"  FAIL: {name}\n    did not want to find: {part}\n    in: {text}")
