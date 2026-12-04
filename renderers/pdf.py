"""
PDF renderer for the cryptic puzzle book.

Reads the curated book selection (data/store.py:book_selection(), the
150-clue set assembled via set_book_selection()) and renders:
  - Per-device chapter PDFs: dot-grid frame, 2 clues per page, answer
    strip, checking-letter hint chip. This is the locked production
    clue-page design ported from output/mockups/build_border_variants.py
    (variant_dot_frame_2up).
  - A solutions index: boxed filled-in answers grouped by device with a
    checking-letter cross-reference caption ("Variant B - Open List",
    ported from output/mockups/build_solutions.py).
  - Front matter (title/copyright/TOC/how-to-solve/per-device teaching
    pages) via renderers/pages/front_matter.py. Title/byline/copyright
    text there are still placeholders pending real book metadata -- see
    that module's docstring.
  - A chapter divider ("chapter opener") page per device via
    renderers/pages/chapter_dividers.py, using the real curated clue
    range instead of that module's own standalone-preview demo ranges.
  - A full assembled book PDF (front matter + [divider, chapter] x7 +
    solutions, merged via PyPDF2).

Trim size 5.25 x 8in with 0.125in bleed (outer width edge + top/bottom
only, never on the bound gutter edge) -- matches
output/mockups/build_border_variants.py exactly, since that file is the
source of truth for the locked design. Per that file's production 2-up
variant, clue pages carry no header or page number; numbering is added
downstream in Canva.
"""

import math
import sys
from pathlib import Path
from typing import Optional

from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

sys.path.insert(0, str(Path(__file__).parent.parent))
from data.store import book_selection, DEVICES
from data.checking_letters import compute_checking_letters

sys.path.insert(0, str(Path(__file__).parent / "pages"))
# The front matter (title page, how-to-solve guide) is book content and is not
# in the public repo. Without it, the full book renders without front matter.
try:
    import front_matter as fm_pages   # noqa: E402
except ImportError:
    fm_pages = None
import chapter_dividers as cd_pages   # noqa: E402

# ---------------------------------------------------------------------------
# Fonts (locked pairing: Fredoka for structural labels, Nunito for reading
# text -- same family/role split as the Canva Brand Kit fonts)
# ---------------------------------------------------------------------------

FONT_DIR = Path(__file__).parent.parent / "assets" / "fonts"
BOOK_FONTS = {
    "Fredoka-Medium":    "Fredoka-Medium.ttf",
    "Nunito-Regular":    "Nunito-Regular.ttf",
    "Nunito-Bold":       "Nunito-Bold.ttf",
    "Nunito-BoldItalic": "Nunito-BoldItalic.ttf",
}
for _name, _filename in BOOK_FONTS.items():
    pdfmetrics.registerFont(TTFont(_name, str(FONT_DIR / _filename)))

# ---------------------------------------------------------------------------
# Layout constants -- mirrors output/mockups/build_border_variants.py
# ---------------------------------------------------------------------------

TRIM_W, TRIM_H = 5.25 * inch, 8 * inch
BLEED          = 0.125 * inch
GUTTER_MARGIN  = 0.5 * inch    # left AND right, direct inset from the page edge
OUTER_MARGIN   = 0.375 * inch  # top AND bottom, direct inset from the page edge

PAGE_W = TRIM_W + BLEED        # bleed only on the outer (non-gutter) width edge
PAGE_H = TRIM_H + 2 * BLEED    # bleed on both top and bottom

FRAME_L = GUTTER_MARGIN
FRAME_R = PAGE_W - GUTTER_MARGIN
FRAME_B = OUTER_MARGIN
FRAME_T = PAGE_H - OUTER_MARGIN

DOT_BORDER_RADIUS = 0.7
DOT_BORDER_INSET  = DOT_BORDER_RADIUS + 0.3

CLUE2_DIVIDER_GAP = 24

HINT_FONT     = "Nunito-BoldItalic"
HINT_SIZE     = 7.3
HINT_LINE_H   = 10
HINT_PAD      = 4.5
HINT_INK_GRAY = 0.2
HINT_BOX_GRAY = 0.85

