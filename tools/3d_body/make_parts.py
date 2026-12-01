"""
EMO Robot — 3D-printable body parts (version 1)
------------------------------------------------
Builds one STL file per part into tools/3d_body/build/stl/ (working files).
Run package.py afterwards to make the 3D_PRINTING1 / 3D_PRINTING2 folders.

    pip install manifold3d trimesh matplotlib
    python tools/3d_body/make_parts.py

Every size the parts depend on is in the MEASUREMENTS block below. Measure
your real servos, screen and screws, change the numbers, and run it again.
All sizes are in millimetres. Each part is modelled in the position it should
be printed in (flat side on the print bed, z = up).

Version 1 has not been test-printed yet: print one leg and the floor plate
first and check that an MG90S servo fits before printing the rest.
"""
import math
import os

import numpy as np
from manifold3d import CrossSection, JoinType, Manifold

# ============================== MEASUREMENTS ==============================
# MG90S metal-gear servo (datasheet values; check yours with calipers)
SERVO_L = 22.8        # body length (along the mounting tabs)
SERVO_W = 12.2        # body width
SERVO_BELOW_TABS = 16.0   # body height from the bottom to the underside of the tabs
SERVO_TAB_SPAN = 32.5     # tab tip to tab tip
SERVO_SCREW_SPACING = 27.8  # distance between the two tab screw holes
SERVO_SHAFT_OFFSET = 5.5    # shaft centre to body centre, along the length
SERVO_TOP_ABOVE_TABS = 6.7  # gear housing height above the tabs
FIT = 0.4             # extra room around the servo body (0.3-0.5 for most printers)
ANKLE_DROP = 22.0     # ankle shaft height above the top of the foot: room for the foot to tilt
LEG_BEVEL = 4.0       # 45-degree bevel on the leg's bottom side edges, also for foot tilt
MOUNT_HUB = 22.0      # tilt shaft distance below the head: room for the head to nod up

HORN_HUB_D = 7.5      # clearance for the horn's centre hub
HORN_HOLES = (8.0, 11.5)  # horn screw holes, distance from the centre
HORN_PILOT_D = 1.8    # pilot hole for the small horn screws
ACCESS_HOLE_D = 5.0   # screwdriver hole to reach a horn's centre screw through a part

SCREW_PILOT_D = 2.2   # M2.5 self-tapping screw: pilot hole in plastic
SCREW_CLEAR_D = 2.9   # M2.5 screw: clearance hole in a plate
SERVO_PILOT_D = 2.0   # pilot for the screws supplied with the servo

SCREEN_WINDOW = (42.0, 32.0)  # 2.0-inch ST7789 active area (40.8 x 30.6) + margin
CAMERA_HOLE_D = 8.0   # OV2640 lens
CAMERA_MODULE = 8.5   # OV2640 module, square
CAMERA_POCKET = 2.5   # how deep the module sits in the back of the face plate
SPEAKER_GRILLE_D = 24.0
MIC_HOLE_D = 2.0

WALL = 2.0            # shell wall thickness
PLATE = 3.0           # front plates and floor
SEG = 64              # circle smoothness

# Look of the head and body. Every rounded edge prints without supports.
HEAD_W, HEAD_H, HEAD_D = 92.0, 80.0, 47.0   # a little wider than the body: friendlier
HEAD_R = 20.0         # head corner radius (seen from the front)
BODY_W, BODY_H, BODY_D = 90.0, 76.0, 57.0
BODY_R_TOP = 18.0     # round shoulders
BODY_R_BOT = 2.0      # nearly square at the bottom, so the floor plate fits flush
BACK_ROUND = 6.0      # rounded back edges of head and body (45 degrees at the bed, then a curve)
FACE_T = 4.0          # face plate and body front thickness
FRONT_ROUND = 2.5     # rounded front edge of the face plate and body front
SCREEN_Y = -3.0       # screen window centre (below the middle of the head)
CAMERA_Y = 26.0       # camera hole centre
BACK_PORT_Y = -28.0   # power switch hole: low on the back, under the battery holder
# USB-C charging hole, low in the robot's LEFT side wall near the back. The real charger
# board (35 x 17.3 mm, USB-C on its short edge) lies flat along that wall, above the
# corner screw post and under the battery holder; its USB-C sits in this hole.
USB_SIDE_Y = -25.3    # hole centre height (board bottom at -28.5, plug on top of the board)
USB_SIDE_Z = 11.65    # hole centre, from the outside of the back wall
USB_HOLE = (10.5, 5.0)  # USB-C plug socket 8.9 x 3.2 mm + room
HEAD_SCREWS = [(sx * 36.0, sy * 30.0) for sx in (-1, 1) for sy in (-1, 1)]
BODY_SCREWS = [(sx * 33.0, 27.0) for sx in (-1, 1)] + [(sx * 39.0, -32.0) for sx in (-1, 1)]
# ==========================================================================

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "build", "stl")   # working files; the print zips are in print/


