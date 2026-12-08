"""The "Nice clue" mark: a tight, witty clue, or one whose every word is both definition and wordplay.

Computed from the stored annotations alone, at one place (is_nice), so a change
to the rule reaches every clue on the next site build. It is never written to a
puzzle file, costs no model call, and reads nothing private (no votes).

The rule, for an annotation as annotation.view() gives it. Either

  * it is witty and tight: a `joke` set in `features`, `aptDefinition` true, and
    cost() <= TIGHT, where cost() is how much the wordplay spends on things the
    clue's words do not earn (filler between the pieces, letters picked off a
    word, a one-letter abbreviation, a crowd of pieces); 0 means nothing was
    wasted. A clue with no tree (a double or cryptic definition) has nothing to
    waste. A missing `features` block, or a missing flag, counts for nothing; or
  * it is an &lit: the whole clue is the definition and the whole clue is the
    wordplay (is_and_lit, which also turns away the few marked `andLit` with
    wordplay outside the definition, such as "Hair dew. (anagram)").

But not

  * a clue whose wordplay picks letters out of its words (PICKED: hidden words,
    initials, every other letter), nor
  * a cryptic or double definition in a puzzle made mostly of them
    (mostly_definitions): there a pun is how every clue works, not a nice one.

Why, measured 2026-12-08 on puzzles kept aside from the tuning. The share of
marked clues that two or more commenters named went from 19.3% to 19.8% on the
Times papers and from 24.5% to 25.2% on the rest; the share Cracking the Cryptic
praised on film from 22.9% to 24.1%. An &lit that picks no letters was named 26%
and 33% of the time and praised 37%, whatever it spends. In puzzles mostly made
of definitions (the Canberra Times of the 1960s-80s) a model not told which
clues were marked found 61% of the marked definitions weak; elsewhere
they were as good as any. Tried and dropped: a cap on marks per puzzle (it
removed more good marks than weak ones), a bar for every definition (on modern
papers a marked cryptic definition is the mark solvers name most), and
`answerInScene` (2026-12-07).

How many clues carry the mark cannot be compared between papers yet: puzzles
explained from 2026-11-04 to 12-08 carry a third as many flagged clues as those before,
inside every paper, because the explainer was told to leave out a flag that was a no.
tools/reflag.py asks again for those.

The mark is shown beside the explanation, which a solver opens only once the
clue is solved or revealed: it would hint that the definition is a pun.
"""
import re

TIGHT = 0.5

# Clue types (annotation.OP_TYPE): definitions doing all the work, and letters picked out of words.
DEFINITION = {"cryptic_definition", "double_definition"}
PICKED = {"hidden_word", "letter_selection"}

# Words that join definition and wordplay without being wasted: 0.25 each.
PLAIN = set("and with of in for to is from by on as or a an the at has are be its it's that's thats &".split())
# Wordier links: 0.5 each. Any other link word is filler: 0.75.
LINKV = set("""getting when having gets being showing making that makes shows given giving gives get make finding finds found
producing produces provides providing creating creates seen see become becomes becoming after before but where which this
these into needs needing taking takes one's here's there's it it'll he's she's they're was were using put bringing brings
leads leading causing causes offering revealing then so over next meeting join joins joining have made seeing shown
accompanying beside above following putting facing""".split())
# Clue words that stand for "some random person": a name they give is a filler pick.
RANDOM_PERSON = set("man boy girl woman lady fellow chap lad guy male female bloke lass miss someone person".split())
# Words too vague to earn the single letter they give (note=N, key=A...): 0.25 extra.
VAGUE = set("note key point points direction quarter pole bearing player partner character letter number unknown quantity "
            "bit river vessel drug doctor worker figure ring circle".split())
