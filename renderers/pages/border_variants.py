"""
Production page-geometry/font/dot-frame module for the cryptic puzzle
book. Trim size 5.25 x 8in, with KDP bleed: 0.125in bleed on the outer
width edge and both top/bottom (never on the gutter/spine edge, which is
bound, not cut). Page canvas is therefore 5.375 x 8.25in. Safe-margin
frame is 0.5in gutter / 0.375in outer-top-bottom, measured directly from
the page edge (see renderers/pdf.py's copy of these same constants for
why -- must stay in sync with the review mockup this was promoted from,
output/mockups/build_border_variants.py).

Relocated from output/mockups/ to renderers/pages/ so front_matter.py and
chapter_dividers.py (which import this as `bv`) have a permanent,
non-gitignored home instead of depending on the mockups review directory.
"""

from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import math

# Embedded book fonts (locked pairing: Fredoka for structural labels,
# Nunito for reading text), same family/role split as the Canva Brand
# Kit fonts, so Canva-imported clue pages match the front matter instead
# of falling back to a generic substitute.
FONT_DIR = Path(__file__).parent.parent.parent / "assets" / "fonts"
BOOK_FONTS = {
    "Fredoka-Medium":   "Fredoka-Medium.ttf",
    "Nunito-Regular":   "Nunito-Regular.ttf",
    "Nunito-Bold":      "Nunito-Bold.ttf",
    "Nunito-BoldItalic": "Nunito-BoldItalic.ttf",
}
for _name, _filename in BOOK_FONTS.items():
    pdfmetrics.registerFont(TTFont(_name, str(FONT_DIR / _filename)))

TRIM_W, TRIM_H = 5.25 * inch, 8 * inch
BLEED         = 0.125 * inch
GUTTER_MARGIN = 0.5 * inch    # left AND right, direct inset from the page edge
OUTER_MARGIN  = 0.375 * inch  # top AND bottom, direct inset from the page edge

PAGE_W = TRIM_W + BLEED       # bleed only on the outer (non-gutter) width edge
PAGE_H = TRIM_H + 2 * BLEED   # bleed on both top and bottom

# Safe content frame, measured directly from the page/canvas edge -- this
# matches how the guides are actually set in Canva (no separate trim-line
# concept there), not a theoretical margin-from-trim-line calculation.
# Confirmed against a real Canva import: measuring outer/top/bottom from
# a computed trim line put the border ~0.125in short of the guides.
FRAME_L = GUTTER_MARGIN
FRAME_R = PAGE_W - GUTTER_MARGIN
FRAME_B = OUTER_MARGIN
FRAME_T = PAGE_H - OUTER_MARGIN

OUT = "border_variants_preview.pdf"

SAMPLE = {
    "num": "1",
    "surface": "Relatives get mixed up when fly aim goes wrong (6)",
    "answer": "FAMILY",
    "device_label": "ANAGRAMS",
    "device_sub": "easy",
}


# ---------------------------------------------------------------------------
# Shared content block (clue + answer strip + notes) so all 3 variants
# can be judged with identical content
# ---------------------------------------------------------------------------

def wrap(cv, text, font, size, max_w):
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


def draw_spaced(cv, x, y, text, font, size, gray=0.0, tracking=0.12):
    """Letter-spaced label, matching the Section Header treatment locked
    for the Canva brand fonts (Fredoka-Medium, tracked out)."""
    cv.setFillGray(gray)
    cv.setFont(font, size)
    cx = x
    for ch in text:
        cv.drawString(cx, y, ch)
        cx += cv.stringWidth(ch, font, size) + size * tracking