# ------------------------------ shape helpers ------------------------------
def box(x, y, z, cx=0.0, cy=0.0, z0=0.0):
    """Axis-aligned box, centred on (cx, cy) in x/y, from z0 up."""
    return Manifold.cube((x, y, z)).translate((cx - x / 2, cy - y / 2, z0))


def cyl(d, h, cx=0.0, cy=0.0, z0=0.0):
    """Vertical cylinder of diameter d, from z0 up."""
    return Manifold.cylinder(h, d / 2, d / 2, SEG).translate((cx, cy, z0))


def rounded(x, y, h, r, z0=0.0):
    """Rectangle with rounded corners (radius r), extruded h, centred in x/y."""
    cs = CrossSection.square((x - 2 * r, y - 2 * r), True).offset(r, JoinType.Round, 2.0, SEG)
    return Manifold.extrude(cs, h).translate((0, 0, z0))


def cs_corners(w, h, r_top, r_bot):
    """Outline with one corner radius at the top (+y) and another at the bottom."""
    circles = []
    for sx in (-1, 1):
        circles.append(CrossSection.circle(r_top, SEG).translate((sx * (w / 2 - r_top), h / 2 - r_top)))
        circles.append(CrossSection.circle(r_bot, SEG).translate((sx * (w / 2 - r_bot), -h / 2 + r_bot)))
    return CrossSection.batch_hull(circles)


def edge_profile(height, r_bed=0.0, r_top=0.0, n=10):
    """(z, inset) pairs along a side. The bed edge gets a 'teardrop' round: a 45-degree
    chamfer at the bed turning into a curve, so it prints without supports.
    The top edge gets a plain round."""
    pts = []
    if r_bed > 0:
        pts.append((0.0, 2 * (1 - math.sqrt(0.5)) * r_bed))
        for k in range(n + 1):
            t = math.radians(45 + 45 * k / n)
            pts.append((r_bed - r_bed * math.cos(t), r_bed - r_bed * math.sin(t)))
    else:
        pts.append((0.0, 0.0))
    if r_top > 0:
        for k in range(n + 1):
            t = math.radians(90 - 90 * k / n)
            pts.append((height - r_top + r_top * math.cos(t), r_top - r_top * math.sin(t)))
    else:
        pts.append((height, 0.0))
    return pts


def hull_slices(cs, profile):
    """Solid through thin slices of the outline, each shrunk by its inset (outline must be convex)."""
    slabs = []
    z_lo, z_hi = min(z for z, _ in profile), max(z for z, _ in profile)
    for z, ins in profile:
        c = cs.offset(-ins, JoinType.Round, 2.0, SEG) if ins > 1e-6 else cs
        z0 = min(max(z - 0.005, z_lo), z_hi - 0.01)   # stay exactly inside 0..height
        slabs.append(Manifold.extrude(c, 0.01).translate((0, 0, z0)))
    return Manifold.batch_hull(slabs)


def soft_solid(cs, height, r_bed=0.0, r_top=0.0):
    """The outline extruded to height, with rounded bed and/or top edges."""
    return hull_slices(cs, edge_profile(height, r_bed, r_top))


def hollow(cs, depth):
    """Shell open at the top: rounded back (bed) edge, walls WALL thick all round."""
    outer = soft_solid(cs, depth, r_bed=BACK_ROUND)
    prof = [(z + WALL, ins + WALL) for z, ins in edge_profile(depth, r_bed=BACK_ROUND) if z + WALL < depth]
    inner = hull_slices(cs, prof + [(depth + 1, WALL)])
    return outer - inner


