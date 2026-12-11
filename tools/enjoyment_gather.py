#!/usr/bin/env python3
"""Gather what solvers said about enjoying a puzzle into tools/data/enjoyment.json.

Off the blog caches tools/fetch_wp_blog.py keeps and never off the network: the
enjoyment stars in bigdave44.com's Toughie reviews, and the comments on Times for
the Times, fifteensquared and bigdave44.com. And off this repo's own files: what Cracking the
Cryptic said as they solved (tools/ctc_transcripts.py). tools/enjoyment.py says what the file holds
and turns it into ratings. ratings.yml runs this daily, after blog-fetch.yml
has topped the caches up. A source whose cache is not here keeps what the file
already says.

A Times for the Times post reaches its puzzle by the .blog sidecar's link, or,
where the puzzle has no sidecar join, by the number its title names; that join
stands only if three of the puzzle's answers appear in the post's comments.

    python3 tools/enjoyment_gather.py             # every source
    python3 tools/enjoyment_gather.py comments    # only the named ones
"""
import datetime
import html
import json
import re
import sys
from pathlib import Path

import blog_comment_difficulty as tftt
import blog_store
import downloads
import enjoyment
import media_manifest
import parse_bigdave44 as bigdave
import puzzle_paths
import solver_pick
import validate_base
from groups import entry_id

# ---------------------------------------------------------------- stars

TAG = re.compile(r"<[^>]+>")
#: "BD Rating – Difficulty **/*** – Enjoyment ***": the stars after Enjoyment.
RATING = re.compile(r"Difficulty\b[^A-Za-z]{0,60}(?:and\s+)?Enjoyment\s*[:=–—-]*\s*([^A-Za-z(“\"]{0,40})", re.I)
STARS = re.compile(r"[*★]+")
#: "Hints and tips by Mr K", the last "by" in the lines above the rating.
REVIEWER = re.compile(r"\bby,? (?:the )?((?:(?!\bby\b)[a-z0-9’'&. ]){2,30})")
#: The Toughie's heading names its setter the same way.
SETTER = re.compile(r"toughie no\.? ?\d+ by [a-z’']+")
#: How much of a post to look at: its heading and its first paragraphs.
HEAD = 2200
#: A prize puzzle's review waits for entries to close. A post further than this
#: from the day its puzzle was printed has the wrong number in its title.
LATE = datetime.timedelta(days=28)


def stars_in(text):
    """The stars a rating says: "***" is 3, "***/****" is 3.5, "***+" is 3.5."""
    runs = [len(m) for m in STARS.findall(text)]
    if not runs or max(runs) > 5:
        return None
    if "/" in text and len(runs) > 1:
        return sum(runs[:2]) / 2
    return min(5, runs[0] + (0.5 if "½" in text or "*+" in text.replace(" ", "") else 0))


def head_of(rendered):
    return re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", rendered)))[:HEAD]


def review(title, head, day):
    """(series, number, reviewer, stars) of a post, or None where it rates no
    puzzle of STAR_SERIES. An unsigned post's reviewer is whoever had that
    series on that day of the week that year, which is how the blog shares the
    puzzles out."""
    series, number = bigdave.series_and_number({"title": {"rendered": html.escape(title)}}, "")
    m = RATING.search(head)
    stars = stars_in(m.group(1)) if m else None
    if series not in enjoyment.STAR_SERIES or stars is None:
        return None
    above = SETTER.sub("", head[:m.start()].lower().split("bd rating")[0]).split("+")[0]
    by = REVIEWER.findall(above)
    who = re.sub(r"[^a-z0-9 &]", "", by[-1]).strip() if by else ""
    return series, number, who or f"{series} {day:%a %Y}", stars


def gather_stars():
    """{series: {number: [[reviewer, stars], ...]}} of every cached review."""
    reviews = []
    for pid, row in sorted(media_manifest.posts(bigdave.POSTS).items()):
        if bigdave.series_and_number({"title": {"rendered": row["title"]}}, "")[0] not in enjoyment.STAR_SERIES:
            continue
        post = json.loads((bigdave.POSTS / f"{pid}.json").read_text(encoding="utf-8"))
        day = datetime.date.fromisoformat(row["date"][:10])
        found = review(html.unescape(row["title"]), head_of(post["content"]["rendered"]), day)
        if found:
            reviews.append((*found, day))
    return file_reviews(reviews, printed({f"{s}-{n}" for s, n, *_ in reviews}))


