"""
Check every STL in hardware/body/stl/ and draw a preview sheet.

    python hardware/body/preview.py

Prints whether each part is a closed solid (what slicers need) and writes
hardware/body/preview.png with every part drawn from two angles.
"""
import glob
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import trimesh
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

HERE = os.path.dirname(os.path.abspath(__file__))
files = sorted(glob.glob(os.path.join(HERE, "stl", "*.stl")))

fig = plt.figure(figsize=(16, 4.2 * len(files) / 2 + 1))
light = np.array([0.4, -0.5, 0.75]) / np.linalg.norm([0.4, -0.5, 0.75])
for i, path in enumerate(files):
    m = trimesh.load_mesh(path)
    name = os.path.splitext(os.path.basename(path))[0]
    ok = "OK closed solid" if (m.is_watertight and m.is_volume) else "PROBLEM: not closed"
    e = m.extents
    print(f"{name:16s} {ok:20s} {e[0]:5.1f} x {e[1]:5.1f} x {e[2]:5.1f} mm  "
          f"{len(m.faces):6d} triangles  bodies={len(m.split(only_watertight=False))}")
    for j, (elev, azim) in enumerate(((28, -55), (-25, 125))):
        ax = fig.add_subplot(len(files), 2, 2 * i + j + 1, projection="3d") if False else \
            fig.add_subplot((len(files) + 1) // 2, 4, 2 * i + j + 1, projection="3d")
        tri = m.vertices[m.faces]
        shade = 0.35 + 0.65 * np.clip(m.face_normals @ light, 0, 1)
        colors = np.c_[0.20 + 0.55 * shade, 0.45 + 0.45 * shade, 0.85 * shade + 0.15, np.ones_like(shade)]
        ax.add_collection3d(Poly3DCollection(tri, facecolors=colors, edgecolors="none"))
        mn, mx = m.bounds
        c, r = (mn + mx) / 2, (mx - mn).max() / 2
        ax.set_xlim(c[0] - r, c[0] + r); ax.set_ylim(c[1] - r, c[1] + r); ax.set_zlim(c[2] - r, c[2] + r)
        ax.view_init(elev=elev, azim=azim)
        ax.set_axis_off()
        ax.set_title(f"{name}  ({'top' if j == 0 else 'underside'})", fontsize=9)
plt.tight_layout()
out = os.path.join(HERE, "preview.png")
plt.savefig(out, dpi=80)
print("preview:", out)
