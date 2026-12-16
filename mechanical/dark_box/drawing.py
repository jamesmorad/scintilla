"""Machining drawing for the Hammond 1550Z124: feedthrough holes in one end wall, M4 threads in the floor bosses.

Writes drawings/box_machining.pdf (A3) and .png. Run: uv run python mechanical/dark_box/drawing.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle  # noqa: E402

import box_model as B  # noqa: E402
from layout import FEED_Y, FEED_Z, IN_L, IN_W  # noqa: E402

HERE = Path(__file__).parent
OUT = HERE / "drawings"

# The box's walls have draft. At the hole height the end face is 145.2 mm wide and the side faces are 3.33 mm outside
# the inside faces (Hammond 1550Z124 drawing and model, measured; check your box).
H_HOLE = FEED_Z + B.FLOOR                         # 25.0 above the outside base
SIDE = 3.33
WIDTH_AT_HOLES = IN_W + 2 * SIDE                  # 145.2
NAMES = ["LED", "I²C", "BIAS", "STD", "FAST"]
INK, FAINT, CUT = "#1b1d21", "#9aa0a6", "#b3261e"


def dim_h(ax, x0, x1, y, text, ext0=None, ext1=None, above=True, fs=7):
    for x, e in ((x0, ext0), (x1, ext1)):
        if e is not None:
            ax.plot([x, x], [e, y + (1.2 if above else -1.2)], color=FAINT, lw=0.4)
    ax.annotate("", (x0, y), (x1, y), arrowprops=dict(arrowstyle="<|-|>", lw=0.5, color=INK, mutation_scale=6))
    ax.text((x0 + x1) / 2, y + (0.9 if above else -0.9), text, ha="center", va="bottom" if above else "top", fontsize=fs)


def dim_v(ax, x, y0, y1, text, ext=None, left=True, fs=7):
    if ext is not None:
        for y in (y0, y1):
            ax.plot([ext, x + (-1.2 if left else 1.2)], [y, y], color=FAINT, lw=0.4)
    ax.annotate("", (x, y0), (x, y1), arrowprops=dict(arrowstyle="<|-|>", lw=0.5, color=INK, mutation_scale=6))
    ax.text(x + (-1.0 if left else 1.0), (y0 + y1) / 2, text, ha="right" if left else "left", va="center",
            fontsize=fs, rotation=90)


def end_wall(ax):
    """Outside view of the feedthrough end wall. Left edge (datum B) = the side with the mounting column."""
    w, h = WIDTH_AT_HOLES, 55.0
    ax.add_patch(FancyBboxPatch((0, 0), w, h, boxstyle="round,pad=0,rounding_size=6", fc="#f4f5f6", ec=INK, lw=0.9))
    ax.plot([0, w], [52.0, 52.0], color=FAINT, lw=0.5, ls="--")
    ax.text(w - 2, 52.6, "lid joint", fontsize=6, color=FAINT, ha="right")
    # u measured from datum B (left) at the hole height
    us = [IN_W + SIDE - y for y in FEED_Y]
    for i, (u, n) in enumerate(zip(us, NAMES)):
        ax.add_patch(Circle((u, H_HOLE), (B.M8_HOLE if i == 1 else B.BNC_HOLE) / 2, fc="white", ec=CUT, lw=0.9))
        ax.plot([u, u], [H_HOLE - 9, H_HOLE + 9], color=FAINT, lw=0.4, ls="-.")
        ax.text(u, H_HOLE - 10.5, n, ha="center", va="top", fontsize=7, weight="bold")
    ax.plot([us[0] + 9, us[-1] - 9], [H_HOLE, H_HOLE], color=FAINT, lw=0.4, ls="-.")
    for k, u in enumerate(us):                      # chain dimensions from datum B at the top
        dim_h(ax, 0, u, h + 4 + 4.2 * k, f"{u:.1f}", ext0=h, ext1=H_HOLE + 7)
    dim_v(ax, -4, 0, H_HOLE, f"{H_HOLE:.1f}", ext=us[-1] - 7)
    dim_v(ax, w + 4, 0, h, "55", ext=w, left=False)
    dim_h(ax, 0, w, -6, f"{w:.1f} at the hole height (146.5 at the lid joint)", ext0=0, ext1=0, above=False)
    for i in range(4):
        dim_h(ax, us[i], us[i + 1], H_HOLE + 11, "22.0", above=True)
    ax.set_title("A  Feedthrough end wall, outside view (box upright, looking at the end)", fontsize=9, loc="left")
    ax.set_xlim(-14, w + 14)
    ax.set_ylim(-14, h + 30)
    ax.set_aspect("equal")
    ax.axis("off")
    return us


def hole_details(ax):
    ax.set_title("B  Holes (enlarged): all round, drilled straight", fontsize=9, loc="left")
    for cx, d, txt in ((0, B.BNC_HOLE, "BNC × 4: Ø14.0\n(step drill, 14 mm step)"), (22, B.M8_HOLE, "I²C (M8) × 1: Ø10.0\n(step drill, 10 mm step)")):
        ax.add_patch(Circle((cx, 0), d / 2, fc="white", ec=CUT, lw=1.0))
        ax.plot([cx - 8, cx + 8], [0, 0], color=FAINT, lw=0.4, ls="-.")
        ax.plot([cx, cx], [-8, 8], color=FAINT, lw=0.4, ls="-.")
        ax.text(cx, -9.5, txt, ha="center", va="top", fontsize=7)
    ax.text(-8, 10, "Oversized on purpose: each thread can float ±0.65 mm (BNC) / ±0.5 mm (M8) in its hole. The printed\n"
            "feedthrough plate outside sets the spacing and keys the thread flats; the connector flanges inside\n"
            "still cover the hole. No flats to file.", fontsize=7, va="bottom")
    ax.set_xlim(-10, 34); ax.set_ylim(-16, 14); ax.set_aspect("equal"); ax.axis("off")


def floor_plan(ax):
    ax.set_title("C  Floor bosses, inside view from above (lid off)", fontsize=9, loc="left")
    ax.add_patch(FancyBboxPatch((0, 0), IN_L, IN_W, boxstyle="round,pad=0,rounding_size=3", fc="#f4f5f6", ec=INK, lw=0.9))
    for (x, y) in B.COLUMNS:
        ax.add_patch(Circle((x, y), 6.0, fc="#dadde1", ec=INK, lw=0.5))
        ax.add_patch(Circle((x, y), 2.25, fc="white", ec=INK, lw=0.5))
    for (x, y) in B.LID_SCREWS:
        ax.add_patch(Circle((x, y), 5.0, fc="#dadde1", ec=INK, lw=0.5))
    for (x, y) in B.BOSSES:
        ax.add_patch(Circle((x, y), 4.6, fc="#dadde1", ec=INK, lw=0.6))
        ax.add_patch(Circle((x, y), B.TAP_DRILL / 2, fc="white", ec=CUT, lw=0.9))
    x, y = B.BOSSES[2]
    ax.annotate("4 × existing Ø3.0 holes:\ndrill Ø3.3, 9 mm deep max\n(hole bottom is ~10 mm down;\nfloor below is 3 mm)\ntap M4 × 0.7, 7 mm of thread",
                (x, y), (x - 70, y + 38), fontsize=7, arrowprops=dict(arrowstyle="-|>", lw=0.5, mutation_scale=6))
    x, y = B.COLUMNS[0]
    ax.annotate("mounting column\n(Ø4.5 floor hole): datum B side", (x, y), (x + 22, y - 30), fontsize=7,
                arrowprops=dict(arrowstyle="-|>", lw=0.5, mutation_scale=6))
    ax.add_patch(Rectangle((-3, 8), 3, IN_W - 16, fc=CUT, ec="none", alpha=0.35))
    ax.text(-5, IN_W / 2, "feedthrough end wall (view A)", rotation=90, ha="right", va="center", fontsize=7, color=CUT)
    ax.set_xlim(-14, IN_L + 4); ax.set_ylim(-6, IN_W + 6); ax.set_aspect("equal"); ax.axis("off")


NOTES = [
    "1. Box: Hammond 1550Z124, cast aluminium, 3.0 mm walls. Dimensions in mm. Check your box against this sheet before cutting.",
    "2. Tools: hand drill, HSS step drill 4–20 mm in 2 mm steps, 3 mm and 3.3 mm twist drills, M4 × 0.7 taps (taper and",
    "    bottoming) with tap wrench, deburring tool, calipers, masking tape. Printed: drill_template, feedthrough_plate.",
    "3. End wall: mark the middle of the wall in pencil. Stand the box and the drill template on the bench, template against",
    "    the end wall, notch on the mark; tape it. Drill the five 3 mm pilots through its guide holes, square to the wall.",
    "4. Remove the template. Open each pilot with the step drill: to the 14 mm step for BNC, the 10 mm step for I²C.",
    "    The step drill follows the pilot; let it cut, don't force it. Without the template, mark out from datum B (view A).",
    "5. Hole tolerance: the plate fits if every hole is within ±0.6 mm of the template (BNC) or ±0.5 mm (I²C). Anything",
    "    further off: measure it and enter it in holes_measured.json; make mechanical regenerates the plate to match.",
    "    Inside, everything clears a hole up to 1.5 mm off.",
    "6. Fit order per connector: from inside, through the wall; outside, the plate, then the lock washer and nut.",
    "7. Floor bosses (view C): drill out the existing holes, then tap. Use a little oil; back the tap off every half turn.",
    "8. Deburr every hole inside and out, then blow and wipe out all chips: aluminium swarf conducts.",
    "9. 3D model of the modified box: mechanical/dark_box/box/dark_box_modified.step (simplified: no draft).",
]


def main():
    OUT.mkdir(exist_ok=True)
    fig = plt.figure(figsize=(16.54, 11.69))       # A3 landscape
    a = fig.add_axes([0.03, 0.47, 0.58, 0.47])
    b = fig.add_axes([0.63, 0.62, 0.35, 0.30])
    c = fig.add_axes([0.63, 0.20, 0.35, 0.40])
    us = end_wall(a)
    a.text(0, -15, "Datum A: the outside base.   Datum B: the outside side face nearer the mounting column (the corner "
           "whose floor has a Ø4.5 mm through-hole).\nDistances along the hole line are measured from datum B at the hole "
           "height; the walls have draft.", fontsize=6.8, va="top")
    hole_details(b)
    floor_plan(c)
    t = fig.add_axes([0.03, 0.04, 0.58, 0.38]); t.axis("off")
    t.text(0, 1, "Notes", fontsize=9, weight="bold", va="top")
    t.text(0, 0.93, "\n".join(NOTES), fontsize=7.6, va="top", family="DejaVu Sans", linespacing=1.55)
    # table of hole positions
    rows = [("Hole", "From datum B", "From centre", "Size")] + [
        (n, f"{u:.1f}", f"{(y - 69.25) * 1:+.0f}".replace("-", "−"), "Ø10.0" if i == 1 else "Ø14.0")
        for i, (n, u, y) in enumerate(zip(NAMES, us, FEED_Y))]
    tb = fig.add_axes([0.63, 0.04, 0.35, 0.14]); tb.axis("off")
    tab = tb.table(cellText=rows[1:], colLabels=rows[0], loc="upper left", cellLoc="center", colLoc="center")
    tab.auto_set_font_size(False); tab.set_fontsize(7.5); tab.scale(1, 1.25)
    fig.text(0.03, 0.965, "Scintilla dark box: machining of the Hammond 1550Z124", fontsize=13, weight="bold")
    fig.text(0.98, 0.965, "mm · generated by mechanical/dark_box/drawing.py", fontsize=8, ha="right", color=FAINT)
    fig.savefig(OUT / "box_machining.pdf")
    fig.savefig(OUT / "box_machining.png", dpi=110)
    print("wrote", OUT / "box_machining.pdf")


if __name__ == "__main__":
    main()