def printed(pids):
    """{puzzle id: the day it was printed} of those we hold."""
    out = {}
    for pid, path in puzzle_paths.find_many(pids).items():
        day = json.loads(path.read_bytes()).get("date")
        if day:
            out[pid] = datetime.date.fromisoformat(day)
    return out


def file_reviews(reviews, days):
    """gather_stars()'s table: one rating a reviewer, and a signed one over the
    unsigned hints post it usually repeats."""
    out = {}
    for series, number, who, stars, day in reviews:
        day_printed = days.get(f"{series}-{number}")
        if day_printed and abs(day - day_printed) <= LATE:
            out.setdefault(series, {}).setdefault(str(number), {})[who] = stars
    for puzzles in out.values():
        for number, by in puzzles.items():
            signed = {w: n for w, n in by.items() if not re.search(r" \d{4}$", w)}
            puzzles[number] = [[w, n] for w, n in sorted((signed or by).items())]
    return out


# ------------------------------------------------------------- comments

WHOLE = r"(?:puzzle|crossword|stuff|setting|solve|challenge|workout|offering|grid|clue?ing|clues)"
GOOD = (r"(?:excellent|lovely|great|super|superb|brilliant|terrific|fine|nice|good|cracking|wonderful|clever|splendid|"
        r"delightful|beautiful|fantastic|first[- ]rate|witty|amusing|elegant|satisfying|entertaining|pleasant|neat|"
        r"classy|inventive|ingenious|top)")
#: A comment that praises the puzzle. Of ten wordings tried on the odd-numbered
#: Times dailies this repeats best between two halves of a puzzle's comments;
#: counting complaints as well repeats worse, since few are made.
PRAISE = re.compile(
    rf"\benjoyed\b|\benjoyable\b|\bfun\b|\b{GOOD}(?:,? (?:and|but|if) \w+)? {WHOLE}\b|\bloved (?:this|it|the puzzle)\b|"
    r"\bsatisfying\b|\bentertaining\b|\bdelightful\b|\bwitty\b|\bcracker\b|\bliked this\b|\ba (?:delight|joy|treat)\b", re.I)
#: And one that takes it back: "didn't really enjoy", "not much fun".
DENIAL = re.compile(
    r"(?:n[’']t|\bnot|\bnever|\bhardly|\bless|\blittle|\bfew|\bnothing|\bno)\W+(?:\w+\W+){0,3}"
    r"(?:enjoy\w*|fun|satisfying|entertaining|liked?|love)\b|\bunenjoyable\b", re.I)
#: "Thanks", "+1": too short to say either way.
MIN_LETTERS = 25


def praises(comment):
    return bool(PRAISE.search(comment)) and not DENIAL.search(comment)


#: A Times for the Times post's title names its puzzle's number: "Times 28,123 ...",
#: "Quick Cryptic 2,345 ...", "Sunday Times 4,987 ...". These are the titles
#: of other puzzles the blog covers, which are left out.
TITLE_OTHER = re.compile(r"mephisto|jumbo|listener|monthly|club special|\bTLS\b", re.I)
TITLE_TIMES = re.compile(r"(?<!\d)(\d{2})[,.]?(\d{3})(?!\d)")
TITLE_QUICK = re.compile(r"\b(?:QC|quick)\D{0,20}(\d{1,4})\b", re.I)
TITLE_SUNDAY = re.compile(r"\b(?:ST|Sunday Times)\D{0,15}(\d{4})\b")
#: A post found by its title's number is the puzzle's only if this many of the
#: puzzle's answers (five letters or more) appear in what its readers wrote.
TITLE_ANSWERS = 3
TITLE_ANSWER_LETTERS = 5


def title_puzzle(title):
    """The puzzle id a post's title names, or None."""
    if TITLE_OTHER.search(title):
        return None
    quick, sunday, times = TITLE_QUICK.search(title), TITLE_SUNDAY.search(title), TITLE_TIMES.search(title)
    return (f"timesquick-{quick.group(1)}" if quick else f"sundaytimes-{sunday.group(1)}" if sunday
            else f"times-{times.group(1)}{times.group(2)}" if times else None)


