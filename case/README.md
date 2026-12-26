# 3D-printed stand: Stream Deck + Argon POD

A one-piece PLA stand that holds an original 15-key Stream Deck (MK.1, stand removed)
at a 45 degree face angle, with the Raspberry Pi in an
[Argon POD case with the HDMI-USB module](https://argon40.com/products/pod-case-with-hdmi-usb-module)
slid into the base underneath.

Current version: **v6**.

| Printed v6, front | Printed v6, back |
|---|---|
| ![Printed v6 stand in yellow PLA holding the Stream Deck, front view](stand_photo_front.jpg) | ![Printed v6 stand from behind, with the coiled USB cable in the bay and the Argon POD ports below](stand_photo_back.jpg) |

![Side cuts with the deck in place](deck_pod_stand_side.png)

## Features

- The deck leans on a ribbed backrest. Its own rubber feet sit in four shallow pockets,
  a front ledge and lip catch the bottom edge, and a low cradle wall on each side keeps
  it centred, so no TPU or liner is needed.
- The Stream Deck MK.1 is a wedge (about 21 mm thick at the cable edge, 12 mm at the
  bottom edge). The backrest is set about 6 degrees lower so the face itself lands at 45.
- The Argon POD slides into a closed pocket in the base from the back, ports facing out.
  Vent slots run along both sides.
- Hollow cable bay behind the backrest, open at the back, for the excess USB cable.
  Two zip-tie anchors on the bay floor at the back opening, each with a hole running
  front to back, take a zip tie or a thin Velcro strap (up to about 5 mm wide) around
  the coiled cable.

  ![Looking into the back: cable bay with the two anchors, POD pocket below](deck_pod_stand_back.png)
- Four 13 mm x 1.2 mm recesses underneath for stick-on bumpers.
- Prints with no supports.

Footprint about 124 x 80 mm, 80 mm tall, about 171 cm3 of PLA.

## Files

| File | What it is |
|---|---|
| `deck_pod_stand.stl` | The stand, already in its print orientation |
| `deck_pod_stand_fittest.stl` | A short front section (ledge, lip, side walls, lower feet pockets) to check the deck fit before the full print, already in its print orientation |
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

Useful parameters: `FACE_ANGLE`, `CLEAR` (fit at the ledge, lip and side walls),
`FOOT_POCKETS` (positions of the deck's feet), `BACK_T` and `RIB_X` (backrest stiffness),
`POD_CLEAR` (Argon POD fit).

Dimensions were taken with a ruler, so print the fit test first.

## Changes

### v6

- **Side cradle walls are back, without the slit.** v5 removed the whole side walls, but
  the only problem was a small slit on the outside of each side where the lip's gap over
  the face ran out to the edge. The walls are restored and that slit is filled solid.
- **Zip-tie holes turned 90 degrees.** They now run front to back through each anchor
  instead of side to side. Printed on the rear face they are plain vertical holes.

### v5

- **Removed the side stops** (restored in v6). The notch they seemed to cause was the lip
  slit, fixed in v6.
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
