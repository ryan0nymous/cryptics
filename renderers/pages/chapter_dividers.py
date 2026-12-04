"""
Chapter/section divider ("chapter opener") pages -- the page that sits at
the start of each device's clue section in the full book. Combines two
ideas from reference screenshots the user supplied: a minimal "CHAPTER N"
eyebrow with a dotted arrow pointing down into a big stylised title
(reference image 1), and a large circular icon badge that abstractly
illustrates the device's trick (reference image 2) -- deliberately
WITHOUT the reference's device-key/legend strip, which the user said to
skip.

Grayscale only, same locked trim/margins/dot-grid frame as the rest of
the book. Reuses common.py's already-registered fonts and content
(SECTION_TAGLINES, DEVICE_TITLES) rather than duplicating them.

Locked design, all 7 devices. Wired into renderers/pdf.py's
render_chapter_divider(), which passes the real curated clue range
(book_selection()-derived) instead of this file's own main()'s
hardcoded demo_ranges -- those demo ranges are only correct for this
file's own standalone preview render, not the production book.
"""

import sys
from pathlib import Path
from reportlab.pdfgen import canvas

sys.path.insert(0, str(Path(__file__).parent))
import border_variants as bv  # noqa: E402
import common as fm  # noqa: E402  (also registers Fredoka-Heading/Nunito-Italic)

OUT = "chapter_dividers_preview.pdf"

PAGE_W, PAGE_H = bv.PAGE_W, bv.PAGE_H
FRAME_L, FRAME_R, FRAME_T, FRAME_B = bv.FRAME_L, bv.FRAME_R, bv.FRAME_T, bv.FRAME_B
draw_dot_frame = bv.draw_dot_frame
dotted_span = bv.dotted_span

CONTENT_L = FRAME_L + 30
CONTENT_R = FRAME_R - 30
CONTENT_W = CONTENT_R - CONTENT_L

DEVICE_ORDER = ["anagram", "hidden", "charade", "homophone", "double_def", "reversal", "deletion"]
PROTOTYPE_DEVICES = DEVICE_ORDER  # now covering all 7 chapters

BADGE_R = 66
BADGE_FILL = 0.88


def draw_badge_circle(cv, cx, cy, r=BADGE_R):
    cv.setFillGray(BADGE_FILL)
    cv.circle(cx, cy, r, stroke=0, fill=1)


# ---------------------------------------------------------------------------
# Per-device badge icons -- simple, abstract, hand-placed (not randomized)
# so each one reads as a deliberate little illustration of the mechanic
# ---------------------------------------------------------------------------

def icon_anagram(cv, cx, cy, r):
    """Actual tossed letter tiles (spelling FAMILY, the book's own first
    anagram example, out of order) -- more literal and instantly
    readable as "anagram" than an abstract scrambled-bars shape, since
    real letters remove any ambiguity about what's being illustrated."""
    tiles = [
        ("F", -0.34, 0.30, -14), ("A", -0.02, 0.40, 9), ("M", 0.32, 0.26, -22),
        ("I", -0.36, -0.16, 18), ("L", 0.03, -0.08, -10), ("Y", 0.34, -0.22, 26),
    ]
    tile_size = r * 0.42
    for letter, dx, dy, angle in tiles:
        cv.saveState()
        cv.translate(cx + dx * r, cy + dy * r)
        cv.rotate(angle)
        cv.setFillGray(1.0)
        cv.setStrokeGray(0.08)
        cv.setLineWidth(1.6)
        cv.roundRect(-tile_size / 2, -tile_size / 2, tile_size, tile_size, 4, stroke=1, fill=1)
        cv.setFillGray(0.08)
        cv.setFont("Fredoka-Medium", tile_size * 0.6)
        cv.drawCentredString(0, -tile_size * 0.19, letter)
        cv.restoreState()