def hole_x(d, length, cy, cz, x0):
    """Cylinder along +x (a hole through a wall facing x)."""
    return Manifold.cylinder(length, d / 2, d / 2, SEG).rotate((0, 90, 0)).translate((x0, cy, cz))


def hole_y(d, length, cx, cz, y0):
    """Cylinder along +y (a hole through a wall facing y)."""
    return Manifold.cylinder(length, d / 2, d / 2, SEG).rotate((-90, 0, 0)).translate((cx, y0, cz))


def servo_slot(cx, cy, along_x=True):
    """Through-slot for a servo body + its two tab screw pilots, in a flat plate."""
    sl, sw = SERVO_L + FIT, SERVO_W + FIT
    s = box(sl, sw, 50, cx, cy, -20) if along_x else box(sw, sl, 50, cx, cy, -20)
    h = SERVO_SCREW_SPACING / 2
    for d in (-h, h):
        px, py = (cx + d, cy) if along_x else (cx, cy + d)
        s = s + cyl(SERVO_PILOT_D, 50, px, py, -20)
    return s


def horn_mount(cx, cy, z_top, depth=8.0, spread="x"):
    """Horn hub recess (2 mm) + horn screw pilots, cut down from z_top."""
    cut = cyl(HORN_HUB_D, 2.0 + 0.01, cx, cy, z_top - 2.0)
    for r in HORN_HOLES:
        for sgn in (-1, 1):
            px, py = (cx + sgn * r, cy) if spread == "x" else (cx, cy + sgn * r)
            cut = cut + cyl(HORN_PILOT_D, depth, px, py, z_top - depth)
    return cut


# --------------------------------- parts ----------------------------------
def face_plate():
    """Front of the head. Print face UP (flat back on the bed): z = FACE_T is the outside.
    Rounded front edge, a stepped frame around the screen, a ring around the camera,
    and counterbores so the screw heads sit flush."""
    w, h = HEAD_W, HEAD_H
    p = soft_solid(cs_corners(w, h, HEAD_R, HEAD_R), FACE_T, r_top=FRONT_ROUND)
    wx, wy = SCREEN_WINDOW
    p = p - rounded(wx, wy, FACE_T + 2, 1.5, -1).translate((0, SCREEN_Y, 0))           # screen window
    p = p - rounded(wx + 10, wy + 10, 2, 5, FACE_T - 0.8).translate((0, SCREEN_Y, 0))   # screen frame step
    p = p - cyl(CAMERA_HOLE_D, 10, 0, CAMERA_Y, -1)                                     # camera
    p = p - cyl(CAMERA_HOLE_D + 5, 2, 0, CAMERA_Y, FACE_T - 0.8)                       # lens ring
    # Square pocket in the back for the OV2640 module (peeled off the board, its ribbon
    # bent forward), so the lens sits 1.5 mm behind the front and sees the full view.
    p = p - box(CAMERA_MODULE + FIT, CAMERA_MODULE + FIT, CAMERA_POCKET, 0, CAMERA_Y, -0.01)
    for sx, sy in HEAD_SCREWS:
        p = p - cyl(SCREW_CLEAR_D, 10, sx, sy, -1) - cyl(5.4, 2, sx, sy, FACE_T - 1.6)
    return p


def head_shell():
    """Back of the head, open at the front. Print back down (open side up)."""
    w, h, d = HEAD_W, HEAD_H, HEAD_D
    s = hollow(cs_corners(w, h, HEAD_R, HEAD_R), d)
    for sx, sy in HEAD_SCREWS:                                  # face plate screw bosses
        s = s + (cyl(6.0, d - WALL + 0.5, sx, sy, WALL - 0.5) - cyl(SCREW_PILOT_D, 12, sx, sy, d - 11))
    # Thin touch window in the top wall: 1.2 mm of plastic over the sensor.
    s = s - box(20, 0.8 + 0.01, 20, 0, h / 2 - WALL + 0.4 - 0.005, 15)
    s = s - cyl(MIC_HOLE_D, 10, 24, 18, -1)                      # microphone, back wall
    s = s - hole_y(12.0, 10, 0, 32, -h / 2 - 5)                 # cable hole, bottom wall
    for z in (20.0, 40.0):                                       # head-mount bracket screws
        s = s - hole_y(SCREW_CLEAR_D, 10, 14, z, -h / 2 - 5)
    return s