def answers_named(solutions, thread):
    """How many of the puzzle's answers of TITLE_ANSWER_LETTERS letters or more are written in `thread`."""
    n = 0
    for solution in solutions:
        letters = validate_base.letters(solution)
        if len(letters) >= TITLE_ANSWER_LETTERS and re.search(
                r"(?<![A-Za-z])" + r"[\s\-'’]{0,2}".join(letters) + r"(?![A-Za-z])", thread, re.I):
            n += 1
    return n


def sidecar_posts(blog, series, ids):
    """{post id: [puzzle ids]} of the puzzles whose .blog sidecar names a post of `blog` (`ids` maps a post's link to its id)."""
    out = {}
    for name in series:
        for pid, facts in blog_store.rows(name):
            post = ids.get((facts.get("url") or "").rstrip("/")) if facts.get("blog") == blog else None
            if post:
                out.setdefault(post, []).append(pid)
    return out


def title_candidates(posts, joined):
    """{post id: puzzle id} of the posts no sidecar joins whose title names a puzzle we hold
    and no sidecar has joined to a post of its own."""
    taken = {pid for pids in joined.values() for pid in pids}
    named = {}
    for post, row in posts.items():
        pid = None if post in joined else title_puzzle(html.unescape(row["title"]))
        if pid and pid not in taken:
            named[post] = pid
    held = puzzle_paths.find_many(sorted(set(named.values())))
    return {post: pid for post, pid in named.items() if pid in held}, held


def comments_by_post(texts_of=(), joined=None, tally=None):
    """({post id: [comments, praising]}, {post id: [(commenter, text) of every comment]}): the
    first with replies left out, since they answer each other; the second only for the posts
    `texts_of`. With a `tally`, each comment on a post of `joined` ({post id: [puzzle ids]}) is
    also given to it. The commenter is only to count a person once; it is never written anywhere."""
    by, said_by = {}, {}
    for month in tftt.months():
        for row in json.loads((tftt.BLOG / "comments" / f"{month}.json").read_text(encoding="utf-8")):
            post, said = row["post"], tftt.text(row["content"]["rendered"]).strip()
            who = row.get("author_name") or f"#{row['id']}"
            if post in texts_of:
                said_by.setdefault(post, []).append((who, said))
            elif tally is not None and post in joined:
                for pid in joined[post]:
                    tally.add(pid, who, said)
            if row.get("parent") or len(said) < MIN_LETTERS:
                continue
            n = by.setdefault(post, [0, 0])
            n[0] += 1
            n[1] += praises(said)
    return by, said_by


def puzzle_answers(path):
    """[(clue id, answer)] of the puzzle file at `path`: what a commenter names a clue by."""
    return [(entry_id(e), e["solution"]) for e in json.loads(Path(path).read_bytes())["entries"] if e.get("solution")]


def title_joins(candidates, held, texts):
    """{post id: puzzle id} of the candidates whose readers wrote TITLE_ANSWERS of the puzzle's
    answers; where two posts name one puzzle, the one with more comments."""
    chosen = {}
    for post, pid in sorted(candidates.items(), key=lambda kv: (-len(texts.get(kv[0], ())), kv[0])):
        if pid in chosen.values() or post not in texts:
            continue
        solutions = [e.get("solution") for e in json.loads(held[pid].read_bytes())["entries"]]
        if answers_named(solutions, " \n ".join(texts[post])) >= TITLE_ANSWERS:
            chosen[post] = pid
    return chosen


def gather_comments():
    """{(file, source): table} for the Times for the Times: the hearts' {series: {number: [comments,
    praising]}} of every commented Times puzzle (those a sidecar joins to a post, then those whose
    post only names the number in its title), and the clues solvers picked (tools/solver_pick.py)."""
    ids, out = tftt.post_ids(), {}
    joined = sidecar_posts("timesforthetimes", tftt.SERIES, ids)
    candidates, held = title_candidates(media_manifest.posts(tftt.BLOG / "posts"), joined)
    tally = solver_pick.Tally("timesforthetimes")
    by, said_by = comments_by_post(set(candidates), joined, tally)
    texts = {post: [text for _, text in said] for post, said in said_by.items()}
    for post, pids in joined.items():
        for pid in pids:
            if by.get(post):
                out.setdefault(pid.rpartition("-")[0], {})[pid.rpartition("-")[2]] = by[post]
    for post, pid in title_joins(candidates, held, texts).items():
        if by.get(post):
            out.setdefault(pid.rpartition("-")[0], {})[pid.rpartition("-")[2]] = by[post]
        for who, text in said_by[post]:
            tally.add(pid, who, text)
    files = {**puzzle_paths.find_many(sorted(tally.cued)), **held}
    return {("enjoyment", "comments"): out, ("picks", "timesforthetimes"): tally.table(lambda pid: puzzle_answers(files[pid]))}


