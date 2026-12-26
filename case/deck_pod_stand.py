"""Stream Deck + Argon POD stand, all PLA (no TPU), like the original Elgato stand.

The base box holds the Argon POD (slides in from the open rear, same pocket
that already fits). On top, a backrest leans back, and a front ledge with a
small lip catches the deck's bottom edge. The deck rests on its own rubber
feet against the backrest, so its tapered body never has to match a pocket.

The Stream Deck MK.1 is a wedge: about 21 mm thick at the cable (top) edge and
12 mm at the bottom edge. So the backrest is tilted about 6 degrees less than
the face angle you want, and the FACE ends up at FACE_ANGLE.

Coordinates: X = width, Y = depth (front to back), Z = up. Sizes in mm.

    python deck_pod_stand.py          -> deck_pod_stand.stl, deck_pod_stand_fittest.stl

Print: stand the part on its flat REAR face (open end of the POD pocket on the
bed), no supports. PLA, 4 walls, 20% infill. Rubber feet underneath.
Fit test: print flat as exported, no supports.
"""
import math
import os

import numpy as np
from manifold3d import Manifold, CrossSection
import trimesh

# ---------------- PARAMETERS ----------------
DECK_W, DECK_D = 118.0, 84.0      # face plate
UNDER_W, UNDER_D = 103.0, 75.0    # flat underside (centered)
THICK_T, THIN_T = 21.0, 12.0      # thickness at the cable edge / bottom edge
FEET_H = 2.0                      # rubber feet on the deck's underside
POD_L, POD_D, POD_H = 81.0, 77.0, 21.0

FACE_ANGLE = 45.0    # angle of the deck's face from the desk
CLEAR = 0.4          # gap at the ledge, lip and side stops
LEDGE_T = 4.0        # thickness of the ledge under the deck's bottom edge
LIP_T = 3.0          # thickness of the lip in front of the face
LIP_H = 4.0          # how far the lip reaches up over the face border
STOP_T = 2.4         # side stop thickness
STOP_L = 25.0        # side stop length up the deck's sides
BACK_TOP = 80.0      # backrest reaches this far up the deck (of 84)

# v2: hollow body, cable bay, feet pockets
SHELL = 3.0          # side wall thickness of the hollow wedge
BACK_T = 4.5         # backrest plate thickness (under the deck)
RIB_T = 3.0          # ribs under the backrest
RIB_X = [16.2, None, 101.8]   # rib positions across the deck (None = middle);
                              # the outer two sit under the deck's feet
RIB_HOLE_H = 12.0    # cable pass-through at the bottom of each rib
FOOT_POCKETS = [(16.2, 19.5), (101.8, 19.5), (16.2, 65.5), (101.8, 65.5)]
                     # deck's rubber feet, (x across the face, s up the face)
FOOT_POCKET_D = 12.0 # pocket diameter (feet are ~8 mm, leaves +-2 mm slop)
FEET_SINK = 1.2      # how deep the deck's feet sink into the pockets
STRAP_W, STRAP_T = 14.0, 3.5   # (v4 side-wall strap slots, removed in v5)
TIE_W, TIE_D, TIE_H = 12.0, 10.0, 7.0   # v5: zip-tie anchor blocks on the bay floor
TIE_SLOT_Y, TIE_SLOT_Z = 6.0, 2.8       # tunnel for a zip tie / Velcro strap (up to ~5 mm wide)
DESK_FOOT_D = 13.0   # recesses for stick-on bumpers under the stand
DESK_FOOT_DEPTH = 1.2

POD_CLEAR = 1.0
WALL, FLOOR, ROOF = 2.4, 2.0, 2.0
VENT_W, VENT_N = 3.0, 4
POD_STOP = 3.0       # v3: 45-degree stops at the open front of the POD pocket
PREFIX = "deck_pod_stand"
# ---------------------------------------------


def box(x, y, z):
    return Manifold.cube([x, y, z])


