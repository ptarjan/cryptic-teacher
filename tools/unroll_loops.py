"""A shell `for` loop over literal words, written out as the plain commands it runs.

A hint run's `for p in <ids>; do python3 tools/scan_crop.py $p 0 0 1 1; done` is
refused by the CLI's permission check ("A variable in this command can't be
checked before it runs"), so the run lost the call and then asked one puzzle at a
time. tools/local_guard.py, the runs' PreToolUse Bash hook, hands the CLI
`unroll(command)` instead (`updatedInput`, and no permission decision): every
command in it still goes through the permission check as if typed singly.

Anything not plainly a loop over literal words gives None, and the command goes
to the check as written: a list word with a variable, glob or brace; any other
`$` or backtick outside single quotes; a heredoc, comment, subshell, background
job or control word; a loop whose place in a `&&`, `||` or pipe would change
once written out; the variable as a command's name.
"""
import re
import shlex

#: Commands a loop may write out to, so a long list stays one readable call.
MOST = 80

_PIECE = re.compile(r"""
    (?P<space>(?:[ \t]|\\\n)+)
  | (?P<op>&&|\|\||\d*>&\d*|&>>?|\d*>>|\d*>\||<<<?|;;|\d*[<>]|[;&|\n()])
  | (?P<single>'[^']*')
  | (?P<double>"(?:[^"\\]|\\.)*")
  | (?P<escape>\\.)
  | (?P<bare>[^ \t\n;&|()<>'"\\]+)
""", re.X | re.S)

_CONTROL = {"for", "while", "until", "if", "then", "else", "elif", "fi", "case", "esac", "select",
            "do", "done", "break", "continue", "exit", "return", "shift", "function", "{", "}", "!"}
_BARE_WORD = re.compile(r"[A-Za-z0-9_./:,@%+=-]+")
_ENDS = (";", "\n")


def _words(command):
    """[(kind, text)] with each word's quoted and bare pieces together, kind "word" or "op"; None
    where the command does not lex."""
    out, at, word = [], 0, []
    while at <= len(command):
        m = _PIECE.match(command, at) if at < len(command) else None
        if at < len(command) and not m:
            return None
        kind = m.lastgroup if m else None
        if kind in ("single", "double", "escape", "bare"):
            word.append((kind, m.group()))
        else:
            if word:
                out.append(("word", word))
                word = []
            if kind == "op":
                out.append(("op", m.group()))
        if not m:
            break
        at = m.end()
    return out


def _text(token):
    return token[1] if token[0] == "op" else "".join(t for _, t in token[1])


def _literal(word):
    """The value of a loop's list word, or None when bash would do more than unquote it."""
    if len(word) != 1:
        return None
    kind, text = word[0]
    if kind == "bare":
        return text if _BARE_WORD.fullmatch(text) else None
    if kind == "single":
        value = text[1:-1]
    elif kind == "double" and not re.search(r"[$`\\]", text):
        value = text[1:-1]
    else:
        return None
    # an unquoted use splits the value on blanks and globs what it finds
    return value if value.strip() and not re.search(r"""[*?\[\n$`\\"']""", value) else None


def _substitute(word, name, value, first):
    """The text of one body word with `$name` replaced by `value`, or None."""
    ref = re.compile(r"\$(?:\{%s\}|%s(?![A-Za-z0-9_]))" % (name, name))
    out = []
    for kind, text in word:
        if kind in ("single", "escape"):
            if kind == "escape" and text == "\\$":
                return None
            out.append(text)
            continue
        found = ref.search(text)
        if found and first:
            return None  # the list would choose the program run
        if kind == "double":
            text = ref.sub(lambda _: value, text)
        elif found:
            fields = [shlex.quote(f) for f in value.split()]
            if (len(word) > 1 or found.group() != text) and fields != value.split():
                return None
            if len(fields) > 1 and (len(word) > 1 or found.group() != text):
                return None
            text = ref.sub(lambda _: " ".join(fields), text)
        if "$" in text or "`" in text:
            return None
        out.append(text)
    return "".join(out)


def _body(tokens, name, value):
    """The loop body as one command line with `value` in place, or None."""
    out, first = [], True
    for kind, item in tokens:
        if kind == "op":
            if item in ("&", "(", ")", ";;") or item.startswith("<<"):
                return None
            item = ";" if item == "\n" else item
            if item in (";", "|", "||", "&&"):
                if first and item == ";":
                    continue  # a blank line
                first = True
                out.append(item)
                continue
            out.append(item)
            continue
        plain = _text((kind, item))
        if plain.startswith("#") or first and (plain in _CONTROL or re.match(r"[A-Za-z_]\w*\+?=", plain)):
            return None
        text = _substitute(item, name, value, first)
        if text is None:
            return None
        out.append(text)
        first = False
    while out and out[-1] == ";":
        out.pop()
    if not out or out[-1] in ("|", "||", "&&"):
        return None
    line = ""
    for i, part in enumerate(out):
        line += part if part == ";" or not i else " " + part
    return line


def unroll(command):
    """`command` with its literal `for` loops written out, or None to leave it as it is."""
    tokens = _words(command)
    if not tokens:
        return None
    out, at, count, start = [], 0, 0, True
    while at < len(tokens):
        kind, item = tokens[at]
        if not (start and kind == "word" and _text(tokens[at]) == "for"):
            if kind == "op" and (item in ("(", ")", ";;") or item.startswith("<<")):
                return None
            if kind == "word":
                if any(k in ("bare", "double") and re.search(r"[$`]", t) for k, t in item):
                    return None
                if start and _text(tokens[at]) in _CONTROL | {"#"} or _text(tokens[at]).startswith("#"):
                    return None
            out.append(_text(tokens[at]))
            start = kind == "op" and item in (";", "\n", "&&", "||", "|", "&")
            at += 1
            continue
        before = next((t for k, t in reversed(tokens[:at]) if not (k == "op" and t == "\n")), None)
        if before not in (None, ";"):
            if not (at and tokens[at - 1] == ("op", "\n") and before not in ("&&", "||", "|", "&")):
                return None
        head = tokens[at + 1:at + 3]
        if len(head) < 2 or head[0][0] != "word" or _text(head[1]) != "in":
            return None
        name = _text(head[0])
        if not re.fullmatch(r"[a-z][a-z0-9_]*", name):  # lower case: never PATH, HOME, IFS
            return None
        at += 3
        values = []
        while at < len(tokens) and tokens[at][0] == "word":
            values.append(_literal(tokens[at][1]))
            at += 1
        if not values or None in values or at >= len(tokens) or tokens[at][1] not in _ENDS:
            return None
        while at < len(tokens) and tokens[at][0] == "op" and tokens[at][1] in _ENDS:
            at += 1
        if at >= len(tokens) or _text(tokens[at]) != "do":
            return None
        at += 1
        body, command_start = [], True
        while at < len(tokens) and not (command_start and _text(tokens[at]) == "done"):
            body.append(tokens[at])
            command_start = tokens[at][0] == "op" and tokens[at][1] in (";", "\n", "&&", "||", "|")
            at += 1
        if at >= len(tokens):
            return None
        at += 1
        if at < len(tokens) and not (tokens[at][0] == "op" and tokens[at][1] in _ENDS):
            return None
        count += len(values)
        if count > MOST:
            return None
        lines = [_body(body, name, v) for v in values]
        if None in lines:
            return None
        out.append("; ".join(lines))
        start = False
    if not count:
        return None
    line = ""
    for part in out:
        line += part if part in (";", "\n") or not line or line.endswith("\n") else " " + part
    return line
