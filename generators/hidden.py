"""
Hidden word candidate generator.

The answer must appear as a contiguous substring spanning at least one word
boundary in a natural carrier phrase. The carrier phrase becomes the fodder.

Strategy:
  1. Build a large sentence corpus from NLTK's gutenberg/brown samples
     (freely available, no copyright issues).
  2. For each candidate answer word, scan corpus sentences for the answer
     as a case-insensitive substring that crosses at least one word boundary.
  3. Score matches by how natural the surrounding phrase reads.
"""

import re
import sys
import os
from typing import Optional

# ---------------------------------------------------------------------------
# Corpus setup
# ---------------------------------------------------------------------------

def _build_sentence_corpus() -> list[str]:
    """Return a large list of plain English sentences."""
    try:
        import nltk
        from nltk.corpus import brown, gutenberg
        sents = []
        for fileid in brown.fileids()[:20]:
            for sent in brown.sents(fileid):
                s = " ".join(sent)
                if 6 <= len(s.split()) <= 18:
                    sents.append(s.lower())
        for fileid in gutenberg.fileids()[:5]:
            for sent in gutenberg.sents(fileid):
                s = " ".join(sent)
                if 6 <= len(s.split()) <= 18:
                    sents.append(s.lower())
        return sents
    except Exception as e:
        print(f"Corpus load failed: {e}")
        print("Run: python -m nltk.downloader brown gutenberg")
        return []


def _build_answer_pool() -> list[str]:
    try:
        from nltk.corpus import words as nltk_words
        from wordfreq import word_frequency
        all_words = set(
            w.lower() for w in nltk_words.words()
            if w.isalpha() and w == w.lower()
        )
        pool = sorted(
            [w for w in all_words
             if 4 <= len(w) <= 8 and word_frequency(w, "en") >= 2e-6],
            key=lambda w: -word_frequency(w, "en"),
        )
        return pool
    except ImportError:
        return []


# ---------------------------------------------------------------------------
# Core finder
# ---------------------------------------------------------------------------

def find_hidden_carriers(
    answer: str,
    sentences: list[str],
    max_results: int = 8,
) -> list[dict]:
    """
    Find sentences where the answer is hidden across a word boundary.
    Returns list of carrier dicts with the phrase and boundary positions.
    """
    answer = answer.lower()
    results = []

    for sent in sentences:
        # strip punctuation for matching, preserve for display
        clean = re.sub(r"[^a-z ]", "", sent).strip()
        if answer not in clean.replace(" ", ""):
            continue

        words = clean.split()
        joined = "".join(words)

        idx = joined.find(answer)
        while idx != -1:
            # Find which word boundaries this spans
            pos = 0
            boundary_found = False
            carrier_words = []
            word_start = 0
            in_answer_start = idx
            in_answer_end = idx + len(answer)

            for w in words:
                wend = word_start + len(w)
                # check overlap with answer span
                if wend > in_answer_start and word_start < in_answer_end:
                    carrier_words.append(w)
                    # boundary found if answer doesn't start at beginning of first word
                    # AND doesn't end at end of last word (or spans >1 word)
                    if word_start < in_answer_start or wend > in_answer_end:
                        boundary_found = True
                word_start = wend

            if boundary_found and 2 <= len(carrier_words) <= 5:
                # Extract a slightly larger context for the clue surface
                phrase = " ".join(carrier_words)
                results.append({
                    "carrier_phrase": phrase,
                    "carrier_words": carrier_words,
                    "context": clean,
                })
                if len(results) >= max_results:
                    return results

            idx = joined.find(answer, idx + 1)

    return results


# ---------------------------------------------------------------------------
# Batch generation
# ---------------------------------------------------------------------------

def generate_candidates(
    n: int = 50,
    exclude_answers: Optional[set] = None,
) -> list[dict]:
    """
    Generate up to `n` hidden-word candidate skeletons.
    """
    sentences = _build_sentence_corpus()
    if not sentences:
        print("No corpus available.")
        return []

    answer_pool  = _build_answer_pool()
    exclude      = exclude_answers or set()
    candidates   = []
    seen_answers: set = set()

    for answer in answer_pool:
        if answer.upper() in exclude or answer.upper() in seen_answers:
            continue

        carriers = find_hidden_carriers(answer, sentences)
        if not carriers:
            continue

        best = carriers[0]
        candidates.append({
            "device":     "hidden",
            "answer":     answer.upper(),
            "length":     len(answer),
            "fodder":     best["carrier_words"],
            "all_carriers": [c["carrier_phrase"] for c in carriers],
            "indicator":  "",
            "definition": "",
            "surface":    "",
            "status":     "draft",
            "notes":      f"context: {best['context'][:80]}",
        })
        seen_answers.add(answer.upper())

        if len(candidates) >= n:
            break

    return candidates


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import json
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
    from data.store import load

    existing = {c["answer"].upper() for c in load("hidden")}
    print(f"Excluding {len(existing)} existing answers\n")
    print("Loading corpus...")

    candidates = generate_candidates(n=60, exclude_answers=existing)
    print(f"Generated {len(candidates)} candidates:\n")
    for c in candidates:
        print(f"  {c['answer']:12} ({c['length']}) <- {c['fodder']}")
        print(f"    context: {c['notes']}")
