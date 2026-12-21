"""A bare piece that spells the edge word of one leaf's words takes that word."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import wordplay as W
import annotation as A

CLUE = "More likely to be just a stoker going around?"


def fairer(words="a stoker", at=28, gives="FIRER", bare="A"):
    return {"op": "container", "indicators": [{"text": "going around", "at": 35}],
            "parts": [{"words": words, "at": at, "gives": gives, "note": "a stoker tends a fire"}, {"gives": bare}]}


def test_edge_word_moves_to_the_bare_piece():
    t = fairer()
    W._free_swallowed_word(t)
    assert t["parts"][1]["words"] == "a" and t["parts"][1]["at"] == 28
    assert t["parts"][0]["words"] == "stoker" and t["parts"][0]["at"] == 30
    assert t["parts"][0]["note"]


def test_last_word_edge():
    t = fairer(words="stoker a", gives="FIRER")
    W._free_swallowed_word(t)
    assert t["parts"][1]["words"] == "a" and t["parts"][1]["at"] == 35 and t["parts"][0]["words"] == "stoker"


def test_near_misses_stay_as_filed():
    # the leaf spells the letter itself
    t = fairer(gives="AFIRER"); W._free_swallowed_word(t); assert "words" not in t["parts"][1]
    # nothing else would remain in the leaf
    t = fairer(words="a"); W._free_swallowed_word(t); assert "words" not in t["parts"][1]
    # the word is in the middle, not at an edge
    t = fairer(words="the a stoker x"); W._free_swallowed_word(t); assert "words" not in t["parts"][1]
    # two leaves hold the word at an edge
    t = {"op": "charade", "parts": [{"words": "a cat", "at": 0, "gives": "TOM"},
                                    {"words": "dog a", "at": 6, "gives": "REX"}, {"gives": "A"}]}
    W._free_swallowed_word(t); assert "words" not in t["parts"][2]
    # two bare pieces for the same word
    t = fairer(); t["parts"].append({"gives": "A"}); W._free_swallowed_word(t); assert "words" not in t["parts"][1]
    # anagram fodder is literal clue text
    t = {"op": "anagram", "parts": [{"words": "a stoker", "at": 0, "gives": "ASTOKER"}, {"gives": "A"}]}
    W._free_swallowed_word(t); assert t["parts"][0]["words"] == "a stoker"


def tree_with_o(ind="Empty", ind_at=0, host_at=6, o="O"):
    return {"op": "container", "indicators": [{"text": ind, "at": ind_at}],
            "parts": [{"words": "spot", "at": host_at, "gives": "SPOT"}, {"gives": o}]}


def test_empty_piece_is_named_by_the_indicator():
    blocks = [{"clueFragment": "spot", "gives": "SPOT"}, {"gives": "O"}]
    out = A.name_empty_piece(blocks, tree_with_o())
    assert out[1]["clueFragment"] == "Empty" and out[1]["note"]


def test_empty_piece_keeps_the_note_the_run_wrote():
    # telegraph-14254 28-down as first drafted: the noted O was refused and a sound clue withheld
    note = "O looks like the figure zero, which stands for nothing"
    out = A.name_empty_piece([{"clueFragment": "spot", "gives": "SPOT"}, {"gives": "O", "note": note}], tree_with_o())
    assert out[1] == {"clueFragment": "Empty", "gives": "O", "note": note}


def test_empty_piece_near_misses():
    blocks = [{"clueFragment": "spot", "gives": "SPOT"}, {"gives": "O"}]
    for t in (tree_with_o(ind="Inside"),                 # not an emptying word
              tree_with_o(host_at=12),                   # not next to the container's words
              tree_with_o(o="E")):                       # not an O
        out = A.name_empty_piece([dict(b) for b in blocks[:1]] + [{"gives": t["parts"][1]["gives"]}], t)
        assert not out[1].get("clueFragment")
    two = [{"gives": "O"}, {"gives": "O"}]
    assert not A.name_empty_piece(two, tree_with_o())[0].get("clueFragment")


if __name__ == "__main__":
    test_edge_word_moves_to_the_bare_piece(); test_last_word_edge(); test_near_misses_stay_as_filed()
    test_empty_piece_is_named_by_the_indicator(); test_empty_piece_keeps_the_note_the_run_wrote()
    test_empty_piece_near_misses(); print("ok")
