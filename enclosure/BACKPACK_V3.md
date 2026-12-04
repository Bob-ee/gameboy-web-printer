# Backpack v3: build sheet

A pod 82 x 43 x 30 mm at the top of the Game Boy Color's back, plus a 14 mm wide fin over the USB-C plug on the
link-port edge. The battery lies crosswise over the velcro; the ESP32 stands on edge beside it with its pin rows
straddling the round bar. The pod ends 70 mm down from the top edge, so the hump, the AA door and the part of the
back the fingers hold stay bare. Everything facing the console is cut from the laser scan.

Revised after the engineer's review (`BACKPACK_V3_REVIEW.md`): looser lid fits, deeper hold-down, push-to-open lid
with thumbnail notches, true 8 mm grip bands, 1 k on GPIO 19, longer plug bay, more air under the skirt.

Pictures: `backpack3-hero-clean.png`, `backpack3-hero-link.png`, `backpack3-back.png`, `backpack3-profile.png`,
`backpack3-exploded.png`, `backpack3-thickness.png`, `backpack3-wiring.png`, `backpack3-print.png`.
Model and checks: `.venv/bin/python enclosure/backpack_v3.py` (about 100 s; `NOIMG=1` skips the pictures, 15 s).

## Before you print: four checks, in this order

### 1. Bench-test the pigtail (no printing)

The whole design depends on the battery switching its USB-C output on for a bare cable with one resistor, and
staying on.

1. Take a **USB-C to USB-C** cable. A USB-A to C cable will not do: it has no CC wire. Cut it about 10 cm from one
   plug and strip 25 mm of jacket. Expect red (VBUS), black (GND), often a bare shield, and two to five thin wires.
   Colours are not standard.
2. GND is the wire that beeps to the plug's metal shell.
3. Plug the cut cable into the battery. With no resistor the battery should stay off (0 V between any wire and GND).
   If one wire already shows 5 V, that is VBUS and this battery does not need the resistor.
4. Hold a 5.1 k resistor (two 10 k in parallel is fine) between GND and each thin wire in turn. With the right one
   (CC), 5 V appears on VBUS within a second. A full-featured cable can have a second look-alike wire (VCONN) that does
   nothing: keep trying the others. If none works, turn the plug over in the battery and repeat (most cables wire
   only one CC pin).
5. Solder 5.1 k from CC to GND, VBUS to the ESP32's 5V/VIN pin, GND to GND. The board should boot.
6. **Voltage under load:** with the real firmware connected to wifi, measure the 5V pin. It must read 4.6 V or more.
7. **Idle run:** leave it running the real firmware, idle, for at least 2 hours, then send a picture from the Game
   Boy. This catches a battery that switches off when the load is small (the firmware only pings every 20 s).
8. **Wake-up:** unplug the pigtail, wait until the battery has gone to sleep (its lights out), plug it back in.
   It must come back on without pressing the battery's button.
9. Optional, for flashing with the battery connected: put a Schottky diode (1N5817 or SS14, stripe towards the
   ESP32) in the VBUS wire, then repeat step 6. If the 5V pin now reads under 4.6 V, take the diode out again and
   pull the battery plug before flashing instead.

If it fails: no 5 V at all with 5.1 k on every wire, both ways up, means this battery needs a real USB-C device and
the fin would have to be redesigned for a second plug: stop. Cuts out after a while (step 7): add a 100 ohm 1 W
resistor from 5 V to GND (50 mA of extra load) and say so, because no room is set aside for it. Does not wake
(step 8): the battery's button would have to be pressed after every swap; it is reachable, but say so.

### 2. Measure the plug

On the cable you cut: from the face that meets the socket to the end of the strain-relief boot. The model assumes
`PLUG_L = 30.0` (top of `backpack_v3.py`) plus 6 mm for the wires to turn back. If yours is longer, set `PLUG_L` and
run the script again: the fin grows by the same amount. If it is much shorter you may shorten it the same way.
While you are there, look at the battery:

- Which way round is its USB-C port: long side round the battery (expected) or along it? Either fits. Along it,
  the plug stands about 1 mm past the end of the bar.
- Is there bare metal on the end opposite the port? That end shows through the 16 mm push-out hole. If so, set
  `PUSH_D = 8` and push with a pen.

### 3. Check the board against the lid

Measure on the ESP32, from the end with the USB connector: centre of BOOT and EN (distance from that end, and
either side of the centre line), where the LED is, and from the pin tips to the centre of the USB shell. The model
assumes buttons 4.5 mm in and 8.0 mm either side (slots are 3 x 5 mm), LED grille centred 14.5 mm in, USB centre
10.95 mm above the pin tips (opening has 0.85 mm to spare either way). Constants: `BTN_FROM_USB_END`, `BTN_OFF`,
`LED_FROM_USB_END`, `USB_YR`. Also check nothing on the underside between the pin rows is taller than 4.5 mm, and
what sits 6 to 9 mm from the USB end on the top side (a lid pad presses there).