# ------------------------------------------------------- fifteensquared

#: The fifteensquared series we keep threads of, and the one whose threads are big
#: enough to say how much a puzzle was enjoyed: the Guardian daily. The others'
#: are a handful of comments each.
FIFTEEN_SERIES = ("cryptic", "quiptic", "everyman", "independent", "indysunday")
FIFTEEN_HEARTS = ("cryptic",)


def fifteen_text(rendered):
    """A fifteensquared comment as plain text, what it quotes of another comment left out."""
    body = re.sub(r"<blockquote.*?</blockquote>", " ", rendered, flags=re.S)
    return html.unescape(TAG.sub(" ", re.sub(r"</p>|<br ?/?>", "\n", body))).strip()


def fifteensquared_threads():
    """{puzzle id: [(commenter, text), ...]} of every cached thread of FIFTEEN_SERIES, or None
    where this machine holds no fifteensquared comments. The commenter is only to count a
    person once; it is never written anywhere."""
    root = downloads.FIFTEENSQUARED
    if not (root / "comments").is_dir():
        return None
    ids = {r["link"].rstrip("/"): i for i, r in media_manifest.posts(root / "posts").items()}
    have = media_manifest.comment_keys(root / "comments")
    out = {}
    for post, pids in sidecar_posts("fifteensquared", FIFTEEN_SERIES, ids).items():
        if str(post) not in have:
            continue
        try:
            rows = json.loads((root / "comments" / f"{post}.json").read_text(encoding="utf-8"))
        except OSError:
            continue
        said = [(row.get("author_name") or f"#{row['id']}", fifteen_text(row["content"]["rendered"])) for row in rows]
        for pid in pids:
            out[pid] = said
    return out


def praised_by_person(thread):
    """[people, those who praised] of a fifteensquared thread: one say a person (their
    comments together), a comment too short to say anything left out. Replies stay in:
    in this thread they are as much a verdict as the rest."""
    said = {}
    for who, text in thread:
        if len(text) >= MIN_LETTERS:
            said[who] = said.get(who, False) or praises(text)
    return [len(said), sum(said.values())]


def gather_fifteensquared():
    """{(file, source): table} for fifteensquared, or None with no cache here: the Guardian daily's
    hearts ({series: {number: [people, praising]}}), and the clues its commenters picked, of all
    FIFTEEN_SERIES."""
    threads = fifteensquared_threads()
    if threads is None:
        return None
    out, tally = {}, solver_pick.Tally("fifteensquared")
    for pid, thread in sorted(threads.items()):
        series, _, number = pid.rpartition("-")
        n = praised_by_person(thread)
        if series in FIFTEEN_HEARTS and n[0]:
            out.setdefault(series, {})[number] = n
        for who, text in thread:
            tally.add(pid, who, text)
    files = puzzle_paths.find_many(sorted(tally.cued))
    return {("enjoyment", "fifteensquared"): out,
            ("picks", "fifteensquared"): tally.table(lambda pid: puzzle_answers(files[pid]))}


# ------------------------------------------------- Big Dave's readers

