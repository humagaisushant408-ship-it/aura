"""
Put the printed parts and the six servos together in their finished positions.

    python hardware/body/assemble.py [--json OUT.json]

* Checks that no two parts overlap (a part that collides with another would not
  go together) and prints the robot's overall size.
* Draws hardware/body/assembly.png: the finished robot from the front, side and back.
* With --json, writes every part, servo and screw in robot coordinates for the
  3D assembly guide.

Robot coordinates (mm): X = toward the robot's left side, Y = up, Z = forward (the face
looks toward +Z). The origin is the back-centre of the body, at body mid-height.
"""
import argparse
import base64
import json
import os
import sys

import numpy as np
from manifold3d import Manifold

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_parts as mp  # noqa: E402

TAB_T = 2.5                                   # servo mounting-tab thickness
HORN_FACE = mp.SERVO_TOP_ABOVE_TABS + 4.0     # tab top face -> outer face of the horn
HIP_X = 22.0                                  # hip shafts, from the centre line

# ------------------------- where everything goes --------------------------
BODY_W, BODY_H, BODY_D = 90.0, 76.0, 57.0
FLOOR_TOP = -BODY_H / 2
MID_Z = BODY_D / 2                            # hip shafts sit under the middle of the body

HIP_Y = FLOOR_TOP                             # tab top face rests on the floor plate
HIP_HORN_Y = HIP_Y - HORN_FACE
LEG_Y = HIP_HORN_Y - 34.0                     # leg bottom (legs are 34 tall)
LEG_FRONT_Z = MID_Z + 14.0
ANKLE_Z0 = LEG_FRONT_Z + TAB_T                # tab top face, servo tabs on the leg front
ANKLE_Y = LEG_Y + 34.0 / 2 - mp.SERVO_SHAFT_OFFSET
ANKLE_HORN_Z = ANKLE_Z0 + HORN_FACE
FOOT_Z = ANKLE_HORN_Z - 23.0                  # foot tab's back face (model y = -23) on the horn
FOOT_Y = ANKLE_Y - (4.0 + 12.5)               # foot hub is 16.5 above the sole

PAN_Y = BODY_H / 2 - mp.WALL                  # tabs under the top wall, gears through it
PAN_Z = (BODY_D + mp.PLATE) / 2
PAN_HORN_Y = PAN_Y + HORN_FACE

YOKE_X = mp.SERVO_W + mp.FIT + 2 * mp.WALL + 2   # yoke size in its own model
YOKE_Z = mp.SERVO_BELOW_TABS + mp.WALL
YOKE_T = (-YOKE_Z / 2, PAN_HORN_Y + YOKE_X / 2, PAN_Z)
TILT_X0 = YOKE_T[0] + YOKE_Z + TAB_T
TILT_Y = YOKE_T[1] + 1.0                      # yoke pocket is shifted 1 mm
TILT_Z = PAN_Z + mp.SERVO_SHAFT_OFFSET
TILT_HORN_X = TILT_X0 + HORN_FACE

MOUNT_T = (TILT_HORN_X - 7.0, TILT_Y + 16.0, TILT_Z)   # arm inner face on the horn, hub on the shaft
HEAD_T = (MOUNT_T[0] - 14.0, MOUNT_T[1] + mp.HEAD_H / 2, MOUNT_T[2] - 30.0)

I3 = np.eye(3)
FLIP_Y = np.diag([-1.0, 1.0, -1.0])           # turned around: printed face-down plates
ROT_FLAT = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)   # model z -> down, model y -> forward
ROT_STAND = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)  # model z -> up, model -y -> forward
ROT_YOKE = np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]], float)
ROT_MOUNT = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)

