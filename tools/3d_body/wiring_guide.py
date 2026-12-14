"""
Wiring guide for the 3D printed EMO body: every wire, where it plugs in, and the path it takes.

    python tools/3d_body/wiring_guide.py [OUT.pdf] [--png DIR]

package.py calls this to put WIRING_GUIDE.pdf in 3D_PRINTING1/. The pictures are see-through
3D renders of the real model (render3d.py) with each wire's path drawn in colour. The paths
follow the real holes in the printed parts; the exact bends do not matter.

Left and right always mean the ROBOT's own left and right.
"""
import os
import sys
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import render3d as R  # noqa: E402

INK, MUTED, ACCENT = "#1d2422", "#5b6662", "#d9711c"
C_SERVO, C_NECK, C_HEAD, C_5V, C_GND, C_3V3, C_SIG = "#e8892b", "#7b48c8", "#1784b8", "#d23c3c", "#222222", "#c79a00", "#1f9a5a"

# ------------------------------------------------------------ key points (robot mm)
HEAD_HOLE = (1.2, 79, 37.5)       # 12 mm hole in the bottom of the head
BODY_HOLE = (0, 38, 12)           # 8 mm hole in the top of the body, behind the pan servo
NECK_LOOP = [(-14, 72, 32), (-15, 56, 20)]   # down the robot's right side of the neck, with slack
FLOOR_HOLE_L, FLOOR_HOLE_R = (22, -39.5, 46.5), (-22, -39.5, 46.5)   # round holes, front of the floor
ESP_L, ESP_R = (15.2, 112, 34.5), (-12.8, 112, 34.5)                # ESP32 pin rows (left/right edge)
PCA_CH = {k: (-20 + 6 * k, 6.7, 30) for k in range(6)}               # servo plugs, channels 0-5
PCA_HEAD = (28, 2, 40)            # the PCA9685's pin row (VCC, GND, SDA, SCL)
PCA_TERM = (-29, -2, 40)          # the PCA9685's green screw terminal (servo power)
STRIP = {"3V3": (33, 12, 34), "GND": (33, 2, 34), "5V": (33, -8, 34)}
CONV1_OUT, CONV2_OUT = (-36.5, 12, 30), (-36.5, -8, 30)
CONV2_IN = (-37, -10, 46)
AMP, IMU = (-26, -12, 51), (26, -12, 50)

HEAD_E = ["lcd_module", "lcd_pins", "esp32", "cam_module", "touch", "mic"]
BODY_E = ["battery", "bms", "pca9685", "buck", "speaker", "amp", "imu", "charger", "switch"]
LOWER = ["floor_plate", "servo_hip_L", "servo_hip_R", "leg_L", "leg_R", "servo_ankle_L", "servo_ankle_R",
         "foot_L", "foot_R", "horn_hip_L", "horn_hip_R", "horn_ankle_L", "horn_ankle_R"]
NECK = ["servo_pan", "horn_pan", "neck_yoke", "servo_tilt", "horn_tilt", "head_mount"]


def neck_path(end):
    return [ESP_R, (0, 88, 36), HEAD_HOLE] + NECK_LOOP + [BODY_HOLE, (0, 28, 16), end]


SERVO_ROUTES = {
    0: [(16.5, -21, 28.5), (14, -6, 30), PCA_CH[0]],
    1: [(-16.5, -21, 28.5), (-14, -6, 30), PCA_CH[1]],
    2: [(22, -70, 46), (31, -62, 47), (29, -46, 47), FLOOR_HOLE_L, (22, -28, 44), PCA_CH[2]],
    3: [(-22, -70, 46), (-31, -62, 47), (-29, -46, 47), FLOOR_HOLE_R, (-22, -28, 44), PCA_CH[3]],
    4: [(0, 18, 34), (2, 12, 31), PCA_CH[4]],
    5: [(-6, 52, 28), (-15, 52, 20), BODY_HOLE, (8, 26, 18), PCA_CH[5]],
}
SERVO_ROWS = [
    ("0", "Left hip", "Channel 0", "Already inside the body (the servo stands up through the floor). Straight to the PCA9685."),
    ("1", "Right hip", "Channel 1", "Same as the left hip."),
    ("2", "Left ankle", "Channel 2", "Out of the leg's side channel, up the OUTSIDE of the leg, in through the LEFT round "
                                    "hole at the front of the floor plate. Leave a 3 cm loop: the hip turns."),
    ("3", "Right ankle", "Channel 3", "The same on the right side, through the RIGHT round hole."),
    ("4", "Neck pan", "Channel 4", "Inside the body: short, straight down to the PCA9685."),
    ("5", "Neck tilt", "Channel 5", "Out of the yoke, down the robot's right side of the neck, into the body through the "
                                   "hole behind the pan servo (with the neck wires). Leave a loop: the head turns and nods."),
]

