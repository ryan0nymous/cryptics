"""
Tests for validators and store integrity.
Run with: python -m pytest tests/ -v
"""

import json
import sys
import os
import tempfile
import shutil
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from validators.validate import validate, validate_surface


# ---------------------------------------------------------------------------
# Validator tests
# ---------------------------------------------------------------------------

class TestAnagramValidator:
    def _clue(self, **kwargs):
        base = {
            "id": "anagram_001",
            "device": "anagram",
            "answer": "WORKING",
            "length": 7,
            "fodder": ["king", "row"],
            "indicator": "scrambled",
            "definition": "functioning",
            "surface": "Functioning well once king row was scrambled (7)",
            "status": "approved",
            "notes": "",
        }
        base.update(kwargs)
        return base

    def test_valid_anagram(self):
        ok, reason = validate(self._clue())
        assert ok, reason

    def test_letter_mismatch(self):
        ok, reason = validate(self._clue(fodder=["king", "rows"]))
        assert not ok
        assert "mismatch" in reason.lower()

    def test_extra_letter(self):
        ok, reason = validate(self._clue(fodder=["kings", "row"]))
        assert not ok

    def test_valid_three_word_fodder(self):
        # HISTORY = shy + riot (7)
        ok, reason = validate(self._clue(
            answer="HISTORY", length=7,
            fodder=["shy", "riot"],
            surface="The past was a twisted shy riot (7)",
        ))
        assert ok, reason


class TestHiddenValidator:
    def _clue(self, **kwargs):
        base = {
            "id": "hidden_001",
            "device": "hidden",
            # ARCHER hidden in "march errand" — spans boundary
            "answer": "ARCHER",
            "length": 6,
            "fodder": ["march", "errand"],
            "indicator": "inside",
            "definition": "bowman",
            "surface": "Bowman found inside march errand (6)",
            "status": "approved",
            "notes": "",
        }
        base.update(kwargs)
        return base

    def test_valid_hidden(self):
        ok, reason = validate(self._clue())
        assert ok, reason

    def test_answer_not_spanning_boundary(self):
        # "hero" alone contains "her" — should fail boundary check
        ok, reason = validate(self._clue(
            answer="HER", length=3,
            fodder=["hero", "ine"],
            surface="Female pronoun inside hero ine (3)",
        ))
        assert not ok

    def test_answer_missing(self):
        ok, reason = validate(self._clue(answer="XYZ", length=3))
        assert not ok


class TestCharadeValidator:
    def _clue(self, **kwargs):
        base = {
            "id": "charade_001",
            "device": "charade",
            "answer": "CANNOT",
            "length": 6,
            "fodder": ["can", "not"],
            "indicator": "",
            "definition": "is unable to",
            "surface": "Is unable to — can not? (6)",
            "status": "approved",
            "notes": "",
        }
        base.update(kwargs)
        return base

    def test_valid_charade(self):
        ok, reason = validate(self._clue())
        assert ok, reason

    def test_wrong_order(self):
        ok, reason = validate(self._clue(fodder=["not", "can"]))
        assert not ok

    def test_three_parts(self):
        ok, reason = validate(self._clue(
            answer="SUNLIT", length=6,
            fodder=["sun", "l", "it"],
            surface="Bright sunlit day, literally sun, l, it (6)",
        ))
        assert ok, reason


class TestHomophoneValidator:
    def _clue(self, **kwargs):
        base = {
            "id": "homophone_001",
            "device": "homophone",
            "answer": "KNIGHT",
            "length": 6,
            "fodder": ["night"],
            "indicator": "sounds like",
            "definition": "chess piece",
            "surface": "Chess piece sounds like the dark part of the day (6)",
            "status": "approved",
            "notes": "",
        }
        base.update(kwargs)
        return base

    def test_valid_homophone(self):
        ok, reason = validate(self._clue())
        assert ok, reason

    def test_same_word(self):
        ok, reason = validate(self._clue(fodder=["knight"]))
        assert not ok

    def test_wrong_pronunciation(self):
        ok, reason = validate(self._clue(fodder=["day"]))
        assert not ok

    def test_two_fodder_words_rejected(self):
        ok, reason = validate(self._clue(fodder=["night", "time"]))
        assert not ok


