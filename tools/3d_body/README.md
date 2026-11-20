# EMO robot body: design code and assembly guide

The STL files in `stl/` are ready for any slicer (Cura, PrusaSlicer, Bambu Studio).
Each part is already in the right position for printing: flat side down.

> **Not test-printed yet. Print in two rounds:**
>
> 1. **Now: the servo parts** (03 head mount, 04 neck yoke, 07 floor plate, 08 leg ×2,
>    09 foot ×2). They only depend on the MG90S servo, whose sizes come from its
>    datasheet. Print one leg first and check that a servo slides in and its screw
>    holes line up. If it is too tight or loose, change `FIT` at the top of
>    `make_parts.py`, run it again, and print the rest.
> 2. **After the electronics arrive: the shells** (01 face plate, 02 head shell,
>    05 body front, 06 body shell). `assemble.py` checks that every board fits inside,
>    but it uses typical sizes from the product listings. Measure the real boards
>    with a ruler, correct the sizes in `HEAD_ELEC` / `BODY_ELEC` in `assemble.py`,
>    run it again, and print once it reports no clashes.

## What to print

**What to give the 3D printing person:** one folder at the top of the project.

- **`3D_PRINTING1/`:** now. The 7 servo pieces on one 220 × 220 bed.
- **`3D_PRINTING2/`:** the 4 shells, after you've measured the electronics. Make it
  with `python tools/3d_body/package.py 2`.

Each folder has the `.3mf` print file (pieces already laid out, coloured and named;
opens in Bambu Studio, PrusaSlicer, OrcaSlicer and Cura), the same parts as STL
files, `PRINT_GUIDE.pdf` for the printer, and `parts_picture.png`.

| File | Print | Colour | Size (mm) | Lay it on the bed | Settings | Notes |
|---|---|---|---|---|---|---|
| `01_face_plate.stl` | 1 | **Black** | 92 × 80 × 4 | As is: **face up**, flat back on the bed | 2 walls, 20% infill | Screen frame, camera ring, sunk screw heads; square camera pocket in the back |
| `02_head_shell.stl` | 1 | White | 92 × 80 × 47 | As is (back down, open side up) | 2 walls, 15% infill | Thin 1.2 mm spot in the top for the touch sensor |
| `03_head_mount.stl` | 1 | Grey | 20 × 34 × 30 | As is (plate down) | 3 walls, 30% infill | Bolts under the head; tilt horn screws to the arm |
| `04_neck_yoke.stl` | 1 | Grey | 19 × 35 × 18 | As is (pocket up) | 3 walls, 30% infill | Holds the tilt servo; side face sits on the pan horn |
| `05_body_front.stl` | 1 | White | 90 × 76 × 4 | As is: **face up**, flat back on the bed | 2 walls, 20% infill | Speaker grille with a ring around it |
| `06_body_shell.stl` | 1 | White | 90 × 76 × 57 | As is (back down, open side up) | 2 walls, 15% infill | Pan servo slot on top; USB-C and switch holes in the back |
| `07_floor_plate.stl` | 1 | White | 90 × 57 × 3 | As is | 3 walls, 30% infill | Two hip servo slots |
| `08_leg.stl` | **2** | Orange | 28 × 28 × 34 | As is (standing up) | 3 walls, 30% infill | Ankle servo pocket in front; hip horn mount on top |
| `09_foot.stl` | **2** | Orange | 34 × 52 × 32 | As is (plate down) | 3 walls, 30% infill | Glue rubber pads underneath |

**For every part:** PLA, 0.2 mm layers, no supports (the rounded edges are shaped to
print without them, and holes in walls bridge fine). Use a brim only if your printer
needs it. Expect roughly 160–200 g of PLA in total; the slicer gives the exact figure.

**Colours:** any colours work. White shells, a black face plate and orange legs and
feet give the look in the 3D guide. If the shop has one colour only, print everything
in it; the black face plate matters most.

## Screws and small parts (44 screws in total)

