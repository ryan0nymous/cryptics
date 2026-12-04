# Cryptics

A Python pipeline that generates, validates and typesets a book of quick "minute cryptic" clues
across seven kinds of wordplay, and renders it to print-ready PDF with ReportLab.

**[See sample pages from the finished book (PDF)](samples/sample-pages.pdf)**

<img src="samples/preview-chapter.png" width="300" alt="Chapter opener page"> <img src="samples/preview-clues.png" width="300" alt="Clue page with answer boxes and workspace">

## What it does

- **Generators** (`generators/`) propose candidate clue skeletons for each device: anagram, hidden
  word, charade, homophone, double definition, reversal and deletion. They draw on word frequency
  lists and the CMU Pronouncing Dictionary.
- **Validators** (`validators/validate.py`) mechanically prove each clue works: anagram letters
  match, hidden answers span a word boundary, charade parts join up, homophones share a
  pronunciation, reversals and deletions spell the answer. Surface checks reject em dashes, answers
  showing in the clue, wrong enumerations and fodder that isn't in the surface text.
- **The clue store** (`data/store.py`) keeps one JSONL file per device and catches duplicates and
  schema errors on every write. The book uses a curated selection, in a set order per chapter.
- **The renderer** (`renderers/`) lays out chapter openers, two-up clue pages with answer boxes,
  checking-letter hints and solutions on a 5.25 × 8 in trim, then merges everything into one PDF.

The real clue bank (839 clues) and the finished book are not in this repo. Without them the
pipeline runs on 14 made-up sample clues in `data/sample_clues/`.

## How to run it

Python 3.10 or newer.

```bash
pip install -r requirements.txt
python -m nltk.downloader cmudict      # pronunciation data for homophone checks

python pipeline.py status              # clue counts per device
python pipeline.py validate            # check every clue
python pipeline.py show --device anagram
python pipeline.py generate --device anagram   # candidate skeletons to write surfaces for
python pipeline.py add --device anagram        # add a clue interactively
python pipeline.py render              # build output/cryptic_puzzles_full.pdf
python -m pytest                       # validator tests
```

To use your own clues, put `{device}.jsonl` files in `data/clues/` (format in
[`data/clues/schema.md`](data/clues/schema.md)) or point `CRYPTICS_CLUES_DIR` at another folder.

## Project layout

| Path | Purpose |
|---|---|
| `pipeline.py` | Command-line entry point |
| `generators/` | Candidate generators, one per device |
| `validators/` | Mechanical and surface validation |
| `data/store.py`, `data/checking_letters.py` | Clue store and checking-letter hints |
| `renderers/pdf.py`, `renderers/pages/` | Page layout and PDF rendering |
| `tests/` | pytest suite for the validators |
| `samples/` | Sample pages from the finished book |

## Credits and licence

- Fonts: [Fredoka](https://github.com/hafontia/Fredoka-One) and
  [Nunito](https://github.com/googlefonts/nunito), SIL Open Font License 1.1
  ([`assets/fonts/OFL.txt`](assets/fonts/OFL.txt)).
- Pronunciations from the [CMU Pronouncing Dictionary](http://www.speech.cs.cmu.edu/cgi-bin/cmudict)
  via NLTK; word frequencies from [wordfreq](https://github.com/rspeer/wordfreq).
- Code and sample pages: © RJ (ryan0nymous). All rights reserved. Shared here to read and try; no
  licence to reuse them is granted.
