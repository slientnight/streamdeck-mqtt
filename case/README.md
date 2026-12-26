# 3D-printed stand: Stream Deck + Argon POD

A one-piece PLA stand that holds an original 15-key Stream Deck (MK.1, stand removed)
at a 45 degree face angle, with the Raspberry Pi in an
[Argon POD case with the HDMI-USB module](https://argon40.com/products/pod-case-with-hdmi-usb-module)
slid into the base underneath.

Current version: **v5**.

![Side cuts with the deck in place](deck_pod_stand_side.png)

## Features

- The deck leans on a ribbed backrest. Its own rubber feet sit in four shallow pockets,
  which also stop it sliding sideways, and a front ledge and lip catch the bottom edge,
  so no TPU or liner is needed.
- The Stream Deck MK.1 is a wedge (about 21 mm thick at the cable edge, 12 mm at the
  bottom edge). The backrest is set about 6 degrees lower so the face itself lands at 45.
- The Argon POD slides into a closed pocket in the base from the back, ports facing out.
  Vent slots run along both sides.
- Hollow cable bay behind the backrest, open at the back, for the excess USB cable.
  Two zip-tie anchors on the bay floor at the back opening take a zip tie or a thin
  Velcro strap (up to about 5 mm wide) around the coiled cable.

  ![Looking into the back: cable bay with the two anchors, POD pocket below](deck_pod_stand_back.png)
- Four 13 mm x 1.2 mm recesses underneath for stick-on bumpers.
- Prints with no supports.

Footprint about 124 x 80 mm, 80 mm tall, about 171 cm3 of PLA.

## Files

| File | What it is |
|---|---|
| `deck_pod_stand.stl` | The stand, already in its print orientation |
| `deck_pod_stand_fittest.stl` | A short front section (ledge, lip, lower feet pockets) to check the deck fit before the full print, already in its print orientation |
| `deck_pod_stand.py` | Parametric generator for both STLs |
| `overhangs.py` | Reports surfaces that would need support in a given print orientation |

## Printing

- **Load both STLs as they are.** Do not rotate or lay them on a face. The stand comes in
  standing on its rear face (the open end of the POD pocket and cable bay on the bed),
  which is the orientation that needs no support.

  ![The stand as it sits on the bed](deck_pod_stand_print.png)

- Supports off. PLA, 4 walls, 20% infill. Add a 5 mm brim, since the stand is 80 mm tall
  on a narrow footprint.
- The only bridge is the closed front end of the POD pocket at the top of the print,
  22 mm across, which prints cleanly without support.
- Add stick-on bumpers (1/2 in / 12.7 mm) in the recesses underneath.

## Changing it

Edit the PARAMETERS block in `deck_pod_stand.py`, then:

```
pip install manifold3d trimesh numpy rtree
python deck_pod_stand.py                       # writes both STLs, in print orientation
python overhangs.py deck_pod_stand.stl base 44 # check the file as it loads for overhangs
```

Useful parameters: `FACE_ANGLE`, `CLEAR` (fit at the ledge and lip),
`FOOT_POCKETS` (positions of the deck's feet), `BACK_T` and `RIB_X` (backrest stiffness),
`POD_CLEAR` (Argon POD fit).

Dimensions were taken with a ruler, so print the fit test first.

## Changes

### v5

- **Removed the side stops.** The 25 mm fins beside the deck left a notch at the top of
  the stand and did nothing useful, since the feet pockets already hold the deck in place.
- **Replaced the side-wall strap slots with zip-tie anchors.** A strap through the side
  wall could not reach around a cable coiled in the bay. The two anchors sit on the bay
  floor at the back opening, where the cable is.

### v4

- **Fixed: supports under the deck surface.** Earlier STLs were saved lying flat on the
  base, so slicers loaded them that way. Flat, the underside of the backrest inside the
  cable bay and the roof of the POD pocket both need support (about 12,500 mm2). The STLs
  are now exported already standing on the rear face, where neither needs support.
- **Fixed: open front.** v3 opened the front of the POD pocket to avoid a bridge. That was
  aimed at the wrong problem and left the POD exposed. The front is closed again; printed
  on the rear face it is only a 22 mm bridge.
- Kept from v3: vent slots, rib cable holes and strap slots have 45 degree pointed ends,
  so nothing else needs bridging.

### v3

- Pointed vent slots, rib cable holes and strap slots. POD pocket opened at the front
  (reverted in v4).