def draw_sample_content(cv, content_l, content_r, content_t):
    """Draws the sample clue block used to preview each border variant."""
    x = content_l
    y = content_t

    # clue number + surface
    cv.setFillGray(0.45)
    cv.setFont("Helvetica-Bold", 10)
    cv.drawString(x, y, SAMPLE["num"])

    text_x = x + 16
    cv.setFillGray(0.0)
    lines = wrap(cv, SAMPLE["surface"], "Times-Roman", 13, content_r - text_x)
    ty = y
    for line in lines:
        cv.setFont("Times-Roman", 13)
        cv.drawString(text_x, ty, line)
        ty -= 17
    ty -= 14

    # answer strip
    cell_w, cell_h, gap = 22, 24, 3
    cv.setStrokeGray(0.0)
    cv.setLineWidth(1.1)
    for i in range(len(SAMPLE["answer"])):
        cv.rect(text_x + i * (cell_w + gap), ty - cell_h, cell_w, cell_h, stroke=1, fill=0)
    ty -= cell_h + 22

    # notes / workspace box
    box_h = 130
    cv.setStrokeGray(0.55)
    cv.setLineWidth(0.8)
    cv.rect(text_x, ty - box_h, content_r - text_x, box_h, stroke=1, fill=0)
    cv.setFillGray(0.55)
    cv.setFont("Helvetica", 7.5)
    cv.drawString(text_x + 8, ty - 14, "N O T E S")


def draw_answer_strip(cv, x, y_top, length, cell_w=22, cell_h=24, gap=3,
                       shadow_dx=2, shadow_dy=-2, shadow_gray=0.1):
    """Answer strip with a hard-edged offset drop shadow behind each box
    (a flat, non-blurred shadow prints reliably at any size, unlike a
    soft/blurred one)."""
    for i in range(length):
        bx = x + i * (cell_w + gap)
        by = y_top - cell_h

        cv.setFillGray(shadow_gray)
        cv.rect(bx + shadow_dx, by + shadow_dy, cell_w, cell_h, stroke=0, fill=1)

        cv.setFillGray(1.0)
        cv.setStrokeGray(0.0)
        cv.setLineWidth(1.1)
        cv.rect(bx, by, cell_w, cell_h, stroke=1, fill=1)


HINT_FONT     = "Nunito-BoldItalic"
HINT_SIZE     = 7.3
HINT_LINE_H   = 10
HINT_PAD      = 4.5
HINT_INK_GRAY = 0.2
HINT_BOX_GRAY = 0.85


def draw_hint_box(cv, text_x, content_r, box_top, hints):
    """Small auto-width chip holding the checking-letter hint lines, sized
    to the text rather than the full content column so it reads as a quiet
    aside, not a banner. Flat mid-light gray (not too pale) so it still
    reads reliably at print, not just on screen."""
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


def draw_workspace_content(cv, content_l, content_r, content_t, clue=None, hints=None):
    """Clue + answer strip + an optional shaded hint inset + a labeled,
    unboxed workspace area below."""
    clue = clue or SAMPLE
    x = content_l
    y = content_t

    cv.setFillGray(0.45)
    cv.setFont("Fredoka-Medium", 10)
    cv.drawString(x, y, clue["num"])

    text_x = x + 16
    cv.setFillGray(0.0)
    lines = wrap(cv, clue["surface"], "Nunito-Regular", 12, content_r - text_x)
    ty = y
    for line in lines:
        cv.setFont("Nunito-Regular", 12)
        cv.drawString(text_x, ty, line)
        ty -= 16
    ty -= 14

    cell_h = 24
    draw_answer_strip(cv, text_x, ty, len(clue["answer"]), cell_h=cell_h)
    ty -= cell_h + 18

    if hints:
        ty = draw_hint_box(cv, text_x, content_r, ty, hints)
        ty -= 16
    else:
        ty -= 10

    draw_spaced(cv, text_x, ty, "WORKSPACE", "Fredoka-Medium", 9, gray=0.0)
    cv.setStrokeGray(0.0)
    cv.setLineWidth(0.8)
    cv.line(text_x, ty - 5, content_r, ty - 5)
    return ty - 5


SAMPLE_2 = {
    "num": "2",
    "surface": "Not once, hidden in what Weston ever admitted to her (5)",
    "answer": "NEVER",
}


