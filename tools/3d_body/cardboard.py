"""
EMO cardboard prototype: real-size cut templates (A4, print at 100 %).

    python tools/3d_body/cardboard.py [--t 3] [--out docx/EMO_Cardboard_Prototype.pdf]

The cardboard robot has the same outside size as the 3D-printed one
(256 x 92 x 61 mm), so the real screen, camera, speaker and boards fit in the
same places. Every box is made of separate panels glued with hot glue:
front and back are full size, the sides sit between them, and the top and
bottom sit inside the four walls. That is why the side, top and bottom panels
are smaller by the cardboard thickness (--t, default 3 mm).
"""
import argparse
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

import make_parts as mp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PAGE_W, PAGE_H, MARGIN, GAP = 210.0, 297.0, 10.0, 6.0

# Outside sizes in mm (width x height x depth), taken from the 3D design.
HEAD = (mp.HEAD_W, mp.HEAD_H, mp.HEAD_D + mp.FACE_T)   # 92 x 80 x 51, face plate included
BODY = (mp.BODY_W, mp.BODY_H + mp.PLATE, mp.BODY_D + mp.FACE_T)  # 90 x 79 x 61, floor included
NECK = (24.0, 41.0, 24.0)    # the gap between body and head, where the pan-tilt servos sit
LEG = (28.0, 41.7, 28.0)     # hip horn gap included, so the leg reaches the body
FOOT = (34.0, 14.5, 52.0)    # the sole; the leg stands on it
COLOURS = {"Head": "#3B6FB6", "Neck": "#7A7A7A", "Body": "#2E8B57", "Leg": "#D9822B", "Foot": "#B5562B"}


def box_panels(name, size, t, qty=1, holes=None):
    """Six panels of a glued box with outside size w x h x d."""
    w, h, d = size
    holes = holes or {}
    spec = [("front", w, h), ("back", w, h), ("left side", d - 2 * t, h), ("right side", d - 2 * t, h),
            ("top", w - 2 * t, d - 2 * t), ("bottom", w - 2 * t, d - 2 * t)]
    return [dict(group=name, name=f"{name} {face}", w=pw, h=ph, qty=qty, holes=holes.get(face, []))
            for face, pw, ph in spec]


def tube_panels(name, size, t, qty):
    """Four walls only (no top or bottom): neck and legs."""
    w, h, d = size
    return [dict(group=name, name=f"{name} front/back", w=w, h=h, qty=2 * qty, holes=[]),
            dict(group=name, name=f"{name} sides", w=d - 2 * t, h=h, qty=2 * qty, holes=[])]


def pieces(t):
    hw, hh, hd = HEAD
    bw, bh, bd = BODY
    # Hole positions are measured from the panel centre, +y up, as you look at the outside.
    head = box_panels("Head", HEAD, t, holes={
        "front": [("rect", 0, mp.SCREEN_Y, *mp.SCREEN_WINDOW, "screen window"),
                  ("circle", 0, mp.CAMERA_Y, mp.CAMERA_HOLE_D, "camera")],
        "back": [("circle", -24, 18, 3, "mic")],
        "top": [("mark", 0, 0, 15, 11, "touch sensor under here")],
        "bottom": [("rect", 0, 0, NECK[0], NECK[2], "neck")],
    })
    body = box_panels("Body", BODY, t, holes={
        "front": [("circle", 0, 1.5, mp.SPEAKER_GRILLE_D, "speaker")],
        "back": [("rect", -20, -bh / 2 + 13, 11, 5, "USB-C"), ("rect", 20, -bh / 2 + 13, 9, 5, "switch")],
        "top": [("rect", 0, 0, NECK[0], NECK[2], "neck")],
        "bottom": [("mark", -22, 2, LEG[0], LEG[2], "leg"), ("mark", 22, 2, LEG[0], LEG[2], "leg")],
    })
    fw, fh, fd = FOOT
    feet = [dict(group="Foot", name="Foot top/sole", w=fw, h=fd, qty=4,
                 holes=[("mark", 0, -4, LEG[0], LEG[2], "leg on top piece; toes this end ↑")]),
            dict(group="Foot", name="Foot long sides", w=fd, h=fh - 2 * t, qty=4, holes=[]),
            dict(group="Foot", name="Foot ends", w=fw - 2 * t, h=fh - 2 * t, qty=4, holes=[])]
    return head + tube_panels("Neck", NECK, t, 1) + body + tube_panels("Leg", LEG, t, 2) + feet


def new_page(pdf, title):
    fig = plt.figure(figsize=(PAGE_W / 25.4, PAGE_H / 25.4))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, PAGE_W)
    ax.set_ylim(0, PAGE_H)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.text(MARGIN, PAGE_H - 8, title, fontsize=11, weight="bold", va="center")
    # scale check: must measure 50 mm on paper
    ax.plot([PAGE_W - MARGIN - 50, PAGE_W - MARGIN], [PAGE_H - 8, PAGE_H - 8], color="k", lw=1.2)
    for x in (PAGE_W - MARGIN - 50, PAGE_W - MARGIN):
        ax.plot([x, x], [PAGE_H - 10, PAGE_H - 6], color="k", lw=1.2)
    ax.text(PAGE_W - MARGIN - 25, PAGE_H - 12.5, "must measure 50 mm", fontsize=6, ha="center")
    return fig, ax