#: The series whose commenters on bigdave44.com say how much a puzzle was enjoyed
#: (enjoyment.py READERS OF BIG DAVE: which passed, which did not).
BIGDAVE_HEARTS = ("telegraph",)
#: A rating as a reader types it: "2.5*", "3**", "***", "**½"; or, beside one that has its star, "2.5".
NUMERAL = r"\d(?:\.\d{1,2}|\s?½)?"
STARRED = rf"(?:{NUMERAL}\s?\*{{1,2}}|\*{{1,5}}\s?[½+]?)"
UNSTARRED = rf"(?:{STARRED}|{NUMERAL})"
#: "2*/4*", "**/****", "2/4*", "2*\4*": difficulty, then enjoyment. With no star it is a fraction or two clues.
OWN_STARS = re.compile(rf"(?<![\w*/.\\-])({UNSTARRED})\s?[/\\]\s?({UNSTARRED})(?![\w*/\\])")
#: "2* and 4*", "***, ****".
OWN_STARS_LISTED = re.compile(r"(?<![\w*/.\\-])(\d(?:\.\d{1,2})?\s?\*|\*{1,5})\s?(?:&|,|and)\s?(\d(?:\.\d{1,2})?\s?\*|\*{1,5})(?![\w*/\\])")
#: "4* for enjoyment", "enjoyment ****".
OWN_ENJOYMENT = re.compile(
    rf"(?<![\w*/.-])({NUMERAL}\s?\*|\*{{1,5}})\s?(?:for |of |in )?(?:the |my )?(?:enjoyment|enjoyability|pleasure|fun)\b|"
    rf"\benjoyment\b[^\w*]{{0,4}}(?:of |was |at |is |a )?({NUMERAL}\s?\*|\*{{1,5}})(?![\w*])", re.I)


def own_stars(said):
    """"3.5*" is 3.5, "**½" and "**+" 2.5; None for what is not one to five."""
    m = re.match(r"\d(?:\.\d{1,2})?", said.strip())
    n = (float(m.group()) if m else said.count("*")) + (0.5 if "½" in said or "+" in said else 0)
    return min(n, 5.0) if 0 < n <= 5.5 else None


def reader_stars(text):
    """The stars for enjoyment a comment gives the puzzle, or None."""
    for m in OWN_STARS.finditer(text):
        if "*" in m.group():
            pair = own_stars(m.group(1)), own_stars(m.group(2))
            if None not in pair:
                return pair[1]
    m = OWN_STARS_LISTED.search(text)
    if m:
        return own_stars(m.group(2))
    m = OWN_ENJOYMENT.search(text)
    return own_stars(m.group(1) or m.group(2)) if m else None


def bigdave_threads():
    """{puzzle id: {commenter: [what they wrote, ...]}} of every cached thread of BIGDAVE_HEARTS,
    replies left out, a prize puzzle's hints and its review together; or None where this machine
    holds no bigdave44 comments. The commenter is only to count a person once and to know their
    usual stars; it is never written anywhere."""
    cache = bigdave.BLOG.comments
    if not cache.is_dir():
        return None
    posts = {}
    for post, row in media_manifest.posts(bigdave.POSTS).items():
        series, number = bigdave.series_and_number({"title": {"rendered": row["title"]}}, "")
        if series in BIGDAVE_HEARTS:
            posts[int(post)] = f"{series}-{number}", datetime.date.fromisoformat(row["date"][:10])
    days = printed({pid for pid, _ in posts.values()})
    posts = {post: pid for post, (pid, day) in posts.items() if pid in days and abs(day - days[pid]) <= LATE}
    out = {}
    for month in sorted(media_manifest.comment_keys(cache)):
        for row in json.loads((cache / f"{month}.json").read_text(encoding="utf-8")):
            pid = posts.get(row["post"])
            if pid and not row.get("parent"):
                who = row.get("author_name") or f"#{row['id']}"
                out.setdefault(pid, {}).setdefault(who, []).append(fifteen_text(row["content"]["rendered"]))
    return out


def reader_table(threads):
    """{series: {number: [people, praising, starrers, stars, squares]}} (tools/enjoyment.py) of bigdave_threads()."""
    stars, out = {}, {}
    for pid, people in threads.items():
        series, _, number = pid.rpartition("-")
        row = out.setdefault(series, {}).setdefault(number, [0, 0, 0, 0, 0])
        for who, texts in people.items():
            given = [n for n in map(reader_stars, texts) if n is not None]
            said = [praises(t) for t in texts if len(t) >= MIN_LETTERS]
            if given:
                stars.setdefault(series, {}).setdefault(number, []).append([who, sum(given) / len(given)])
            elif said:
                row[0] += 1
                row[1] += any(said)
    usual = enjoyment.reviewer_means(stars)
    for series, puzzles in stars.items():
        for number, ratings in puzzles.items():
            above = [n - usual[who] for who, n in ratings]
            out[series][number][2:] = [len(above), round(sum(above), 2), round(sum(x * x for x in above), 2)]
    return {s: {n: row for n, row in puzzles.items() if row[0] or row[2]} for s, puzzles in out.items()}


