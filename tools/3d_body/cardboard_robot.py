"""
EMO cardboard robot: a working body made of cardboard, with real-size cut templates (A4).

    python tools/3d_body/cardboard_robot.py            # docx/EMO_Cardboard_Robot.pdf + cardboard_look.png

Same outside size and part positions as the 3D-printed design (head 92 x 80, body 90 x 79),
so the wiring guide stays valid. It holds all six servos, the screen, camera, sensors and
battery. Made for 3 mm corrugated cardboard (a delivery box), hot glue and the servo screws.

How the boxes are built: a front plate and a back plate with rounded corners, joined by one
strip of cardboard bent around the curve (score lines on the inside let it bend smoothly).
Parts that carry weight (floor, feet, neck) are 2 or 3 layers glued together.
"""
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Circle, PathPatch, Polygon, Rectangle
from matplotlib.path import Path

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
T = 3.0                                  # cardboard thickness (mm)
PAGE_W, PAGE_H, MARGIN, GAP = 210.0, 297.0, 10.0, 5.0

# servo (MG90S) cut-outs
SLOT_L, SLOT_W = 23.2, 12.6              # body hole: 22.8 x 12.2 + a little room
HUB = 7.5                                # horn centre hub

COL = {"head": "#2B5BA8", "neck": "#56677D", "body": "#2E8B57", "leg": "#D9822B", "foot": "#B5562B"}


