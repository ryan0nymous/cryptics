"""
Shared bits for the chapter dividers: chapter titles, taglines, extra fonts
and text helpers. (The book's front matter lives in a private
front_matter.py that isn't part of this repo.)
"""

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

import border_variants as bv

# border_variants registers the clue-page fonts; dividers also need these.
for _name, _filename in {"Fredoka-Heading": "Fredoka-Heading.ttf",
                         "Nunito-Italic": "Nunito-Italic.ttf"}.items():
    pdfmetrics.registerFont(TTFont(_name, str(bv.FONT_DIR / _filename)))

wrap = bv.wrap
draw_spaced = bv.draw_spaced

SECTION_TAGLINES = {
    "anagram":    "Each answer is an anagram of words hidden in the clue",
    "hidden":     "Each answer lurks inside consecutive letters of the clue",
    "charade":    "Each answer is built from smaller words clued in sequence",
    "homophone":  "Each answer sounds like another word hinted in the clue",
    "double_def": "Each clue contains two separate definitions of the answer",
    "reversal":   "Each answer is spelled by reading another word backward",
    "deletion":   "Each answer appears once a single letter is dropped from the clue",
}

DEVICE_TITLES = {
    "anagram":    "Anagrams",
    "hidden":     "Hidden Words",
    "charade":    "Charades",
    "homophone":  "Homophones",
    "double_def": "Double Definitions",
    "reversal":   "Reversals",
    "deletion":   "Deletions",
}