HEAD_ROWS = [
    ("Screen", "VCC", "3V3 splitter"), ("Screen", "GND", "GND splitter"), ("Screen", "SCK / SCL", "GPIO 21"),
    ("Screen", "SDA / MOSI", "GPIO 47"), ("Screen", "CS", "GPIO 14"), ("Screen", "DC", "GPIO 2"),
    ("Screen", "BLK / BL", "GPIO 48"), ("Screen", "RES / RST", "EN"),
    ("Microphone", "VDD", "3V3 splitter"), ("Microphone", "GND", "GND splitter"), ("Microphone", "L/R", "GND splitter"),
    ("Microphone", "SCK", "GPIO 39 (Y-wire)"), ("Microphone", "WS", "GPIO 40 (Y-wire)"), ("Microphone", "SD", "GPIO 41"),
    ("Touch sensor", "VCC", "3V3 splitter"), ("Touch sensor", "GND", "GND splitter"), ("Touch sensor", "I/O (OUT)", "GPIO 46"),
    ("3V3 splitter", "single end", "ESP32 3V3 (other ends: screen, mic, touch, neck)"),
    ("GND splitter", "single end", "ESP32 GND (other ends: screen, mic GND + L/R, touch, neck)"),
]

NECK_ROWS = [
    ("1", "5V", "ESP32 5V pin", "power strip 5V row", "battery powers the ESP32"),
    ("2", "GND", "head GND splitter", "power strip GND row", "one shared ground"),
    ("3", "3V3", "head 3V3 splitter", "power strip 3V3 row", "for the PCA9685 and tilt sensor"),
    ("4", "SDA", "GPIO 3", "PCA9685 SDA", "the tilt sensor gets it from the PCA9685's 2nd pin row"),
    ("5", "SCL", "GPIO 42", "PCA9685 SCL", "the same"),
    ("6", "BCLK", "GPIO 39 Y-wire", "amplifier BCLK", "the Y-wire's other end goes to the mic"),
    ("7", "LRC / WS", "GPIO 40 Y-wire", "amplifier LRC", "the Y-wire's other end goes to the mic"),
    ("8", "DIN", "GPIO 38", "amplifier DIN", "sound out"),
    ("9", "battery", "GPIO 1", "yellow wire (resistor middle)", "battery reading"),
    ("+", "servo cable", "neck tilt servo", "PCA9685 channel 5", "3-wire servo cable, same path"),
]

BODY_ROWS = [
    ("Power strip 3V3", "→ PCA9685 VCC", "from the neck 3V3 wire"),
    ("Power strip GND", "→ PCA9685 GND, amplifier GND", "+ converter 1 OUT− and the neck GND wire come in here"),
    ("Power strip 5V", "→ amplifier Vin, neck 5V wire", "converter 1 OUT+ comes in here"),
    ("PCA9685 2nd pin row", "→ tilt sensor VCC, GND, SDA, SCL", "the PCA9685 passes them through: no extra splitting"),
    ("Amplifier", "BCLK, LRC, DIN from the neck", "speaker wires into its green screw terminal"),
    ("Converter 2 OUT+ / OUT−", "→ PCA9685 screw terminal V+ / GND", "servo power (already done)"),
    ("Charger BAT / GND", "→ BMS P+ / P−", "already soldered"),
    ("BMS P+ → switch → converters IN+", "BMS P− → converters IN−", "already soldered"),
    ("20k + 10k resistors", "converter 2 IN+ / IN−", "the yellow middle wire goes up the neck to GPIO 1"),
]


# ------------------------------------------------------------------ drawing
def label(ax, pt, text, side, y, colour):
    x, yy = R.screen_xy(ax, pt)
    tx = 0.02 if side == "l" else 0.98
    ax.annotate(text, xy=(x, yy), xycoords="axes fraction", xytext=(tx, y), textcoords="axes fraction",
                ha="left" if side == "l" else "right", va="center", fontsize=7.5, color=INK, zorder=30,
                bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=colour, lw=1),
                arrowprops=dict(arrowstyle="-", color=colour, lw=0.9))


def picture(fig, rect, parts, ghost, new, elev, azim, routes, labels=(), zoom=1.0, centre=None):
    ax = fig.add_axes(rect, projection="3d")
    R.render(ax, parts, new=new, ghost=ghost, elev=elev, azim=azim, zoom=zoom, centre=centre, pale=0.35)
    for pts, colour in routes:
        R.route(ax, pts, colour)
    fig.canvas.draw()
    for pt, text, side, y, colour in labels:
        label(ax, pt, text, side, y, colour)
    return ax


