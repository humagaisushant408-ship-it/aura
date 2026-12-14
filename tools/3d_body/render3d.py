"""
Shaded 3D pictures of the assembled EMO robot, for the assembly guide.

render(ax, parts, new, view) draws the chosen parts in their finished positions
(from assemble.py), with the parts added in this step in full colour and the parts
fitted in earlier steps paler. Robot coordinates: X = robot's left, Y = up, Z = forward.
"""
import os
import sys

import numpy as np
from mpl_toolkits.mplot3d import proj3d
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import assemble as A  # noqa: E402

COLOUR = {"shell": (0.93, 0.92, 0.89), "face": (0.20, 0.21, 0.24), "joint": (0.47, 0.52, 0.56),
          "limb": (0.91, 0.54, 0.17), "servo": (0.17, 0.31, 0.62), "horn": (0.97, 0.97, 0.97),
          "elec": (0.18, 0.49, 0.31), "battery": (0.23, 0.44, 0.82)}
ELEC_COLOUR = {"battery": (0.30, 0.31, 0.34), "lcd_module": (0.10, 0.12, 0.16), "speaker": (0.25, 0.25, 0.28),
               "capacitor": (0.35, 0.18, 0.12), "switch": (0.12, 0.12, 0.12), "pca9685": (0.22, 0.30, 0.66),
               "amp": (0.45, 0.20, 0.55), "imu": (0.10, 0.45, 0.70), "charger": (0.12, 0.14, 0.18),
               "buck": (0.15, 0.35, 0.72), "bms": (0.15, 0.35, 0.72), "esp32": (0.08, 0.08, 0.10),
               "esp32_wires": (0.55, 0.55, 0.58), "touch": (0.15, 0.45, 0.30), "mic": (0.10, 0.10, 0.12),
               "cam_module": (0.05, 0.05, 0.05), "lcd_pins": (0.20, 0.20, 0.22)}
_CACHE = {}


def model():
    if "items" not in _CACHE:
        built, _ = A.build()
        _CACHE["items"] = {it[0]: it for it in built}
    return _CACHE["items"]


def tris(pid, offset=(0, 0, 0)):
    key = pid
    if key not in _CACHE:
        m = model()[pid][3].to_mesh()
        v = np.asarray(m.vert_properties)[:, :3].astype(float)
        t = np.asarray(m.tri_verts)
        _CACHE[key] = v[t]
    return _CACHE[key] + np.asarray(offset, float)


def colour_of(pid):
    g = model()[pid][2]
    return ELEC_COLOUR.get(pid, COLOUR[g])


def eye_vector(elev, azim):
    """Direction from the robot toward the viewer, in robot coordinates (Y up)."""
    e, a = np.radians(elev), np.radians(azim)
    # azim 0 = from the robot's left side, 90 = from the front, -90 = from the back
    return np.array([np.cos(e) * np.cos(a), np.sin(e), np.cos(e) * np.sin(a)])


def render(ax, parts, new=(), elev=18, azim=60, ghost=(), offsets=None, pale=0.55, zoom=1.0, centre=None):
    """parts: ids to draw. new: ids drawn in full colour (others paler).
    ghost: ids drawn see-through (e.g. a shell you look into)."""
    offsets = offsets or {}
    eye = eye_vector(elev, azim)
    light = eye * 0.6 + np.array([0.3, 0.75, 0.2]); light /= np.linalg.norm(light)
    polys, colours, all_pts = [], [], []
    for pid in parts:
        T = tris(pid, offsets.get(pid, (0, 0, 0)))
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        keep = n @ eye > 0 if pid not in ghost else np.ones(len(T), bool)
        T, n = T[keep], n[keep]
        base = np.array(colour_of(pid))
        if pid not in new:
            base = base * (1 - pale) + np.array([0.86, 0.87, 0.88]) * pale
        shade = 0.5 + 0.5 * np.clip(np.abs(n @ light), 0, 1)
        rgb = np.clip(base[None] * shade[:, None], 0, 1)
        alpha = 0.16 if pid in ghost else 1.0
        rgba = np.c_[rgb, np.full(len(rgb), alpha)]
        polys.append(np.stack([T[..., 0], -T[..., 2], T[..., 1]], -1))   # robot -> plot (X, -Z, Y), not mirrored
        colours.append(rgba)
        all_pts.append(T.reshape(-1, 3))
    P = np.concatenate(polys)
    C = np.concatenate(colours)
    ax.add_collection3d(Poly3DCollection(P, facecolors=C, edgecolors=C, linewidths=0.25))
    pts = np.concatenate(all_pts)
    mn, mx = pts.min(0), pts.max(0)
    cen = (mn + mx) / 2 if centre is None else np.asarray(centre, float)
    rad = (mx - mn).max() / 2 / zoom
    ax.set_xlim(cen[0] - rad, cen[0] + rad)
    ax.set_ylim(-cen[2] - rad, -cen[2] + rad)
    ax.set_zlim(cen[1] - rad, cen[1] + rad)
    ax.set_box_aspect((1, 1, 1))
    ax.set_proj_type("ortho")
    ax.view_init(elev=elev, azim=-azim)
    ax.set_axis_off()
    ax.computed_zorder = False      # wires drawn after the parts stay on top


def screen_xy(ax, p):
    """A robot-coordinate point -> axes fraction (0..1) for 2D labels."""
    x, y, _ = proj3d.proj_transform(p[0], -p[2], p[1], ax.get_proj())
    disp = ax.transData.transform((x, y))
    return ax.transAxes.inverted().transform(disp)


def centre_of(pid, offset=(0, 0, 0)):
    bb = np.asarray(model()[pid][3].bounding_box(), float).reshape(2, 3)
    return bb.mean(0) + np.asarray(offset, float)


def route(ax, pts, colour, lw=2.6, ls="-"):
    """A wire drawn through the given robot-coordinate points, on top of the parts."""
    import numpy as _np
    P = _np.asarray(pts, float)
    ax.plot(P[:, 0], -P[:, 2], P[:, 1], color="white", lw=lw + 2.2, solid_capstyle="round", zorder=20)
    ax.plot(P[:, 0], -P[:, 2], P[:, 1], color=colour, lw=lw, ls=ls, solid_capstyle="round", zorder=21)
    ax.plot([P[-1, 0]], [-P[-1, 2]], [P[-1, 1]], "o", color=colour, ms=lw * 2.0, zorder=22)
