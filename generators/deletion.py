"""
Deletion candidate generator.

The answer is found by removing exactly one letter from *inside* a longer
source word — not from the very front or back. E.g. CHAT loses its H to
become CAT; CART loses its R to become CAT.

This is deliberately restricted to interior removals (never the first or
last letter). If the removed letter sat at either edge, the source word
would contain the answer as a literal, unbroken prefix or suffix — e.g.
HAVEN contains HAVE outright — which would make it impossible to satisfy
both "fodder must appear in the surface" and "answer must not appear in
the surface" at once. An interior removal breaks up the answer's letters
inside the source word, the same way hidden-word answers are only safe
once they span a word boundary.

Strategy:
  1. Build a common-word set from NLTK's words corpus, filtered by frequency.
  2. For each candidate answer, try inserting each letter of the alphabet at
     each interior position and check whether the result is a valid,
     common word (the source).
"""

import sys
import os
import string
from typing import Optional


def _build_pools() -> tuple[list[str], set]:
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
    common = set(
        w for w in all_words
        if 3 <= len(w) <= 9 and word_frequency(w, "en") >= 1e-6
    )
    answer_pool = sorted(
        [w for w in common if 4 <= len(w) <= 8],
        key=lambda w: -word_frequency(w, "en"),
    )
    return answer_pool, common


# ---------------------------------------------------------------------------
# Core finder
# ---------------------------------------------------------------------------

def find_deletion_sources(answer: str, word_set: set) -> list[dict]:
    """
    Return possible {source, position} pairs for the given answer, where
    `position` is the interior index (1 <= position <= len(answer)-1) the
    extra letter was inserted at in the source word.
    """
    results = []
    for i in range(1, len(answer)):
        for letter in string.ascii_lowercase:
            source = answer[:i] + letter + answer[i:]
            if source in word_set:
                results.append({"source": source, "position": i})
    return results


# ---------------------------------------------------------------------------
# Batch generation
# ---------------------------------------------------------------------------

def generate_candidates(
    n: int = 50,
    exclude_answers: Optional[set] = None,
) -> list[dict]:
    from wordfreq import word_frequency

    answer_pool, word_set = _build_pools()
    exclude = exclude_answers or set()

    candidates = []
    seen_answers: set = set()

    for answer in answer_pool:
        if answer.upper() in exclude or answer.upper() in seen_answers:
            continue

        sources = find_deletion_sources(answer, word_set)
        if not sources:
            continue
        sources.sort(key=lambda s: -word_frequency(s["source"], "en"))
        best = sources[0]

        candidates.append({
            "device":      "deletion",
            "answer":      answer.upper(),
            "length":      len(answer),
            "fodder":      [best["source"]],
            "position":    best["position"],
            "all_sources": sources,
            "indicator":   "",
            "definition":  "",
            "surface":     "",
            "status":      "draft",
            "notes":       f"interior letter at position {best['position']}",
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

    existing = {c["answer"].upper() for c in load("deletion")}
    print(f"Excluding {len(existing)} existing answers\n")

    candidates = generate_candidates(n=60, exclude_answers=existing)
    print(f"Generated {len(candidates)} candidates:\n")
    for c in candidates:
        print(f"  {c['answer']:12} ({c['length']}) <- '{c['fodder'][0]}' ({c['notes']})")
