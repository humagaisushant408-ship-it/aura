"""
Make 3D_PRINTING1/: the one folder to give the 3D printing person.

    python tools/3d_body/make_parts.py      # first: builds the parts (build/stl/)
    python tools/3d_body/package.py

3D_PRINTING1/ holds all 11 pieces and only what the printer needs:
  EMO_bed1_servo_parts.3mf   7 pieces on one 220 x 220 bed: 2 legs, 2 feet, floor plate,
                             neck yoke, head mount
  EMO_bed2_shells.3mf        4 pieces on one bed: head shell, face plate, body shell, body front
                             (.3mf opens in Bambu Studio, PrusaSlicer, OrcaSlicer, Cura)
  STL/                       the same 9 parts as separate STL files
  PRINT_GUIDE.pdf            what to print, how many, colour and settings, with pictures
  ASSEMBLY_GUIDE.pdf         after printing: where every part goes, the assembly steps, screws
  WIRING_GUIDE.pdf           every wire: where it plugs in and the path it takes through the body
  parts_picture.png          picture of every piece with its name
"""
import os
import shutil
import sys
import zipfile
from xml.sax.saxutils import escape

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import trimesh
from matplotlib.backends.backend_pdf import PdfPages
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
STL = os.path.join(HERE, "build", "stl")

COLOURS = {  # name -> RGBA hex for the slicer preview
    "White PLA": "#EEEEEAFF",
    "Black PLA": "#26282CFF",
    "Orange PLA": "#E8892BFF",
    "Grey PLA": "#6B747CFF",
}

# (file, nice name, colour, settings, bed position of each copy (x, y mm) on a 220 x 220 bed)
STRONG = "3 walls, 30% infill"
BEDS = [
    ("EMO_bed1_servo_parts.3mf", "Bed 1: servo parts", [
        ("07_floor_plate", "Floor plate", "White PLA", STRONG, [(50, 35)]),
        ("03_head_mount", "Head mount bracket", "Grey PLA", STRONG, [(115, 25)]),
        ("04_neck_yoke", "Neck yoke", "Grey PLA", STRONG, [(145, 25)]),
        ("08_leg", "Leg", "Orange PLA", STRONG, [(185, 25), (185, 60)]),
        ("09_foot", "Foot", "Orange PLA", STRONG, [(30, 110), (75, 110)]),
    ]),
    ("EMO_bed2_shells.3mf", "Bed 2: head and body shells", [
        ("02_head_shell", "Head shell", "White PLA", "2 walls, 15% infill", [(52, 48)]),
        ("06_body_shell", "Body shell", "White PLA", "2 walls, 15% infill", [(158, 46)]),
        ("05_body_front", "Body front", "White PLA", "2 walls, 20% infill", [(52, 136)]),
        ("01_face_plate", "Face plate", "Black PLA", "2 walls, 20% infill", [(158, 140)]),
    ]),
]
FIRST = ("Print ONE leg first. Push an MG90S servo into its front pocket: it should slide in and "
         "its two screw holes should line up. If it is too tight or too loose, stop and tell the EMO "
         "team before printing the rest.")


def placed(name):
    m = trimesh.load_mesh(os.path.join(STL, name + ".stl"))
    m.merge_vertices()
    v = m.vertices
    m.vertices = v - np.array([(v[:, 0].min() + v[:, 0].max()) / 2, (v[:, 1].min() + v[:, 1].max()) / 2, v[:, 2].min()])
    return m


def model_xml(parts, title):
    names = list(COLOURS)
    res, build = [], []
    res.append('<basematerials id="1">' + "".join(
        f'<base name="{escape(n)}" displaycolor="{COLOURS[n]}"/>' for n in names) + "</basematerials>")
    for oid, (name, nice, colour, _, spots) in enumerate(parts, start=2):
        m = placed(name)
        verts = "".join(f'<vertex x="{a:.3f}" y="{b:.3f}" z="{c:.3f}"/>' for a, b, c in m.vertices)
        tris = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in m.faces)
        label = f"{name} {nice} ({colour}{', print ' + str(len(spots)) if len(spots) > 1 else ''})"
        res.append(f'<object id="{oid}" type="model" name="{escape(label)}" pid="1" pindex="{names.index(colour)}">'
                   f"<mesh><vertices>{verts}</vertices><triangles>{tris}</triangles></mesh></object>")
        for x, y in spots:
            build.append(f'<item objectid="{oid}" transform="1 0 0 0 1 0 0 0 1 {x} {y} 0"/>')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<model unit="millimeter" xml:lang="en-US" '
            'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
            f'<metadata name="Title">{escape(title)}</metadata>'
            f'<resources>{"".join(res)}</resources><build>{"".join(build)}</build></model>')