def to_trimesh(m):
    mesh = m.to_mesh()
    return trimesh.Trimesh(vertices=np.asarray(mesh.vert_properties)[:, :3],
                           faces=np.asarray(mesh.tri_verts), process=True)


def build():
    a = math.radians(FACE_ANGLE)
    ca, sa = math.cos(a), math.sin(a)
    x0 = STOP_T + CLEAR                     # deck's left edge in world X
    width = DECK_W + 2 * (CLEAR + STOP_T)

    # Deck frame: s = up the face from its bottom edge, w = out of the face
    # (w = 0 on the face, negative into the deck).
    def back_w(s):                          # backrest surface (deck feet sit in pockets)
        return -(THIN_T + (THICK_T - THIN_T) * s / DECK_D + FEET_H - FEET_SINK)

    def to_world(s, w, oy, oz):
        return (oy + s * ca - w * sa, oz + s * sa + w * ca)

    def deck_frame(m, oy, oz):              # place a deck-frame solid in the world
        mat = [[1, 0, 0, x0], [0, ca, -sa, oy], [0, sa, ca, oz]]
        return m.transform(mat)

    def dbox(x_lo, x_hi, s_lo, s_hi, w_lo, w_hi):
        return box(x_hi - x_lo, s_hi - s_lo, w_hi - w_lo).translate([x_lo, s_lo, w_lo])

    s_foot = -CLEAR - LEDGE_T
    pocket_w, pocket_d, pocket_h = POD_L + POD_CLEAR, POD_D + POD_CLEAR, POD_H + POD_CLEAR
    box_h = FLOOR + pocket_h + ROOF

    # Place the deck frame: backrest foot sits on the box top, backrest top
    # at the rear face; then make sure nothing pokes out of the front.
    by_top, bz_top = to_world(BACK_TOP, back_w(BACK_TOP), 0, 0)
    by_ft, bz_ft = to_world(s_foot, back_w(0), 0, 0)
    oz = box_h - bz_ft
    lip_y, _ = to_world(s_foot, LIP_T + CLEAR + FEET_SINK, 0, 0)
    depth = max(pocket_d + WALL, by_top - lip_y + 1.0)
    oy = depth - by_top
    pts = {k: to_world(s, w, oy, oz) for k, (s, w) in {
        "top": (BACK_TOP, back_w(BACK_TOP)), "foot": (s_foot, back_w(0))}.items()}

    # Body: base box + wedge under the backrest.
    (ty, tz), (fy, fz) = pts["top"], pts["foot"]
    profile = CrossSection([[(0.0, 0.0), (depth, 0.0), (depth, tz), (ty, tz),
                             (fy, fz), (fy, box_h), (0.0, box_h)]])
    body = profile.extrude(width).rotate([90, 0, 90])

    # Ledge + lip + side stops (deck frame), filled down to the desk.
    ledge = dbox(-STOP_T - CLEAR, DECK_W + CLEAR + STOP_T, s_foot, -CLEAR, back_w(0) - 1,
                 CLEAR + FEET_SINK + LIP_T)
    # Lip gap allows for the feet missing their pockets (deck sits FEET_SINK higher).
    lip_gap = CLEAR + FEET_SINK
    lip = dbox(-STOP_T - CLEAR, DECK_W + CLEAR + STOP_T, s_foot, LIP_H, lip_gap, lip_gap + LIP_T)
    # v6: side cradle walls are back. Where they meet the lip, they are filled
    # up to the top of the lip, closing the little slit (the lip's gap over the
    # face) that used to show on the outside of each side.
    lip_top = lip_gap + LIP_T
    stops = (dbox(-STOP_T - CLEAR, -CLEAR, s_foot, STOP_L, back_w(STOP_L) - 1, 0) +
             dbox(DECK_W + CLEAR, DECK_W + CLEAR + STOP_T, s_foot, STOP_L, back_w(STOP_L) - 1, 0) +
             dbox(-STOP_T - CLEAR, -CLEAR, s_foot, LIP_H, -0.01, lip_top) +
             dbox(DECK_W + CLEAR, DECK_W + CLEAR + STOP_T, s_foot, LIP_H, -0.01, lip_top))
    front = deck_frame(ledge + lip + stops, oy, oz)
    v = np.asarray(deck_frame(ledge, oy, oz).to_mesh().vert_properties)[:, :3]
    under = Manifold.hull_points([tuple(p) for p in v] + [(p[0], p[1], 0.0) for p in v])
    body = body + front + under

    # POD pocket (open rear) and vents.
    px = (width - pocket_w) / 2
    py0 = depth - pocket_d
    # v4: closed front again. Printed on its rear face, the front end of the
    # pocket is a short 22 mm bridge, which prints cleanly without support.
    body = body - box(pocket_w, pocket_d + 5, pocket_h).translate([px, py0, FLOOR])
    # v3: vents are long horizontal slots with pointed (45-degree) ends, so
    # nothing needs bridging when the part stands on its rear face.
    y0v, y1v = 10.0, depth - 10.0
    for i in range(VENT_N):
        zc = FLOOR + 4 + i * (pocket_h - 8) / max(VENT_N - 1, 1)
        h = VENT_W / 2
        slot = CrossSection([[(y0v, zc), (y0v + h, zc - h), (y1v - h, zc - h),
                              (y1v, zc), (y1v - h, zc + h), (y0v + h, zc + h)]])
        body = body - slot.extrude(width + 2).rotate([90, 0, 90]).translate([-1, 0, 0])
    # ---- v2: hollow the wedge into a cable bay, open at the rear ----
    th = math.atan2(tz - fz, ty - fy)                 # backrest angle
    nin = (math.sin(th), -math.cos(th))               # into the body, away from the deck
    oy0, oz0 = fy + BACK_T * nin[0], fz + BACK_T * nin[1]
    k = math.tan(th)
    def off_z(y):                                     # inner face of the backrest plate
        return oz0 + (y - oy0) * k
    y_floor = oy0 + (box_h - oz0) / k                 # where it meets the POD roof
    bay = CrossSection([[(y_floor, box_h), (depth + 1, box_h), (depth + 1, off_z(depth + 1))]])
    bay = bay.extrude(width - 2 * SHELL).rotate([90, 0, 90]).translate([SHELL, 0, 0])
    body = body - bay
    # Ribs under the backrest: one under each column of deck feet and one in
    # the middle, each with a pass-through near the floor for the cable.
    rib_prof = CrossSection([[(y_floor - 1, box_h - 0.5), (depth, box_h - 0.5),
                              (depth, off_z(depth) + 0.5), (y_floor - 1, off_z(y_floor - 1) + 0.5)]])
    for cx_ in RIB_X:
        xc = x0 + cx_ if cx_ is not None else width / 2
        rib = rib_prof.extrude(RIB_T).rotate([90, 0, 90]).translate([xc - RIB_T / 2, 0, 0])
        # Pass-through with a 45-degree front end (no flat ceiling on the rear-face print).
        hy0 = depth - (depth - y_floor) * 0.6
        hole = CrossSection([[(hy0, box_h + 0.01), (depth + 1, box_h + 0.01),
                              (depth + 1, box_h + RIB_HOLE_H), (hy0 + RIB_HOLE_H, box_h + RIB_HOLE_H)]])
        hole = hole.extrude(RIB_T + 2).rotate([90, 0, 90]).translate([xc - RIB_T / 2 - 1, 0, 0])
        body = body + (rib - hole)
    # v5: zip-tie anchors on the cable-bay floor at the rear opening, one between
    # each pair of ribs (replaces the side-wall strap slots, which a strap could
    # not really use). Thread a zip tie or Velcro strap through the tunnel and
    # around the coiled cable.
    rib_xs = sorted([(x0 + c) if c is not None else width / 2 for c in RIB_X])
    for xa in [(a + b) / 2 for a, b in zip(rib_xs, rib_xs[1:])]:
        blk = box(TIE_W, TIE_D, TIE_H).translate([xa - TIE_W / 2, depth - TIE_D, box_h - 0.01])
        # v6: tunnel turned 90 degrees, now running front to back through the
        # block (side to side in v5). Printed on the rear face it is a plain
        # vertical hole, so it needs no bridge.
        tun = box(TIE_SLOT_Y, TIE_D + 2, TIE_SLOT_Z).translate(
            [xa - TIE_SLOT_Y / 2, depth - TIE_D - 1, box_h + 1.5])
        body = body + (blk - tun)

    # Pockets in the backrest for the deck's rubber feet.
    for (fx, fs) in FOOT_POCKETS:
        cyl = Manifold.cylinder(FEET_SINK + 1.0, FOOT_POCKET_D / 2, -1.0, 48)
        cyl = cyl.translate([fx, fs, back_w(fs) - FEET_SINK])
        body = body - deck_frame(cyl, oy, oz)

    # Recesses under the stand for stick-on bumpers (in the solid side walls).
    r = DESK_FOOT_D / 2
    for x in (r + 3, width - r - 3):
        for y in (r + 3, depth - r - 3):
            body = body - Manifold.cylinder(DESK_FOOT_DEPTH + 1, r, -1.0, 48).translate([x, y, -1])

    body = body ^ box(width + 2, depth, 500).translate([-1, 0, -1])   # flat rear face

    # Deck model (for the clearance check and the picture): plate + tapered body.
    def deck_pts():
        p = [(x, s, w) for x in (0, DECK_W) for s in (0, DECK_D) for w in (0, -3)]
        for x in ((DECK_W - UNDER_W) / 2, (DECK_W + UNDER_W) / 2):
            for s in ((DECK_D - UNDER_D) / 2, (DECK_D + UNDER_D) / 2):
                p.append((x, s, back_w(s) + FEET_H - FEET_SINK))
        return p
    deck = deck_frame(Manifold.hull_points(deck_pts()), oy, oz)

    # Fit test: the front of the stand from just under the box top upward,
    # up to the lower third of the backrest.
    cut_y, _ = to_world(30, back_w(30), oy, oz)
    # v3: cut just above the POD pocket (no floating ceiling), and stand it on
    # its flat back cut face so, like the full stand, it needs no supports.
    z_cut = FLOOR + pocket_h
    fit = body ^ box(width + 2, cut_y, 500).translate([-1, -1, z_cut])
    fit = fit.translate([0, 0, -z_cut]).rotate([-90, 0, 0])     # cut face (y = cut_y) onto the bed
    fb = fit.bounding_box()
    fit = fit.translate([-fb[0], -fb[1], -fb[2]])

    info = {"width": width, "depth": depth, "height": body.bounding_box()[5],
            "backrest_angle": math.degrees(math.atan2(tz - fz, ty - fy)),
            "face_angle": FACE_ANGLE, "deck_front_edge_h": to_world(0, 0, oy, oz)[1]}
    return body, deck, fit, info


if __name__ == "__main__":
    body, deck, fit, info = build()
    for k, val in info.items():
        print(f"{k}: {round(val, 1)}")
    print(f"deck/stand overlap: {(body ^ deck).volume():.3f} mm3 (should be 0)")
    # v4: export the stand already standing on its rear face (print orientation),
    # so it lands on the bed the right way in the slicer.
    printed = body.rotate([-90, 0, 0])
    pb = printed.bounding_box()
    printed = printed.translate([-pb[0], -pb[1], -pb[2]])
    for name, m in {f"{PREFIX}.stl": printed, f"{PREFIX}_fittest.stl": fit}.items():
        tm = to_trimesh(m)
        tm.export(name, file_type="stl_ascii")
        lo, hi = tm.bounds
        print(f"{name}: watertight={tm.is_watertight}, {tm.volume / 1000:.1f} cm3, box {np.round(hi - lo, 1)}")
    if os.environ.get("DECK_DEBUG"):
        to_trimesh(deck).export("deck_model.stl")