def dotted_span(cv, x1, y1, x2, y2, step=7, radius=0.7, gray=0.0):
    dist = math.hypot(x2 - x1, y2 - y1)
    n = max(1, int(dist // step))
    cv.setFillGray(gray)
    for i in range(n + 1):
        t = i / n
        cv.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, radius, stroke=0, fill=1)


DOT_BORDER_RADIUS = 0.7
DOT_BORDER_INSET  = DOT_BORDER_RADIUS + 0.3  # keeps every dot's ink fully
                                              # inside the safe-margin line,
                                              # never straddling it


def draw_dot_frame(cv):
    """Dotted perimeter + fading corner scatter, tight to the corner so it
    never reaches the content inset (content starts 30pt in from the frame).
    The perimeter is inset from FRAME_* by DOT_BORDER_INSET so the dots sit
    fully inside the KDP safe margin instead of straddling it."""
    L, R = FRAME_L + DOT_BORDER_INSET, FRAME_R - DOT_BORDER_INSET
    T, B = FRAME_T - DOT_BORDER_INSET, FRAME_B + DOT_BORDER_INSET
    dotted_span(cv, L, B, L, T, radius=DOT_BORDER_RADIUS)
    dotted_span(cv, R, B, R, T, radius=DOT_BORDER_RADIUS)
    dotted_span(cv, L, T, R, T, radius=DOT_BORDER_RADIUS)
    dotted_span(cv, L, B, R, B, radius=DOT_BORDER_RADIUS)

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


def draw_header(cv, inset=14):
    cv.setFillGray(0.0)
    cv.setFont("Helvetica-Bold", 9)
    cv.drawString(FRAME_L + inset, FRAME_T - 22, SAMPLE["device_label"])
    cv.setFillGray(0.5)
    cv.setFont("Helvetica-Oblique", 8)
    cv.drawRightString(FRAME_R - inset, FRAME_T - 22, SAMPLE["device_sub"])


def draw_footer(cv, label):
    cv.setFillGray(0.55)
    cv.setFont("Helvetica", 7)
    cv.drawCentredString(PAGE_W / 2, FRAME_B + 8, "12")
    cv.setFillGray(0.75)
    cv.setFont("Helvetica-Oblique", 7)
    cv.drawCentredString(PAGE_W / 2, 10, label)


# ---------------------------------------------------------------------------
# Variant A - Grid Frame: double rule border + checkerboard corner motif
# ---------------------------------------------------------------------------

def variant_grid_frame(cv):
    cv.setStrokeGray(0.0)
    cv.setLineWidth(1.3)
    cv.rect(FRAME_L, FRAME_B, FRAME_R - FRAME_L, FRAME_T - FRAME_B, stroke=1, fill=0)

    inset = 4
    cv.setLineWidth(0.4)
    cv.setStrokeGray(0.35)
    cv.rect(FRAME_L + inset, FRAME_B + inset,
            FRAME_R - FRAME_L - 2 * inset, FRAME_T - FRAME_B - 2 * inset,
            stroke=1, fill=0)

    # 3x3 checkerboard corner motif, flush to each corner
    cell = 8
    n = 3
    corners = [
        (FRAME_L, FRAME_T, +1, -1),   # top-left: grows right, down
        (FRAME_R, FRAME_T, -1, -1),   # top-right: grows left, down
        (FRAME_L, FRAME_B, +1, +1),   # bottom-left: grows right, up
        (FRAME_R, FRAME_B, -1, +1),   # bottom-right: grows left, up
    ]
    for cx, cy, dx, dy in corners:
        for row in range(n):
            for col in range(n):
                filled = (row + col) % 2 == 0
                px = cx + dx * col * cell + (0 if dx > 0 else -cell)
                py = cy + dy * row * cell + (0 if dy > 0 else -cell)
                if filled:
                    cv.setFillGray(0.0)
                    cv.rect(px, py, cell, cell, stroke=0, fill=1)
                else:
                    cv.setStrokeGray(0.6)
                    cv.setLineWidth(0.3)
                    cv.rect(px, py, cell, cell, stroke=1, fill=0)

    draw_header(cv, inset=34)
    content_l = FRAME_L + 34
    content_r = FRAME_R - 34
    draw_sample_content(cv, content_l, content_r, FRAME_T - 46)
    draw_footer(cv, "Variant A - Grid Frame")


# ---------------------------------------------------------------------------
# Variant B - Ledger Rules: header/footer rule pairs + corner register marks
# ---------------------------------------------------------------------------

def variant_ledger_rules(cv):
    tick = 9

    def corner_mark(x, y, dx, dy):
        cv.setStrokeGray(0.0)
        cv.setLineWidth(1.0)
        cv.line(x, y, x + dx * tick, y)
        cv.line(x, y, x, y + dy * tick)

    corner_mark(FRAME_L, FRAME_T, +1, -1)
    corner_mark(FRAME_R, FRAME_T, -1, -1)
    corner_mark(FRAME_L, FRAME_B, +1, +1)
    corner_mark(FRAME_R, FRAME_B, -1, +1)

    # header double rule
    hy = FRAME_T - 30
    cv.setStrokeGray(0.0)
    cv.setLineWidth(1.1)
    cv.line(FRAME_L, hy, FRAME_R, hy)
    cv.setLineWidth(0.35)
    cv.setStrokeGray(0.5)
    cv.line(FRAME_L, hy - 3, FRAME_R, hy - 3)

    # footer double rule
    fy = FRAME_B + 22
    cv.setStrokeGray(0.5)
    cv.setLineWidth(0.35)
    cv.line(FRAME_L, fy + 3, FRAME_R, fy + 3)
    cv.setStrokeGray(0.0)
    cv.setLineWidth(1.1)
    cv.line(FRAME_L, fy, FRAME_R, fy)

    cv.setFillGray(0.0)
    cv.setFont("Helvetica-Bold", 9)
    cv.drawString(FRAME_L, hy + 6, SAMPLE["device_label"])
    cv.setFillGray(0.5)
    cv.setFont("Helvetica-Oblique", 8)
    cv.drawRightString(FRAME_R, hy + 6, SAMPLE["device_sub"])

    content_l = FRAME_L + 2
    content_r = FRAME_R - 2
    draw_sample_content(cv, content_l, content_r, hy - 24)

    cv.setFillGray(0.55)
    cv.setFont("Helvetica", 7)
    cv.drawCentredString(PAGE_W / 2, fy - 13, "12")
    cv.setFillGray(0.75)
    cv.setFont("Helvetica-Oblique", 7)
    cv.drawCentredString(PAGE_W / 2, 10, "Variant B - Ledger Rules")


# ---------------------------------------------------------------------------
# Variant C - Dot Grid Frame: dotted perimeter + fading corner scatter
# ---------------------------------------------------------------------------

def variant_dot_frame(cv):
    draw_dot_frame(cv)
    content_l = FRAME_L + 30
    content_r = FRAME_R - 30
    draw_workspace_content(cv, content_l, content_r, FRAME_T - 40, clue=SAMPLE,
                           hints=["Box 2 - Clue 16, Box 4", "Box 5 - Clue 9, Box 1"])


# ---------------------------------------------------------------------------
# Dot Grid Frame, 2-up: two clues stacked per page, separated by a light
# dotted divider. This is the production layout for clue pages. No page
# number is rendered -- added separately downstream in Canva.
# ---------------------------------------------------------------------------

CLUE2_DIVIDER_GAP = 24  # small gap between the divider and clue 2's start,
                        # so clue 2 keeps most of its half of the page


def draw_two_up_clues(cv):
    content_l = FRAME_L + 30
    content_r = FRAME_R - 30

    top_start   = FRAME_T - 40
    bottom_stop = FRAME_B + 34
    half        = (top_start - bottom_stop) / 2

    divider_y   = top_start - half
    clue2_start = divider_y - CLUE2_DIVIDER_GAP

    draw_workspace_content(cv, content_l, content_r, top_start, clue=SAMPLE,
                           hints=["Box 2 - Clue 16, Box 4", "Box 5 - Clue 9, Box 1"])

    dotted_span(cv, content_l, divider_y, content_r, divider_y, step=6, radius=0.6, gray=0.55)

    draw_workspace_content(cv, content_l, content_r, clue2_start, clue=SAMPLE_2,
                           hints=["Box 1 - Clue 3, Box 6", "Box 4 - Clue 20, Box 2"])


def variant_dot_frame_2up(cv):
    draw_dot_frame(cv)
    draw_two_up_clues(cv)


# ---------------------------------------------------------------------------

def main():
    cv = canvas.Canvas(OUT, pagesize=(PAGE_W, PAGE_H))
    for fn in (variant_grid_frame, variant_ledger_rules, variant_dot_frame, variant_dot_frame_2up):
        fn(cv)
        cv.showPage()
    cv.save()
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