def head_mount():
    """L-bracket: bolts under the head; the tilt servo's horn screws to its arm.
    Print as modelled: plate on the bed, arm standing up."""
    plate = box(20, 34, PLATE, 0, 0, 0)
    plate = plate - cyl(SCREW_CLEAR_D, 10, 0, -10, -1) - cyl(SCREW_CLEAR_D, 10, 0, 10, -1)
    arm = box(3.0, 24, MOUNT_HUB + 14, 10 - 1.5, 0, 0)
    # Hub + horn holes go through the arm (along x), arm pointing up from the hub.
    hub_z = MOUNT_HUB
    arm = arm - hole_x(HORN_HUB_D, 10, 0, hub_z, 4)
    for r in HORN_HOLES:
        arm = arm - hole_x(HORN_PILOT_D, 10, 0, hub_z + r, 4)
    return plate + arm


def neck_yoke():
    """Holds the tilt servo (shaft sideways). Its side face sits on the pan servo's horn.
    Print as modelled: the servo pocket opens upward."""
    x, y, z = SERVO_W + FIT + 2 * WALL + 2, SERVO_TAB_SPAN + 2, SERVO_BELOW_TABS + WALL
    yk = box(x, y, z)
    px = 1.0  # pocket shifted 1 mm toward +x: a 4 mm wall on the horn side
    yk = yk - box(SERVO_W + FIT, SERVO_L + FIT, z, px, 0, WALL)  # servo body pocket
    h = SERVO_SCREW_SPACING / 2
    for d in (-h, h):
        yk = yk - cyl(SERVO_PILOT_D, 8, px, d, z - 7)
    yk = yk - hole_y(5.0, 10, 0, 4, -y / 2 - 1)                 # servo cable exit
    # Pan horn mount on the -x side face (this face sits on the horn).
    hub = Manifold.cylinder(2.01, HORN_HUB_D / 2, HORN_HUB_D / 2, SEG).rotate((0, 90, 0)).translate((-x / 2 - 0.01, 0, z / 2))
    yk = yk - hub
    for r in HORN_HOLES:
        for sgn in (-1, 1):  # 3.5 mm deep: horn screws stop before the servo pocket
            yk = yk - hole_x(HORN_PILOT_D, 3.5, sgn * r, z / 2, -x / 2 - 0.01)
    # Screwdriver hole straight through both side walls, on the pan shaft's axis: the
    # horn's centre screw goes in through here before the tilt servo fills the pocket.
    yk = yk - hole_x(ACCESS_HOLE_D, x + 2, 0, z / 2, -x / 2 - 1)
    return yk


def body_front():
    """Front of the body with the speaker grille. Print face UP, like the face plate."""
    w, h = BODY_W, BODY_H
    p = soft_solid(cs_corners(w, h, BODY_R_TOP, BODY_R_BOT), FACE_T, r_top=FRONT_ROUND)
    pitch, r_max = 3.6, SPEAKER_GRILLE_D / 2                    # hexagonal grid of 2 mm holes
    holes = None
    for row in range(-8, 9):
        for col in range(-8, 9):
            hx = col * pitch + (pitch / 2 if row % 2 else 0)
            hy = row * pitch * math.sqrt(3) / 2
            if math.hypot(hx, hy) <= r_max - 1:
                c = cyl(2.0, 10, hx, hy, -1)
                holes = c if holes is None else holes + c
    p = p - holes
    ring_d = SPEAKER_GRILLE_D + 7                               # decorative groove around the grille
    p = p - (cyl(ring_d + 2, 2, 0, 0, FACE_T - 0.8) - cyl(ring_d - 2, 3, 0, 0, FACE_T - 1))
    for bx, by in BODY_SCREWS:
        p = p - cyl(SCREW_CLEAR_D, 10, bx, by, -1) - cyl(5.4, 2, bx, by, FACE_T - 1.6)
    return p