# (id, label, builder, rotation, translation, colour group)
PARTS = [
    ("face_plate", "01 Face plate", mp.face_plate, I3, (HEAD_T[0], HEAD_T[1], HEAD_T[2] + mp.HEAD_D), "face"),
    ("head_shell", "02 Head shell", mp.head_shell, I3, HEAD_T, "shell"),
    ("head_mount", "03 Head mount", mp.head_mount, ROT_MOUNT, MOUNT_T, "joint"),
    ("neck_yoke", "04 Neck yoke", mp.neck_yoke, ROT_YOKE, YOKE_T, "joint"),
    ("body_front", "05 Body front", mp.body_front, I3, (0, 0, BODY_D), "shell"),
    ("body_shell", "06 Body shell", mp.body_shell, I3, (0, 0, 0), "shell"),
    ("floor_plate", "07 Floor plate", mp.floor_plate, ROT_FLAT, (0, FLOOR_TOP, MID_Z), "joint"),
    ("leg_L", "08 Leg (left)", mp.leg, ROT_STAND, (HIP_X, LEG_Y, MID_Z), "limb"),
    ("leg_R", "08 Leg (right)", mp.leg, ROT_STAND, (-HIP_X, LEG_Y, MID_Z), "limb"),
    ("foot_L", "09 Foot (left)", mp.foot, ROT_STAND, (HIP_X, FOOT_Y, FOOT_Z), "limb"),
    ("foot_R", "09 Foot (right)", mp.foot, ROT_STAND, (-HIP_X, FOOT_Y, FOOT_Z), "limb"),
]

# Servos: id, label, shaft point on the tab top face, local x (shaft -> away from the body),
# local z (shaft direction), horn arm direction, single/double horn, which way the tab screws go.
X, Y, Z = np.eye(3)
SERVOS = [
    ("servo_hip_L", "Left hip servo", (HIP_X, HIP_Y, MID_Z), X, -Y, X, "double", +1),
    ("servo_hip_R", "Right hip servo", (-HIP_X, HIP_Y, MID_Z), -X, -Y, X, "double", +1),
    ("servo_ankle_L", "Left ankle servo", (HIP_X, ANKLE_Y, ANKLE_Z0), -Y, Z, Y, "single", -1),
    ("servo_ankle_R", "Right ankle servo", (-HIP_X, ANKLE_Y, ANKLE_Z0), -Y, Z, Y, "single", -1),
    ("servo_pan", "Neck pan servo", (0, PAN_Y, PAN_Z), -Z, Y, Z, "double", +1),
    ("servo_tilt", "Neck tilt servo", (TILT_X0, TILT_Y, TILT_Z), Z, X, -Y, "single", -1),
]


def place(m: Manifold, R, t) -> Manifold:
    return m.transform(np.c_[np.asarray(R, float), np.asarray(t, float)])


def servo_shapes(horn_dir_local, kind):
    """MG90S in its own frame: shaft on the z axis, tab top face at z = 0."""
    L, W, sh = mp.SERVO_L, mp.SERVO_W, mp.SERVO_SHAFT_OFFSET
    body = mp.box(L, W, mp.SERVO_BELOW_TABS, -sh, 0, -TAB_T - mp.SERVO_BELOW_TABS)
    tabs = mp.box(mp.SERVO_TAB_SPAN, W, TAB_T, -sh, 0, -TAB_T)
    for d in (-mp.SERVO_SCREW_SPACING / 2, mp.SERVO_SCREW_SPACING / 2):
        tabs = tabs - mp.cyl(2.2, 10, -sh + d, 0, -5)
    top = mp.box(L, W, 4.0, -sh, 0, 0) + mp.cyl(11.8, mp.SERVO_TOP_ABOVE_TABS, 0, 0, 0)
    shaft = mp.cyl(4.8, HORN_FACE - mp.SERVO_TOP_ABOVE_TABS - 1.0, 0, 0, mp.SERVO_TOP_ABOVE_TABS)
    servo = body + tabs + top + shaft
    # Horn: hub + flat arm(s), outer face at z = HORN_FACE.
    hub = mp.cyl(7.0, 2.6, 0, 0, HORN_FACE - 2.6)
    ang = np.degrees(np.arctan2(horn_dir_local[1], horn_dir_local[0]))
    arm_len = 14.0
    if kind == "double":
        arm = mp.box(2 * arm_len, 5.0, 1.6, 0, 0, HORN_FACE - 1.6)
    else:
        arm = mp.box(arm_len, 5.0, 1.6, arm_len / 2, 0, HORN_FACE - 1.6)
    arm = arm.rotate((0, 0, ang))
    return servo, hub + arm


