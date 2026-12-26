# 3D-printed stand: Stream Deck + Argon POD

A one-piece PLA stand that holds an original 15-key Stream Deck (MK.1, stand removed)
at a 45 degree face angle, with the Raspberry Pi in an
[Argon POD case with the HDMI-USB module](https://argon40.com/products/pod-case-with-hdmi-usb-module)
slid into the base underneath.

![Side cuts](deck_pod_stand_side.png)

## Features

- The deck leans on a ribbed backrest. Its own rubber feet sit in four shallow pockets,
  and a front ledge and lip catch the bottom edge, so no TPU or liner is needed.
- The Stream Deck MK.1 is a wedge (about 21 mm thick at the cable edge, 12 mm at the
  bottom edge). The backrest is set about 6 degrees lower so the face itself lands at 45.
- The Argon POD slides into the base from the back, ports facing out. Small 45 degree
  stops at the open front keep it from sliding through. Vent slots run along both sides.
- Hollow cable bay behind the backrest, open at the back, for the excess USB cable.
  A slot through each side wall takes a Velcro strap or zip tie across the bay.
- Four 13 mm x 1.2 mm recesses underneath for stick-on bumpers.
- Prints with no supports.

Footprint about 124 x 80 mm, 80 mm tall, about 167 cm3 of PLA.

## Files

| File | What it is |
|---|---|
| `deck_pod_stand.stl` | The stand |
| `deck_pod_stand_fittest.stl` | A short front section (ledge, lip, side stops, lower feet pockets) to check the deck fit before the full print |
| `deck_pod_stand.py` | Parametric generator for both STLs |
| `overhangs.py` | Reports surfaces that would need support in a given print orientation |

## Printing

- **Stand:** stand it on its flat rear face (the open end of the POD pocket and cable
  bay on the bed). Supports off. PLA, 4 walls, 20% infill.
- **Fit test:** print it lying on its flat cut face, as exported. Supports off.
- Add stick-on bumpers (1/2 in / 12.7 mm) in the recesses underneath.

## Changing it

Edit the PARAMETERS block in `deck_pod_stand.py`, then:

```
pip install manifold3d trimesh numpy rtree
python deck_pod_stand.py                       # writes both STLs
python overhangs.py deck_pod_stand.stl rear 44 # check for overhangs
```

Useful parameters: `FACE_ANGLE`, `CLEAR` (fit at the ledge, lip and side stops),
`FOOT_POCKETS` (positions of the deck's feet), `BACK_T` and `RIB_X` (backrest stiffness),
`POD_CLEAR` (Argon POD fit).

Dimensions were taken with a ruler, so print the fit test first.
