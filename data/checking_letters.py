"""
Checking-letter hint matching for the curated book.

For each clue in a device's curated book_selection(), finds one other
same-device clue that shares a letter with it, so the clue page can show a
small hint chip ("Box 2 - Clue 16, Box 4") and the solutions page can
highlight the same box when the answer is revealed.

Matching prefers a *distinctive* letter -- one that appears exactly once in
both answers, so the box position is unambiguous -- and falls back to any
shared letter (first occurrence in each word) if no distinctive match
exists. Validated against the real curated corpus: every chapter-scale set
of curated clues has at least one same-chapter letter match for every
clue, but a pure-distinctive rule leaves some clues with none, hence the
fallback.

Matches are same-device only, computed fresh from the current
book_selection() rather than stored on the clue -- book_order can change
under curation, and this is cheap to recompute, so nothing here is
persisted to the JSONL (unlike book_order/reserved, which are genuine
editorial decisions worth keeping durable).
"""

import sys
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent.parent))
from data import store


def compute_checking_letters(device: str) -> dict[str, dict]:
    """
    Returns {clue_id: hint} for every clue in the device's curated
    book_selection(), where hint is:
        {
            "own_box":   1-indexed letter position in this clue's answer,
            "ref_id":    the referenced clue's id,
            "ref_order": the referenced clue's book_order,
            "ref_box":   1-indexed letter position in the referenced answer,
            "letter":    the shared letter,
            "distinctive": True if the letter is unambiguous in both words,
        }
    A clue with no same-device letter overlap at all (not expected at
    normal chapter sizes, but possible for a very small or unlucky
    curated set) is simply omitted from the returned dict.
    """
    clues = store.book_selection(device)
    result: dict[str, dict] = {}

    for src in clues:
        src_answer = src["answer"]
        distinctive_match: Optional[dict] = None
        fallback_match: Optional[dict] = None

        for tgt in clues:
            if tgt["id"] == src["id"]:
                continue
            tgt_answer = tgt["answer"]
            shared_letters = sorted(set(src_answer) & set(tgt_answer))
            if not shared_letters:
                continue

            if fallback_match is None:
                letter = shared_letters[0]
                fallback_match = {
                    "own_box": src_answer.index(letter) + 1,
                    "ref_id": tgt["id"],
                    "ref_order": tgt["book_order"],
                    "ref_box": tgt_answer.index(letter) + 1,
                    "letter": letter,
                    "distinctive": False,
                }

            for letter in shared_letters:
                if src_answer.count(letter) == 1 and tgt_answer.count(letter) == 1:
                    distinctive_match = {
                        "own_box": src_answer.index(letter) + 1,
                        "ref_id": tgt["id"],
                        "ref_order": tgt["book_order"],
                        "ref_box": tgt_answer.index(letter) + 1,
                        "letter": letter,
                        "distinctive": True,
                    }
                    break

            if distinctive_match:
                break

        chosen = distinctive_match or fallback_match
        if chosen:
            result[src["id"]] = chosen

    return result


if __name__ == "__main__":
    for device in store.DEVICES:
        hints = compute_checking_letters(device)
        clues = store.book_selection(device)
        distinctive = sum(1 for h in hints.values() if h["distinctive"])
        print(f"{device:<12} {len(hints)}/{len(clues)} matched "
              f"({distinctive} distinctive, {len(hints) - distinctive} fallback)")