def draw_piece(ax, p, x, y):
    c = COLOURS[p["group"]]
    ax.add_patch(Rectangle((x, y), p["w"], p["h"], fill=True, fc=c + "14", ec="k", lw=0.8))
    cx, cy = x + p["w"] / 2, y + p["h"] / 2
    for kind, hx, hy, a, *rest in p["holes"]:
        if kind == "circle":
            ax.add_patch(Circle((cx + hx, cy + hy), a / 2, fc="#FFFFFF", ec="#C0392B", lw=0.8, hatch="////"))
            label = rest[0]
        else:
            b, label = rest
            cut = kind == "rect"
            ax.add_patch(Rectangle((cx + hx - a / 2, cy + hy - b / 2), a, b, fc="#FFFFFF" if cut else "none",
                                   ec="#C0392B" if cut else c, lw=0.8, ls="-" if cut else "--",
                                   hatch="////" if cut else None))
        ax.text(cx + hx, cy + hy, label, fontsize=4.5, ha="center", va="center", color="#7B1E14",
                bbox=dict(fc="white", ec="none", pad=0.4))
    name = p["name"] + (f"  ×{p['qty']}" if p["qty"] > 1 else "")
    big = p["w"] > 40 and p["h"] > 22
    ty = y + p["h"] - 4 if big else y + p["h"] + 2.5
    ax.text(x + 2 if big else x, ty, name, fontsize=6 if big else 5, weight="bold", color=c, va="center")
    size = f"{p['w']:.0f} × {p['h']:.0f} mm" if (p["w"] % 1 < 0.05 and p["h"] % 1 < 0.05) \
        else f"{p['w']:.1f} × {p['h']:.1f} mm"
    if big:
        ax.text(x + 2, y + 3, size, fontsize=5, color="#444", va="center")
    else:
        ax.text(x, y - 2.5, size, fontsize=4.5, color="#444", va="center")


def rotate_hole(hole):
    """The same hole on a panel turned 90 degrees anticlockwise."""
    kind, hx, hy, a, *rest = hole
    if kind == "circle":
        return (kind, -hy, hx, a, *rest)
    b, label = rest
    return (kind, -hy, hx, b, a, label)


def layout(pdf, items, t):
    """Shelf packing: biggest first, left to right, top to bottom; one drawing per copy."""
    flat = []
    for p in items:
        for _ in range(p["qty"]):
            q = dict(p)
            if q["w"] < q["h"] and q["h"] > 60:          # lay tall thin panels on their side
                q["w"], q["h"] = q["h"], q["w"]
                q["holes"] = [rotate_hole(hole) for hole in q["holes"]]
            flat.append(q)
    order = list(COLOURS)
    flat.sort(key=lambda q: (order.index(q["group"]), -q["h"], -q["w"]))
    page_no, fig, ax = 0, None, None
    x = y = shelf = 0.0

    def start():
        nonlocal page_no, fig, ax, x, y, shelf
        if fig:
            pdf.savefig(fig)
            plt.close(fig)
        page_no += 1
        fig, ax = new_page(pdf, f"EMO cut sheet {page_no} · print at 100 % · {t:g} mm cardboard")
        x, y, shelf = MARGIN, PAGE_H - 20, 0.0

    start()
    for q in flat:
        w, h = q["w"], q["h"]
        if x + w > PAGE_W - MARGIN:
            x, y, shelf = MARGIN, y - shelf - GAP - 6, 0.0
        if y - h < MARGIN + 4:
            start()
        draw_piece(ax, dict(q, qty=1), x, y - h)
        x += w + GAP
        shelf = max(shelf, h)
    pdf.savefig(fig)
    plt.close(fig)
    return page_no