class TestDoubleDefValidator:
    def _clue(self, **kwargs):
        base = {
            "id": "double_def_001",
            "device": "double_def",
            "answer": "BANK",
            "length": 4,
            "fodder": ["financial institution", "slope of a river"],
            "indicator": "",
            "definition": "financial institution / slope of a river",
            "surface": "Financial institution by the slope of a river (4)",
            "status": "approved",
            "notes": "",
        }
        base.update(kwargs)
        return base

    def test_valid_double_def(self):
        ok, reason = validate(self._clue())
        assert ok, reason

    def test_identical_definitions(self):
        ok, reason = validate(self._clue(
            fodder=["financial institution", "financial institution"]
        ))
        assert not ok

    def test_missing_second_def(self):
        ok, reason = validate(self._clue(fodder=["financial institution"]))
        assert not ok

    def test_empty_definition(self):
        ok, reason = validate(self._clue(fodder=["", "slope of a river"]))
        assert not ok


# ---------------------------------------------------------------------------
# Surface validator tests
# ---------------------------------------------------------------------------

class TestSurfaceValidator:
    def _base(self):
        return {
            "answer": "KNIGHT",
            "length": 6,
            "fodder": ["night"],
            "indicator": "sounds like",
            "surface": "Chess piece sounds like night, the dark part of the day (6)",
        }

    def test_valid_surface(self):
        ok, reason = validate_surface(self._base())
        assert ok, reason

    def test_em_dash(self):
        c = self._base()
        c["surface"] = "Chess piece \u2014 sounds like the dark part of the day (6)"
        ok, _ = validate_surface(c)
        assert not ok

    def test_double_dash(self):
        c = self._base()
        c["surface"] = "Chess piece -- sounds like the dark (6)"
        ok, _ = validate_surface(c)
        assert not ok

    def test_answer_in_surface(self):
        c = self._base()
        c["surface"] = "The knight sounds like the dark part of the day (6)"
        ok, _ = validate_surface(c)
        assert not ok

    def test_missing_enumeration(self):
        c = self._base()
        c["surface"] = "Chess piece sounds like the dark part of the day"
        ok, _ = validate_surface(c)
        assert not ok

    def test_wrong_enumeration(self):
        c = self._base()
        c["surface"] = "Chess piece sounds like the dark part of the day (5)"
        ok, _ = validate_surface(c)
        assert not ok

    def test_fodder_missing(self):
        c = self._base()
        c["surface"] = "Chess piece sounds like something (6)"
        ok, _ = validate_surface(c)
        assert not ok

    def test_indicator_missing(self):
        c = self._base()
        c["surface"] = "Chess piece night the dark part of the day (6)"
        ok, _ = validate_surface(c)
        assert not ok


# ---------------------------------------------------------------------------
# Anagram letter-count property test
# ---------------------------------------------------------------------------

def test_anagram_letter_counts():
    """All approved anagram clues must have matching letter counts."""
    from data.store import load
    clues = load("anagram")
    for c in clues:
        answer  = c["answer"].lower()
        fodder  = "".join(c["fodder"]).lower()
        assert Counter(answer) == Counter(fodder), (
            f"{c['id']}: {c['answer']} != {''.join(c['fodder'])}"
        )


def test_no_duplicate_answers():
    """No device section should have duplicate answer words."""
    from data.store import load, DEVICES
    for device in DEVICES:
        clues   = load(device)
        answers = [c["answer"].upper() for c in clues]
        assert len(answers) == len(set(answers)), (
            f"Duplicate answers in {device}: "
            f"{[a for a in set(answers) if answers.count(a) > 1]}"
        )


def test_no_em_dashes_in_store():
    """No clue in the store should contain em dashes."""
    from data.store import load_all
    for c in load_all():
        assert "\u2014" not in c["surface"], f"Em dash in {c['id']}"
        assert "--" not in c["surface"], f"Double dash in {c['id']}"
