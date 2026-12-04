"""
Homophone and double-definition candidate generators.
"""

import sys
import os
from collections import defaultdict
from typing import Optional


# ===========================================================================
# HOMOPHONE GENERATOR
# ===========================================================================

def _build_homophone_map() -> dict[str, list[str]]:
    """
    Group words by their CMUdict pronunciation.
    Returns {pronunciation_key: [word1, word2, ...]} for pairs only.
    """
    try:
        from nltk.corpus import cmudict
        from nltk.corpus import words as nltk_words
        from wordfreq import word_frequency
    except ImportError:
        return {}

    cmu = cmudict.dict()
    all_words = set(
        w.lower() for w in nltk_words.words()
        if w.isalpha() and w == w.lower()
    )
    common = set(
        w for w in all_words
        if word_frequency(w, "en") >= 5e-6
    )

    by_pron: dict = defaultdict(list)
    for word in common:
        for pron in cmu.get(word, []):
            key = tuple(pron)
            by_pron[key].append(word)

    # Keep only groups with 2+ distinct spellings
    return {
        k: sorted(set(v), key=lambda w: -__import__("wordfreq").word_frequency(w, "en"))
        for k, v in by_pron.items()
        if len(set(v)) >= 2
    }


def generate_homophone_candidates(
    n: int = 50,
    exclude_answers: Optional[set] = None,
) -> list[dict]:
    """
    Generate homophone candidate skeletons.
    The answer and its homophone source word sound identical but are spelled
    differently. fodder = [source_word].
    """
    try:
        from wordfreq import word_frequency
    except ImportError:
        return []

    hmap         = _build_homophone_map()
    exclude      = exclude_answers or set()
    candidates   = []
    seen_answers: set = set()

    # Flatten into (answer, source) pairs, ordered by answer frequency
    pairs = []
    for pron_key, words in hmap.items():
        for i, w_ans in enumerate(words):
            for w_src in words:
                if w_src != w_ans:
                    pairs.append((
                        word_frequency(w_ans, "en"),
                        w_ans,
                        w_src,
                        pron_key,
                    ))

    pairs.sort(reverse=True)

    for freq, answer, source, pron_key in pairs:
        if answer.upper() in exclude or answer.upper() in seen_answers:
            continue
        if len(answer) < 4 or len(answer) > 9:
            continue
        if len(source) < 3:
            continue

        candidates.append({
            "device":     "homophone",
            "answer":     answer.upper(),
            "length":     len(answer),
            "fodder":     [source],
            "indicator":  "",
            "definition": "",
            "surface":    "",
            "status":     "draft",
            "notes":      f"sounds like: {source}",
        })
        seen_answers.add(answer.upper())

        if len(candidates) >= n:
            break

    return candidates


# ===========================================================================
# DOUBLE DEFINITION GENERATOR
# ===========================================================================

def _get_synsets(word: str):
    try:
        from nltk.corpus import wordnet as wn
        return wn.synsets(word)
    except Exception:
        return []


def _definition_summary(synset) -> str:
    """Return a short plain-English gloss."""
    defn = synset.definition()
    # Truncate to first clause
    for sep in [";", ",", " and ", " or "]:
        if sep in defn:
            defn = defn.split(sep)[0]
    return defn.strip()


def generate_double_def_candidates(
    n: int = 50,
    exclude_answers: Optional[set] = None,
) -> list[dict]:
    """
    Generate double-definition candidates.
    These are words with 2+ genuinely distinct senses (different POS or
    very different meanings). fodder = [definition_1, definition_2].
    """
    try:
        from nltk.corpus import words as nltk_words
        from nltk.corpus import wordnet as wn
        from wordfreq import word_frequency
    except ImportError:
        return []

    all_words = set(
        w.lower() for w in nltk_words.words()
        if w.isalpha() and w == w.lower()
    )
    answer_pool = sorted(
        [w for w in all_words
         if 4 <= len(w) <= 8 and word_frequency(w, "en") >= 5e-6],
        key=lambda w: -word_frequency(w, "en"),
    )

    exclude      = exclude_answers or set()
    candidates   = []
    seen_answers: set = set()

    for answer in answer_pool:
        if answer.upper() in exclude or answer.upper() in seen_answers:
            continue

        synsets = wn.synsets(answer)
        if len(synsets) < 2:
            continue

        # Find synsets with distinct POS or very different definitions
        by_pos: dict = defaultdict(list)
        for s in synsets:
            by_pos[s.pos()].append(s)

        def_pairs = []

        # Best: same word, different POS (e.g. noun vs verb)
        pos_list = list(by_pos.keys())
        for i in range(len(pos_list)):
            for j in range(i + 1, len(pos_list)):
                s1 = by_pos[pos_list[i]][0]
                s2 = by_pos[pos_list[j]][0]
                d1 = _definition_summary(s1)
                d2 = _definition_summary(s2)
                if d1 and d2 and d1.lower() != d2.lower():
                    def_pairs.append((d1, d2, pos_list[i], pos_list[j]))

        # Fallback: same POS, first two distinct definitions
        if not def_pairs and len(synsets) >= 2:
            d1 = _definition_summary(synsets[0])
            d2 = _definition_summary(synsets[1])
            if d1 and d2 and d1.lower() != d2.lower():
                def_pairs.append((d1, d2, synsets[0].pos(), synsets[1].pos()))

        if not def_pairs:
            continue

        d1, d2, pos1, pos2 = def_pairs[0]
        candidates.append({
            "device":     "double_def",
            "answer":     answer.upper(),
            "length":     len(answer),
            "fodder":     [d1, d2],
            "indicator":  "",      # double defs typically have no indicator
            "definition": f"{d1} / {d2}",
            "surface":    "",
            "status":     "draft",
            "notes":      f"pos: {pos1}/{pos2}",
        })
        seen_answers.add(answer.upper())

        if len(candidates) >= n:
            break

    return candidates


# ===========================================================================
# CLI
# ===========================================================================

if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
    from data.store import load

    print("=== HOMOPHONES ===")
    existing_h = {c["answer"].upper() for c in load("homophone")}
    hcands = generate_homophone_candidates(n=30, exclude_answers=existing_h)
    for c in hcands[:20]:
        print(f"  {c['answer']:10} ({c['length']}) sounds like: {c['fodder'][0]}")

    print("\n=== DOUBLE DEFINITIONS ===")
    existing_d = {c["answer"].upper() for c in load("double_def")}
    dcands = generate_double_def_candidates(n=30, exclude_answers=existing_d)
    for c in dcands[:20]:
        d1, d2 = c["fodder"]
        print(f"  {c['answer']:10} ({c['length']}): '{d1[:30]}' / '{d2[:30]}'")