CONTENT_TYPES = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                 '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                 '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                 '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
                 '</Types>')
RELS = ('<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
        'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')


def write_3mf(path, parts, title):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CONTENT_TYPES)
        z.writestr("_rels/.rels", RELS)
        z.writestr("3D/3dmodel.model", model_xml(parts, title))


def draw_parts(parts, fig, rect=(0, 0, 1, 1)):
    """Each piece drawn from above-front with its name, count and colour."""
    light = np.array([0.35, -0.55, 0.75]); light /= np.linalg.norm(light)
    n = len(parts)
    cols = 3 if n > 4 else 2
    rows = (n + cols - 1) // cols
    x0, y0, w, h = rect
    elev, azim = 32, -60
    eye = np.array([np.cos(np.radians(elev)) * np.cos(np.radians(azim)),
                    np.cos(np.radians(elev)) * np.sin(np.radians(azim)), np.sin(np.radians(elev))])
    for i, (name, nice, colour, _, spots) in enumerate(parts):
        r, c = divmod(i, cols)
        ax = fig.add_axes((x0 + c * w / cols, y0 + h - (r + 1) * h / rows, w / cols, h / rows * 0.86), projection="3d")
        m = placed(name)
        front = m.face_normals @ eye > 0          # only faces turned toward the viewer
        tri = m.vertices[m.faces[front]]
        base = np.array([int(COLOURS[colour][i:i + 2], 16) / 255 for i in (1, 3, 5)])
        if colour == "White PLA":
            base = base * 0.92
        shade = 0.45 + 0.55 * np.clip(m.face_normals[front] @ light, 0, 1)
        fc = np.c_[np.clip(base[None] * shade[:, None] + (0.12 if colour == "Black PLA" else 0), 0, 1), np.ones(len(shade))]
        ax.add_collection3d(Poly3DCollection(tri, facecolors=fc, edgecolors=fc, linewidths=0.3))  # edges hide seams
        mn, mx = m.bounds
        cen, rad = (mn + mx) / 2, (mx - mn).max() / 2
        ax.set_xlim(cen[0] - rad, cen[0] + rad); ax.set_ylim(cen[1] - rad, cen[1] + rad); ax.set_zlim(cen[2] - rad, cen[2] + rad)
        ax.set_box_aspect((1, 1, 1)); ax.view_init(elev=elev, azim=azim); ax.set_axis_off()
        e = m.extents
        ax.set_title(f"{nice}  x{len(spots)}\n{colour}  |  {e[0]:.0f} x {e[1]:.0f} x {e[2]:.0f} mm",
                     fontsize=9, pad=0)


def write_picture(parts, path, title):
    n = len(parts)
    cols = 3 if n > 4 else 2
    rows = (n + cols - 1) // cols
    fig = plt.figure(figsize=(4.2 * cols, 4.0 * rows + 0.8))
    fig.suptitle(title, fontsize=13, fontweight="bold")
    draw_parts(parts, fig, (0, 0, 1, 1 - 0.8 / (4.0 * rows + 0.8)))
    fig.savefig(path, dpi=110)
    plt.close(fig)


