"""
Reversal candidate generator.

The answer is found by reading another word's letters backward.
E.g. STAR read backward is RATS.

Strategy:
  1. Build a word pool from NLTK's words corpus, filtered by frequency and length.
  2. For each word, reverse it and check whether the reversal is also a real,
     sufficiently common word (and not a palindrome).
  3. Prefer the more frequent spelling as the answer; the other becomes the
     fodder (the word that gets reversed).
"""

import sys
import os
from typing import Optional


def _build_pool() -> list[str]:
    try:
        from nltk.corpus import words as nltk_words
        from wordfreq import word_frequency
    except ImportError:
        print("Run: pip install nltk wordfreq && python -m nltk.downloader words")
        sys.exit(1)

    all_words = set(
        w.lower() for w in nltk_words.words()
        if w.isalpha() and w == w.lower()
    )
    pool = sorted(
        [w for w in all_words
         if 3 <= len(w) <= 9 and word_frequency(w, "en") >= 1e-6],
        key=lambda w: -word_frequency(w, "en"),
    )
    return pool


# ---------------------------------------------------------------------------
# Batch generation
# ---------------------------------------------------------------------------

def generate_candidates(
    n: int = 50,
    exclude_answers: Optional[set] = None,
) -> list[dict]:
    """
    Generate up to `n` reversal candidate skeletons.
    Excludes answers already in `exclude_answers`.
    """
    from wordfreq import word_frequency

    pool = _build_pool()
    pool_set = set(pool)
    exclude = exclude_answers or set()

    candidates = []
    seen_pairs: set = set()
    seen_answers: set = set()

    for w in pool:
        rev = w[::-1]
        if rev == w or rev not in pool_set:
            continue

        pair_key = tuple(sorted([w, rev]))
        if pair_key in seen_pairs:
            continue
        seen_pairs.add(pair_key)

        # Prefer the more frequent spelling as the puzzle answer.
        if word_frequency(w, "en") >= word_frequency(rev, "en"):
            answer, source = w, rev
        else:
            answer, source = rev, w

        if answer.upper() in exclude or answer.upper() in seen_answers:
            continue
        seen_answers.add(answer.upper())

        candidates.append({
            "device":     "reversal",
            "answer":     answer.upper(),
            "length":     len(answer),
            "fodder":     [source],
            "indicator":  "",
            "definition": "",
            "surface":    "",
            "status":     "draft",
            "notes":      "",
        })
        if len(candidates) >= n:
            break

    return candidates


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
    from data.store import load

    existing = {c["answer"].upper() for c in load("reversal")}
    print(f"Excluding {len(existing)} existing answers\n")

    candidates = generate_candidates(n=60, exclude_answers=existing)
    print(f"Generated {len(candidates)} candidates:\n")
    for c in candidates:
        print(f"  {c['answer']:12} ({c['length']}) <- '{c['fodder'][0]}' reversed")
