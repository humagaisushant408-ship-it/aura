"""
Draw the finished robot large, from the front and the back: tools/3d_body/final_look.png

    python tools/3d_body/final_look.py
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import assemble as A        # noqa: E402
import make_parts as mp     # noqa: E402

COLOURS = {"shell": (0.93, 0.93, 0.90), "face": (0.15, 0.16, 0.18), "limb": (0.91, 0.54, 0.17),
           "joint": (0.42, 0.46, 0.50), "servo": (0.17, 0.31, 0.62), "horn": (0.95, 0.95, 0.95),
           "screen": (0.03, 0.04, 0.05), "eye": (0.37, 0.94, 1.0)}


def scene():
    items, _ = A.build()
    keep = [(g, m) for pid, _, g, m, _ in items if g not in ("elec", "battery")]
    # The screen behind the window, with EMO's two eyes on it.
    hx, hy, hz = A.HEAD_T
    back = hz + mp.HEAD_D
    sy = hy + mp.SCREEN_Y
    keep.append(("screen", mp.box(mp.SCREEN_WINDOW[0] + 4, mp.SCREEN_WINDOW[1] + 4, 1.0, hx, sy, back - 1.2)))
    for ex in (-9.5, 9.5):
        keep.append(("eye", mp.box(9.0, 14.0, 0.6, hx + ex, sy + 1.0, back - 0.4)))
    return keep


def draw(ax, parts, elev, azim, light):
    eye = np.array([np.cos(np.radians(elev)) * np.cos(np.radians(azim)),
                    np.cos(np.radians(elev)) * np.sin(np.radians(azim)), np.sin(np.radians(elev))])
    tris, cols = [], []
    for group, m in parts:
        mesh = m.to_mesh()
        v = np.asarray(mesh.vert_properties)[:, :3][:, [0, 2, 1]]      # robot (X, Y up, Z fwd) -> plot (X, Z, Y)
        t = np.asarray(mesh.tri_verts)
        tri = v[t]
        n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        front = n @ eye > 0
        tri, n = tri[front], n[front]
        if group == "eye":
            shade = np.ones(len(tri))
        else:
            shade = 0.42 + 0.58 * np.clip(n @ light, 0, 1)
        c = np.clip(np.array(COLOURS[group])[None] * shade[:, None], 0, 1)
        tris.append(tri); cols.append(c)
    tri = np.concatenate(tris); col = np.c_[np.concatenate(cols), np.ones(len(tri))]
    ax.add_collection3d(Poly3DCollection(tri, facecolors=col, edgecolors=col, linewidths=0.2))
    allv = tri.reshape(-1, 3)
    mn, mx = allv.min(0), allv.max(0)
    c, r = (mn + mx) / 2, (mx - mn).max() / 2
    ax.set_xlim(c[0] - r, c[0] + r); ax.set_ylim(c[1] - r, c[1] + r); ax.set_zlim(c[2] - r, c[2] + r)
    ax.set_box_aspect((1, 1, 1)); ax.view_init(elev=elev, azim=azim); ax.set_axis_off()


def main():
    parts = scene()
    fig = plt.figure(figsize=(14, 9.5))
    light = np.array([0.45, 0.75, 0.6]); light /= np.linalg.norm(light)
    for k, (title, elev, azim) in enumerate((("Front", 12, 62), ("Back", 12, -118))):
        ax = fig.add_axes((0.02 + k * 0.49, 0.02, 0.47, 0.9), projection="3d")
        draw(ax, parts, elev, azim, light)
        ax.set_title(title, fontsize=14)
    fig.suptitle("EMO robot: finished look  (256 x 92 x 61 mm)", fontsize=17, fontweight="bold")
    out = os.path.join(HERE, "final_look.png")
    fig.savefig(out, dpi=110)
    print("wrote", out)


if __name__ == "__main__":
    main()