NAMES = set("""AL ALAN ALEC ALEX ALF ALI ALICE AMY ANA ANDY ANN ANNA ANNE ANITA ART ARTHUR AVA BEA BELLA BEN BERT BERNIE BESS BETH
BETTY BILL BOB BRAD BRIAN CAL CARL CARLA CARO CAROL CATH CHAS CHRIS CLAIRE CLARA CLEM CLIVE COLIN CRAIG CYRIL DAN DANA DAVE
DAVID DEAN DEB DEBS DEE DEN DENIS DEREK DI DIANA DIANE DICK DINAH DON DORA DOT DREW ED EDDIE EDGAR EDITH EDNA EDIE ELI ELLA
ELLE ELLEN ELSA ELSIE EMMA ENID ERIC ERICA ERIN ERNIE ERROL ETHEL ETTA EVA EVAN EVE EWAN FLO FLORA FRAN FRANK FRED GARY GENE
GEORGE GERALD GERRY GINA GRETA GUS GWEN HAL HANK HANNAH HARRY HEIDI HELEN HENRY HERB HUGH IAN IDA INA INES INGRID IRA IRENE
IRIS IRMA IVAN IVOR IVY JACK JAKE JAMES JAN JANE JANET JEAN JEN JENNY JERRY JESS JESSE JILL JIM JO JOAN JOE JOHN JOSH JUDE
JULIA JUNE KAREN KATE KATIE KAY KEITH KEN KENNY KEVIN KIM KIT KITTY LAURA LEAH LEN LENA LENNY LEO LEON LES LESLIE LEW LIAM
LILY LINDA LISA LIZ LOIS LOLA LORNA LOU LOUIS LUCY LUKE LYNN MABEL MAE MAISIE MARC MARIA MARIE MARK MARTIN MARTINA MARY MAT
MATT MAUD MAUREEN MAX MAY MEG MEL MIA MICK MIKE MILES MO MOIRA MOLLY MONA MYRA NAN NANCY NAT NATALIE NED NEIL NELL NICK
NIGEL NINA NOEL NORA NORM NORMA NORMAN OLGA OLIVE OSCAR OTTO PAM PAT PATRICK PAUL PAULA PEG PENNY PERCY PETE PETER PHIL
POLLY RACHEL RAE RALPH RAY REG RENE REX RHODA RICH RITA ROB ROBERT ROD ROGER RON RONALD RORY ROSA ROSE ROSIE ROY RUBY RUTH
SADIE SAL SALLY SAM SANDRA SARA SARAH SEAN SID SIMON STAN STELLA STEVE STU SUE SUSAN SUSIE TED TERESA TERRY TESS THEA TIM
TINA TOBY TOM TONI TONY TRACEY TRISHA UNA URSULA VAL VERA VI VIC VICTOR VIV WALLY WALT WILL WIN WINNIE ZOE MERV LIONEL CLARE
CHARLES NICO AMOS ABE ABEL ADAM ADA AGNES AIDAN HERMAN SELMA THELMA GILES LANA LENORE BRENDA SHEILA NADINE TOMMY TAMARA
ANGELA ANGUS BASIL BARRY""".split())
# Ops that pick letters out of a word (first, last, alternate...).
SELECT = {"first", "last", "middle", "outer", "alternate", "regular", "nth"}


def _letters(s):
    return re.sub("[^A-Z]", "", (s or "").upper())


def _words(s):
    return [t for t in re.findall(r"[A-Za-z']+|&", (s or "").replace("’", "'").lower()) if t.strip("'")]


def _walk(node, parent=None):
    if isinstance(node, dict):
        yield node, parent
        for p in node.get("parts") or []:
            yield from _walk(p, node)


