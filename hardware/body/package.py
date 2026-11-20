"""
Make the two zip files to give the print shop.

    python hardware/body/make_parts.py   # first: builds the parts (build/stl/)
    python hardware/body/package.py

Writes hardware/body/print/:
  1_print_now_servo_parts.zip   the 7 parts that only depend on the servo (2 legs,
                                2 feet, floor plate, neck yoke, head mount), one bed
  2_print_later_shells.zip      head shell, face plate, body shell, body front, one bed.
                                Print after measuring the electronics (README.md).
Each zip contains:
  a .3mf file    the pieces already in print position, coloured and named
                 (opens in Bambu Studio, PrusaSlicer, OrcaSlicer, Cura)
  stl/           the same parts as separate STL files
  PRINT_GUIDE.md settings, colours, screws and assembly order
"""
import os
import zipfile
from xml.sax.saxutils import escape

import numpy as np
import trimesh

HERE = os.path.dirname(os.path.abspath(__file__))
STL = os.path.join(HERE, "build", "stl")
PRINT = os.path.join(HERE, "print")

COLOURS = {  # name -> RGBA hex for the slicer preview
    "White PLA": "#EEEEEAFF",
    "Black PLA": "#26282CFF",
    "Orange PLA": "#E8892BFF",
    "Grey PLA": "#6B747CFF",
}

# file, colour, bed position of each copy (x, y in mm) on a 220 x 220 bed.
ROUND1 = [
    ("07_floor_plate", "White PLA", [(50, 35)]),
    ("03_head_mount", "Grey PLA", [(115, 25)]),
    ("04_neck_yoke", "Grey PLA", [(145, 25)]),
    ("08_leg", "Orange PLA", [(185, 25), (185, 60)]),
    ("09_foot", "Orange PLA", [(30, 110), (75, 110)]),
]
ROUND2 = [
    ("02_head_shell", "White PLA", [(52, 48)]),
    ("06_body_shell", "White PLA", [(158, 46)]),
    ("05_body_front", "White PLA", [(52, 136)]),
    ("01_face_plate", "Black PLA", [(158, 140)]),
]


def model_xml(layout):
    names = list(COLOURS)
    res, build = [], []
    res.append('<basematerials id="1">' + "".join(
        f'<base name="{escape(n)}" displaycolor="{COLOURS[n]}"/>' for n in names) + "</basematerials>")
    oid = 2
    for name, colour, spots in layout:
        m = trimesh.load_mesh(os.path.join(STL, name + ".stl"))
        m.merge_vertices()
        v, f = m.vertices, m.faces
        # Centre in x/y, sit on the bed.
        v = v - np.array([(v[:, 0].min() + v[:, 0].max()) / 2, (v[:, 1].min() + v[:, 1].max()) / 2, v[:, 2].min()])
        verts = "".join(f'<vertex x="{a:.3f}" y="{b:.3f}" z="{c:.3f}"/>' for a, b, c in v)
        tris = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in f)
        label = f"{name} ({colour}{', print ' + str(len(spots)) if len(spots) > 1 else ''})"
        res.append(f'<object id="{oid}" type="model" name="{escape(label)}" pid="1" pindex="{names.index(colour)}">'
                   f"<mesh><vertices>{verts}</vertices><triangles>{tris}</triangles></mesh></object>")
        for x, y in spots:
            build.append(f'<item objectid="{oid}" transform="1 0 0 0 1 0 0 0 1 {x} {y} 0"/>')
        oid += 1
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<model unit="millimeter" xml:lang="en-US" '
            'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
            '<metadata name="Title">EMO robot body v2</metadata>'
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


def write_3mf(path, layout):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CONTENT_TYPES)
        z.writestr("_rels/.rels", RELS)
        z.writestr("3D/3dmodel.model", model_xml(layout))


def make_package(out, layout, tmf_name):
    tmf = os.path.join(HERE, tmf_name)
    write_3mf(tmf, layout)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(tmf, tmf_name)
        for name, _, spots in layout:
            suffix = f"_print{len(spots)}" if len(spots) > 1 else ""
            z.write(os.path.join(STL, name + ".stl"), f"stl/{name}{suffix}.stl")
        z.write(os.path.join(HERE, "README.md"), "PRINT_GUIDE.md")
    os.remove(tmf)
    print("wrote", out, os.path.getsize(out) // 1024, "KB")


def main():
    os.makedirs(PRINT, exist_ok=True)
    make_package(os.path.join(PRINT, "1_print_now_servo_parts.zip"), ROUND1, "EMO_servo_parts.3mf")
    make_package(os.path.join(PRINT, "2_print_later_shells.zip"), ROUND2, "EMO_shells.3mf")


if __name__ == "__main__":
    main()