def title(fig, t, sub):
    fig.text(0.06, 0.955, t, fontsize=17, fontweight="bold", color=INK)
    fig.text(0.06, 0.935, "\n".join(textwrap.wrap(sub, 115)), fontsize=9, color=MUTED, va="top")


def table(fig, top, cols, rows, widths, size=8.2, wrap=None, step=0.019):
    x = 0.06
    xs = []
    for w in widths:
        xs.append(x); x += w
    for c, h in zip(xs, cols):
        fig.text(c, top, h, fontsize=size, fontweight="bold", color=ACCENT)
    y = top - 0.024
    for row in rows:
        lines = 1
        for k, (c, cell) in enumerate(zip(xs, row)):
            w = (wrap or {}).get(k)
            parts = textwrap.wrap(cell, w) if w else [cell]
            for j, ln in enumerate(parts):
                fig.text(c, y - j * 0.015, ln, fontsize=size, color=INK, fontweight="bold" if k == 0 else "normal")
            lines = max(lines, len(parts))
        y -= step + (lines - 1) * 0.015
    return y


def legend(fig, y, items):
    x = 0.06
    for colour, name in items:
        fig.lines.append(plt.Line2D([x, x + 0.03], [y, y], transform=fig.transFigure, color=colour, lw=3))
        fig.text(x + 0.035, y, name, fontsize=8, color=INK, va="center")
        x += 0.035 + 0.0085 * len(name) + 0.02


def everything():
    return list(R.model().keys())


def page_overview(pdf):
    fig = plt.figure(figsize=(8.27, 11.69))
    title(fig, "EMO wiring in the 3D body", "Every wire's path, seen through the shells. Colours below. "
          "Left and right = the robot's own left and right.")
    routes = [(SERVO_ROUTES[k], C_SERVO) for k in range(6)]
    routes += [(neck_path(STRIP["5V"]), C_NECK)]
    routes += [([(28.6, 116, 43.5), (20, 116, 40), ESP_L], C_HEAD), ([(25, 137, 13), (18, 128, 30), ESP_L], C_HEAD),
               ([(1.2, 155, 30.5), (8, 148, 34), ESP_L], C_HEAD)]
    routes += [([CONV1_OUT, (-30, 16, 40), (20, 16, 40), STRIP["5V"]], C_5V), ([CONV2_OUT, PCA_TERM], C_5V),
               ([STRIP["GND"], (10, -12, 46), AMP], C_GND), ([PCA_HEAD, IMU], C_SIG)]
    show = [p for p in everything() if p not in ("face_plate", "body_front")]
    picture(fig, [0.0, 0.33, 1.0, 0.58], show, ghost=["head_shell", "body_shell"], new=[], elev=14, azim=52,
            routes=routes,
            labels=[(ESP_L, "ESP32 in the head", "r", 0.8, C_HEAD), (HEAD_HOLE, "Hole under the head", "l", 0.62, C_NECK),
                    (BODY_HOLE, "Hole in the body top", "l", 0.55, C_NECK), (STRIP["GND"], "Power strip", "r", 0.5, C_5V),
                    (PCA_CH[2], "PCA9685 (servo plugs)", "r", 0.42, C_SERVO),
                    (FLOOR_HOLE_L, "Floor holes: ankle cables", "r", 0.3, C_SERVO)])
    legend(fig, 0.315, [(C_SERVO, "servo cables"), (C_NECK, "neck wires (head ↔ body)"), (C_HEAD, "head wires"),
                        (C_5V, "power"), (C_GND, "ground"), (C_SIG, "signals")])
    rules = [
        "Batteries OUT and switch OFF while you wire.",
        "Put a tape label with the pin name on both ends of every wire before you close anything.",
        "Leave a loose LOOP where a joint moves: at the neck (the head turns 90° each way and nods) and at "
        "each hip (the ankle cables).",
        "Cut long jumper wires shorter and tape bundles together: loose wire fills the body fastest.",
        "Never power the ESP32 from USB and the battery at the same time: unplug the neck 5V wire before "
        "you plug in the USB cable.",
        "Servo plugs: brown = GND (the edge row of the PCA9685), red = V+, orange = PWM. All 6 the same way.",
    ]
    y = 0.28
    fig.text(0.06, y, "Rules for every wire", fontsize=12, fontweight="bold", color=ACCENT); y -= 0.028
    for r in rules:
        for k, w in enumerate(textwrap.wrap(r, 100)):
            fig.text(0.075, y, ("•  " if k == 0 else "    ") + w, fontsize=8.8, color=INK); y -= 0.018
        y -= 0.004
    pdf.savefig(fig)
    return fig