def icon_hidden(cv, cx, cy, r):
    """A row of letter blocks with a contiguous run in the middle
    highlighted -- the answer hiding inside an unbroken string."""
    n = 9
    block_w, block_h, gap = r * 0.26, r * 0.46, r * 0.06
    total_w = n * block_w + (n - 1) * gap
    start_x = cx - total_w / 2
    hidden_start, hidden_len = 3, 4
    for i in range(n):
        bx = start_x + i * (block_w + gap)
        by = cy - block_h / 2
        if hidden_start <= i < hidden_start + hidden_len:
            cv.setFillGray(0.08)
        else:
            cv.setFillGray(0.65)
        cv.roundRect(bx, by, block_w, block_h, 2, stroke=0, fill=1)


def icon_charade(cv, cx, cy, r):
    """Three differently sized blocks in sequence with plus signs between
    them -- pieces stacking left to right into one answer."""
    sizes = [0.34, 0.5, 0.4]
    gap = r * 0.22
    widths = [r * 0.42 * s / 0.5 for s in sizes]
    total_w = sum(widths) + gap * (len(sizes) - 1)
    x = cx - total_w / 2
    cv.setFillGray(0.08)
    for i, (w, s) in enumerate(zip(widths, sizes)):
        h = r * 1.1 * s
        cv.roundRect(x, cy - h / 2, w, h, 3, stroke=0, fill=1)
        x += w
        if i < len(sizes) - 1:
            plus_cx = x + gap / 2
            cv.setLineWidth(2.2)
            cv.setStrokeGray(0.08)
            pl = r * 0.1
            cv.line(plus_cx - pl, cy, plus_cx + pl, cy)
            cv.line(plus_cx, cy - pl, plus_cx, cy + pl)
            x += gap


def icon_homophone(cv, cx, cy, r):
    """A small sound-wave / equalizer -- listen instead of read."""
    heights = [0.35, 0.65, 1.0, 0.55, 0.8, 0.4]
    bar_w, gap = r * 0.14, r * 0.1
    total_w = len(heights) * bar_w + (len(heights) - 1) * gap
    x = cx - total_w / 2
    cv.setFillGray(0.08)
    for h_scale in heights:
        h = r * 1.05 * h_scale
        cv.roundRect(x, cy - h / 2, bar_w, h, bar_w / 2, stroke=0, fill=1)
        x += bar_w + gap


def icon_double_def(cv, cx, cy, r):
    """Two overlapping circles, the overlap shaded -- one word, two
    genuine meanings."""
    offset = r * 0.34
    cv.setLineWidth(2.2)
    cv.setStrokeGray(0.08)
    cv.setFillGray(0.97)
    cv.circle(cx - offset, cy, r * 0.5, stroke=1, fill=1)
    cv.circle(cx + offset, cy, r * 0.5, stroke=1, fill=1)
    cv.setFillGray(0.08)
    p = cv.beginPath()
    p.moveTo(cx, cy - r * 0.44)
    p.curveTo(cx - r * 0.28, cy - r * 0.2, cx - r * 0.28, cy + r * 0.2, cx, cy + r * 0.44)
    p.curveTo(cx + r * 0.28, cy + r * 0.2, cx + r * 0.28, cy - r * 0.2, cx, cy - r * 0.44)
    p.close()
    cv.drawPath(p, fill=1, stroke=0)


def icon_reversal(cv, cx, cy, r):
    """A pair of mirrored chevron arrows -- read it backward."""
    def chevron(x0, direction):
        w, h = r * 0.34, r * 0.5
        cv.setFillGray(0.08)
        p = cv.beginPath()
        if direction > 0:
            p.moveTo(x0 - w / 2, cy - h / 2)
            p.lineTo(x0 + w / 2, cy)
            p.lineTo(x0 - w / 2, cy + h / 2)
            p.lineTo(x0 - w / 2 + w * 0.4, cy)
        else:
            p.moveTo(x0 + w / 2, cy - h / 2)
            p.lineTo(x0 - w / 2, cy)
            p.lineTo(x0 + w / 2, cy + h / 2)
            p.lineTo(x0 + w / 2 - w * 0.4, cy)
        p.close()
        cv.drawPath(p, fill=1, stroke=0)

    chevron(cx - r * 0.28, -1)
    chevron(cx + r * 0.28, 1)