### 4. Print `backpack3-feel-test.stl` and hold it on the console

One piece, hollow, real underside, with a 3 mm block where the velcro goes. It needs the same support as the lid
(below). Check, with the link cable plugged into the console:

- index fingers against the lid face and its cove; the fin under the left hand
- it sits level on the flat zone; you can feel the two 1.9 mm overhangs to centre it
- link plug goes in under the end of the pack; volume wheel and power switch are usable
- a Game Boy Camera goes in and out, and a thumb gets behind a cartridge
- the AA door comes out (it can tilt 19 degrees before touching the fin; the door surface is an estimate)

Two cheap test cuts once the body STL is final: in the slicer, cut the body at Z = 53 mm and print the top 29 mm to
try the battery in the grip band; cut body and lid at the same height and print a 15 mm slice of each to try the lid
fit and snap.

## Parts

| Part | Notes |
|---|---|
| `stl/backpack3-body.stl` | 24 g. Bar, velcro face, contoured floor, board pocket |
| `stl/backpack3-lid.stl` | 9 g. Roof, face, toe and the fin over the plug |
| Ryobi USB Lithium FVB02 | 77.9 x 24.5 mm; USB-C port on the side wall, 4.4 mm from the top end |
| NodeMCU ESP-32S (USB-C) | 48.4 x 25.9, 12.8 high with pins |
| USB-C to USB-C cable, cut | about 10 cm with one plug |
| Game Boy link cable, cut | about 12 cm with one plug |
| Resistors (six) | 5.1 k (or 2 x 10 k in parallel), 2 x 10 k, 2 x 20 k (or 2 x 10 k in series each), 1 k |
| Schottky diode, optional | 1N5817 or SS14, see bench test step 9 |
| Velcro | up to 63 x 31 mm; mated thickness about 3 mm, not under 2 mm |
| Small zip tie | on the link cable inside, as a pull stop |
| Heat-shrink | over the splice, and one piece over the plug's boot and its three wires |
| Foam dots, 1 mm, two | on the lid's two pads, so the board cannot rattle |

No screws, no glue.

## Printing

Bambu, 0.4 mm nozzle, 0.2 mm layers, PLA or PETG, 3 walls, 15 % infill. Load the STLs as they are; do not rotate or
mirror them. Seam: aligned, and painted onto the edge that faces the console. On the body keep it out of the bore:
a seam ridge there uses up the battery's clearance.

| Part | Stands on | Supports | What the script's print check reports |
|---|---|---|---|
| Body | power-switch end | none | 922 mm2 first layer; 40 mm2 unsupported: 26 bridged (13 mm at most), 14 is the 1.4 mm ledge round the USB counterbore, 0.9 mm above the bed, which prints as it is |
| Lid | link-port end, fin on the bed | **required** | 170 mm2 first layer; 364 mm2 slab with nothing under it at 12.7 mm (the fin's inboard wall); the rest is 9 mm grille bridges |
| Feel test | as the lid | **required** | the same 364 mm2 slab; plus internal bridges up to 25 mm that need nothing |

Supports for the lid and the feel test: **only under the fin's inboard wall.** In Bambu Studio use support painting
(manual), paint the underside of that wall (the flat face 12.7 mm up, inside the open plug bay), type "normal",
on build plate only. Do not use automatic supports: they would also fill the feel test's hollow and put a 30 mm
tower under the lid's ridge. The support is a block about 14 x 21 x 12 mm standing on the bed inside the plug bay
and breaks out sideways. The scar is on the inside face of the fin wall, facing the plug: out of sight, and 0.6 mm
clear of the plug. No outside surface carries support. Lid also needs a 5 mm brim (80 mm tall on 170 mm2).

Smallest features: snap bead 0.55 mm high, hold-down ridge 0.7 mm in a 1.1 mm groove, debossed pixels
0.9 x 1.0 x 0.4 mm (on an upright wall they will read as texture as much as text). Walls are 1.2 mm or more except
the deliberate spots the script lists.

## Assembly

1. Wire up on the bench following `backpack3-wiring.png`. Put the 1 k close to the board. Keep the wires between
   the splice and the board 30-40 mm long. Solder to the pins on the underside of the board, on the inner faces of
   the two pin rows. Dupont connectors do not fit.
2. Thread the link cable's cut end through the slot at the link-port end of the body (between the bar's foot and
   the sill) before soldering it. Put the zip tie on it just inside, then press the cable down into the narrow
   3.6 mm mouth of the slot.
3. Before closing up, hold the board against the battery and check the wifi signal: the antenna end sits 8 mm from
   the cell.