def page_servos(pdf):
    fig = plt.figure(figsize=(8.27, 11.69))
    title(fig, "1 · Servo cables", "All 6 servos plug into the PCA9685 servo board (in the body, in front of the battery).")
    show = LOWER + ["body_shell", "pca9685", "battery"] + NECK
    routes = [(SERVO_ROUTES[k], C_SERVO) for k in range(6)]
    picture(fig, [0.0, 0.40, 1.0, 0.52], show, ghost=["body_shell"], elev=12, azim=60,
            new=[p for p in show if p.startswith("servo_")] + ["pca9685"], routes=routes,
            labels=[(SERVO_ROUTES[5][0], "5 · neck tilt", "l", 0.9, C_SERVO), (SERVO_ROUTES[4][0], "4 · neck pan", "l", 0.75, C_SERVO),
                    (SERVO_ROUTES[1][0], "1 · right hip", "l", 0.45, C_SERVO), (SERVO_ROUTES[3][0], "3 · right ankle", "l", 0.2, C_SERVO),
                    (SERVO_ROUTES[0][0], "0 · left hip", "r", 0.5, C_SERVO), (SERVO_ROUTES[2][0], "2 · left ankle", "r", 0.2, C_SERVO),
                    (PCA_CH[3], "PCA9685 channels 0-5", "r", 0.68, C_SERVO), (FLOOR_HOLE_L, "Round floor hole", "r", 0.35, C_SERVO)])
    table(fig, 0.375, ["#", "Servo", "PCA9685", "Cable path"], SERVO_ROWS, [0.04, 0.12, 0.12, 0.6], size=8.4,
          wrap={3: 72}, step=0.021)
    fig.text(0.06, 0.08, "\n".join(textwrap.wrap(
        "Plug each servo the same way round: brown wire on GND (the row at the board's edge), red on V+ (middle), "
        "orange on PWM. The servo power comes from converter 2 into the PCA9685's green screw terminal. "
        "Servo cables are about 25 cm long, enough for every path; fold the extra length and tie it.", 110)),
        fontsize=8.6, color=INK, va="top")
    pdf.savefig(fig)
    return fig


def page_head(pdf):
    fig = plt.figure(figsize=(8.27, 11.69))
    title(fig, "2 · Head wires", "Screen, microphone and touch sensor plug straight into the ESP32 inside the head. "
          "Use your twisted 3V3 and GND splitters here.")
    show = ["head_shell"] + HEAD_E + NECK
    routes = [([(28.6, 116, 43.5), (22, 116, 40), ESP_L], C_HEAD), ([(25, 137, 13), (18, 128, 28), ESP_L], C_HEAD),
              ([(1.2, 155, 30.5), (8, 148, 34), ESP_L], C_HEAD), ([ESP_R, (0, 88, 36), HEAD_HOLE, NECK_LOOP[0]], C_NECK)]
    picture(fig, [0.0, 0.46, 1.0, 0.46], show, ghost=["head_shell"], new=HEAD_E, elev=12, azim=40,
            routes=routes, zoom=1.0,
            labels=[((28.6, 116, 43.5), "Screen pins", "r", 0.6, C_HEAD), ((25, 137, 13), "Microphone", "r", 0.8, C_HEAD),
                    ((1.2, 155, 30.5), "Touch sensor", "l", 0.85, C_HEAD), (ESP_L, "ESP32-S3", "l", 0.62, C_HEAD),
                    (HEAD_HOLE, "12 mm hole: neck wires go down", "l", 0.3, C_NECK)])
    table(fig, 0.44, ["Part", "Pin on the part", "Goes to (ESP32)"], HEAD_ROWS, [0.2, 0.2, 0.5], size=8.2, step=0.0175)
    pdf.savefig(fig)
    return fig


