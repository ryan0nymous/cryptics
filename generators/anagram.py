"""
Anagram candidate generator.

Finds answer words with valid, evocative two-word fodder pairs.
Outputs candidate dicts ready for surface-text generation and human review.
Does NOT write to the store — that happens after surface text is added.
"""

from collections import Counter, defaultdict
from typing import Optional
import sys
import os

# ---------------------------------------------------------------------------
# Corpus setup
# ---------------------------------------------------------------------------

def _build_pools():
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

    fodder_pool = set(
        w for w in all_words
        if 3 <= len(w) <= 7 and word_frequency(w, "en") >= 5e-6
    )

    answer_pool = sorted(
        [w for w in all_words
         if 5 <= len(w) <= 8 and word_frequency(w, "en") >= 2e-6],
        key=lambda w: -word_frequency(w, "en"),
    )

    sorted_to_words: dict = defaultdict(list)
    for w in fodder_pool:
        sorted_to_words[tuple(sorted(w))].append(w)

    return fodder_pool, answer_pool, sorted_to_words


# Function words that make poor fodder (short, abstract, unimaginable)
_FUNCTION = {
    "per","and","nor","are","the","for","but","not","its","had","has","was",
    "did","can","may","let","got","put","set","met","ran","sat","ate","cut",
    "hit","led","lit","won","our","her","his","him","who","why","how","any",
    "all","too","yet","ago","via","due","far","see","sir","lay","rep","son",
    "era","ear","gen","one","two","ten","six","now","new","old","own","say",
    "try","get","run","lot","nor","air","die","pro","red","key","ill","rim",
    "duo","cop","lie","fly","aim","shy","ray","sun","ego","pet","fin","ark",
    "jet","hat","ref","art","rat","plan","rose","cell","rest","pen","here",
    "scar","case","lip","sail","said","hurt","site","core","dirt","need",
    "vice","sure","city","boss","pile","limit","dirty","corn","turf",
}

# Words that should not appear as puzzle answers
_SKIP_ANSWERS = {
    "about","after","again","also","another","around","because","before",
    "being","between","during","enough","every","first","getting","going",
    "great","having","however","indeed","just","large","later","least",
    "less","like","little","looking","making","many","more","most","much",
    "myself","never","nothing","often","only","other","over","people",
    "please","quite","rather","really","second","should","since","small",
    "someone","something","still","such","though","thought","three",
    "through","together","under","until","upon","using","very","want",
    "where","which","while","whose","within","without","would","always",
    "against","already","believe","country","company","support","anyone",
    "become","coming","either","except","follow","happen","inside","needed",
    "others","saying","taking","trying","turned","wanted","wonder","better",
    "although","yourself","himself","herself","themselves","ourselves",
    "working","running","talking","thinking","building",
}


# ---------------------------------------------------------------------------
# Core finder
# ---------------------------------------------------------------------------

def find_pairs(
    answer: str,
    fodder_pool: set,
    sorted_to_words: dict,
    min_word_len: int = 3,
    require_concrete: bool = True,
) -> list[tuple[str, str]]:
    """
    Return up to 10 fodder pairs for the given answer, scored by concreteness.
    """
    from wordfreq import word_frequency

    target = Counter(answer.lower())
    results = []
    seen: set = set()

    for w1 in sorted(fodder_pool, key=lambda w: -word_frequency(w, "en")):
        if len(w1) < min_word_len or len(w1) > len(answer) - min_word_len:
            continue
        if any(Counter(w1)[k] > target[k] for k in Counter(w1)):
            continue
        remainder = target - Counter(w1)
        rem_key = tuple(sorted(remainder.elements()))
        for w2 in sorted_to_words.get(rem_key, []):
            if w2 == answer.lower() or w1 == answer.lower():
                continue
            if word_frequency(w2, "en") < 5e-6:
                continue
            pair = tuple(sorted([w1, w2], key=lambda w: -word_frequency(w, "en")))
            if pair in seen:
                continue
            seen.add(pair)
            score = (
                (len(w1) >= 4) * 2 + (len(w2) >= 4) * 2 +
                (w1 not in _FUNCTION) * 3 + (w2 not in _FUNCTION) * 3 +
                word_frequency(w1, "en") * 500 + word_frequency(w2, "en") * 500
            )
            results.append((score, w1, w2))

    results.sort(reverse=True)
    return [(w1, w2) for _, w1, w2 in results[:10]]


# ---------------------------------------------------------------------------
# Batch candidate generation
# ---------------------------------------------------------------------------

def generate_candidates(
    n: int = 50,
    exclude_answers: Optional[set] = None,
    min_concrete_score: int = 4,
) -> list[dict]:
    """
    Generate up to `n` candidate clue skeletons with verified fodder pairs.
    Excludes answers already in `exclude_answers`.
    Returns list of dicts (without surface text — that is added by human/LLM).
    """
    from wordfreq import word_frequency

    fodder_pool, answer_pool, sorted_to_words = _build_pools()
    exclude = exclude_answers or set()

    # De-duplicate anagram groups — only use the most frequent spelling
    from collections import defaultdict as dd
    anagram_groups: dict = dd(list)
    for w in answer_pool:
        anagram_groups[tuple(sorted(w))].append(w)
    unique_answers = sorted(
        [max(g, key=lambda w: word_frequency(w, "en")) for g in anagram_groups.values()],
        key=lambda w: -word_frequency(w, "en"),
    )

    candidates = []
    for answer in unique_answers:
        if answer.upper() in exclude or answer in _SKIP_ANSWERS:
            continue
        pairs = find_pairs(answer, fodder_pool, sorted_to_words)
        if not pairs:
            continue
        # Score the best pair
        w1, w2 = pairs[0]
        score = (
            (len(w1) >= 4) * 2 + (len(w2) >= 4) * 2 +
            (w1 not in _FUNCTION) * 3 + (w2 not in _FUNCTION) * 3
        )
        if score < min_concrete_score:
            continue
        candidates.append({
            "device": "anagram",
            "answer": answer.upper(),
            "length": len(answer),
            "fodder": list(pairs[0]),
            "all_pairs": [list(p) for p in pairs],
            "indicator": "",      # filled at surface-gen stage
            "definition": "",     # filled at surface-gen stage
            "surface": "",        # filled at surface-gen stage
            "status": "draft",
            "notes": "",
        })
        if len(candidates) >= n:
            break

    return candidates


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import json
    import sys

    # Load existing answers to exclude
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
    from data.store import load

    existing = {c["answer"].upper() for c in load("anagram")}
    print(f"Excluding {len(existing)} existing answers")

    candidates = generate_candidates(n=60, exclude_answers=existing)
    print(f"\nGenerated {len(candidates)} candidates:\n")
    for c in candidates:
        w1, w2 = c["fodder"]
        print(f"  {c['answer']:12} ({c['length']}) <- '{w1} + {w2}'")
