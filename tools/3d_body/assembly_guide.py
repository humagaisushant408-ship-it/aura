"""
Picture assembly guide for the 3D printed EMO body.

    python tools/3d_body/assembly_guide.py [OUT.pdf] [--png DIR]

package.py calls this to put ASSEMBLY_GUIDE.pdf in 3D_PRINTING1/. Every picture is a
shaded 3D render of the real model (assemble.py), so each part is shown in its exact
finished place. The parts added in a step are in full colour; earlier parts are pale.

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

INK, MUTED, ACCENT, OK, BUY = "#1d2422", "#5b6662", "#d9711c", "#2e7d4f", "#c0392b"

L1 = ["floor_plate", "servo_hip_L", "servo_hip_R"]
L2 = L1 + ["horn_hip_L", "horn_hip_R", "leg_L", "leg_R"]
L3 = L2 + ["servo_ankle_L", "servo_ankle_R"]
L4 = L3 + ["horn_ankle_L", "horn_ankle_R", "foot_L", "foot_R"]
U1 = ["body_shell", "servo_pan"]
U2 = U1 + ["horn_pan", "neck_yoke"]
U3 = U2 + ["servo_tilt"]
U4 = U3 + ["horn_tilt", "head_mount"]
HEAD_E = ["lcd_module", "lcd_pins", "esp32", "esp32_wires", "cam_module", "touch", "mic"]
BACK_E = ["battery", "bms", "pca9685", "buck", "charger", "switch"]
FRONT_E = ["speaker", "amp", "imu", "capacitor"]
NECK = (0, 50, 30)       # neck centre, robot coordinates
HEAD = (1, 119, 30)

# Each step: title, parts shown, new parts, camera, labels {part: text}, instructions
STEPS = [
    dict(title="Step 1 · Hip servos into the floor plate", show=L1, new=L1, elev=22, azim=60,
         labels={"floor_plate": "Floor plate (07)", "servo_hip_L": "Left hip servo", "servo_hip_R": "Right hip servo"},
         do=["Set all 6 servos to 90° first (parts test, key c). Label them 0-5.",
             "Turn the floor plate so its 2 small round holes are at the FRONT.",
             "Push each hip servo DOWN through its slot: the shaft points down and toward the outside.",
             "Screw each servo's 2 tabs to the plate (screws from the servo bag)."]),
    dict(title="Step 2 · Legs onto the hip servos", show=L2, new=["horn_hip_L", "horn_hip_R", "leg_L", "leg_R"],
         elev=12, azim=60, labels={"leg_L": "Left leg (08)", "leg_R": "Right leg (08)", "horn_hip_L": "Horn (2 arms)"},
         do=["Screw a 2-arm horn onto the top of each leg: 2 small M2 screws.",
             "Press the leg onto the hip shaft. The open pocket of the leg faces FORWARD.",
             "Put the horn's centre screw in from below, through the hole in the bottom of the leg.",
             "Do this before step 3: the ankle servo will cover that hole."]),
    dict(title="Step 3 · Ankle servos into the legs", show=L3, new=["servo_ankle_L", "servo_ankle_R"],
         elev=12, azim=50, labels={"servo_ankle_L": "Left ankle servo", "servo_ankle_R": "Right ankle servo"},
         do=["Slide a servo into the front pocket of each leg.",
             "The shaft points FORWARD and sits at the LOWER end of the pocket.",
             "Screw the 2 tabs to the front of the leg."]),
    dict(title="Step 4 · Feet onto the ankle servos", show=L4, new=["horn_ankle_L", "horn_ankle_R", "foot_L", "foot_R"],
         elev=14, azim=55, labels={"foot_L": "Left foot (09)", "foot_R": "Right foot (09)", "horn_ankle_L": "Horn (1 arm)"},
         do=["Screw a 1-arm horn to the back of each foot's tall tab, arm pointing UP.",
             "Press it onto the ankle shaft with the foot flat on the table.",
             "Put the centre screw in through the hole in the tab.",
             "Test now: plug the 4 leg servos into the PCA9685 and run the servo test."]),
    dict(title="Step 5 · Neck servo into the body", show=U1, new=["servo_pan"], ghost=["body_shell"],
         elev=30, azim=55, labels={"servo_pan": "Neck pan servo", "body_shell": "Body shell (06)"},
         do=["From INSIDE the body shell, push the servo up through the slot in the top.",
             "The shaft points UP, out of the top of the body.",
             "Screw its 2 tabs up into the top wall."]),
    dict(title="Step 6 · Neck yoke onto the neck servo", show=U2, new=["horn_pan", "neck_yoke"],
         elev=20, azim=55, zoom=2.3, centre=NECK, labels={"neck_yoke": "Neck yoke (04)", "horn_pan": "Horn (2 arms)"},
         do=["Screw a 2-arm horn to the yoke's flat side (the side with 4 small holes).",
             "Press it onto the neck shaft. The yoke's open pocket faces the robot's LEFT.",
             "Put the centre screw in through the yoke's side hole NOW, before step 7."]),
    dict(title="Step 7 · Nod servo into the yoke", show=U3, new=["servo_tilt"],
         elev=20, azim=55, zoom=2.3, centre=NECK, labels={"servo_tilt": "Neck tilt (nod) servo"},
         do=["Drop the servo into the yoke's pocket.",
             "Its shaft points to the robot's LEFT.",
             "Screw the 2 tabs to the yoke."]),
    dict(title="Step 8 · Head mount and head shell", show=U4 + ["head_shell"], new=["head_mount", "horn_tilt", "head_shell"],
         elev=14, azim=40, labels={"head_mount": "Head mount (03)", "head_shell": "Head shell (02)", "horn_tilt": "Horn"},
         do=["Bolt the head mount under the head shell: 2 M2.5 bolts from below, nuts inside the head.",
             "Screw a horn to the mount's upright arm, pointing down.",
             "Press it onto the nod servo's shaft with the head level. Put the centre screw in."]),
    dict(title="Step 9 · Electronics into the head", show=["head_shell"] + HEAD_E, new=HEAD_E, ghost=["head_shell"],
         elev=12, azim=35, zoom=1.0,
         labels={"lcd_module": "Screen (behind the window)", "esp32": "ESP32-S3 (behind the screen)",
                 "cam_module": "Camera (into the face plate pocket)", "touch": "Touch sensor (under the top)",
                 "mic": "Microphone (at the back hole)", "esp32_wires": "Wires go out the bottom hole"},
         do=["Screen behind the window, ESP32-S3 standing up behind the screen.",
             "Peel the camera off the board and press it into the small square pocket behind the face "
             "plate's camera hole (step 13 closes it).",
             "Touch sensor flat under the thin spot in the top. Microphone at the small back hole, sound hole out.",
             "All head wires go out through the hole in the bottom of the head and down the neck."]),
    dict(title="Step 10 · Power parts into the body", show=["body_shell"] + BACK_E, new=BACK_E,
         ghost=["body_shell"], elev=-16, azim=62,
         labels={"battery": "Battery holder (against back wall)", "pca9685": "PCA9685 servo board",
                 "buck": "2 x 5 V converters (right wall)", "charger": "USB-C charger (left wall, in hole)",
                 "switch": "Switch (back hole)", "bms": "BMS (on top of battery)"},
         anchors={"charger": (38, -26, 12), "switch": (-20, -28, 4), "bms": (-18, 24.5, 12),
                  "battery": (-30, 0, 23), "buck": (-39.5, -10, 40), "pca9685": (10, -15, 45)},
         do=["Batteries OUT, switch OFF while you work. (Picture: seen from below the front.)",
             "Battery holder upright against the back wall, BMS lying on top of it.",
             "USB-C charger flat on the LEFT wall, low at the back, USB-C pushed into the side hole.",
             "Switch into the low hole in the back wall. 2 x 5 V converters standing on the RIGHT wall.",
             "PCA9685 in front of the battery, servo plugs facing up.",
             "A dot of hot glue at each board's corners so nothing moves or touches."]),
    dict(title="Step 11 · Sound and sensor parts behind the front", show=["body_shell"] + BACK_E + FRONT_E,
         new=FRONT_E, ghost=["body_shell"], elev=14, azim=78,
         labels={"speaker": "Speaker (glued behind the grille)", "amp": "Amplifier",
                 "imu": "Tilt sensor (fixed flat)", "capacitor": "Capacitor (optional)"},
         do=["These sit just behind the body front (05).",
             "Speaker in the middle, facing out through the grille holes: glue its rim to the body front.",
             "Amplifier lower on the robot's right, tilt sensor lower on the robot's left.",
             "Tilt sensor must be FLAT and firm, or EMO thinks it is falling.",
             "Capacitor (optional) at the bottom middle."]),
    dict(title="Step 12 · Join the legs to the body", show=U4 + ["head_shell"] + L4, new=L4,
         elev=12, azim=55, labels={"floor_plate": "Floor plate with legs", "body_shell": "Body"},
         do=["Feed the servo cables up through the holes in the floor plate.",
             "Hold the floor plate (with the legs) under the body, round holes at the front.",
             "Screw it up into the body's 2 side rails: 4 M2.5 x 8 screws."]),
    dict(title="Step 13 · Close the face and the body", show="ALL", new=["face_plate", "body_front"],
         elev=12, azim=40, labels={"face_plate": "Face plate (01)", "body_front": "Body front (05)"},
         do=["Plug all wires back in and run the parts test once more.",
             "Face plate onto the head: 4 M2.5 x 8 screws.",
             "Body front onto the body: 4 M2.5 x 8 screws.",
             "Batteries in, switch ON. EMO is finished!"]),
]

CHECKLIST = [
    ("3D printed pieces", "11 pieces from the 9 files (2 legs, 2 feet)", "print"),
    ("MG90S servos", "6 needed (you have 8: 2 spare)", "have"),
    ("Servo horns", "In each servo bag: use 4 two-arm and 2 one-arm horns", "have"),
    ("M2.5 x 8 self-tapping screws", "12 (screw kit #21)", "have"),
    ("M2 x 6 self-tapping screws", "12 (screw kit #21)", "have"),
    ("M2.5 bolts + nuts", "2 (bolt set #22)", "have"),
    ("All electronics", "Bought and tested on the table", "have"),
    ("Female-female jumper wires", "About 35 needed: 40 bought is just enough; 1 spare pack helps", "have"),
    ("Perfboard", "Use as a small power strip for 3V3 / GND / 5 V inside the body", "have"),
    ("Hot glue gun + sticks", "Holds the boards, switch, charger and speaker", "have"),
    ("Rubber pads", "4-8 thin self-adhesive pads under the feet (Daiso)", "buy"),
]

SCREWS = [
    ("M2.5 x 8 self-tapping", "12", "Face plate (4), body front (4), floor plate into the rails (4)"),
    ("M2.5 x 8 bolt + nut", "2", "Head mount under the head shell"),
    ("M2 x 6 self-tapping", "12", "Horn arms into the printed parts (2 per horn)"),
    ("Servo tab screws", "12", "In the servo bags: 2 per servo"),
    ("Horn centre screws", "6", "In the servo bags: 1 per servo"),
]


def all_parts():
    return list(R.model().keys())


def draw_step(fig, rect, step):
    ax = fig.add_axes(rect, projection="3d")
    show = all_parts() if step["show"] == "ALL" else step["show"]
    R.render(ax, show, new=step["new"], elev=step["elev"], azim=step["azim"], ghost=step.get("ghost", ()),
             zoom=step.get("zoom", 1.0), centre=step.get("centre"))
    fig.canvas.draw()
    # labels: a line from each named part to a tag at the left or right edge of the picture
    labs = []
    for pid, text in step.get("labels", {}).items():
        if pid in show:
            x, y = R.screen_xy(ax, step.get("anchors", {}).get(pid, R.centre_of(pid)))
            labs.append([x, y, text])
    for side in ("l", "r"):
        group = sorted([l for l in labs if (l[0] < 0.5) == (side == "l")], key=lambda l: -l[1])
        ty = [min(0.95, max(0.05, l[1])) for l in group]
        for i in range(1, len(ty)):
            ty[i] = min(ty[i], ty[i - 1] - 0.075)
        for (x, y, text), t in zip(group, ty):
            tx = 0.02 if side == "l" else 0.98
            ax.annotate(text, xy=(x, y), xycoords="axes fraction", xytext=(tx, t), textcoords="axes fraction",
                        ha="left" if side == "l" else "right", va="center", fontsize=7.5, color=INK,
                        bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=ACCENT, lw=0.8),
                        arrowprops=dict(arrowstyle="-", color=ACCENT, lw=0.9))
    return ax


def step_text(fig, x, y, step, width=46):
    fig.text(x, y, step["title"], fontsize=12, fontweight="bold", color=ACCENT, va="top")
    y -= 0.032
    for i, line in enumerate(step["do"], 1):
        wrapped = textwrap.wrap(line, width)
        fig.text(x, y, f"{i}.", fontsize=9.2, fontweight="bold", color=INK, va="top")
        for w in wrapped:
            fig.text(x + 0.025, y, w, fontsize=9.2, color=INK, va="top")
            y -= 0.0175
        y -= 0.008


def page_cover(pdf):
    fig = plt.figure(figsize=(8.27, 11.69))
    fig.text(0.06, 0.955, "EMO robot: how to put it together", fontsize=19, fontweight="bold", color=INK)
    fig.text(0.06, 0.928, "13 steps with pictures. In every picture the NEW parts are in colour and the "
             "parts you already fitted are pale.", fontsize=9.2, color=MUTED)
    ax = fig.add_axes([0.0, 0.42, 0.55, 0.5], projection="3d")
    R.render(ax, all_parts(), new=all_parts(), elev=12, azim=40)
    ax2 = fig.add_axes([0.45, 0.42, 0.55, 0.5], projection="3d")
    R.render(ax2, all_parts(), new=all_parts(), elev=12, azim=-140)
    fig.text(0.27, 0.42, "front", ha="center", fontsize=9, color=MUTED)
    fig.text(0.73, 0.42, "back (switch hole)", ha="center", fontsize=9, color=MUTED)
    fig.text(0.06, 0.385, "Everything you need: is it enough?", fontsize=13, fontweight="bold", color=INK)
    y = 0.355
    for name, note, status in CHECKLIST:
        tag, col = {"have": ("HAVE", OK), "buy": ("BUY", BUY), "print": ("PRINT", ACCENT)}[status]
        fig.text(0.06, y, tag, fontsize=7.5, fontweight="bold", color="white", va="center",
                 bbox=dict(boxstyle="round,pad=0.3", fc=col, ec="none"))
        fig.text(0.15, y, name, fontsize=9, fontweight="bold", color=INK, va="center")
        fig.text(0.47, y, note, fontsize=8.6, color=INK, va="center")
        y -= 0.026
    fig.text(0.06, y - 0.01, "\n".join(textwrap.wrap(
        "Yes: the 11 printed pieces hold every part. The boards have no clips on purpose; a dot of hot glue "
        "holds each one. The breadboard does NOT go inside: the wires plug straight onto the ESP32's pins. "
        "Only the rubber pads are still to buy.", 105)), fontsize=8.8, color=INK, va="top")
    pdf.savefig(fig)
    return fig


def page_parts(pdf):
    import package
    fig = plt.figure(figsize=(8.27, 11.69))
    fig.text(0.06, 0.955, "The 3D printed pieces", fontsize=17, fontweight="bold", color=INK)
    fig.text(0.06, 0.93, "Check you have all 11 before you start (legs and feet are printed twice).",
             fontsize=9.2, color=MUTED)
    parts = []
    for _, _, ps in package.BEDS:
        parts += ps
    package.draw_parts(sorted(parts), fig, (0.02, 0.04, 0.96, 0.86))
    pdf.savefig(fig)
    return fig


def page_steps(pdf, pair):
    fig = plt.figure(figsize=(8.27, 11.69))
    for k, step in enumerate(pair):
        top = 0.97 - k * 0.485
        draw_step(fig, [0.0, top - 0.46, 0.55, 0.46], step)
        step_text(fig, 0.56, top - 0.02, step)
    pdf.savefig(fig)
    return fig


def page_screws(pdf):
    fig = plt.figure(figsize=(8.27, 11.69))
    fig.text(0.06, 0.955, "Screws and final checks", fontsize=17, fontweight="bold", color=INK)
    y = 0.89
    for name, qty, where in SCREWS:
        fig.text(0.06, y, name, fontsize=9.2, fontweight="bold", color=INK)
        fig.text(0.33, y, qty, fontsize=9.2, color=INK)
        fig.text(0.39, y, where, fontsize=9.2, color=INK)
        y -= 0.026
    y -= 0.03
    fig.text(0.06, y, "Before you close it", fontsize=12, fontweight="bold", color=ACCENT)
    y -= 0.032
    for t in ["The horns went on with every servo at 90°, so EMO stands straight.",
              "No bare wire or solder joint touches another one (tape every bare joint).",
              "The USB-C cable goes fully into the charger through the side hole.",
              "The switch slides freely and turns EMO on and off.",
              "Each joint turns freely by hand with the power off.",
              "The parts test passes: keys 1-9, then s and c for the servos.",
              "Never power the ESP32 from the USB cable and the battery 5 V at the same time."]:
        for k, w in enumerate(textwrap.wrap(t, 95)):
            fig.text(0.075, y, ("•  " if k == 0 else "    ") + w, fontsize=9.2, color=INK)
            y -= 0.021
    fig.text(0.06, 0.05, "Left and right always mean the robot's own left and right.", fontsize=8.5, color=MUTED)
    pdf.savefig(fig)
    return fig


def write_guide(path, png_dir=None):
    figs = []
    with PdfPages(path) as pdf:
        figs.append(("cover", page_cover(pdf)))
        figs.append(("parts", page_parts(pdf)))
        for i in range(0, len(STEPS), 2):
            figs.append((f"steps{i // 2 + 1}", page_steps(pdf, STEPS[i:i + 2])))
        figs.append(("screws", page_screws(pdf)))
    if png_dir:
        os.makedirs(png_dir, exist_ok=True)
        for name, fig in figs:
            fig.savefig(os.path.join(png_dir, f"{name}.png"), dpi=100)
    for _, fig in figs:
        plt.close(fig)


def step_pictures(png_dir):
    """One big picture per step (for the web guide)."""
    os.makedirs(png_dir, exist_ok=True)
    for i, step in enumerate(STEPS, 1):
        fig = plt.figure(figsize=(6, 6))
        draw_step(fig, [0, 0, 1, 1], step)
        fig.savefig(os.path.join(png_dir, f"step{i:02d}.png"), dpi=110)
        plt.close(fig)


if __name__ == "__main__":
    args = sys.argv[1:]
    png = None
    if "--png" in args:
        i = args.index("--png")
        png = args[i + 1]
        del args[i:i + 2]
    out = args[0] if args else os.path.join(HERE, "..", "..", "3D_PRINTING1", "ASSEMBLY_GUIDE.pdf")
    write_guide(out, png)
    print("wrote", os.path.abspath(out))