SECTION_LABELS = {
    "anagram":    ("Anagrams",           "Each answer is an anagram of words hidden in the clue"),
    "hidden":     ("Hidden Words",       "Each answer lurks inside consecutive letters of the clue"),
    "charade":    ("Charades",           "Each answer is built from smaller words clued in sequence"),
    "homophone":  ("Homophones",         "Each answer sounds like another word hinted in the clue"),
    "double_def": ("Double Definitions", "Each clue contains two separate definitions of the answer"),
    "reversal":   ("Reversals",          "Each answer is spelled by reading another word backward"),
    "deletion":   ("Deletions",          "Each answer appears once a single letter is dropped from the clue"),
}

OUTPUT_DIR = Path(__file__).parent.parent / "output"

BLACK = (0.00, 0.00, 0.00)
GRAY  = (0.50, 0.50, 0.50)
LGRAY = (0.82, 0.82, 0.82)

# Chapter 1 (anagram) intentionally carries no checking-letter hint chips
# or solutions-page cross-reference captions/highlights -- a deliberate
# per-chapter curation decision (first chapter stays "no training wheels"),
# not an oversight. Every other chapter gets them. See
# output/mockups/build_solutions.py's NO_HINTS_DEVICES and the
# clue_page_design_locked / solutions_page_design_locked memories.
NO_HINTS_DEVICES = {"anagram"}


# ---------------------------------------------------------------------------
# Shared drawing helpers
# ---------------------------------------------------------------------------