def gather_bigdave():
    threads = bigdave_threads()
    return None if threads is None else {("enjoyment", "bigdave"): reader_table(threads)}


# ------------------------------------------------- Cracking the Cryptic

def ctc_tables(moments, reasons, verdicts):
    """{(file, source): table} from tools/ctc_transcripts.py's files: for each puzzle they
    filmed and somebody judged, [their verdict on it, clues they praised] where they said
    either; and those clues. Of two videos of a puzzle, the stronger verdict stands."""
    puzzle = {v["video"]: v["puzzle"] for v in moments["videos"] if v.get("puzzle") and v["video"] in verdicts}
    praised, said = {}, {}
    for m in moments["moments"]:
        if m.get("entry") and m["video"] in puzzle and (reasons.get(m["id"]) or {}).get("verdict") == "praise":
            praised.setdefault(puzzle[m["video"]], set()).add(f"{m['entry']['number']}-{m['entry']['direction']}")
    for video, pid in puzzle.items():
        said[pid] = max(said.get(pid, 0), verdicts[video][0], key=abs)
    liked, picks = {}, {}
    for pid, verdict in said.items():
        series, _, number = pid.rpartition("-")
        clues = praised.get(pid, ())
        if verdict or clues:
            liked.setdefault(series, {})[number] = [verdict, len(clues)]
        if clues:
            picks.setdefault(series, {})[number] = sorted(clues, key=lambda e: (int(e.split("-")[0]), e))
    return {("enjoyment", "ctc"): liked, ("picks", solver_pick.CTC): picks}


def gather_ctc():
    return ctc_tables(*(json.loads((enjoyment.DATA.parent / f"ctc_{kind}.json").read_text(encoding="utf-8"))
                        for kind in ("moments", "reasons", "verdicts")))


# ------------------------------------------------------------------ file

def dump(data):
    """The file's text: one line a puzzle, so a day's news is a day's lines."""
    parts = []
    for source, table in sorted(data.items()):
        series = [f' "{s}": {{\n' + ",\n".join(
            f'"{n}":{json.dumps(v, ensure_ascii=False, separators=(",", ":"))}'
            for n, v in sorted(puzzles.items(), key=lambda kv: int(kv[0]))) + "}" for s, puzzles in sorted(table.items())]
        parts.append(f'"{source}": {{\n' + ",\n".join(series) + "}")
    return "{" + ",\n".join(parts) + "}\n"


#: Sources whose cache lives only where the comments were fetched (the CI runner has none): a
#: run without it is not a failure, and the file keeps what it says.
HOME_ONLY = ("fifteensquared", "bigdave")


def main(only=()):
    """Gather every source, or only those named (a tree that holds some series' puzzles but not
    all cannot rebuild the stars, and would otherwise lose them)."""
    files = {"enjoyment": (enjoyment.load(), enjoyment.DATA), "picks": (solver_pick.load(), solver_pick.DATA)}
    rc = 0
    for job, gather in (("stars", lambda: {("enjoyment", "stars"): gather_stars()}),
                        ("comments", gather_comments), ("fifteensquared", gather_fifteensquared),
                        ("bigdave", gather_bigdave), ("ctc", gather_ctc)):
        if only and job not in only:
            continue
        try:
            tables = gather()
        except (OSError, SystemExit) as err:   # no cache or no manifest here
            tables = None
            print(f"{job}: {err}", file=sys.stderr)
        if tables is None:
            print(f"{job}: nothing gathered here; left as it was", file=sys.stderr)
            rc = rc if job in HOME_ONLY else 1
            continue
        for (name, source), found in tables.items():
            data = files[name][0]
            had, has = (sum(map(len, (t or {}).values())) for t in (data.get(source), found))
            # A cache half restored would silently drop ratings; none is ever withdrawn in bulk.
            if not found or has < 0.98 * had:
                print(f"{name} {source}: {has:,} puzzles found, {had:,} on file; left as they were", file=sys.stderr)
                rc = 1
                continue
            data[source] = found
            print(f"{name} {source}: {has:,} puzzles")
    for data, path in files.values():
        text = dump(data)
        assert json.loads(text) == data
        path.write_text(text, encoding="utf-8")
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