def cover(pdf, t, n_sheets, count):
    fig, ax = new_page(pdf, "EMO cardboard prototype · real size (256 × 92 × 61 mm)")
    # front view at 1:1 on the right
    ox, oy = PAGE_W - MARGIN - 56, MARGIN + 99      # robot origin: body centre line, y=0 at hip line
    def r(x0, y0, w, h, g, rad=0.0):
        if rad:
            ax.add_patch(FancyBboxPatch((ox + x0 + rad, oy + y0 + rad), w - 2 * rad, h - 2 * rad,
                                        boxstyle=f"round,pad={rad}", fc=COLOURS[g] + "33", ec="k", lw=0.8))
        else:
            ax.add_patch(Rectangle((ox + x0, oy + y0), w, h, fc=COLOURS[g] + "33", ec="k", lw=0.8))
    fy = -97.2
    for s in (-1, 1):
        r(s * 22 - FOOT[0] / 2, fy, FOOT[0], FOOT[1], "Foot")
        r(s * 22 - LEG[0] / 2, fy + FOOT[1], LEG[0], LEG[1], "Leg")
    by = fy + FOOT[1] + LEG[1]
    r(-BODY[0] / 2, by, BODY[0], BODY[1], "Body")
    ax.add_patch(Circle((ox, oy + by + BODY[1] / 2 + 1.5), mp.SPEAKER_GRILLE_D / 2, fc="#555", ec="k", lw=0.6))
    ny = by + BODY[1]
    r(-NECK[0] / 2, ny, NECK[0], NECK[1], "Neck")
    hy = ny + NECK[1]
    r(-HEAD[0] / 2, hy, HEAD[0], HEAD[1], "Head")
    sw, sh = mp.SCREEN_WINDOW
    ax.add_patch(Rectangle((ox - sw / 2, oy + hy + HEAD[1] / 2 + mp.SCREEN_Y - sh / 2), sw, sh, fc="#111", ec="k"))
    for ex in (-9, 9):
        ax.add_patch(Circle((ox + ex, oy + hy + HEAD[1] / 2 + mp.SCREEN_Y + 2), 4, fc="#5BD1FF", ec="none"))
    ax.add_patch(Circle((ox, oy + hy + HEAD[1] / 2 + mp.CAMERA_Y), mp.CAMERA_HOLE_D / 2, fc="#222", ec="k"))
    for yy, label in ((hy + 8, "head 92 × 80"), (by + 8, "body 90 × 79"),
                      (ny + NECK[1] / 2, "neck")):
        ax.text(ox, oy + yy, label, fontsize=6, ha="center", va="center", color="#333")
    for s in (-1, 1):
        ax.text(ox + s * 22, oy + fy + FOOT[1] + LEG[1] / 2, "leg", fontsize=6, ha="center", va="center")
        ax.text(ox + s * 22, oy + fy + FOOT[1] / 2, "foot", fontsize=6, ha="center", va="center")
    ax.text(ox, oy + fy - 5, "front view, actual size", fontsize=6, ha="center", color="#333")

    steps = [
        "WHAT YOU NEED",
        f"• Corrugated cardboard, {t:g} mm (one delivery box is enough)",
        "• Craft knife, steel ruler, cutting mat or old board",
        "• Hot glue gun, pencil, paper glue stick",
        "• Optional: white and orange paint or paper, black tape",
        "",
        "HOW TO PRINT",
        f"• Print the {n_sheets} cut sheets at 100 % / “actual size”.",
        "• Check the bar at the top right measures 50 mm.",
        "",
        "HOW TO BUILD (about 2 hours)",
        f"1. Glue the sheets onto cardboard, cut out all {count} panels.",
        "    Red hatched areas are holes: cut them out.",
        "    Dashed boxes are only marks for where parts go.",
        "2. Each box: front panel flat, glue the 2 sides on its",
        "    edges, then the back. Top and bottom go inside.",
        "3. Feet: sole + 4 walls + top.",
        "4. Legs and neck: 4 walls each, open at both ends.",
        "5. Glue legs on the leg marks under the body,",
        "    feet under the legs (toes 4 mm forward).",
        "6. Neck into the hole on top of the body, head on top.",
        "7. Before closing each box, put the real parts in:",
        "    screen behind the window, ESP32-CAM behind the",
        "    camera hole, speaker behind the grille, battery",
        "    holder in the body, charger at the USB-C slot.",
        "",
        "WHAT IT SHOWS",
        "• The real size and look of EMO before printing",
        "• Where every electronic part sits",
        "• The 6 joints: 2 hips, 2 ankles, neck pan + tilt",
        "    (mark them with a dot of paint).",
        "",
        "AFTER THIS: TEST ON THE TABLE FIRST",
        "• Power board: 7.4-8.4 V in, 5.0 V out, before any part",
        "• Each part alone on the ESP32-S3, then all together",
        "• Servos on the bare printed frame, outside the shell",
        "• Only then fit the parts into the 3D-printed body.",
        "",
        "Colours on the sheets:",
    ]
    yy = PAGE_H - 22
    for s in steps:
        bold = s.split(" (")[0].isupper() and s.strip() != ""
        ax.text(MARGIN, yy, s, fontsize=7.2, weight="bold" if bold else "normal", va="center")
        yy -= 5.6
    for i, (g, c) in enumerate(COLOURS.items()):
        ax.add_patch(Rectangle((MARGIN + i * 20, yy - 2), 5, 4, fc=c + "33", ec=c))
        ax.text(MARGIN + i * 20 + 6.5, yy, g, fontsize=6.5, va="center")
    pdf.savefig(fig)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--t", type=float, default=3.0, help="cardboard thickness in mm")
    ap.add_argument("--out", default=os.path.join(ROOT, "docx", "EMO_Cardboard_Prototype.pdf"))
    a = ap.parse_args()
    items = pieces(a.t)
    count = sum(p["qty"] for p in items)
    # count the sheets first, then write the cover in front
    tmp = a.out + ".tmp"
    with PdfPages(tmp) as pdf:
        n = layout(pdf, items, a.t)
    os.remove(tmp)
    with PdfPages(a.out) as pdf:
        cover(pdf, a.t, n, count)
        layout(pdf, items, a.t)
    print(f"wrote {a.out}: cover + {n} cut sheets, {count} panels, {a.t:g} mm cardboard")


if __name__ == "__main__":
    main()
