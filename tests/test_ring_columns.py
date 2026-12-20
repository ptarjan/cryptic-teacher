#!/usr/bin/env python3
# RING_COLUMNS: the real words of the Gale Telegraph 1941-03-11 page (No. 4,801; grid x 3283-4009, y 4409-5169): ACROSS in four columns over
# the grid, its end and the DOWN list in the fourth, right of the grid. The default window (ends 40 px past the grid) holds an ACROSS
# heading and no DOWN one (down_unread), and the ringed window finds four columns, not three (the OCR joined a line across the first
# gutter), each with its own edge. Pure functions on the saved words; no page is read.
#
#     python3 tests/test_ring_columns.py
import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import file_archive_org_puzzles as fa
from PIL import Image

fails = 0


def check(name, want, got):
    global fails
    ok = want == got
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok else f" (want {want!r}, got {got!r})"))
    fails += not ok


DEFAULT_WORDS = [
    [3282, 4079, 3547, 4108, "No.4.801 ACR0SS"],
    [3804, 4074, 3946, 4099, "great race"],
    [3967, 4075, 4022, 4095, "(two"],
    [3805, 4096, 3950, 4116, "words-5.8)"],
    [3281, 4116, 3670, 4139, "1 With thissupport13Material"],
    [3718, 4116, 3774, 4137, "for"],
    [3784, 4116, 4023, 4139, "23Ups and downs"],
    [3299, 4139, 3517, 4159, "a cat is probably"],
    [3551, 4138, 3657, 4159, "hides (5)"],
    [3804, 4137, 4020, 4159, "areitsmormal ex-"],
    [3300, 4159, 3518, 4182, "preparing to fight"],
    [3804, 4159, 3948, 4179, "perience (4)"],
    [3536, 4166, 3769, 4184, "14Peculiar_talkof"],
    [3301, 4180, 3510, 4200, "(twowords-4.2\uff09"],
    [3785, 4177, 4022, 4202, "24An old golf club"],
    [3551, 4186, 3699, 4208, "inabiiity (4)"],
    [3280, 4202, 3519, 4229, "4Afirm building"],
    [3808, 4200, 3840, 4218, "(6)"],
    [3536, 4213, 3769, 4234, "17Appears tobe in"],
    [3787, 4219, 4022, 4240, "25 No.this glass has"],
    [3300, 4226, 3333, 4247, "(6)"],
    [3551, 4234, 3769, 4255, "an instruction for"],
    [3803, 4243, 3841, 4260, "no"],
    [3888, 4241, 4021, 4260, "connection"],
    [3283, 4251, 3495, 4271, "10obviously"],
    [3499, 4256, 3517, 4271, "a"],
    [3553, 4255, 3765, 4276, "a power ofattor-"],
    [3804, 4261, 3990, 4283, "with a Jetty (4)"],
    [3299, 4272, 3447, 4293, "songbird (7)"],
    [3553, 4275, 3767, 4297, "ney but actually"],
    [3787, 4282, 4019, 4301, "28Dotheseunder-"],
    [3282, 4296, 3519, 4319, "11Painfulprocess"],
    [3553, 4297, 3767, 4316, "isofnoimport-"],
    [3805, 4302, 4022, 4324, "lingsmake up our"],
    [3298, 4318, 3516, 4340, "in winemakingi7)"],
    [3552, 4317, 3661, 4337, "ance(13)"],
    [3806, 4323, 3937, 4344, "Empire (7)"],
    [3283, 4343, 3517, 4365, "12Bird often seen"],
    [3536, 4343, 3770, 4363, "18 Of coursein this"],
    [3786, 4343, 4020, 4363, "29The sort of glass"],
    [3300, 4365, 3517, 4386, "onboard squares"],
    [3551, 4364, 3771, 4386, "sporting event"],
    [3805, 4364, 4020, 4384, "for a champion at"],
    [3299, 4385, 3335, 4406, "\uff084\uff09"],
    [3550, 4387, 3601, 4407, "vou"],
    [3621, 4387, 3668, 4405, "can"],
    [3687, 4386, 3732, 4407, "see"],
    [3753, 4388, 3771, 4404, "a"],
    [3802, 4383, 4021, 4408, "acard game (7)"],
]