def cost(ann):
    """How much of the clue's wordplay is not earned: 0 = nothing wasted. `ann`
    is a viewed annotation (its `wordplay`, `linkWords` and `answer`). The link
    and filler total is not capped, which a gate of 0.5 cannot tell from a cap."""
    total = 0.0
    for run in ann.get("linkWords") or []:
        for t in _words(run):
            if t not in ("s", "'s"):
                total += .25 if t in PLAIN else .5 if t in LINKV else .75
    answer = _letters(ann.get("answer"))
    nodes = list(_walk(ann.get("wordplay")))
    selecting = [n for n, p in nodes if n.get("words") and ((p or {}).get("op") in SELECT or n.get("op") in SELECT)]
    picked = {id(n) for n in selecting}
    initials = [n for n, _ in nodes if n.get("words") and id(n) not in picked and len(_letters(n.get("gives"))) == 1
                and len(_letters(n["words"])) > 1 and _letters(n["gives"]) in (_letters(n["words"])[0], _letters(n["words"])[-1])]
    # An acrostic or the like: every letter of the answer is picked, so each pick is earned.
    spelt_by_picks = bool(selecting) and len(selecting) + len(initials) >= 3 and len(selecting) + len(initials) == len(answer)
    pieces = 0
    for node, parent in nodes:
        words = node.get("words")
        if node.get("parts") or not words:
            continue
        op, pop = node.get("op"), (parent or {}).get("op")
        gives = _letters(node.get("gives"))
        pieces += 1
        selects = op in SELECT or pop in SELECT
        if spelt_by_picks and (selects or (len(gives) == 1 and _letters(words)[:1] == gives or _letters(words)[-1:] == gives and len(gives) == 1)):
            continue
        if selects:
            if pop in SELECT and len([q for q in parent["parts"] if q.get("words")]) > 1:
                continue
            left = len(_letters(node.get("yields") if op in SELECT else parent.get("yields"))) or len(words.split())
            total += .75 if left <= 1 else .25 if left == 2 else 0
            continue
        if op == "hidden" or pop == "hidden":
            # Words of the fodder that the hidden answer does not touch are padding.
            ws = [_letters(x) for x in words.split()]
            joined = "".join(ws)
            for target in (answer, answer[::-1]):
                i = joined.find(target)
                if i >= 0:
                    p = 0
                    for x in ws:
                        if x and (p + len(x) <= i or p >= i + len(target)):
                            total += 1.0
                        p += len(x)
                    break
            continue
        if not gives or gives == _letters(words):
            continue                    # letters printed in the clue: earned
        heads = set(_words(words))
        if heads & RANDOM_PERSON and gives in NAMES:
            total += 1.0
        elif len(gives) == 1:
            total += .5 + (.25 if heads & VAGUE else 0)
        elif len(gives) == 2:
            total += .25
    if pieces > 3:
        total += .25 * (pieces - 3)
    return total


def is_and_lit(ann):
    """Whether a viewed annotation is an &lit all of whose wordplay is inside its definition."""
    if "and_lit" not in (ann.get("type") or ()):
        return False
    whole = " / ".join(d["text"] for d in ann.get("definitions") or ())
    nodes = [n for n, _ in _walk(ann.get("wordplay"))]
    used = [n["words"] for n in nodes if n.get("words")] + [i["text"] for n in nodes for i in n.get("indicators") or ()]
    return all(text.strip(" .,?!") in whole for text in used)


def is_definition(ann):
    """Whether a viewed annotation is a cryptic or double definition."""
    return bool(DEFINITION & set(ann.get("type") or ()))


def mostly_definitions(puz):
    """Whether more than half the explained clues of a viewed puzzle are cryptic or double definitions."""
    anns = [h["annotation"] for e in puz.get("entries") or () for h in [e, *(e.get("alsoLeads") or [])]
            if isinstance(h.get("annotation"), dict) and not h["annotation"].get("seeClue")]
    return sum(map(is_definition, anns)) > len(anns) / 2


def is_nice(ann, in_mostly_definitions=False):
    """Whether a viewed annotation earns the "Nice clue" mark; `in_mostly_definitions`
    is mostly_definitions() of its puzzle."""
    if not isinstance(ann, dict) or ann.get("seeClue") or ann.get("withheld"):
        return False
    types = set(ann.get("type") or ())
    if is_definition(ann):
        if in_mostly_definitions:
            return False
    elif types & PICKED:
        return False
    elif is_and_lit(ann):
        return True
    f = ann.get("features")
    return isinstance(f, dict) and bool(f.get("joke")) and f.get("aptDefinition") is True and cost(ann) <= TIGHT