4. Stand the ESP32 in the pocket: pins towards the bar, USB connector into the opening in the end wall, component
   side facing you. It rests on its pin tips, as in the tested tray.
5. Fold the splice into the bay beside the board.
6. Slide the battery in from the link-port end, port end last, until it stops. Turn it until the port looks straight
   down the console through the slot in the bar. Push the plug in; lay its wires forward beside the plug into the bay.
7. Lid: lower it on from behind about 2 mm towards the bottom of the console, then push it towards the bar until it
   clicks. **To open:** put both thumbnails in the two notches at the seam and push the lid's edge 2 mm down the
   console; lift it off. This works with the pack on the console and the plug in.
8. Velcro on the flat face under the bar, the other half on the console's flat zone below the cartridge slot. Note
   that part of that zone is the console's label; adhesive velcro will take it off if ever removed. Centre the pack
   by feeling the two side overhangs before pressing it down.

Charging: lid off, pull the plug, push the battery out through the hole in the power-switch end. (The plug cannot
be pulled with the lid on.)

Re-flashing: the ESP32's USB-C port is open at the power-switch end, with a counterbore so the plug seats. BOOT and
EN are behind the two slots (toothpick). Pull the battery plug first unless the diode from bench test step 9 is in.

## What changed from the tested ESP32 tray

The tested tray was a 49.0 x 26.5 x 13.2 mm box, board resting on its pin tips. Here the same 49.0 x 26.5 opening
stands on edge. Under each pin row there is a 3.65 mm wide channel with its floor where the tray's floor was;
between the rows the round bar rises 3.8 mm above the pin-tip plane, leaving 4.7 mm under the board where the tray
had 8.5 mm. The lid has two 0.7 mm pads that bring the depth back to 13.2 mm (0.4 mm of play: hence the foam dots).
The far end stop is a small rib on the lid.

## Numbers (from the script)

- Pack 81.7 wide (1.9 mm past each side of the console), pod y 27.2 to 70.3, fin to 90.8, 29.3 high above the velcro
  face. Console + pack 54.9 mm at most (v1 57.1 to y 127.6; v2 54.3, 57.8 on the link side, to y 100.5). Average
  over y 27.5-127.6: v1 57.1, v2 39.8 (45.6 link side), v3 36.3; bare console 23.8.
- Underside outside the velcro face: 1.85 mm of air at the tightest, median 2.0, on 3 mm velcro (0.85 on 2 mm).
  Over the link port the skirt goes only 0.5 mm below the flat back.
- Lid fits: 0.20 mm per side on the ridge in its groove, 0.15 on the roof seat and bead, 0.15 nowhere less.
- Lid retention, beam estimate, treat as +-50 %: the foot leaves its groove only if the face bows out 1.25 mm,
  about 18 N at the toe in PLA (11 N PETG). The bead lifts the lid's edge 0.40 mm: about 22-35 N of push to open
  in PLA (14-21 N PETG), 13-19 N to close.
- Battery bore: 16.0 mm at the tested 24.8 mm, in two 8.0 mm bands (measured on the mesh), 25.2 elsewhere.
- Velcro face 1922 mm2; centre of mass (145 g, masses assumed) 12.3 mm inside its lower edge.
- AA door: pod ends 2.7 mm above it; the fin's inboard wall crosses a 3.5 mm strip of its link-side edge, at least
  6.2 mm above it.

## Not verified

- **Battery powers a bare pigtail, stays on at idle, wakes by itself.** Bench test.
- **Plug length, port orientation, board positions.** Checks 2 and 3. Until the port's orientation is known the fin
  has no outer wall, so the plug's side and its wires show on the link side: cover them with one piece of
  heat-shrink.
- **Comfort.** Numbers and renders only. The pod is as thick as v2's bar and 12 mm longer down the back; the bet is
  that bare console below it is worth more than a low shelf.
- **Lid forces.** Calculated, not printed. The foot is the weaker hold (11-18 N). Too tight to push open: scrape
  the bead. Too loose: tape along the bead. If the foot lets go in use, the next step is a screw through the toe.
- **Battery grip** in a 78 mm tube (the test was an 8 mm ring), and the battery's diameter along its length.
- **AA door removal**, link plug under the pack's end (plug body assumed 3 mm proud of the port's surround), wheel
  and switch access: feel test.
- **Link-cable pinch**: assumes a 4.0 mm cable. Measure it; `LINK_PINCH` sets the mouth.
- **Wifi range** next to the battery. **Velcro** under prying: it holds the weight with a large margin but peels
  with about 13 N pulling back on the toe.
- Handedness is checked in the script and was confirmed independently by the reviewer; not yet against a print.
- The link plug and its cable loop still stick out of the console's side: that is the Game Boy's connector.
