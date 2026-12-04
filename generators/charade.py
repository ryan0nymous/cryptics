"""
Charade candidate generator.

A charade clue breaks the answer into 2-3 consecutive parts, each with its
own mini-definition. The parts concatenate (in order) to spell the answer.

Strategy:
  - For each candidate answer, find all 2 and 3-part splits where every
    part is a real common word or a recognised cryptic abbreviation.
  - Score by concreteness of the parts.
  - Abbreviation table covers standard cryptic crossword conventions.
"""

import sys
import os
from itertools import product
from typing import Optional

# ---------------------------------------------------------------------------
# Abbreviation table (standard cryptic conventions)
# ---------------------------------------------------------------------------

ABBREVIATIONS: dict[str, list[str]] = {
    # compass
    "n":  ["north"],
    "s":  ["south"],
    "e":  ["east"],
    "w":  ["west"],
    "ne": ["northeast"],
    "nw": ["northwest"],
    "se": ["southeast"],
    "sw": ["southwest"],
    # time
    "am": ["morning", "ante meridiem"],
    "pm": ["afternoon", "post meridiem"],
    "mo": ["month", "monday"],
    "tu": ["tuesday"],
    "we": ["wednesday"],
    "th": ["thursday"],
    "fr": ["friday"],
    "sa": ["saturday"],
    "su": ["sunday"],
    "hr": ["hour"],
    "yr": ["year"],
    "bc": ["before christ"],
    "ad": ["anno domini"],
    # titles / people
    "mr": ["mister"],
    "dr": ["doctor"],
    "ms": ["miss"],
    "st": ["saint", "street"],
    "mp": ["member of parliament"],
    "pm": ["prime minister"],
    "gp": ["doctor", "general practitioner"],
    "vp": ["vice president"],
    "ceo":["chief executive"],
    # music
    "do": ["note"],
    "re": ["note"],
    "mi": ["note"],
    "fa": ["note"],
    "sol":["note"],
    "la": ["note"],
    "ti": ["note"],
    # roman numerals
    "i":  ["one"],
    "v":  ["five"],
    "x":  ["ten"],
    "l":  ["fifty"],
    "c":  ["hundred"],
    "d":  ["five hundred"],
    "m":  ["thousand"],
    "iv": ["four"],
    "vi": ["six"],
    "ix": ["nine"],
    "xi": ["eleven"],
    # misc common cryptic
    "a":  ["one", "article"],
    "an": ["one", "article"],
    "eg": ["for example"],
    "ie": ["that is"],
    "co": ["company"],
    "inc":["company"],
    "ltd":["company"],
    "plc":["company"],
    "uk": ["country", "britain"],
    "us": ["country", "america"],
    "oz": ["australia", "ounce"],
    "rx": ["recipe", "prescription"],
    "no": ["number", "norwegian"],
}


# ---------------------------------------------------------------------------
# Corpus setup
# ---------------------------------------------------------------------------

def _build_word_set() -> set:
    try:
        from nltk.corpus import words as nltk_words
        from wordfreq import word_frequency
        all_words = set(
            w.lower() for w in nltk_words.words()
            if w.isalpha() and w == w.lower()
        )
        return set(
            w for w in all_words
            if word_frequency(w, "en") >= 5e-6
        ) | set(ABBREVIATIONS.keys())
    except ImportError:
        return set(ABBREVIATIONS.keys())


def _build_answer_pool() -> list[str]:
    try:
        from nltk.corpus import words as nltk_words
        from wordfreq import word_frequency
        all_words = set(
            w.lower() for w in nltk_words.words()
            if w.isalpha() and w == w.lower()
        )
        return sorted(
            [w for w in all_words
             if 5 <= len(w) <= 9 and word_frequency(w, "en") >= 2e-6],
            key=lambda w: -word_frequency(w, "en"),
        )
    except ImportError:
        return []


# ---------------------------------------------------------------------------
# Core finder
# ---------------------------------------------------------------------------

def _word_score(w: str) -> int:
    """Higher = more concrete / puzzle-worthy."""
    try:
        from wordfreq import word_frequency
        freq = word_frequency(w, "en")
    except Exception:
        freq = 0.0
    is_abbrev = w in ABBREVIATIONS
    return (
        (len(w) >= 4) * 2 +
        (len(w) >= 5) * 1 +
        (not is_abbrev) * 2 +
        (freq >= 1e-4) * 2 +
        (freq >= 1e-5) * 1
    )


def find_charade_splits(
    answer: str,
    word_set: set,
    max_results: int = 8,
) -> list[list[str]]:
    """
    Return up to max_results orderings of 2-3 parts that concatenate to answer.
    Each part must be in word_set or ABBREVIATIONS.
    """
    answer = answer.lower()
    n = len(answer)
    results = []
    seen: set = set()

    # 2-part splits
    for i in range(1, n):
        p1, p2 = answer[:i], answer[i:]
        if p1 in word_set and p2 in word_set:
            key = (p1, p2)
            if key not in seen:
                seen.add(key)
                score = _word_score(p1) + _word_score(p2)
                results.append((score, [p1, p2]))

    # 3-part splits
    for i in range(1, n - 1):
        for j in range(i + 1, n):
            p1, p2, p3 = answer[:i], answer[i:j], answer[j:]
            if p1 in word_set and p2 in word_set and p3 in word_set:
                key = (p1, p2, p3)
                if key not in seen:
                    seen.add(key)
                    score = _word_score(p1) + _word_score(p2) + _word_score(p3)
                    results.append((score, [p1, p2, p3]))

    results.sort(reverse=True)
    return [parts for _, parts in results[:max_results]]


# ---------------------------------------------------------------------------
# Batch generation
# ---------------------------------------------------------------------------

def generate_candidates(
    n: int = 50,
    exclude_answers: Optional[set] = None,
) -> list[dict]:
    word_set     = _build_word_set()
    answer_pool  = _build_answer_pool()
    exclude      = exclude_answers or set()
    candidates   = []
    seen_answers: set = set()

    for answer in answer_pool:
        if answer.upper() in exclude or answer.upper() in seen_answers:
            continue
        splits = find_charade_splits(answer, word_set)
        if not splits:
            continue
        best = splits[0]
        # Require at least one part >= 3 chars (avoid single-letter-only splits)
        if all(len(p) <= 2 for p in best):
            continue
        parts_display = " + ".join(best)
        candidates.append({
            "device":     "charade",
            "answer":     answer.upper(),
            "length":     len(answer),
            "fodder":     best,
            "all_splits": splits,
            "indicator":  "",
            "definition": "",
            "surface":    "",
            "status":     "draft",
            "notes":      f"parts: {parts_display}",
        })
        seen_answers.add(answer.upper())
        if len(candidates) >= n:
            break

    return candidates


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
    from data.store import load

    existing = {c["answer"].upper() for c in load("charade")}
    print(f"Excluding {len(existing)} existing answers\n")

    candidates = generate_candidates(n=60, exclude_answers=existing)
    print(f"Generated {len(candidates)} candidates:\n")
    for c in candidates:
        parts = " + ".join(c["fodder"])
        print(f"  {c['answer']:12} ({c['length']}) <- {parts}")
