"""The "Nice clue" mark: a clue with a joke or pun, a witty definition and no wasted words.

Computed from the stored annotation alone, at one place (is_nice), so a change
to the rule reaches every clue on the next site build. It is never written to a
puzzle file, costs no model call, and reads nothing private (no votes).

The rule, for an annotation as annotation.view() gives it:

  * tight wordplay: cost() <= TIGHT, where cost() is how much the wordplay
    spends on things the clue's words do not earn (filler between the pieces,
    letters picked off a word, a one-letter abbreviation, a crowd of pieces);
    0 means nothing was wasted. A clue with no tree (a double or cryptic
    definition) has nothing to waste and is tight.
  * a `joke` set in `features` and `aptDefinition` true: a joke or pun, a
    witty definition and no wasted words. A missing `features` block, or a
    missing flag, counts for nothing. (`answerInScene` was part of the rule
    until 2026-12-07; held out on puzzles whose clues solvers named, joke +
    aptDefinition + tight picked the named clues as well as the old rule on
    fewer marks, and a joke with no witty definition was named less often.)

The mark is shown beside the explanation, which a solver opens only once the
clue is solved or revealed: it would hint that the definition is a pun.
"""
import re

TIGHT = 0.5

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


def is_nice(ann):
    """Whether a viewed annotation earns the "Nice clue" mark."""
    if not isinstance(ann, dict) or ann.get("seeClue") or ann.get("withheld") or not isinstance(ann.get("features"), dict):
        return False
    f = ann["features"]
    return bool(f.get("joke")) and f.get("aptDefinition") is True and cost(ann) <= TIGHT
