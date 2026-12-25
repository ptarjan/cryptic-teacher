"""Mephisto, Jumbo and TLS PDF pages read with a clue on every light and left unfiled whole for one or two clues no write
may hold: each reader now files the rest with that clue missing (gale_jumbo_read.UNREADABLE_FIX). The readers name the
reason themselves (their due_reason), so no `due` here."""
from fix_reasons import Reason

TEXT = "left unfiled for a doubtful clue before its fix"  # gale_jumbo_read.UNREADABLE_REASON
REASON = Reason(TEXT, rank=2)