# ----------------------------------------------------------------- shapes
def rounded(w, h, r_bl=0, r_br=0, r_tr=0, r_tl=0, n=12):
    """Outline points of a w x h rectangle with its own radius at each corner."""
    pts = []
    def arc(cx, cy, r, a0, a1):
        if r <= 0:
            pts.append((cx, cy))
            return
        for k in range(n + 1):
            a = math.radians(a0 + (a1 - a0) * k / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    arc(r_bl, r_bl, r_bl, 180, 270) if r_bl else pts.append((0, 0))
    arc(w - r_br, r_br, r_br, 270, 360) if r_br else pts.append((w, 0))
    arc(w - r_tr, h - r_tr, r_tr, 0, 90) if r_tr else pts.append((w, h))
    arc(r_tl, h - r_tl, r_tl, 90, 180) if r_tl else pts.append((0, h))
    return pts


def panel(group, name, w, h, cut=1, layers="", outline=None, feats=()):
    return dict(group=group, name=name, w=w, h=h, cut=cut, layers=layers,
                outline=outline or rounded(w, h), feats=list(feats))


def strip(group, name, segs, width, feats, flap=0):
    """A wrap strip: segs = [(length, 'flat'|'bend', label)], score lines in the bends."""
    f = []
    x = flap
    if flap:
        f.append(("flap", 0, 0, flap, width))
    for length, kind, label in segs:
        if kind == "bend":
            for k in range(1, 6):
                xs = x + length * k / 6
                f.append(("score", xs, 0, xs, width))
        f.append(("seg", x + length / 2, width - 4, label))
        x += length
    return panel(group, name, x, width, feats=f + list(feats))


def hexholes(cx, cy, radius, pitch, d):
    out = []
    rows = int(radius // (pitch * 0.866)) + 1
    for j in range(-rows, rows + 1):
        y = cy + j * pitch * 0.866
        off = pitch / 2 if j % 2 else 0
        for i in range(-6, 7):
            x = cx + i * pitch + off
            if math.hypot(x - cx, y - cy) <= radius:
                out.append(("punch", x, y, d))
    return out


# ----------------------------------------------------------------- the parts
def parts():
    P = []
    # ---- head: 92 x 80 plates, R16 corners; strip 45 wide (51 deep - two plates)
    HW, HH, HR = 92.0, 80.0, 16.0
    mid_r = HR - T / 2
    arc_h = math.pi * mid_r / 2
    top_len = (HW - T) - 2 * mid_r          # 60
    side_len = (HH - T) - 2 * mid_r         # 48
    hd = 51 - 2 * T                         # 45
    face = rounded(HW, HH, HR, HR, HR, HR)
    P.append(panel("head", "Head face plate (paint black)", HW, HH, outline=face, feats=[
        ("hole", HW / 2, HH / 2 - 3, 42, 32, "screen window"),
        ("circle", HW / 2, HH / 2 + 26, 8, "camera"),
    ]))
    visor = rounded(HW, HH, HR, HR, HR, HR)
    P.append(panel("head", "Head visor rim (glue on the face)", HW, HH, outline=visor, feats=[
        ("roundhole", HW / 2, HH / 2, 76, 64, 10, "cut out: rim only"),
    ]))
    P.append(panel("head", "Head back plate (seen from behind)", HW, HH, outline=face, feats=[
        ("circle", HW / 2 - 24, HH / 2 + 18, 3, "mic"),
    ]))
    segs = [(side_len / 2, "flat", "side"), (arc_h, "bend", "bend"), (top_len, "flat", "TOP"),
            (arc_h, "bend", "bend"), (side_len / 2, "flat", "side")]
    top_mid = 10 + side_len / 2 + arc_h + top_len / 2
    P.append(strip("head", "Head strip, top half (back edge at the bottom)", segs, hd, flap=10, feats=[
        ("hole", top_mid, hd / 2 + 4, 16, 12, "touch window: cover with paper"),
    ]))
    segs_b = [(side_len / 2, "flat", "side"), (arc_h, "bend", "bend"), (top_len, "flat", "BOTTOM"),
              (arc_h, "bend", "bend"), (side_len / 2, "flat", "side")]
    P.append(strip("head", "Head strip, bottom half (back edge at the bottom)", segs_b, hd, flap=10, feats=[
        ("circle", top_mid, 12, 12, "cables"),
        ("mark", top_mid, 32, 34, 20, "neck bracket glues here (outside)"),
    ]))
    P.append(panel("head", "Ear", 30, 30, cut=4, layers="optional, 2 per ear",
                   outline=rounded(30, 30, 15, 15, 15, 15), feats=[("text", 15, 15, "ear")]))

    # ---- neck: pan plate on the pan horn, tilt servo on top, bracket under the head
    P.append(panel("neck", "Neck pan plate", 30, 40, cut=3, layers="3 layers", feats=[
        ("hub", 15, 20, "pan horn underneath"),
        ("mark", 13, 20, 22, 23, "tilt servo on top, on its side"),
    ]))
    P.append(panel("neck", "Neck bracket flange", 34, 20, cut=3, layers="3 layers",
                   feats=[("text", 17, 10, "glue under the head")]))
    P.append(panel("neck", "Neck bracket fin", 34, 32, cut=3, layers="3 layers",
                   feats=[("hub", 17, 12, "tilt horn")]))
    P.append(panel("neck", "Neck gusset", 14, 14, cut=2, outline=[(0, 0), (14, 0), (0, 14)]))

    # ---- body: 90 x 79 plates, round shoulders R18; strip 55 wide (61 deep - two plates)
    BW, BH, BR = 90.0, 79.0, 18.0
    bmid = BR - T / 2
    barc = math.pi * bmid / 2
    btop = (BW - T) - 2 * bmid               # 54
    bside = BH - BR                          # 61
    bd = 61 - 2 * T                          # 55
    shoulders = rounded(BW, BH, 2, 2, BR, BR)
    P.append(panel("body", "Body front plate", BW, BH, outline=shoulders,
                   feats=[("text", BW / 2, 14, "speaker grille: punch the dots")] +
                   hexholes(BW / 2, 41, 11.5, 5.0, 2.6)))
    P.append(panel("body", "Body back plate (seen from behind)", BW, BH, outline=shoulders, feats=[
        ("hole", BW / 2 - 20, 13, 11, 5, "USB-C"),
        ("hole", BW / 2 + 20, 13, 9, 5, "switch"),
    ]))
    bmidx = bside + barc + btop / 2
    P.append(strip("body", "Body strip (back edge at the bottom)",
                   [(bside, "flat", "side"), (barc, "bend", "bend"), (btop, "flat", "TOP"),
                    (barc, "bend", "bend"), (bside, "flat", "side")], bd, feats=[
        ("hole", bmidx, 32.5, SLOT_W, SLOT_L, "pan servo"),
        ("circle", bmidx, 9, 8, "neck cables"),
    ]))
    FW, FD = BW - 2 * T, bd                  # 84 x 55, inside the body
    P.append(panel("body", "Body floor (front edge at the top)", FW, FD, cut=2, layers="2 layers", feats=[
        ("hole", FW / 2 - 16.5, 25.5, SLOT_L, SLOT_W, "right hip"),
        ("hole", FW / 2 + 16.5, 25.5, SLOT_L, SLOT_W, "left hip"),
        ("circle", FW / 2 - 22, 6, 8, ""), ("circle", FW / 2 + 22, 6, 8, ""),
        ("text", FW / 2, 46, "hip shafts point down and outwards"),
    ]))

    # ---- legs (x2): 28 x 28 x 40 tubes; the ankle servo sits in the front wall
    P.append(panel("leg", "Leg front", 28, 40, cut=2, feats=[("hole", 14, 21.5, SLOT_W, SLOT_L, "ankle servo")]))
    P.append(panel("leg", "Leg back", 28, 40, cut=2, feats=[("circle", 14, 34, 6, "cable")]))
    P.append(panel("leg", "Leg side", 28 - 2 * T, 40, cut=4))
    P.append(panel("leg", "Leg top cap", 28, 28, cut=4, layers="2 per leg", feats=[("hub", 14, 14, "hip horn")]))

    # ---- feet (x2): 2-layer sole + 3-layer upright tab at the front for the ankle horn
    P.append(panel("foot", "Foot sole", 34, 56, cut=4, layers="2 per foot, front at top", feats=[
        ("mark", 17, 21.8, 28, 28, "leg above here"),
        ("mark", 17, 50.5, 34, 9, "tab"),
    ]))
    P.append(panel("foot", "Foot tab", 34, 40, cut=6, layers="3 per foot", feats=[("hub", 17, 22, "ankle horn")]))
    P.append(panel("foot", "Foot gusset", 18, 18, cut=4, outline=[(0, 0), (18, 0), (0, 18)]))
    return P


# ----------------------------------------------------------------- drawing the sheets
def draw(ax, p, x, y):
    c = COL[p["group"]]
    pts = [(x + a, y + b) for a, b in p["outline"]]
    ax.add_patch(Polygon(pts, closed=True, fc=c + "12", ec="#1B2433", lw=0.8))
    small = p["w"] < 40 or p["h"] < 60
    for f in p["feats"]:
        k = f[0]
        if k == "hole":
            _, cx, cy, a, b, lab = f
            ax.add_patch(Rectangle((x + cx - a / 2, y + cy - b / 2), a, b, fc="white", ec="#C0392B", lw=0.8, hatch="////"))
            if lab:
                ax.text(x + cx, y + cy, lab, fontsize=4.2, ha="center", va="center", color="#7B1E14",
                        bbox=dict(fc="white", ec="none", pad=0.3))
        elif k == "roundhole":
            _, cx, cy, a, b, r, lab = f
            hole = [(x + cx - a / 2 + u, y + cy - b / 2 + v) for u, v in rounded(a, b, r, r, r, r)]
            ax.add_patch(Polygon(hole, closed=True, fc="white", ec="#C0392B", lw=0.8, hatch="////"))
            ax.text(x + cx, y + cy, lab, fontsize=4.5, ha="center", va="center", color="#7B1E14",
                    bbox=dict(fc="white", ec="none", pad=0.3))
        elif k == "circle":
            _, cx, cy, d, lab = f
            ax.add_patch(Circle((x + cx, y + cy), d / 2, fc="white", ec="#C0392B", lw=0.8, hatch="////"))
            if lab:
                ax.text(x + cx, y + cy - d / 2 - 2.2, lab, fontsize=4.2, ha="center", va="center", color="#7B1E14")
        elif k == "punch":
            _, cx, cy, d = f
            ax.add_patch(Circle((x + cx, y + cy), d / 2, fc="#C0392B", ec="none"))
        elif k == "hub":
            _, cx, cy, lab = f
            ax.add_patch(Circle((x + cx, y + cy), HUB / 2, fc="none", ec=c, lw=0.8, ls="--"))
            ax.plot([x + cx - 2, x + cx + 2], [y + cy, y + cy], color=c, lw=0.6)
            ax.plot([x + cx, x + cx], [y + cy - 2, y + cy + 2], color=c, lw=0.6)
            ax.text(x + cx, y + cy - HUB / 2 - 2.2, lab, fontsize=4.2, ha="center", va="center", color=c)
        elif k == "mark":
            _, cx, cy, a, b, lab = f
            ax.add_patch(Rectangle((x + cx - a / 2, y + cy - b / 2), a, b, fc="none", ec=c, lw=0.7, ls="--"))
            ax.text(x + cx, y + cy + b / 2 - 2.6, lab, fontsize=4.2, ha="center", va="center", color=c,
                    bbox=dict(fc="white", ec="none", pad=0.3))
        elif k == "score":
            _, x1, y1, x2, y2 = f
            ax.plot([x + x1, x + x2], [y + y1, y + y2], color="#2B5BA8", lw=0.6, ls=(0, (2, 1.5)))
        elif k == "flap":
            _, fx, fy, fw, fh = f
            ax.add_patch(Rectangle((x + fx, y + fy), fw, fh, fc="#E5E9EF", ec="#56677D", lw=0.6, hatch=".."))
            ax.text(x + fx + fw / 2, y + fy + fh / 2, "glue", fontsize=4, rotation=90, ha="center", va="center", color="#56677D")
        elif k == "seg":
            _, sx, sy, lab = f
            ax.text(x + sx, y + sy, lab, fontsize=4.2, ha="center", va="center", color="#56677D")
        elif k == "text":
            _, tx, ty, lab = f
            ax.text(x + tx, y + ty, lab, fontsize=4.5, ha="center", va="center", color="#56677D")
    label = p["name"] + (f"  ·  {p['layers']}" if p["layers"] else "")
    size = f"{p['w'] / 10:.1f} × {p['h'] / 10:.1f} cm"
    if small:
        ax.text(x, y + p["h"] + 2.6, label, fontsize=4.6, fontweight="bold", color=c, va="center")
        ax.text(x, y - 2.4, size, fontsize=4.2, color="#444", va="center")
    else:
        ax.text(x + 2.5, y + p["h"] - 3.6, label, fontsize=5.2, fontweight="bold", color=c, va="center")
        ax.text(x + 2.5, y + 3.2, size, fontsize=4.5, color="#444", va="center")


def turned(p):
    """The same piece turned 90 degrees anticlockwise, so a long strip fits down the page."""
    w, h = p["w"], p["h"]
    pt = lambda x, y: (h - y, x)
    feats = []
    for f in p["feats"]:
        k = f[0]
        if k in ("hole", "mark"):
            _, cx, cy, a, b, lab = f
            feats.append((k, *pt(cx, cy), b, a, lab))
        elif k == "roundhole":
            _, cx, cy, a, b, r, lab = f
            feats.append((k, *pt(cx, cy), b, a, r, lab))
        elif k == "circle":
            _, cx, cy, d, lab = f
            feats.append((k, *pt(cx, cy), d, lab))
        elif k == "punch":
            _, cx, cy, d = f
            feats.append((k, *pt(cx, cy), d))
        elif k == "hub":
            _, cx, cy, lab = f
            feats.append((k, *pt(cx, cy), lab))
        elif k == "score":
            _, x1, y1, x2, y2 = f
            feats.append((k, *pt(x1, y1), *pt(x2, y2)))
        elif k == "flap":
            _, fx, fy, fw, fh = f
            feats.append((k, h - (fy + fh), fx, fh, fw))
        elif k in ("seg", "text"):
            _, tx, ty, lab = f
            feats.append((k, *pt(tx, ty), lab))
    name = p["name"].replace("back edge at the bottom", "back edge on the right")
    return dict(p, name=name, w=h, h=w, outline=[pt(x, y) for x, y in p["outline"]], feats=feats)


def new_page(title):
    fig = plt.figure(figsize=(PAGE_W / 25.4, PAGE_H / 25.4))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, PAGE_W); ax.set_ylim(0, PAGE_H); ax.set_aspect("equal"); ax.axis("off")
    ax.text(MARGIN, PAGE_H - 8, title, fontsize=10.5, weight="bold", va="center")
    x0 = PAGE_W - MARGIN - 50
    ax.plot([x0, x0 + 50], [PAGE_H - 8] * 2, color="k", lw=1.2)
    for xx in (x0, x0 + 50):
        ax.plot([xx, xx], [PAGE_H - 10, PAGE_H - 6], color="k", lw=1.2)
    ax.text(x0 + 25, PAGE_H - 12.5, "must measure 5 cm", fontsize=6, ha="center")
    return fig, ax


def sheets(pdf, items):
    order = list(COL)
    flat = []
    for p in items:
        q = turned(p) if p["w"] > PAGE_W - 2 * MARGIN else p
        for _ in range(p["cut"]):
            flat.append(q)
    flat.sort(key=lambda p: (order.index(p["group"]), -p["h"], -p["w"]))
    n, fig, ax = 0, None, None
    x = y = shelf = 0.0

    def start():
        nonlocal n, fig, ax, x, y, shelf
        if fig:
            pdf.savefig(fig); plt.close(fig)
        n += 1
        fig, ax = new_page(f"EMO cardboard robot · sheet {n} · print at 100 %")
        x, y, shelf = MARGIN, PAGE_H - 22, 0.0

    start()
    for p in flat:
        w, h = p["w"], p["h"]
        if x + w > PAGE_W - MARGIN:
            x, y, shelf = MARGIN, y - shelf - GAP - 7, 0.0
        if y - h < MARGIN + 4:
            start()
        draw(ax, p, x, y - h)
        x += w + GAP
        shelf = max(shelf, h)
    pdf.savefig(fig); plt.close(fig)
    return n


# ----------------------------------------------------------------- the look (front + side view)
LOOK = {"shell": "#EEF1F5", "edge": "#1B2433", "face": "#14161C", "eye": "#3FD7E8", "accent": "#E8892B",
        "mech": "#56677D", "dark": "#2A2F3A"}


def look_png(path):
    fig = plt.figure(figsize=(11, 7.4), dpi=150)
    fig.patch.set_facecolor("#F7F8FA")
    for col, title in ((0, "Front"), (1, "Side (facing right)")):
        ax = fig.add_axes([0.04 + col * 0.42, 0.05, 0.38, 0.86])
        ax.set_xlim(-80, 80) if col == 0 else ax.set_xlim(-50, 110)
        ax.set_ylim(-5, 300); ax.set_aspect("equal"); ax.axis("off")
        ax.text(0 if col == 0 else 30, 292, title, ha="center", fontsize=13, weight="bold", color=LOOK["edge"])
        def shape(pts, fc, ec=LOOK["edge"], lw=1.6, z=1):
            ax.add_patch(Polygon(pts, closed=True, fc=fc, ec=ec, lw=lw, zorder=z))
        def at(pts, dx, dy):
            return [(a + dx, b + dy) for a, b in pts]
        sole_y, leg_y0, body_y0 = 0, 12, 52
        neck_y0, head_y0 = body_y0 + 79, body_y0 + 79 + 54
        if col == 0:
            for s in (-1, 1):
                cx = s * 22
                shape(at(rounded(28, 40, 3, 3, 3, 3), cx - 14, leg_y0), LOOK["shell"], z=1)
                shape(at(rounded(34, 6, 2, 2, 2, 2), cx - 17, sole_y), LOOK["accent"], z=2)
                shape(at(rounded(34, 40, 3, 3, 6, 6), cx - 17, 6), LOOK["accent"], z=3)
                ax.add_patch(Circle((cx, 28), 5, fc=LOOK["dark"], ec=LOOK["edge"], lw=1, zorder=4))
            shape(at(rounded(90, 79, 2, 2, 18, 18), -45, body_y0), LOOK["shell"], z=2)
            for (_, hx, hy, d) in hexholes(0, body_y0 + 41, 11.5, 5.0, 2.6):
                ax.add_patch(Circle((hx, hy), 1.4, fc=LOOK["mech"], ec="none", zorder=3))
            ax.add_patch(Circle((-30, body_y0 + 64), 3, fc=LOOK["accent"], ec="none", zorder=3))
            shape(at(rounded(24, 56, 3, 3, 3, 3), -12, neck_y0 - 1), LOOK["mech"], z=1)
            ax.add_patch(Circle((0, neck_y0 + 30), 6, fc=LOOK["dark"], ec=LOOK["edge"], lw=1, zorder=2))
            for s in (-1, 1):
                ax.add_patch(Circle((s * 49, head_y0 + 40), 15, fc=LOOK["accent"], ec=LOOK["edge"], lw=1.6, zorder=2))
                ax.add_patch(Circle((s * 49, head_y0 + 40), 7, fc=LOOK["dark"], ec="none", zorder=3))
            shape(at(rounded(92, 80, 16, 16, 16, 16), -46, head_y0), LOOK["shell"], z=3)
            shape(at(rounded(76, 64, 10, 10, 10, 10), -38, head_y0 + 8), LOOK["face"], lw=1.2, z=4)
            for s in (-1, 1):
                shape(at(rounded(13, 18, 3.5, 3.5, 3.5, 3.5), s * 11 - 6.5, head_y0 + 31), LOOK["eye"], ec=LOOK["eye"], lw=0.5, z=5)
            ax.add_patch(Circle((0, head_y0 + 66), 4, fc="#0D0F14", ec="#56677D", lw=1, zorder=5))
            ax.plot([0, 0], [head_y0 + 80, head_y0 + 102], color=LOOK["edge"], lw=2, zorder=1)
            ax.add_patch(Circle((0, head_y0 + 104), 4.5, fc=LOOK["accent"], ec=LOOK["edge"], lw=1.2, zorder=2))
            ax.text(0, -2, "", fontsize=1)
        else:                                    # side view, front to the right; x = depth from the back (mm)
            shape(at(rounded(56, 6, 2, 2, 2, 2), 6.7, sole_y), LOOK["accent"], z=2)
            shape(at(rounded(28, 40, 3, 3, 3, 3), 14.5, leg_y0), LOOK["shell"], z=1)
            shape(at(rounded(9, 40, 2, 2, 3, 3), 52.7, 6), LOOK["accent"], z=3)
            shape(at(rounded(61, 79, 2, 2, 3, 3), 0, body_y0), LOOK["shell"], z=2)
            shape(at(rounded(24, 56, 3, 3, 3, 3), 18.5, neck_y0 - 1), LOOK["mech"], z=1)
            ax.add_patch(Circle((30.5, neck_y0 + 30), 6, fc=LOOK["dark"], ec=LOOK["edge"], lw=1, zorder=2))
            shape(at(rounded(51, 80, 4, 4, 4, 4), 5.5, head_y0), LOOK["shell"], z=3)
            shape(at(rounded(4, 64, 1.5, 1.5, 1.5, 1.5), 56.5, head_y0 + 8), LOOK["face"], lw=1, z=4)
            ax.add_patch(Circle((31, head_y0 + 40), 15, fc=LOOK["accent"], ec=LOOK["edge"], lw=1.6, zorder=4))
            ax.add_patch(Circle((31, head_y0 + 40), 7, fc=LOOK["dark"], ec="none", zorder=5))
            ax.plot([14, 14], [head_y0 + 80, head_y0 + 102], color=LOOK["edge"], lw=2, zorder=1)
            ax.add_patch(Circle((14, head_y0 + 104), 4.5, fc=LOOK["accent"], ec=LOOK["edge"], lw=1.2, zorder=2))
    fig.text(0.5, 0.015, "EMO cardboard robot · about 26.5 cm tall (29 cm with the antenna), 9.2 cm wide, 6.1 cm deep · white shell, black face, orange feet and ears",
             ha="center", fontsize=10, color="#56677D")
    fig.savefig(path, facecolor=fig.get_facecolor())
    plt.close(fig)


def cover(pdf, n_sheets, count, look_path):
    fig, ax = new_page("EMO cardboard robot · real size, working body")
    img = plt.imread(look_path)
    ax.imshow(img, extent=(MARGIN, PAGE_W - MARGIN, 150, 150 + (PAGE_W - 2 * MARGIN) * img.shape[0] / img.shape[1]))
    lines = [
        ("WHAT YOU NEED", True),
        (f"• Corrugated cardboard, {T / 10:g} cm thick (2–3 delivery boxes) • craft knife, steel ruler, cutting mat", False),
        ("• Hot glue gun • a ball-point pen for scoring • a skewer or pencil to punch holes", False),
        ("• Optional: white and black paint or paper, orange paper, a straw or wire + bead for the antenna", False),
        ("", False),
        ("HOW TO READ THE SHEETS", True),
        (f"• Print the {n_sheets} cut sheets at 100 %; the bar on each must measure 5 cm. {count} pieces in total.", False),
        ("• Black line: cut.  Red hatched: cut out (holes).  Blue dashed: score with a pen, don't cut.", False),
        ("• Grey dots: glue flap.  Dashed box: where a part goes.  “3 layers”: glue the copies into one thick piece.", False),
        ("", False),
        ("BUILD ORDER (we go through each step together)", True),
        ("1. Glue the sheets onto cardboard, cut every piece, glue the layered pieces together.", False),
        ("2. Feet: sole + upright tab + gussets.  3. Legs: 4 walls, ankle servo in the front window.", False),
        ("4. Body: floor with both hip servos, front and back plates, then bend the strip round them.", False),
        ("5. Neck: pan servo in the body top, pan plate on its horn, tilt servo on the plate.", False),
        ("6. Head: face + visor, back, two strip halves bent round; bracket under it on the tilt horn.", False),
        ("7. Electronics inside as in the wiring guide, test, then close up and paint.", False),
        ("", False),
        ("Set every servo to 90° (parts test, key c) before fitting any horn.", True),
    ]
    yy = 142
    for text, bold in lines:
        ax.text(MARGIN, yy, text, fontsize=7.4, weight="bold" if bold else "normal", va="center")
        yy -= 6.4
    pdf.savefig(fig); plt.close(fig)


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "docx", "EMO_Cardboard_Robot.pdf"))
    a = ap.parse_args()
    items = parts()
    count = sum(p["cut"] for p in items)
    look = os.path.join(HERE, "cardboard_look.png")
    look_png(look)
    tmp = a.out + ".tmp"
    with PdfPages(tmp) as pdf:
        n = sheets(pdf, items)
    os.remove(tmp)
    with PdfPages(a.out) as pdf:
        cover(pdf, n, count, look)
        sheets(pdf, items)
    print(f"wrote {a.out}: cover + {n} cut sheets, {count} pieces; preview {look}")


if __name__ == "__main__":
    main()