def body_shell():
    """Body: back, sides and top; open at the front and bottom. Print back down."""
    w, h, d = BODY_W, BODY_H, BODY_D
    s = hollow(cs_corners(w, h, BODY_R_TOP, BODY_R_BOT), d)
    s = s - box(w - 2 * WALL, 20, d + 1, 0, -h / 2 + 5, WALL)  # open bottom
    for bx, by in BODY_SCREWS:                                  # front plate screw bosses
        s = s + (cyl(6.0, d - WALL + 0.5, bx, by, WALL - 0.5) - cyl(SCREW_PILOT_D, 12, bx, by, d - 11))
    for sx in (-1, 1):                                          # floor rails, starting past the rounded back edge
        # 6.5 wide: reaches 0.5 mm into the side wall so it prints as one piece with it.
        rail = box(6.5, 6.0, d - 6 - BACK_ROUND, sx * (w / 2 - WALL - 3 + 0.25), -h / 2 + 3, BACK_ROUND)
        for z in (14.0, 42.0):
            rail = rail - hole_y(SCREW_PILOT_D, 10, sx * (w / 2 - WALL - 3), z, -h / 2 - 1)
        s = s + rail
    # Pan servo slot in the top wall (y = +38): long side front-to-back, shaft over the middle.
    shaft_z = (d + PLATE) / 2
    cz = shaft_z + SERVO_SHAFT_OFFSET
    slot = Manifold.cube((SERVO_W + FIT, 10, SERVO_L + FIT)).translate((-(SERVO_W + FIT) / 2, h / 2 - 5, cz - (SERVO_L + FIT) / 2))
    s = s - slot
    for dz in (-SERVO_SCREW_SPACING / 2, SERVO_SCREW_SPACING / 2):
        s = s - hole_y(SERVO_PILOT_D, 10, 0, cz + dz, h / 2 - 6)
    s = s - box(6.0, USB_HOLE[1], USB_HOLE[0], w / 2 - 1, USB_SIDE_Y, USB_SIDE_Z - USB_HOLE[0] / 2)  # USB-C (left side)
    s = s - box(9.0, 5.0, 10, -20, BACK_PORT_Y, -1)             # power switch (back)
    s = s - hole_y(8.0, 10, 0, 12, h / 2 - 6)                   # neck cable hole (top, behind the servo)
    return s


def floor_plate():
    """Bottom of the body; the two hip servos hang through it. Print flat."""
    w, d = 90.0, 57.0
    p = rounded(w, d, PLATE, 6.0)
    for sx in (-1, 1):                                          # hip servos, shafts 22 mm from centre
        cx = sx * (22.0 - SERVO_SHAFT_OFFSET)
        p = p - servo_slot(cx, 0)
        p = p - cyl(6.0, 10, sx * 22, 18, -1)                   # ankle servo cable hole
    for sx in (-1, 1):                                          # screws up into the body's rails
        for z in (14.0, 42.0):
            p = p - cyl(SCREW_CLEAR_D, 10, sx * (w / 2 - WALL - 3), z - d / 2, -1)
    return p


def leg():
    """Holds an ankle servo (shaft forward); its top mounts on the hip servo's horn.
    Print standing up as modelled. Print two."""
    x, y, z = 28.0, 28.0, 34.0   # 28 wide so the outer horn holes stay inside the walls
    lg = rounded(x, y, z, 4.0)   # soft vertical edges
    # Bevel the bottom side edges (front view) so the foot can tilt; 45 degrees prints fine.
    b = LEG_BEVEL
    front = CrossSection([[(-x / 2, b), (-x / 2 + b, 0), (x / 2 - b, 0), (x / 2, b), (x / 2, z + 1), (-x / 2, z + 1)]])
    lg = lg ^ Manifold.extrude(front, y + 2).rotate((90, 0, 0)).translate((0, y / 2 + 1, 0))
    pocket_cz = z / 2                                           # ankle shaft ends up 5.5 mm lower
    pocket = Manifold.cube((SERVO_W + FIT, SERVO_BELOW_TABS + 0.4, SERVO_L + FIT)).translate(
        (-(SERVO_W + FIT) / 2, -y / 2 - 0.01, pocket_cz - (SERVO_L + FIT) / 2))
    lg = lg - pocket
    for dz in (-SERVO_SCREW_SPACING / 2, SERVO_SCREW_SPACING / 2):
        lg = lg - hole_y(SERVO_PILOT_D, 8, 0, pocket_cz + dz, -y / 2 - 0.01)
    lg = lg - hole_y(5.0, y, 8.5, 6, -y / 2)                    # servo cable channel
    lg = lg - horn_mount(0, 0, z, spread="x")                   # hip horn on top
    # Screwdriver hole from the bottom, through the empty pocket, to the hip horn's
    # centre screw. Fit the leg to the hip before the ankle servo goes in.
    lg = lg - cyl(ACCESS_HOLE_D, z + 2, 0, 0, -1)
    return lg


