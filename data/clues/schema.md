# Clue Schema

Each clue stored as one JSON object per line in `{device}.jsonl`.

## Fields

```json
{
  "id": "anagram_001",
  "device": "anagram",
  "answer": "WORKING",
  "length": 7,
  "fodder": ["king", "row"],
  "indicator": "scrambled",
  "definition": "functioning well",
  "surface": "Functioning well once king row was scrambled (7)",
  "status": "approved",
  "notes": ""
}
```

## Field rules

- `id`: `{device}_{seq:03d}` — never reuse, never renumber
- `device`: one of `anagram | hidden | charade | homophone | double_def | reversal | deletion`
- `answer`: uppercase
- `length`: must equal `len(answer)` — validated on write
- `fodder`: list of strings; concatenated letters must be anagram of answer (anagram),
  substring carrier words (hidden), parts in order (charade), source word (homophone),
  two definitions (double_def), source word reversed (reversal), source word one
  letter longer (deletion)
- `indicator`: the word used in surface text
- `definition`: plain English synonym used at start or end of surface
- `surface`: the full clue text including enumeration `(n)` at end
- `status`: `draft | approved | rejected`
- `notes`: freeform, used for rejection reasons or edge-case flags
- `reserved` (optional): `true` if the clue is spent as a worked example in
  front matter — set via `data/store.py:mark_reserved()`. Excluded from
  `approved()` by default.
- `book_order` (optional): 1-indexed position within this device's chapter
  in the curated ~150-clue book, distinct from the full approved pool. Set
  via `data/store.py:set_book_selection()`, read via `book_selection()`.
  Absent/`None` means the clue is not in this curated book. This is the
  position the checking-letter hint chip system refers to (e.g. "Clue 16"
  means `book_order == 16` for that device).

## Validation rules (enforced by validators/validate.py)

- No em dashes anywhere in surface
- Answer not present in surface (case-insensitive)
- Enumeration `(n)` matches `length`
- Fodder letters verify mechanically per device
- No duplicate answers within a device section
- No duplicate surfaces across entire corpus
