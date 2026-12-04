"""
Mechanical validators for each cryptic device.
Each validator takes a clue dict and returns (ok: bool, reason: str).
These check wordplay correctness only — surface quality is a separate concern.
"""

from collections import Counter
from typing import Optional

try:
    from nltk.corpus import cmudict
    _CMU = cmudict.dict()
except Exception:
    _CMU = {}


# ---------------------------------------------------------------------------
# Public interface
# ---------------------------------------------------------------------------

def validate(clue: dict) -> tuple[bool, str]:
    """Route to the correct device validator."""
    device = clue.get("device")
    validators = {
        "anagram":    _validate_anagram,
        "hidden":     _validate_hidden,
        "charade":    _validate_charade,
        "homophone":  _validate_homophone,
        "double_def": _validate_double_def,
        "reversal":   _validate_reversal,
        "deletion":   _validate_deletion,
    }
    fn = validators.get(device)
    if not fn:
        return False, f"Unknown device: {device}"
    return fn(clue)


def validate_surface(clue: dict) -> tuple[bool, str]:
    """
    Surface-text checks independent of device mechanics.
    Returns (ok, reason).
    """
    surface = clue.get("surface", "")
    answer  = clue.get("answer", "").lower()

    if "\u2014" in surface or "--" in surface:
        return False, "Em dash in surface"
    if answer in surface.lower():
        return False, f"Answer '{answer}' visible in surface"

    import re
    m = re.search(r"\((\d+)\)", surface)
    if not m:
        return False, "No enumeration in surface"
    if int(m.group(1)) != clue.get("length", -1):
        return False, f"Enumeration ({m.group(1)}) != length ({clue.get('length')})"

    fodder = clue.get("fodder", [])
    for word in fodder:
        if word.lower() not in surface.lower():
            return False, f"Fodder word '{word}' not found in surface"

    indicator = clue.get("indicator", "")
    if indicator and indicator.lower() not in surface.lower():
        return False, f"Indicator '{indicator}' not found in surface"

    return True, "ok"


# ---------------------------------------------------------------------------
# Device validators
# ---------------------------------------------------------------------------

def _validate_anagram(clue: dict) -> tuple[bool, str]:
    answer = clue["answer"].lower()
    fodder = "".join(clue["fodder"]).lower()
    if Counter(answer) != Counter(fodder):
        return False, (
            f"Letter mismatch: answer={sorted(answer)} "
            f"fodder={sorted(fodder)}"
        )
    return True, "ok"


def _validate_hidden(clue: dict) -> tuple[bool, str]:
    """
    fodder is a list of words forming the carrier phrase.
    The answer must appear as a contiguous substring spanning at least one
    word boundary within the joined carrier phrase.
    """
    answer  = clue["answer"].lower()
    carrier = "".join(clue["fodder"]).lower()
    joined  = " ".join(clue["fodder"]).lower()

    if answer not in carrier:
        return False, f"Answer '{answer}' not found as substring in '{carrier}'"

    # Must span a word boundary (not entirely within one word)
    for word in clue["fodder"]:
        if answer in word.lower():
            return False, (
                f"Answer '{answer}' is contained entirely within "
                f"single word '{word}' — must span a boundary"
            )

    return True, "ok"


def _validate_charade(clue: dict) -> tuple[bool, str]:
    """
    fodder is an ordered list of parts whose concatenation equals the answer.
    """
    answer = clue["answer"].lower()
    concat = "".join(clue["fodder"]).lower()
    if concat != answer:
        return False, (
            f"Charade parts '{'+'.join(clue['fodder'])}' "
            f"concatenate to '{concat}', not '{answer}'"
        )
    return True, "ok"


def _validate_homophone(clue: dict) -> tuple[bool, str]:
    """
    fodder is a one-element list containing the homophone source word.
    The source word must have the same CMUdict pronunciation as the answer.
    """
    answer = clue["answer"].lower()
    if len(clue["fodder"]) != 1:
        return False, "Homophone fodder must be exactly one word"
    source = clue["fodder"][0].lower()

    if not _CMU:
        return False, "CMUdict not available — cannot validate homophone"

    ans_prons  = _CMU.get(answer, [])
    src_prons  = _CMU.get(source, [])

    if not ans_prons:
        return False, f"Answer '{answer}' not in CMUdict"
    if not src_prons:
        return False, f"Source '{source}' not in CMUdict"

    # Accept if any pronunciation pair matches
    ans_set = {tuple(p) for p in ans_prons}
    src_set = {tuple(p) for p in src_prons}

    if ans_set & src_set:
        if answer == source:
            return False, "Answer and source are the same word"
        return True, "ok"

    return False, (
        f"No matching pronunciation: "
        f"'{answer}' {ans_prons[0]} vs '{source}' {src_prons[0]}"
    )


def _validate_reversal(clue: dict) -> tuple[bool, str]:
    """
    fodder is a one-element list containing the source word.
    Reading the source word's letters backward must spell the answer exactly.
    """
    answer = clue["answer"].lower()
    if len(clue["fodder"]) != 1:
        return False, "Reversal fodder must be exactly one word"
    source = clue["fodder"][0].lower()

    if source[::-1] != answer:
        return False, (
            f"Reversed '{source}' = '{source[::-1]}', not '{answer}'"
        )
    if source == answer:
        return False, "Answer and source are identical — not a true reversal (palindrome)"
    return True, "ok"


def _validate_deletion(clue: dict) -> tuple[bool, str]:
    """
    fodder is a one-element list containing the longer source word.
    Removing exactly one letter from the source (from any single position)
    must spell the answer exactly.
    """
    answer = clue["answer"].lower()
    if len(clue["fodder"]) != 1:
        return False, "Deletion fodder must be exactly one word"
    source = clue["fodder"][0].lower()

    if len(source) != len(answer) + 1:
        return False, (
            f"Source '{source}' ({len(source)} letters) must be exactly one "
            f"letter longer than answer '{answer}' ({len(answer)} letters)"
        )

    for i in range(len(source)):
        if source[:i] + source[i + 1:] == answer:
            return True, "ok"

    return False, f"No single-letter removal from '{source}' yields '{answer}'"


def _validate_double_def(clue: dict) -> tuple[bool, str]:
    """
    fodder is a two-element list: [definition_1, definition_2].
    Both must be non-empty and distinct.
    No automated synonym check — quality is enforced in review.
    """
    if len(clue["fodder"]) != 2:
        return False, "Double definition requires exactly 2 fodder elements"
    d1, d2 = clue["fodder"]
    if not d1.strip() or not d2.strip():
        return False, "Both definitions must be non-empty"
    if d1.lower().strip() == d2.lower().strip():
        return False, "Both definitions are identical"
    return True, "ok"