RING_WORDS = [
    [3804, 4074, 3945, 4099, "great race"],
    [3968, 4074, 4023, 4095, "(two"],
    [4037, 4073, 4270, 4096, "30 Scottish river (6)"],
    [3283, 4080, 3546, 4107, "No.4.801 ACR0SS"],
    [3806, 4095, 3950, 4117, "words-5.8)"],
    [4037, 4094, 4272, 4118, "31 Artist's material"],
    [3280, 4115, 3670, 4138, "1 With thissupport13Material"],
    [3718, 4116, 3776, 4137, "for"],
    [3784, 4115, 4023, 4140, "23Ups and downs"],
    [4055, 4117, 4272, 4137, "mainly made  of"],
    [3298, 4138, 3517, 4159, "a cat is probably"],
    [3551, 4139, 3656, 4158, "hides (5)"],
    [3805, 4137, 4021, 4159, "are its mormal ex-"],
    [4055, 4137, 4261, 4160, "artifcial silk (6)"],
    [3300, 4159, 3518, 4182, "preparing to fight"],
    [3806, 4159, 3947, 4179, "perience (4)"],
    [4111, 4158, 4196, 4178, "DOWN"],
    [3535, 4164, 3770, 4184, "14Peculiartalk of"],
    [3301, 4179, 3511, 4200, "(twowords-4.2)"],
    [3784, 4176, 4021, 4202, "24An old golf club"],
    [4036, 4176, 4105, 4199, "1But"],
    [4128, 4179, 4198, 4200, "could"],
    [4211, 4179, 4273, 4200, "this"],
    [3551, 4187, 3700, 4207, "inability (4)"],
    [3279, 4201, 3519, 4229, "4A frm building"],
    [3806, 4198, 3839, 4219, "(6)"],
    [4056, 4201, 4107, 4219, "sort"],
    [4126, 4201, 4157, 4218, "of"],
    [4176, 4202, 4271, 4220, "proverb"],
    [3535, 4213, 3769, 4234, "17Appears tobe in"],
    [3786, 4219, 4022, 4241, "25 No.this glass has"],
    [4055, 4219, 4246, 4241, "bewritten? (6)"],
    [3301, 4225, 3332, 4247, "(6)"],
    [3552, 4233, 3769, 4255, "an instruction for"],
    [3802, 4242, 3842, 4261, "no"],
    [3888, 4241, 4021, 4260, "connection"],
    [4036, 4240, 4177, 4262, "2Picture"],
    [4172, 4240, 4273, 4262, "(ofan"],
    [3282, 4250, 3498, 4271, "10obviously"],
    [3552, 4255, 3767, 4275, "a power ofattor-"],
    [3804, 4261, 3990, 4282, "with a Jetty (4)"],
    [4055, 4262, 4271, 4284, "empty package?)"],
    [3298, 4272, 3448, 4293, "songbird (7)"],
    [3552, 4275, 3767, 4297, "ney but actually"],
    [3786, 4280, 4020, 4303, "28 Do theseunder-"],
    [4058, 4281, 4091, 4302, "(7)"],
    [3283, 4298, 3418, 4316, "11 Painfu!"],
    [3428, 4300, 3519, 4319, "process"],
    [3552, 4297, 3768, 4317, "isofnoimport-"],
    [3804, 4302, 4022, 4324, "lngsmake up our"],
    [4035, 4301, 4272, 4325, "3 One might expect"],
    [3299, 4319, 3516, 4339, "in winemaking(7)"],
    [3551, 4314, 3662, 4340, "ance(13)"],
    [3804, 4321, 3937, 4344, "Empire (7)"],
    [4057, 4322, 4142, 4345, "beauty"],
    [4168, 4323, 4272, 4345, "parlours"],
    [3282, 4343, 3518, 4365, "12Birdoftenseen"],
    [3536, 4343, 3769, 4363, "18 Ofcoursein this"],
    [3785, 4342, 4021, 4364, "29The sort of glass"],
    [4057, 4344, 4084, 4364, "to"],
    [4118, 4345, 4182, 4365, "have"],
    [4215, 4343, 4270, 4367, "oniy"],
    [3300, 4363, 3517, 4386, "on board squares"],
    [3551, 4365, 3654, 4386, "sporting"],
    [3674, 4367, 3769, 4384, "eveni"],
    [3806, 4365, 4020, 4385, "for a champion at"],
    [4055, 4362, 4121, 4386, "these"],
    [4151, 4366, 4271, 4385, "customers"],
    [3298, 4383, 3335, 4408, "(4\uff09"],
    [3551, 4387, 3605, 4407, "vou"],
    [3621, 4386, 3666, 4404, "can"],
    [3687, 4387, 3757, 4406, "see"],
    [3748, 4387, 3775, 4404, "a"],
    [3803, 4381, 4022, 4409, "a card game (7)"],
    [4056, 4384, 4262, 4405, "todealwitn\uff084)"],
    [4037, 4404, 4270, 4427, "5When hard sail-"],
    [4057, 4429, 4271, 4447, "orsmayhaveto"],
    [4055, 4446, 4272, 4468, "eat this course at"],
    [4054, 4468, 4142, 4489, "sea(4)"],
    [4037, 4486, 4116, 4509, "6This"],
    [4148, 4486, 4196, 4511, "has"],
    [4232, 4487, 4274, 4510, "the"],
    [4053, 4509, 4271, 4529, "makings of a bar"],
    [4055, 4529, 4159, 4550, "init(7\uff09"],
    [4037, 4548, 4160, 4572, "7Welghty"],
    [4186, 4548, 4271, 4572, "when"],
    [4055, 4570, 4203, 4593, "headless (6)"],
    [4037, 4591, 4272, 4613, "8T heimperfect"],
    [4059, 4612, 4172, 4635, "language"],
    [4222, 4613, 4274, 4633, "that"],
    [4056, 4633, 4274, 4655, "would please our"],
    [4057, 4655, 4157, 4674, "enemies"],
    [4182, 4652, 4275, 4676, "(two"],
    [4054, 4673, 4206, 4693, "words-6.7)"],
    [4034, 4692, 4273, 4717, "9\"Hangar felt"],
    [4049, 4712, 4272, 4738, "dry\"(anag.\uff09\uff0813)"],
    [4037, 4734, 4271, 4758, "15Thedevilitis"],
    [4054, 4755, 4088, 4779, "(5)"],
    [4037, 4777, 4121, 4799, "16No"],
    [4132, 4776, 4271, 4798, "catcould"],
    [4055, 4799, 4148, 4820, "come"],
    [4138, 4797, 4272, 4820, "fromthis"],
    [4056, 4818, 4165, 4840, "place (5)"],
    [4038, 4839, 4276, 4860, "19 No coarseness,Is"],
    [4055, 4859, 4271, 4881, "the motto for his"],
    [4055, 4880, 4162, 4902, "work(7)"],
    [4035, 4901, 4270, 4923, "20Werethispower"],
    [4054, 4923, 4270, 4945, "to have a cap on"],
    [4055, 4943, 4268, 4963, "its head it would"],
    [4054, 4963, 4269, 4984, "makelittledif-"],
    [4053, 4983, 4190, 5006, "ference(7)"],
    [4035, 5003, 4201, 5027, "21Coldand"],
    [4196, 5004, 4271, 5025, "wet"],
    [4058, 5024, 4270, 5047, "(like a shellfish?)"],
    [4057, 5047, 4089, 5066, "(6)"],
    [4037, 5066, 4270, 5088, "22 No. this \u03b8y is not"],
    [4055, 5087, 4206, 5108, "fabulous(6)"],
    [4036, 5106, 4260, 5130, "26Italian lake(4)"],
    [4036, 5129, 4269, 5150, "27African place to"],
    [4054, 5149, 4259, 5172, "find a grouse \uff084)"],
]