def icon_deletion(cv, cx, cy, r):
    """A row of letter blocks with one hollow gap in the middle -- a
    letter scooped out of the interior."""
    n = 6
    block_w, block_h, gap = r * 0.28, r * 0.46, r * 0.1
    total_w = n * block_w + (n - 1) * gap
    start_x = cx - total_w / 2
    hollow_index = n // 2
    for i in range(n):
        bx = start_x + i * (block_w + gap)
        by = cy - block_h / 2
        if i == hollow_index:
            cv.setStrokeGray(0.35)
            cv.setLineWidth(1.4)
            cv.setDash(3, 2)
            cv.roundRect(bx, by, block_w, block_h, 2, stroke=1, fill=0)
            cv.setDash()
        else:
            cv.setFillGray(0.08)
            cv.roundRect(bx, by, block_w, block_h, 2, stroke=0, fill=1)


DEVICE_ICONS = {
    "anagram": icon_anagram,
    "hidden": icon_hidden,
    "charade": icon_charade,
    "homophone": icon_homophone,
    "double_def": icon_double_def,
    "reversal": icon_reversal,
    "deletion": icon_deletion,
}


# ---------------------------------------------------------------------------
# The page itself
# ---------------------------------------------------------------------------

def page_chapter_divider(cv, device, chapter_num, clue_range):
    draw_dot_frame(cv)
    x = CONTENT_L
    max_w = CONTENT_W

    y = FRAME_T - 90
    cv.setFillGray(0.4)
    fm.draw_spaced(cv, x, y, f"CHAPTER {chapter_num}", "Fredoka-Medium", 10, gray=0.4, tracking=0.14)

    arrow_x = x + 2
    arrow_top = y - 8
    arrow_bottom = arrow_top - 26
    dotted_span(cv, arrow_x, arrow_top, arrow_x, arrow_bottom, step=4, radius=0.6, gray=0.4)
    cv.setFillGray(0.4)
    cv.setLineWidth(0)
    ah = 4
    p = cv.beginPath()
    p.moveTo(arrow_x - ah * 0.6, arrow_bottom - ah * 0.3)
    p.lineTo(arrow_x + ah * 0.6, arrow_bottom - ah * 0.3)
    p.lineTo(arrow_x, arrow_bottom + ah * 0.7)
    p.close()
    cv.drawPath(p, fill=1, stroke=0)

    title_text = fm.DEVICE_TITLES[device].lower()
    title_size = 24
    for candidate in (40, 34, 28, 24):
        if cv.stringWidth(title_text, "Fredoka-Heading", candidate) <= max_w:
            title_size = candidate
            break
    title_lines = fm.wrap(cv, title_text, "Fredoka-Heading", title_size, max_w)

    y = arrow_bottom - 44
    cv.setFillGray(0.0)
    for line in title_lines:
        cv.setFont("Fredoka-Heading", title_size)
        cv.drawString(x, y, line)
        y -= title_size * 1.05
    y -= 8

    cv.setFont("Nunito-Italic", 11)
    cv.setFillGray(0.35)
    for line in fm.wrap(cv, fm.SECTION_TAGLINES[device], "Nunito-Italic", 11, max_w):
        cv.drawString(x, y, line)
        y -= 15

    badge_cx = PAGE_W / 2
    badge_cy = FRAME_B + (y - FRAME_B) * 0.42
    draw_badge_circle(cv, badge_cx, badge_cy)
    DEVICE_ICONS[device](cv, badge_cx, badge_cy, BADGE_R)

    cv.setFillGray(0.5)
    cv.setFont("Nunito-Regular", 9)
    cv.drawCentredString(PAGE_W / 2, FRAME_B + 20, f"Clues {clue_range}")


def main():
    cv = canvas.Canvas(OUT, pagesize=(PAGE_W, PAGE_H))
    demo_ranges = {
        "anagram": "1–14", "hidden": "15–28", "charade": "29–42",
        "homophone": "43–56", "double_def": "57–70", "reversal": "71–84",
        "deletion": "85–98",
    }
    for i, device in enumerate(PROTOTYPE_DEVICES, start=1):
        chapter_num = DEVICE_ORDER.index(device) + 1
        page_chapter_divider(cv, device, chapter_num, demo_ranges[device])
        cv.showPage()
    cv.save()
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