def _wrap(cv, text: str, font: str, size: float, max_w: float) -> list[str]:
    words = text.split()
    lines, cur = [], ""
    for w in words:
        test = (cur + " " + w).strip()
        cv.setFont(font, size)
        if cv.stringWidth(test) <= max_w:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _dotted_span(cv, x1, y1, x2, y2, step=7, radius=0.7, gray=0.0):
    dist = math.hypot(x2 - x1, y2 - y1)
    n = max(1, int(dist // step))
    cv.setFillGray(gray)
    for i in range(n + 1):
        t = i / n
        cv.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, radius, stroke=0, fill=1)


def _draw_dot_frame(cv) -> None:
    """Dotted perimeter + fading corner scatter, inset from FRAME_* so the
    dots sit fully inside the KDP safe margin instead of straddling it."""
    L, R = FRAME_L + DOT_BORDER_INSET, FRAME_R - DOT_BORDER_INSET
    T, B = FRAME_T - DOT_BORDER_INSET, FRAME_B + DOT_BORDER_INSET
    _dotted_span(cv, L, B, L, T, radius=DOT_BORDER_RADIUS)
    _dotted_span(cv, R, B, R, T, radius=DOT_BORDER_RADIUS)
    _dotted_span(cv, L, T, R, T, radius=DOT_BORDER_RADIUS)
    _dotted_span(cv, L, B, R, B, radius=DOT_BORDER_RADIUS)

    def corner_scatter(cx, cy, dx, dy):
        radii = [1.5, 1.2, 0.9, 0.6]
        for i, rad in enumerate(radii):
            px = cx + dx * (7 + i * 5)
            py = cy + dy * (7 + i * 5)
            cv.setFillGray(0.0)
            cv.circle(px, py, rad, stroke=0, fill=1)

    corner_scatter(FRAME_L, FRAME_T, +1, -1)
    corner_scatter(FRAME_R, FRAME_T, -1, -1)
    corner_scatter(FRAME_L, FRAME_B, +1, +1)
    corner_scatter(FRAME_R, FRAME_B, -1, +1)


def _draw_answer_strip(cv, x, y_top, length, cell_w=22, cell_h=24, gap=3,
                        shadow_dx=2, shadow_dy=-2, shadow_gray=0.1):
    """Answer strip with a hard-edged offset drop shadow behind each box."""
    for i in range(length):
        bx = x + i * (cell_w + gap)
        by = y_top - cell_h

        cv.setFillGray(shadow_gray)
        cv.rect(bx + shadow_dx, by + shadow_dy, cell_w, cell_h, stroke=0, fill=1)

        cv.setFillGray(1.0)
        cv.setStrokeGray(0.0)
        cv.setLineWidth(1.1)
        cv.rect(bx, by, cell_w, cell_h, stroke=1, fill=1)


def _draw_hint_box(cv, text_x, content_r, box_top, hints):
    """Small auto-width chip holding the checking-letter hint line(s)."""
    cv.setFont(HINT_FONT, HINT_SIZE)
    max_w = max(cv.stringWidth(h, HINT_FONT, HINT_SIZE) for h in hints)
    box_w = min(max_w + HINT_PAD * 2, content_r - text_x)
    box_h = HINT_PAD * 2 + HINT_LINE_H * len(hints)

    cv.setFillGray(HINT_BOX_GRAY)
    cv.rect(text_x, box_top - box_h, box_w, box_h, stroke=0, fill=1)
    cv.setStrokeGray(0.7)
    cv.setLineWidth(0.3)
    cv.rect(text_x, box_top - box_h, box_w, box_h, stroke=1, fill=0)

    cv.setFillGray(HINT_INK_GRAY)
    hy = box_top - HINT_PAD - HINT_SIZE * 0.8
    for hint in hints:
        cv.drawString(text_x + HINT_PAD, hy, hint)
        hy -= HINT_LINE_H

    return box_top - box_h


def _hint_lines(hint: Optional[dict]) -> Optional[list[str]]:
    if not hint:
        return None
    return [f"Box {hint['own_box']} - Clue {hint['ref_order']}, Box {hint['ref_box']}"]


def _draw_spaced(cv, x, y, text, font, size, gray=0.0, tracking=0.12):
    """Letter-spaced label (locked Section Header treatment: Fredoka-Medium,
    tracked out)."""
    cv.setFillGray(gray)
    cv.setFont(font, size)
    cx = x
    for ch in text:
        cv.drawString(cx, y, ch)
        cx += cv.stringWidth(ch, font, size) + size * tracking


def _draw_workspace_content(cv, content_l, content_r, content_t, clue, hint):
    """Clue + answer strip + an optional shaded hint chip + a labeled,
    unboxed workspace area below. Returns the y-coordinate of the
    workspace rule (top of the space left for the reader)."""
    x = content_l
    y = content_t

    cv.setFillGray(0.45)
    cv.setFont("Fredoka-Medium", 10)
    cv.drawString(x, y, str(clue["book_order"]))

    text_x = x + 16
    cv.setFillGray(0.0)
    lines = _wrap(cv, clue["surface"], "Nunito-Regular", 12, content_r - text_x)
    ty = y
    for line in lines:
        cv.setFont("Nunito-Regular", 12)
        cv.drawString(text_x, ty, line)
        ty -= 16
    ty -= 14

    cell_h = 24
    _draw_answer_strip(cv, text_x, ty, len(clue["answer"]), cell_h=cell_h)
    ty -= cell_h + 18

    hints = _hint_lines(hint)
    if hints:
        ty = _draw_hint_box(cv, text_x, content_r, ty, hints)
        ty -= 16
    else:
        ty -= 10

    _draw_spaced(cv, text_x, ty, "WORKSPACE", "Fredoka-Medium", 9, gray=0.0)
    cv.setStrokeGray(0.0)
    cv.setLineWidth(0.8)
    cv.line(text_x, ty - 5, content_r, ty - 5)
    return ty - 5


def _draw_two_up_clues(cv, clue1, hint1, clue2, hint2) -> None:
    content_l = FRAME_L + 30
    content_r = FRAME_R - 30

    top_start   = FRAME_T - 40
    bottom_stop = FRAME_B + 34
    half        = (top_start - bottom_stop) / 2

    if clue2 is None:
        _draw_workspace_content(cv, content_l, content_r, top_start, clue1, hint1)
        return

    divider_y   = top_start - half
    clue2_start = divider_y - CLUE2_DIVIDER_GAP

    _draw_workspace_content(cv, content_l, content_r, top_start, clue1, hint1)
    _dotted_span(cv, content_l, divider_y, content_r, divider_y, step=6, radius=0.6, gray=0.55)
    _draw_workspace_content(cv, content_l, content_r, clue2_start, clue2, hint2)


# ---------------------------------------------------------------------------
# Chapter (clue page) renderer
# ---------------------------------------------------------------------------

def render_section(device: str, out_path: Path, page_offset: int = 1) -> int:
    """
    Render the curated book selection for one device, 2 clues per page,
    using the locked dot-grid-frame design. Returns the number of pages
    produced.
    """
    clues = book_selection(device)
    if not clues:
        print(f"  No curated book selection for {device} — skipping")
        return 0

    hints = {} if device in NO_HINTS_DEVICES else compute_checking_letters(device)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    cv = canvas.Canvas(str(out_path), pagesize=(PAGE_W, PAGE_H))

    pages = 0
    for i in range(0, len(clues), 2):
        clue1 = clues[i]
        clue2 = clues[i + 1] if i + 1 < len(clues) else None
        hint1 = hints.get(clue1["id"])
        hint2 = hints.get(clue2["id"]) if clue2 else None

        _draw_dot_frame(cv)
        _draw_two_up_clues(cv, clue1, hint1, clue2, hint2)
        cv.showPage()
        pages += 1

    cv.save()
    print(f"  {device}: {len(clues)} clues -> {out_path.name} ({pages} page{'s' if pages > 1 else ''})")
    return pages


# ---------------------------------------------------------------------------
# Solutions renderer -- locked "Variant B - Open List" design, ported from
# output/mockups/build_solutions.py: same dot-grid frame and 5.25x8in trim
# as the clue pages, boxed filled-in answer letters, an explicit
# cross-reference caption under any answer with a checking-letter match.
# Like the clue pages, no page number is rendered (added downstream in
# Canva).
# ---------------------------------------------------------------------------

SOL_CONTENT_L   = FRAME_L + 30
SOL_CONTENT_R   = FRAME_R - 30
SOL_CONTENT_W   = SOL_CONTENT_R - SOL_CONTENT_L
SOL_TOP_START   = FRAME_T - 46
SOL_BOTTOM_STOP = FRAME_B + 26

SOL_CELL = dict(cell_w=17, cell_h=20, gap=2.2, letter_size=13)
SOL_CAPTION_GAP_TOP            = 11  # box bottom -> caption baseline
SOL_NEXT_ROW_GAP               = 15  # gap before next entry, no caption
SOL_NEXT_ROW_GAP_AFTER_CAPTION = 16  # gap after a caption line
SOL_GROUP_GAP                  = 12


def _draw_solution_boxes(cv, x, y_top, answer, cell_w, cell_h, gap, letter_size,
                          highlight_box=None):
    """Boxed, filled-in answer strip. highlight_box is 1-indexed; that cell
    gets a shaded fill so it reads as the checking-letter box on sight."""
    for i, ch in enumerate(answer):
        bx = x + i * (cell_w + gap)
        by = y_top - cell_h
        is_hit = highlight_box == i + 1

        cv.setFillGray(0.82 if is_hit else 1.0)
        cv.setStrokeGray(0.0)
        cv.setLineWidth(1.0)
        cv.rect(bx, by, cell_w, cell_h, stroke=1, fill=1)

        cv.setFillGray(0.0)
        cv.setFont("Nunito-Bold", letter_size)
        cv.drawCentredString(bx + cell_w / 2, by + cell_h / 2 - letter_size * 0.35, ch)
    return x + len(answer) * (cell_w + gap) - gap


def _draw_device_bar(cv, y, device, first_n, last_n, bar_h=20):
    cv.setFillGray(0.85)
    cv.rect(SOL_CONTENT_L, y - bar_h, SOL_CONTENT_W, bar_h, stroke=0, fill=1)
    cv.setStrokeGray(0.7)
    cv.setLineWidth(0.3)
    cv.rect(SOL_CONTENT_L, y - bar_h, SOL_CONTENT_W, bar_h, stroke=1, fill=0)

    title = SECTION_LABELS[device][0]
    _draw_spaced(cv, SOL_CONTENT_L + 8, y - bar_h + 6.5, title.upper(),
                 "Fredoka-Medium", 9.5, gray=0.15, tracking=0.1)

    range_label = f"Clues {first_n}–{last_n}"
    cv.setFont("Nunito-Regular", 8)
    cv.setFillGray(0.4)
    cv.drawRightString(SOL_CONTENT_R - 8, y - bar_h + 7, range_label)


def render_solutions(out_path: Optional[Path] = None) -> int:
    """
    Render the solutions (answer key) page: every curated answer, grouped
    by device, boxed letters with a checking-letter cross-reference
    caption. Returns the number of pages produced.
    """
    if out_path is None:
        out_path = OUTPUT_DIR / "solutions.pdf"

    out_path.parent.mkdir(parents=True, exist_ok=True)
    cv = canvas.Canvas(str(out_path), pagesize=(PAGE_W, PAGE_H))

    state = {"y": SOL_TOP_START, "page": 1}

    def new_page():
        _draw_dot_frame(cv)
        state["y"] = SOL_TOP_START

    new_page()
    cv.setFillGray(0.0)
    cv.setFont("Fredoka-Medium", 15)
    cv.drawString(SOL_CONTENT_L, state["y"], "Solutions")
    state["y"] -= 30

    total = 0
    for device in DEVICES:
        clues = book_selection(device)
        if not clues:
            continue
        total += len(clues)
        hints = {} if device in NO_HINTS_DEVICES else compute_checking_letters(device)

        needed = 20 + 14 + SOL_CELL["cell_h"] + SOL_NEXT_ROW_GAP
        if state["y"] - needed < SOL_BOTTOM_STOP:
            cv.showPage()
            state["page"] += 1
            new_page()

        _draw_device_bar(cv, state["y"], device, clues[0]["book_order"], clues[-1]["book_order"])
        state["y"] -= 20 + 16

        for clue in clues:
            hint = hints.get(clue["id"])
            row_needed = SOL_CELL["cell_h"] + (
                SOL_CAPTION_GAP_TOP + SOL_NEXT_ROW_GAP_AFTER_CAPTION if hint
                else SOL_NEXT_ROW_GAP
            )
            if state["y"] - row_needed < SOL_BOTTOM_STOP:
                cv.showPage()
                state["page"] += 1
                new_page()

            y = state["y"]
            cv.setFont("Fredoka-Medium", 9.5)
            cv.setFillGray(0.5)
            num_str = f"{clue['book_order']}."
            cv.drawString(SOL_CONTENT_L, y - SOL_CELL["cell_h"] / 2 - 3, num_str)
            num_w = cv.stringWidth(num_str, "Fredoka-Medium", 9.5)

            hl = hint["own_box"] if hint else None
            _draw_solution_boxes(cv, SOL_CONTENT_L + num_w + 6, y, clue["answer"],
                                  highlight_box=hl, **SOL_CELL)

            box_bottom = y - SOL_CELL["cell_h"]
            if hint:
                caption_y = box_bottom - SOL_CAPTION_GAP_TOP
                cv.setFont("Nunito-BoldItalic", 7.3)
                cv.setFillGray(0.4)
                cv.drawString(
                    SOL_CONTENT_L + num_w + 6, caption_y,
                    f"Box {hint['own_box']} matches Clue {hint['ref_order']}, "
                    f"Box {hint['ref_box']}"
                )
                state["y"] = caption_y - SOL_NEXT_ROW_GAP_AFTER_CAPTION
            else:
                state["y"] = box_bottom - SOL_NEXT_ROW_GAP

        state["y"] -= SOL_GROUP_GAP

    cv.save()
    print(f"  solutions: {total} answers -> {out_path.name} ({state['page']} page{'s' if state['page'] > 1 else ''})")
    return state["page"]


# ---------------------------------------------------------------------------
# Front matter renderer -- ported from renderers/pages/front_matter.py
# (relocated from output/mockups/build_front_matter.py). Title/byline/
# copyright text there are still placeholders -- see that module's
# docstring; not fully KDP-final until the user supplies real text.
# ---------------------------------------------------------------------------

def render_front_matter(out_path: Optional[Path] = None) -> int:
    """
    Render the front matter (title, copyright, TOC, how-to-solve section,
    per-device teaching pages) into a single PDF. Returns the number of
    pages produced.
    """
    if fm_pages is None:
        print("  front_matter.py not found: skipping front matter")
        return 0
    if out_path is None:
        out_path = OUTPUT_DIR / "front_matter.pdf"

    out_path.parent.mkdir(parents=True, exist_ok=True)
    cv = canvas.Canvas(str(out_path), pagesize=(PAGE_W, PAGE_H))

    fixed_pages = [
        fm_pages.page_title, fm_pages.page_copyright, fm_pages.page_toc,
        fm_pages.page_welcome, fm_pages.page_what_makes_up, fm_pages.page_have_a_go,
        fm_pages.page_surface, fm_pages.page_punctuation, fm_pages.page_how_to_use,
        fm_pages.page_checking_letters, fm_pages.page_stuck, fm_pages.page_identify_device,
    ]
    for page_fn in fixed_pages:
        page_fn(cv)
        cv.showPage()

    for i, device in enumerate(fm_pages.DEVICES, start=1):
        fm_pages.page_device(cv, device, i)
        cv.showPage()
        if device in fm_pages.WALKTHROUGH_STEPS:
            fm_pages.page_device_walkthrough(cv, device, i)
            cv.showPage()
            fm_pages.page_device_more_examples(cv, device, i)
            cv.showPage()

    # Several page_* functions above paginate internally (their own
    # cv.showPage() when content overflows one page), so the true page
    # count isn't 1-per-function-call -- read it back from the canvas
    # rather than hand-counting loop iterations.
    pages = cv.getPageNumber() - 1
    cv.save()
    print(f"  front matter -> {out_path.name} ({pages} pages)")
    return pages


# ---------------------------------------------------------------------------
# Chapter divider renderer -- ported from renderers/pages/chapter_dividers.py
# (relocated from output/mockups/build_chapter_dividers.py). Uses the real
# curated clue range (book_selection()), not that module's own standalone-
# preview demo ranges.
# ---------------------------------------------------------------------------

def render_chapter_divider(device: str, out_path: Path) -> int:
    """
    Render the single chapter-opener page for one device. Returns 1, or 0
    if the device has no curated clues (nothing to open a chapter for).
    """
    clues = book_selection(device)
    if not clues:
        return 0

    chapter_num = DEVICES.index(device) + 1
    clue_range = f"{clues[0]['book_order']}–{clues[-1]['book_order']}"

    out_path.parent.mkdir(parents=True, exist_ok=True)
    cv = canvas.Canvas(str(out_path), pagesize=(PAGE_W, PAGE_H))
    cd_pages.page_chapter_divider(cv, device, chapter_num, clue_range)
    cv.showPage()
    cv.save()
    return 1


# ---------------------------------------------------------------------------
# Full book renderer
# ---------------------------------------------------------------------------

def render_book(out_path: Optional[Path] = None) -> None:
    """
    Render front matter, then each chapter (divider + clue pages), then
    the solutions page, into a single PDF. All pages share the same
    5.25x8in trim + bleed canvas. Note: front matter's title/byline/
    copyright text is still placeholder -- see render_front_matter.
    """
    from PyPDF2 import PdfMerger

    if out_path is None:
        out_path = OUTPUT_DIR / "cryptic_puzzles_full.pdf"

    section_files = []

    fm_path = OUTPUT_DIR / "front_matter.pdf"
    if render_front_matter(fm_path) > 0:
        section_files.append(fm_path)

    for device in DEVICES:
        divider_path = OUTPUT_DIR / f"divider_{device}.pdf"
        if render_chapter_divider(device, divider_path) > 0:
            section_files.append(divider_path)

        section_path = OUTPUT_DIR / f"section_{device}.pdf"
        pages = render_section(device, section_path)
        if pages > 0:
            section_files.append(section_path)

    sol_path = OUTPUT_DIR / "solutions.pdf"
    sol_pages = render_solutions(sol_path)
    if sol_pages > 0:
        section_files.append(sol_path)

    if not section_files:
        print("No sections to merge.")
        return

    try:
        merger = PdfMerger()
        for f in section_files:
            merger.append(str(f))
        merger.write(str(out_path))
        merger.close()
        print(f"\nFull book: {out_path}")
    except ImportError:
        print("\nPyPDF2 not installed — section PDFs available individually.")
        print("Install with: pip install PyPDF2")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Render cryptic puzzle PDFs")
    parser.add_argument("--device", choices=DEVICES + ["all"], default="all")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    if args.device == "all":
        print("Rendering all sections...")
        render_book(args.out)
    elif args.device == "solutions":
        out = args.out or OUTPUT_DIR / "solutions.pdf"
        render_solutions(out)
    else:
        out = args.out or OUTPUT_DIR / f"section_{args.device}.pdf"
        render_section(args.device, out)