def arrays(m: Manifold):
    mesh = m.to_mesh()
    return np.asarray(mesh.vert_properties)[:, :3].astype(float), np.asarray(mesh.tri_verts).astype(np.int64)


def build():
    items = []     # (id, label, group, manifold, parent)
    for pid, label, fn, R, t, group in PARTS:
        items.append((pid, label, group, place(fn(), R, t), pid))
    screws = []
    for sid, label, p, xl, zl, horn_dir, kind, tab_dir in SERVOS:
        p, xl, zl = np.asarray(p, float), np.asarray(xl, float), np.asarray(zl, float)
        yl = np.cross(zl, xl)
        R = np.c_[xl, yl, zl]
        servo, horn = servo_shapes(R.T @ np.asarray(horn_dir, float), kind)
        items.append((sid, label, "servo", place(servo, R, p), sid))
        items.append((sid.replace("servo", "horn"), label.replace("servo", "horn"), "horn", place(horn, R, p), sid))
        # Tab screws (2): into the part the tabs sit against.
        for d in (-mp.SERVO_SCREW_SPACING / 2, mp.SERVO_SCREW_SPACING / 2):
            lx = -mp.SERVO_SHAFT_OFFSET + d
            head_z = -TAB_T if tab_dir > 0 else 0.0
            screws.append(dict(kind="servo", at=p + R @ (lx, 0, head_z), dir=zl * tab_dir, length=8, servo=sid))
        # Horn screws (2): through the horn into the printed part.
        hd = np.asarray(horn_dir, float)
        radii = (-mp.HORN_HOLES[0], mp.HORN_HOLES[0]) if kind == "double" else mp.HORN_HOLES
        for r in radii:
            screws.append(dict(kind="horn", at=p + zl * (HORN_FACE - 1.6) + hd * r, dir=zl, length=5, servo=sid))
        # Centre screw: locks the horn onto the shaft.
        screws.append(dict(kind="centre", at=p + zl * HORN_FACE, dir=-zl, length=4, servo=sid))

    hx, hy, hz = HEAD_T
    sunk = mp.FACE_T - 1.6                       # screw heads sit in counterbores
    for x, y in mp.HEAD_SCREWS:
        screws.append(dict(kind="tap", at=(hx + x, hy + y, hz + mp.HEAD_D + sunk), dir=-Z, length=8, part="face_plate"))
    for x, y in mp.BODY_SCREWS:
        screws.append(dict(kind="tap", at=(x, y, BODY_D + sunk), dir=-Z, length=8, part="body_front"))
    for sx in (-1, 1):
        for sy in (-1, 1):
            screws.append(dict(kind="tap", at=(sx * (BODY_W / 2 - mp.WALL - 3), FLOOR_TOP - mp.PLATE, 28 + sy * 14), dir=Y, length=8, part="floor_plate"))
    mx_, my_, mz_ = MOUNT_T
    for dz in (-10, 10):
        screws.append(dict(kind="bolt", at=(mx_, my_ - mp.PLATE, mz_ + dz), dir=Y, length=8, part="head_mount"))
    return items, screws


def check_overlaps(items):
    """Every pair of solids that share volume (more than a sliver) is a clash."""
    clashes = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a, b = items[i], items[j]
            if a[0].replace("horn", "servo") == b[0].replace("horn", "servo"):
                continue          # a horn and its own servo touch by design
            v = (a[3] ^ b[3]).volume()
            if v > 1.0:
                clashes.append((a[1], b[1], v))
    return clashes