def write_guide(path, folder):
    import textwrap
    total = sum(len(sp) for _, _, parts in BEDS for *_, sp in parts)
    with PdfPages(path) as pdf:
        fig = plt.figure(figsize=(8.27, 11.69))   # A4
        fig.text(0.07, 0.95, f"EMO robot: {folder}", fontsize=20, fontweight="bold")
        fig.text(0.07, 0.925, f"{total} pieces in total, on two print beds (220 x 220 mm). "
                              "Print bed 1 first, then bed 2.", fontsize=11)
        top = 0.89
        for fname, bed_title, parts in BEDS:
            fig.text(0.07, top, f"{bed_title}  (file: {fname})", fontsize=12, fontweight="bold")
            rows = [["Piece", "How many", "Colour", "Size (mm)", "Settings"]]
            for name, nice, colour, settings, spots in parts:
                e = placed(name).extents
                rows.append([f"{nice}" + chr(10) + f"({name}.stl)", str(len(spots)), colour.replace(" PLA", ""),
                             f"{e[0]:.0f} x {e[1]:.0f} x {e[2]:.0f}", settings])
            tab_h = 0.034 * len(rows)
            tab = fig.add_axes((0.07, top - 0.012 - tab_h, 0.86, tab_h)); tab.axis("off")
            t = tab.table(cellText=rows[1:], colLabels=rows[0], loc="upper left", cellLoc="left",
                          colWidths=[0.30, 0.12, 0.13, 0.17, 0.28])
            t.auto_set_font_size(False); t.set_fontsize(9); t.scale(1, 2.1)
            for (r, _), cell in t.get_celld().items():
                if r == 0:
                    cell.set_text_props(fontweight="bold"); cell.set_facecolor("#e8ebe9")
            top -= tab_h + 0.06
        notes = [
            ("Files", "Each .3mf file is one print bed, with the pieces already laid out, coloured and named. "
                      "It opens in Bambu Studio, PrusaSlicer, OrcaSlicer and Cura. If a piece shows off the "
                      "bed, press Arrange. The STL folder has the same parts separately."),
            ("For every piece", "PLA, 0.2 mm layers, NO supports. Print each piece the way the file places it. "
                                "The face plate and body front print FACE UP (flat back on the bed). Brim only "
                                "if your printer needs it."),
            ("Before printing everything", FIRST),
            ("Colours", "The colours give the robot its look. If you have only one colour, print everything "
                        "in it; it works the same."),
        ]
        y = top + 0.01
        for head, body in notes:
            fig.text(0.07, y, head, fontsize=11, fontweight="bold")
            lines = textwrap.wrap(body, 92)
            for k, line in enumerate(lines):
                fig.text(0.07, y - 0.021 * (k + 1), line, fontsize=10)
            y -= 0.021 * (len(lines) + 1) + 0.01
        pdf.savefig(fig); plt.close(fig)
        for fname, bed_title, parts in BEDS:
            fig = plt.figure(figsize=(8.27, 11.69))
            fig.text(0.07, 0.95, f"{bed_title}: what each piece looks like", fontsize=16, fontweight="bold")
            draw_parts(parts, fig, (0.03, 0.30, 0.94, 0.62))
            pdf.savefig(fig); plt.close(fig)


def main():
    folder = "3D_PRINTING1"
    out = os.path.join(ROOT, folder)
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(os.path.join(out, "STL"))
    every = []
    for fname, bed_title, parts in BEDS:
        write_3mf(os.path.join(out, fname), parts, f"EMO robot, {bed_title}")
        every += parts
    for name, _, _, _, spots in every:
        suffix = f"_x{len(spots)}" if len(spots) > 1 else ""
        shutil.copy(os.path.join(STL, name + ".stl"), os.path.join(out, "STL", f"{name}{suffix}.stl"))
    write_picture(sorted(every), os.path.join(out, "parts_picture.png"), "EMO robot: all 3D printed pieces")
    write_guide(os.path.join(out, "PRINT_GUIDE.pdf"), folder)
    import assembly_guide
    assembly_guide.write_guide(os.path.join(out, "ASSEMBLY_GUIDE.pdf"))
    import wiring_guide
    wiring_guide.write_guide(os.path.join(out, "WIRING_GUIDE.pdf"))
    print("wrote", out)
    for root, _, files in os.walk(out):
        for f in sorted(files):
            p = os.path.join(root, f)
            print(f"  {os.path.relpath(p, out):40s} {os.path.getsize(p) // 1024:5d} KB")


if __name__ == "__main__":
    main()