def foot():
    """Wide flat foot; the ankle servo's horn screws to the front tab. Print flat. Print two."""
    x, y = 34.0, 52.0
    ft = soft_solid(CrossSection.square((x - 20, y - 20), True).offset(10.0, JoinType.Round, 2.0, SEG), 4.0, r_top=1.5)
    tab_y = -y / 2 + 1.5                                        # tab near the front edge
    # Tab with a rounded top, tall enough for the outer horn hole.
    tab_h = 4.0 + ANKLE_DROP + HORN_HOLES[1] + 4.5           # reaches past the outer horn hole
    top = [Manifold.cylinder(3.0, 6.0, 6.0, SEG).rotate((-90, 0, 0)).translate((sx * 4.0, tab_y - 1.5, tab_h - 6.0)) for sx in (-1, 1)]
    tab = Manifold.batch_hull([box(20.0, 3.0, 10.0, 0, tab_y, 0)] + top)
    hub_z = 4.0 + ANKLE_DROP                                    # ankle shaft height above the sole
    tab = tab - hole_y(HORN_HUB_D, 10, 0, hub_z, tab_y - 5)
    for r in HORN_HOLES:
        tab = tab - hole_y(HORN_PILOT_D, 10, 0, hub_z + r, tab_y - 5)
    return ft + tab


PARTS = [
    # (file name, builder, how many to print)
    ("01_face_plate", face_plate, 1),
    ("02_head_shell", head_shell, 1),
    ("03_head_mount", head_mount, 1),
    ("04_neck_yoke", neck_yoke, 1),
    ("05_body_front", body_front, 1),
    ("06_body_shell", body_shell, 1),
    ("07_floor_plate", floor_plate, 1),
    ("08_leg", leg, 2),
    ("09_foot", foot, 2),
]


# ------------------------------ STL writing -------------------------------
def to_arrays(m: Manifold):
    mesh = m.to_mesh()
    verts = np.asarray(mesh.vert_properties)[:, :3].astype(np.float64)
    tris = np.asarray(mesh.tri_verts).astype(np.int64)
    # Put the part on the print bed (z = 0) and centre it in x/y.
    mn, mx = verts.min(axis=0), verts.max(axis=0)
    verts -= np.array([(mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, mn[2]])
    return verts, tris


def write_stl(path, verts, tris):
    """Binary STL (what every slicer reads)."""
    v = verts[tris]
    n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    data = np.zeros(len(tris), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    data["n"], data["v"] = n, v
    with open(path, "wb") as f:
        f.write(b"EMO robot body part".ljust(80, b" "))
        f.write(np.uint32(len(tris)).tobytes())
        f.write(data.tobytes())


def main():
    os.makedirs(OUT, exist_ok=True)
    built = []
    for name, build, count in PARTS:
        m = build()
        verts, tris = to_arrays(m)
        path = os.path.join(OUT, f"{name}.stl")
        write_stl(path, verts, tris)
        size = verts.max(axis=0) - verts.min(axis=0)
        built.append((name, count, size, m.volume() / 1000.0, verts, tris))
        print(f"{name:16s} x{count}  {size[0]:6.1f} x {size[1]:6.1f} x {size[2]:6.1f} mm  "
              f"solid volume {m.volume() / 1000:6.1f} cm3")
    return built


if __name__ == "__main__":
    main()
