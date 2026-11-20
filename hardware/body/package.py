"""
Pack every print part into one file to send to the print shop.

    python hardware/body/package.py

Writes two packages:
  EMO_print_round1_servo_parts.zip  print now: the 7 parts that only depend on the servo,
                                    all on one 220 x 220 bed
  EMO_robot_body_print.zip          everything (print the shells after measuring the
                                    electronics; see README.md)
Each contains:
  EMO_robot_body.3mf   all 11 pieces, already in print position, coloured and named
                       (opens in Bambu Studio, PrusaSlicer, OrcaSlicer, Cura)
  stl/                 the same parts as separate STL files
  PRINT_GUIDE.md       settings, colours, screws and assembly order
"""
import os
import zipfile
from xml.sax.saxutils import escape

import numpy as np
import trimesh

HERE = os.path.dirname(os.path.abspath(__file__))
STL = os.path.join(HERE, "stl")
OUT = os.path.join(HERE, "EMO_robot_body_print.zip")
OUT_ROUND1 = os.path.join(HERE, "EMO_print_round1_servo_parts.zip")

COLOURS = {  # name -> RGBA hex for the slicer preview
    "White PLA": "#EEEEEAFF",
    "Black PLA": "#26282CFF",
    "Orange PLA": "#E8892BFF",
    "Grey PLA": "#6B747CFF",
}

# file, colour, copies, bed position of each copy (x, y in mm). Plate 1 is x 0-220,
# plate 2 is x 240-460, both 220 x 220 (most printers' bed size).
LAYOUT = [
    ("02_head_shell", "White PLA", [(52, 48)]),
    ("06_body_shell", "White PLA", [(158, 46)]),
    ("05_body_front", "White PLA", [(52, 136)]),
    ("07_floor_plate", "White PLA", [(158, 126)]),
    ("03_head_mount", "Grey PLA", [(130, 190)]),
    ("04_neck_yoke", "Grey PLA", [(170, 190)]),
    ("01_face_plate", "Black PLA", [(292, 48)]),
    ("08_leg", "Orange PLA", [(370, 30), (410, 30)]),
    ("09_foot", "Orange PLA", [(275, 140), (320, 140)]),
]

# Round 1: only the parts that depend on the servo, on one bed.
LAYOUT_ROUND1 = [
    ("07_floor_plate", "White PLA", [(50, 35)]),
    ("03_head_mount", "Grey PLA", [(115, 25)]),
    ("04_neck_yoke", "Grey PLA", [(145, 25)]),
    ("08_leg", "Orange PLA", [(185, 25), (185, 60)]),
    ("09_foot", "Orange PLA", [(30, 110), (75, 110)]),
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
    make_package(OUT_ROUND1, LAYOUT_ROUND1, "EMO_round1_servo_parts.3mf")
    make_package(OUT, LAYOUT, "EMO_robot_body.3mf")


if __name__ == "__main__":
    main()