def draw(items, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    colours = {"shell": (0.93, 0.93, 0.90), "face": (0.14, 0.15, 0.17), "limb": (0.95, 0.55, 0.20), "joint": (0.42, 0.46, 0.50), "servo": (0.20, 0.32, 0.65), "horn": (0.95, 0.95, 0.95)}
    fig = plt.figure(figsize=(15, 7))
    light = np.array([0.35, 0.6, 0.7]); light /= np.linalg.norm(light)
    views = (("front", 0, 90), ("side (face on the right)", 0, 0), ("from front-left, above", 22, 125), ("back", 0, -90))
    allv = np.vstack([arrays(m)[0] for *_, m, _ in [(it[0], it[1], it[2], it[3], it[4]) for it in items]])
    mn, mx = allv.min(0), allv.max(0)
    c, r = (mn + mx) / 2, (mx - mn).max() / 2
    for k, (title, elev, azim) in enumerate(views):
        ax = fig.add_subplot(1, 4, k + 1, projection="3d")
        for _, _, group, m, _ in items:
            v, t = arrays(m)
            # matplotlib's z is up: robot (X, Y, Z) -> plot (X, Z, Y)
            pv = v[:, [0, 2, 1]]
            tri = pv[t]
            n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
            shade = 0.45 + 0.55 * np.abs(n @ light[[0, 2, 1]])
            col = np.array(colours[group])
            fc = np.c_[np.clip(col[None] * shade[:, None], 0, 1), np.ones(len(t))]
            ax.add_collection3d(Poly3DCollection(tri, facecolors=fc, edgecolors="none"))
        ax.set_xlim(c[0] - r, c[0] + r); ax.set_ylim(c[2] - r, c[2] + r); ax.set_zlim(c[1] - r, c[1] + r)
        ax.set_box_aspect((1, 1, 1))
        ax.view_init(elev=elev, azim=azim)
        ax.set_axis_off()
        ax.set_title(title, fontsize=10)
    plt.tight_layout()
    plt.savefig(path, dpi=90)


def export(items, screws, path):
    def b64(a):
        return base64.b64encode(np.ascontiguousarray(a).tobytes()).decode()
    out = {"parts": [], "screws": []}
    for pid, label, group, m, parent in items:
        v, t = arrays(m)
        q = np.round(v * 100).astype("<i2")          # 0.01 mm steps
        idx = t.astype("<u2" if len(v) < 65536 else "<u4")
        out["parts"].append(dict(id=pid, label=label, group=group, parent=parent,
                                 pos=b64(q), idx=b64(idx), wide=bool(len(v) >= 65536),
                                 tris=int(len(t))))
    for s in screws:
        s = {k: (np.round(np.asarray(v, float), 2).tolist() if k in ("at", "dir") else v) for k, v in s.items()}
        out["screws"].append(s)
    hx, hy, hz = HEAD_T
    back = hz + mp.HEAD_D                         # back face of the face plate
    out["screen"] = dict(center=[hx, hy + mp.SCREEN_Y, back - 0.4], size=list(mp.SCREEN_WINDOW))
    out["camera"] = dict(center=[hx, hy + mp.CAMERA_Y, back + 0.8], d=mp.CAMERA_HOLE_D)
    allv = np.vstack([arrays(it[3])[0] for it in items])
    out["size"] = np.round(allv.max(0) - allv.min(0)).astype(int).tolist()
    with open(path, "w") as f:
        json.dump(out, f, separators=(",", ":"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    a = ap.parse_args()
    items, screws = build()
    allv = np.vstack([arrays(it[3])[0] for it in items])
    size = allv.max(0) - allv.min(0)
    print(f"finished robot: {size[0]:.0f} wide x {size[1]:.0f} tall x {size[2]:.0f} deep (mm)")
    print(f"{len(items)} solids, {len(screws)} screws")
    clashes = check_overlaps(items)
    for a_, b_, v in clashes:
        print(f"  CLASH {a_} <-> {b_}: {v:.1f} mm3")
    print("no clashes" if not clashes else f"{len(clashes)} clashes")
    draw(items, os.path.join(HERE, "assembly.png"))
    print("drawing:", os.path.join(HERE, "assembly.png"))
    if a.json:
        export(items, screws, a.json)
        print("json:", a.json, os.path.getsize(a.json) // 1024, "KB")


if __name__ == "__main__":
    main()