BLANK = Image.new("L", (4477, 6136), 255)  # a page with no print at the window's edge: tele_left_edge leaves it


class Paper:
    margin = 15


GRID, TITLE = (3283, 4409, 4009, 5169), (3273, 4071, 3560, 4121)
PRINTED = BLANK.copy()  # the ringed window's words as ink: ring_gutter cuts at the page's own white between the columns
for x0, y0, x1, y1, _ in RING_WORDS:
    PRINTED.paste(0, (x0, y0, x1, y1))
check("the default window's words: ACROSS, no DOWN", True, fa.down_unread([[DEFAULT_WORDS]]))
check("the ringed window's words hold the DOWN heading", False, fa.down_unread([[RING_WORDS]]))
check("no words, no heading: not this layout", False, fa.down_unread([[]]))
fa.rapid_lines = lambda *a, **k: [RING_WORDS]
# ROW_TOP: a raised window's top is moved to the white row above the line it would cut, never further than its reach, and a top
# already on white stays (Gale Telegraph 1943-06-14: the last raise ended 11 px inside the "No. 5,501 ACROSS" row).
_page = Image.new("L", (400, 200), 255)
_page.paste(0, (50, 60, 300, 85))
check("a top inside a printed row goes to the white row above it", 59, fa.row_top(_page, 0, 400, 71, 25))
check("a top on a white row stays", 100, fa.row_top(_page, 0, 400, 100, 25))
check("no white row in reach: the top asked for", 84, fa.row_top(_page, 0, 400, 84, 10))
check("the page's top edge", 0, fa.row_top(_page, 0, 400, -5, 25))
ring = fa.ringed_columns(PRINTED, GRID, TITLE, "k", Paper())
check("four columns, five edges", 5, len(ring.edges) if ring else None)
if ring:
    check("the gutters fall between the columns", True,
          all(a < 3535 for a in ring.edges[1:2]) and 3519 < ring.edges[1] < 3535 and 3770 < ring.edges[2] < 3785
          and 4023 < ring.edges[3] < 4037)
    check("the last edge is one column wide, not the probe's reach", True, ring.edges[4] < 4372)
spec = importlib.util.spec_from_file_location("ring_columns", os.path.join(ROOT, "tools", "reasons", "20261231_2359_ring_columns.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
fa.specific_fix_reason = lambda r: None
why = "no ACROSS and DOWN lists under the grid"
row = {"edition": "GaleTelegraph1941UKEnglish/1941-03-11", "inputs": "x", "readAt": "2026-01-01T07:45:12+00:00",
       "verdicts": [{"number": 4801, "refused": "no reading parses", "unparsed": {"ch": why, "vlm": why}}]}
check("the refused page is due", True, bool(mod.due(row)))
check("a read after the cutoff is not", False, bool(mod.due(dict(row, readAt="2999-01-01T00:00:00+00:00"))))
check("a page that read is not", False, bool(mod.due(dict(row, verdicts=[{"number": 1, "complete": True}]))))
sys.exit(1 if fails else 0)
