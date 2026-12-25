#!/usr/bin/env python3
"""What a model's tokens cost: the one price table, for the audits' dollars and the burn's pace.

    cost(model, usage)    # dollars, None for a model with no row
    total_cost(model, usage)  # the same for a whole session's summed usage
    weight(model, usage)  # the same dollars in units of an uncached $5/MTok input token;
                          # a model with no row is priced as its family's current one, as Opus if none
    total_weight(model, usage)  # the same for a whole session's summed usage
    price(model)          # the row ($/MTok: input, output, cache read, 5-minute write, 1-hour write), or None

Source: https://platform.claude.com/docs/en/about-claude/pricing (read 2026-12-22). A dated id
("claude-haiku-4-5-20251001") is priced as its undated one. A cache hit is 0.1x the input
price, but 0.05x on Opus and Sonnet 5.5 and 5.6 and 0.025x on Fable 5.1 and 5.2: the rows hold the
price, not a multiplier. A new model needs its row here (a test fails while provenance.ANNOTATOR_MODEL has none).
Until it has one its cost is unknown, never $0: annotate_ledger records null and wakes the room once, naming the id
(12-21: `--model opus` moved to 5.6 and nine rows read $0).
"""
import hashlib
import json
import re

SOURCE = "https://platform.claude.com/docs/en/about-claude/pricing"
PRICES = {
    "claude-fable-5-2": (8, 40, 0.20, 10, 16),
    "claude-fable-5-1": (10, 50, 0.25, 12.5, 20),
    "claude-fable-5": (10, 50, 1, 12.5, 20),
    "claude-opus-5-6": (4, 20, 0.20, 5, 8),
    "claude-opus-5-5": (4, 20, 0.20, 5, 8),
    "claude-opus-5": (5, 25, 0.50, 6.25, 10),
    "claude-opus-4-8": (5, 25, 0.50, 6.25, 10),
    "claude-opus-4-7": (5, 25, 0.50, 6.25, 10),
    "claude-opus-4-6": (5, 25, 0.50, 6.25, 10),
    "claude-opus-4-5": (5, 25, 0.50, 6.25, 10),
    "claude-opus-4-1": (15, 75, 1.50, 18.75, 30),
    "claude-opus-4": (15, 75, 1.50, 18.75, 30),
    "claude-sonnet-5-6": (2, 10, 0.10, 2.5, 4),
    "claude-sonnet-5-5": (2, 10, 0.10, 2.5, 4),
    "claude-sonnet-5": (2, 10, 0.20, 2.5, 4),
    "claude-sonnet-4-6": (3, 15, 0.30, 3.75, 6),
    "claude-sonnet-4-5": (3, 15, 0.30, 3.75, 6),
    "claude-sonnet-4": (3, 15, 0.30, 3.75, 6),
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125, 0.20),
    "claude-haiku-4-5": (1, 5, 0.10, 1.25, 2),
}
# Haiku 5.5 charges these for a request whose prompt (input + cache reads + cache writes) is over 100,000 tokens.
LONG_PROMPT = {"claude-haiku-5-5": (0.50, 2.50, 0.05, 0.625, 1)}
LONG_PROMPT_TOKENS = 100_000
# The row a model of a family with no row of its own (an alias such as "opus") is priced at.
CURRENT = {"fable": "claude-fable-5-2", "opus": "claude-opus-5-6", "sonnet": "claude-sonnet-5-6",
           "haiku": "claude-haiku-5-5"}
# $/MTok of the input price a weight of 1 stands for: the Opus 5 price the burn's weights were first set against.
WEIGHT_UNIT = 5.0
#: Changes with any price; a number cached from weight() under another stamp is stale.
STAMP = hashlib.sha1(json.dumps([PRICES, LONG_PROMPT, CURRENT, WEIGHT_UNIT]).encode()).hexdigest()[:10]

DATED = re.compile(r"-\d{8}$")


def _id(model):
    return DATED.sub("", model or "")


def price(model):
    """The row for this model id, None when it has none."""
    return PRICES.get(_id(model))


def _dollars(model, row, usage):
    cc = usage.get("cache_creation") or {}
    reads = usage.get("cache_read_input_tokens") or 0
    inp = usage.get("input_tokens") or 0
    w5 = (cc.get("ephemeral_5m_input_tokens") or 0) if cc else (usage.get("cache_creation_input_tokens") or 0)
    w1 = cc.get("ephemeral_1h_input_tokens") or 0
    if _id(model) in LONG_PROMPT and inp + reads + w5 + w1 > LONG_PROMPT_TOKENS:
        row = LONG_PROMPT[_id(model)]
    return (inp * row[0] + (usage.get("output_tokens") or 0) * row[1] + reads * row[2]
            + w5 * row[3] + w1 * row[4]) / 1e6


def cost(model, usage):
    """The dollars a message's usage cost, None when the model has no row."""
    row = price(model)
    return None if row is None else _dollars(model, row, usage)


def total_cost(model, usage):
    """The dollars a whole session's summed usage cost, None when the model has no row. A long prompt's rate is per
    request, which a total cannot show, so the total is priced at the base row."""
    row = price(model)
    return None if row is None else _total_dollars(row, usage)


def _total_dollars(row, usage):
    cc = usage.get("cache_creation") or {}
    return ((usage.get("input_tokens") or 0) * row[0] + (usage.get("output_tokens") or 0) * row[1]
            + (usage.get("cache_read_input_tokens") or 0) * row[2] + (cc.get("ephemeral_5m_input_tokens") or 0) * row[3]
            + (cc.get("ephemeral_1h_input_tokens") or 0) * row[4]) / 1e6


def weight(model, usage):
    """A message's tokens at list price, relative to an uncached input token at WEIGHT_UNIT $/MTok.
    A model with no row costs as its family's current one, as Opus when it names none."""
    key = _priced_as(model)
    return _dollars(key, PRICES[key], usage) * 1e6 / WEIGHT_UNIT


def total_weight(model, usage):
    """weight() of a whole session's summed usage, at the base row as total_cost."""
    return _total_dollars(PRICES[_priced_as(model)], usage) * 1e6 / WEIGHT_UNIT


def _priced_as(model):
    key = _id(model)
    return key if key in PRICES else CURRENT[next((f for f in CURRENT if f in (model or "")), "opus")]