| Item | How many | Used for |
|---|---|---|
| M2.5 × 8 mm self-tapping screws | 12 | Face plate (4), body front (4), floor plate (4) |
| M2.5 × 8 mm bolts + nuts | 2 | Head-mount bracket under the head |
| M2 × 6 mm self-tapping screws | 12 | Horn arms into the printed parts (2 per horn) |
| Servo tab screws | 12 (in the servo bags) | 2 per servo |
| Horn centre screws | 6 (in the servo bags) | 1 per servo, locks the horn on the shaft |
| Rubber pads (thin, self-adhesive) | 4–8 | Under the feet for grip |

## Putting it together

The 3D assembly guide shows each of these steps with the screws in place.
`assemble.py` builds the finished model and checks that no parts collide.

**Every horn goes on the same way:** screw the horn to the printed part first
(2 M2 screws), press it onto the servo shaft, then put the centre screw in through
the part's screwdriver hole.

1. Centre all six servos at 90° **before** fitting any horn.
2. **Hips:** turn the floor plate so its cable holes face forward. Push the hip servos
   down through the slots (shafts down, toward the outside) and screw the tabs.
3. **Legs:** horn onto each leg top, press onto the hip shaft with the pocket facing
   forward, and fit the centre screw up through the hole in the leg bottom.
   Do this **before** the ankle servo goes in, because the ankle servo blocks that hole.
4. **Ankles:** servo into each leg's front pocket (shaft forward, at the lower end).
   Screw the tabs to the leg front.
5. **Feet:** horn on the back of the foot tab (arm up), press onto the ankle shaft
   with the foot flat, and fit the centre screw through the tab's hole. Test the walk
   on this bare frame first.
6. **Pan servo:** from inside the body, up through the top slot (shaft up). Screw the
   tabs up into the top wall.
7. **Yoke:** horn on the yoke's side face, press onto the pan shaft (pocket facing the
   robot's left), and fit the centre screw down through the yoke's hole, **before** the
   tilt servo goes in.
8. **Tilt servo:** into the yoke pocket, shaft to the robot's left. Screw the tabs.
9. **Head:** bolt the bracket under the head shell (nuts inside). Put a horn on the arm
   (pointing down), press it onto the tilt shaft with the head level, and fit the
   centre screw through the arm. Screen behind the window, ESP32-S3 behind the screen.
   Peel the camera module off the board and press it into the square pocket behind
   the camera hole (its ribbon bends forward), so the lens sees the full view. Mic at
   the back hole, touch sensor under the thin top spot.
10. **Join:** fit the body electronics first. The battery holder stands against the back
    wall with the BMS on top; the USB-C charger and the switch go below it, in the two
    low holes in the back. The PCA9685 goes in front of the battery; the speaker,
    amplifier, gyro, capacitor and the two 5 V converters go just behind the front.
    Then screw the floor up into the body's side rails with 4 M2.5 screws.
11. **Close:** face plate (4 screws) and body front (4 screws). Weigh the robot: the target
    is under 400 g.

## Changes from the first design sketch

The part sizes come from the MG90S datasheet, which made a few things change:
legs are 28 × 28 × 34 mm (room for the servo tabs and horn screws), the floor is a
full 90 × 57 mm plate under the body, and the neck is a pan-tilt pair (yoke +
head-mount bracket). The leg and the yoke have a 5 mm screwdriver hole for the horn
centre screw.

Version 2 changed the look only; every servo, horn and screw position is the same.
The head is bigger (92 × 80) with softer corners, the body has round shoulders, the
back edges of the head and body are rounded, the front plates have rounded edges and
sunk screw heads, and the legs and feet are rounded. The finished robot is
**241 mm tall, 92 mm wide and 61 mm deep**.

## Changing a part

All sizes are in the `MEASUREMENTS` block at the top of `make_parts.py`.
After measuring your parts:

```bash
pip install manifold3d trimesh matplotlib
python tools/3d_body/make_parts.py     # rebuilds every part (working files in build/)
python tools/3d_body/preview.py        # checks them and redraws preview.png
python tools/3d_body/assemble.py       # checks everything fits together, redraws assembly.png
python tools/3d_body/package.py 1      # remakes 3D_PRINTING1/ (servo parts)
python tools/3d_body/package.py 2      # makes 3D_PRINTING2/ (shells), after measuring
```
