"""List surfaces that need support, for a given print orientation.

usage: python overhangs.py model.stl [rear|base]
  rear = standing on the rear face (world +Y face on the bed, build direction -Y)
  base = flat on its base (world -Z face on the bed, build direction +Z)
Reports faces pointing down more than 45 deg from vertical, grouped into patches.
"""
import sys
import numpy as np
import trimesh

m = trimesh.load(sys.argv[1])
mode = sys.argv[2] if len(sys.argv) > 2 else "rear"
up = np.array([0, -1, 0]) if mode == "rear" else np.array([0, 0, 1])
lo, hi = m.bounds
bed = hi[1] if mode == "rear" else lo[2]
coord = (lambda c: c[:, 1]) if mode == "rear" else (lambda c: c[:, 2])

dots = m.face_normals @ up
cent = m.triangles_center
on_bed = np.abs(coord(cent) - bed) < 0.05
bad = (dots < -np.cos(np.radians(float(sys.argv[3]) if len(sys.argv) > 3 else 45))) & ~on_bed
idx = np.nonzero(bad)[0]
print(f"{mode}: {len(idx)} overhang faces, {m.area_faces[idx].sum():.0f} mm2")
if len(idx):
    sub = m.submesh([idx], append=True)
    for part in sorted(sub.split(only_watertight=False), key=lambda p: -p.area)[:12]:
        b = part.bounds.round(1)
        print(f"  {part.area:7.0f} mm2  x {b[0][0]}..{b[1][0]}  y {b[0][1]}..{b[1][1]}  z {b[0][2]}..{b[1][2]}")