def page_neck(pdf):
    fig = plt.figure(figsize=(8.27, 11.69))
    title(fig, "3 · Neck wires (head ↔ body)", "9 jumper wires + the tilt servo cable go down the neck, "
          "through the hole under the head and the hole in the body top.")
    show = ["head_shell", "body_shell", "esp32", "pca9685", "amp", "battery"] + NECK
    routes = [(neck_path(STRIP["5V"]), C_NECK), (neck_path(PCA_HEAD), C_NECK), (neck_path(AMP), C_NECK),
              (SERVO_ROUTES[5], C_SERVO)]
    picture(fig, [0.0, 0.42, 1.0, 0.5], show, ghost=["head_shell", "body_shell"], new=NECK + ["esp32"], elev=14,
            azim=30, routes=routes, zoom=1.35, centre=(0, 60, 30),
            labels=[(HEAD_HOLE, "12 mm hole under the head", "r", 0.72, C_NECK),
                    (NECK_LOOP[1], "Loose loop beside the neck", "l", 0.55, C_NECK),
                    (BODY_HOLE, "8 mm hole behind the pan servo", "r", 0.45, C_NECK),
                    (SERVO_ROUTES[5][0], "Tilt servo cable", "l", 0.72, C_SERVO)])
    table(fig, 0.4, ["#", "Wire", "Head end", "Body end", "Note"], NECK_ROWS, [0.04, 0.12, 0.2, 0.26, 0.34],
          size=8.2, wrap={4: 40}, step=0.02)
    fig.text(0.06, 0.12, "\n".join(textwrap.wrap(
        "Push the plugs through the holes ONE at a time, before you plug them in. Leave about 5 cm of slack between "
        "the head and the body, then turn the head by hand 90° each way and nod it: no wire may pull tight.", 110)),
        fontsize=8.6, color=INK, va="top")
    pdf.savefig(fig)
    return fig


def page_body(pdf):
    fig = plt.figure(figsize=(8.27, 11.69))
    title(fig, "4 · Body wires", "The power strip feeds 3V3, GND and 5V. The power board (battery, BMS, switch, "
          "converters, charger) is already soldered.")
    show = ["body_shell"] + BODY_E + ["servo_pan"]
    routes = [([CONV1_OUT, (-30, 16, 40), (20, 16, 40), STRIP["5V"]], C_5V),
              ([CONV2_OUT, PCA_TERM], C_5V),
              ([STRIP["5V"], (10, -4, 46), AMP], C_5V),
              ([STRIP["GND"], (10, -14, 47), AMP], C_GND),
              ([STRIP["3V3"], (30, 6, 40), PCA_HEAD], C_3V3),
              ([PCA_HEAD, IMU], C_SIG),
              ([(26, -25, 6), (12, 0, 8), (0, 23, 10)], C_5V),
              ([CONV2_IN, (-30, 20, 20), BODY_HOLE], C_SIG)]
    picture(fig, [0.0, 0.44, 1.0, 0.48], show, ghost=["body_shell"], new=BODY_E, elev=24, azim=60, routes=routes,
            labels=[(STRIP["3V3"], "Power strip (left wall)", "r", 0.8, C_3V3), (PCA_HEAD, "PCA9685 pin rows", "r", 0.62, C_SIG),
                    (IMU, "Tilt sensor", "r", 0.4, C_SIG), (AMP, "Amplifier", "l", 0.35, C_5V),
                    (CONV1_OUT, "Converter 1 → strip 5V", "l", 0.72, C_5V), (PCA_TERM, "Converter 2 → servo power", "l", 0.55, C_5V),
                    (CONV2_IN, "Yellow battery wire → up the neck", "l", 0.88, C_SIG)])
    table(fig, 0.42, ["Wire", "Goes to", "Note"], BODY_ROWS, [0.27, 0.3, 0.4], size=8.2,
          wrap={0: 34, 1: 38, 2: 52}, step=0.022)
    fig.text(0.06, 0.1, "\n".join(textwrap.wrap(
        "The power strip: a small piece of perfboard with 3 rows of pins (3V3, GND, 5V) and an empty row between "
        "them. On the back, join the pins of each row with solder. Check with the multimeter that the 3 rows do "
        "NOT touch each other before you plug anything in.", 110)), fontsize=8.6, color=INK, va="top")
    pdf.savefig(fig)
    return fig


def write_guide(path, png_dir=None):
    figs = []
    with PdfPages(path) as pdf:
        for name, page in [("overview", page_overview), ("servos", page_servos), ("head", page_head),
                           ("neck", page_neck), ("body", page_body)]:
            figs.append((name, page(pdf)))
    if png_dir:
        os.makedirs(png_dir, exist_ok=True)
        for name, fig in figs:
            fig.savefig(os.path.join(png_dir, f"w_{name}.png"), dpi=100)
    for _, fig in figs:
        plt.close(fig)


if __name__ == "__main__":
    args = sys.argv[1:]
    png = None
    if "--png" in args:
        i = args.index("--png")
        png = args[i + 1]
        del args[i:i + 2]
    out = args[0] if args else os.path.join(HERE, "..", "..", "3D_PRINTING1", "WIRING_GUIDE.pdf")
    write_guide(out, png)
    print("wrote", os.path.abspath(out))
