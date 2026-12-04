# Backpack v3: independent design review

Reviewed 2026-12-03 from the exported STLs (`stl/backpack3-*.stl`), the height map and the script. Nothing existing was
modified. `backpack_v3.py` was run once with `NOIMG=1`; the three STLs and `backpack3-placement.json` have the same SHA-1
before and after (body `888863fe…`, lid `38730a30…`, feel test `be28b7fe…`, placement `cfe9da1e…`). Review scripts,
their output and section images are in `enclosure/review/`.

Frame used below is the designer's: x across (+x = link-port side), y down from the console's top edge, z out of the back,
z = 0 at the velcro face.

## Verdict: fix first

The layout is sound and the body is a good part: it fits the scan, it is the right way round, and it prints without
supports. Do not print the lid or the feel test as the build sheet says. Both contain a 385 mm2 wall that starts in
mid-air and will fail without supports, and the feel test is the first thing the owner is told to print. Beyond that, the
lid is the weak half of the design: its mating clearances are 0.05 mm (it will not close as printed), its foot is held by
0.55 mm of engagement and lets go at about 5 N, and there is no way to get a fingernail into it to open it, which has to
be done for every charge. The battery's entry grip is 21 mm long, not the 8 mm that was tested and that the build sheet
claims. One resistor is missing from the link wiring. All of this is a few constants and a few lines in the script, not a
rethink. Fix the BLOCKER and the six MAJOR items, re-run, then print the feel test (with supports) and the cut-down
battery sleeve listed under "Cannot be known" before the real parts.

## Findings

| # | Severity | Finding | Evidence | Fix |
|---|---|---|---|---|
| 1 | BLOCKER | **Lid and feel test cannot print "no supports".** The fin's inner wall (x 26.95..28.55) is a horizontal slab 12.3 mm above the bed, held on two adjacent edges only (fin roof and fin end wall). The build sheet calls it "one internal bridge, 16 x 20 mm". It is not a bridge: the lid face is cut away under it, so the corner nearest the pod is a 20 mm cantilever. | `review/printcheck_output.txt`: lid layer 12.3 mm, 385 mm2 with nothing under it, 37 % bridgeable in the best direction, about 242 mm2 true cantilever; feel test the same (387 / 241 mm2). Picture: `review/P1_lid_fin_wall_unsupported.png`. The designer's own print check reports "397 mm2 at height 12" and passes it. | No CAD: print lid and feel test with supports, build plate only, threshold 30 degrees; the support is a 12 mm block inside the open plug bay and breaks out easily. Because a supported face is rough, open the plug's side clearance from 0.2 to 0.6 mm (`SOCK_X0 = PORT_X - PLUG_ENV/2 - 0.6`). Correct the build sheet. |
| 2 | MAJOR | **Lid will not close as printed: 0.05 mm clearances.** The hold-down ridge is 0.67..0.70 mm thick in a 0.80 mm groove (0.05 and 0.085 mm per side), and the roof underside sits 0.05 mm above the body. A 0.8 mm slot printed with a 0.4 mm nozzle normally closes by 0.1..0.2 mm. | `review/zoom.py` probes at x = 0: ridge z 0.635..1.30 in groove z 0.55..1.35; roof underside z 27.70 over body top z 27.65. Pictures `review/Z2_foot_x0.png`, `review/Z1_snap_x0.png`. Everything else between lid and body is 0.15 mm or more. | Groove 1.00 wide (`HGROOVE` z 0.45..1.45), ridge unchanged: 0.15 per side. Drop the body top and the bead base from `_zr - 0.05` to `_zr - 0.15` (both `LREG_BODY` and `BUMP`), keeping the 0.45 mm catch overlap. |
| 3 | MAJOR | **The lid's foot is barely held.** The ridge enters the groove by 0.55 mm and nothing stops the foot moving down the console (+y) except the bending stiffness of the lid itself. Pushing the lower face outward 0.55 mm takes about 5 N in PLA, 3 N in PETG. The wiring stuffed in the bay, a drop with the board resting on the lid, or a finger hooked under the toe will open it. The script's "cannot shift 0.5 mm" check is a rigid-body test and cannot see this. | Engagement: ridge tip y 64.40, body front y 64.95 (`zoom.py`). Stiffness: L-frame pinned at the nose, face 27 mm, roof 16 mm, t 1.6, width 79 mm: k = 3EI / (L2^2 (L1 + L2)) = 8.5 N/mm with E = 3.3 GPa; x 0.55 mm = 4.7 N. | `HINGE_D` 0.8 to 1.6, `LID_TRAVEL` 1.0 to 2.0 (lengthen the bead's 30 degree ramp by the same 1 mm), `FACE_T` 1.6 to 2.2. Result about 22 N/mm x 1.35 mm = 30 N. If that is still not trusted: one M2 x 6 self-tapping screw through the toe into the curb at x = -15. |
| 4 | MAJOR | **No way to open the lid by hand.** The instruction is "lift the upper edge at the seam with a fingernail". The seam is 0.25 mm wide and flush on both sides, the catch face is 70 degrees (self-locking: it will not cam open by pushing), and the nose has to rise 0.45 mm against about 13 N. The lid comes off for every charge. A knife will be used and the edge will be chewed up. | Seam: body ends y 48.25, lid starts y 48.50, both tops at z 29.30. Catch: nose bottom z 27.70, bead top z 28.15. Force: same frame as #3 loaded at the nose, 28.5 N/mm x 0.45 mm. Stress in the roof is trivial (about 6 MPa, 0.2 % strain, in-plane with the layers), so fatigue is not a concern in either material. Picture `review/Z1_snap_x0.png`. | Either add two thumbnail notches in the body's top edge at the seam (8 long in x, 1.5 in y, 1.2 deep, at x = -15 and x = +15), or make it a push-to-open detent: catch face 45 degrees and `BEAD_H` 0.35, which opens with roughly 13 N of thumb push down the console. Prefer the detent; fingers in use push the lid closed, not open. |
| 5 | MAJOR | **Battery entry grip is 21.2 mm, not 8 mm.** Build sheet and script comment say "two 8 mm bands". The far band is 8.0 mm. The relief stops at x 19.65 and the 24.8 mm bore then runs to the open end: 21.2 mm (12.3 mm of it slotted for the plug). Total grip 29 mm against the 8 mm ring that was tested, on a battery that sits 1.2 mm below the rim and can only be pushed out with a fingertip through a 16 mm hole. | `review/misc.py`: free radius 12.4 at x -38..-30.5, 12.6 at x -29.5..+19, 12.4 at x +20.5, +27, +30, +40. The script's assertion only tests that material exists in x 19.65..27.65, so it passes. | Add `tube(BAT_X1 - 1.5 * GRIP, XE + 1, R_BORE + BORE_EASE / 2)` to the body cuts: two true 8 mm bands, 16 mm in all. Put the seam outside the bore (paint it on the console-side edge); a seam ridge of 0.15 mm uses the whole radial clearance. |
| 6 | MAJOR | **GPIO 19 drives the Game Boy's serial-in with no series resistor.** Cable colours are not standard and the project README's own fault-finding step is "swap the two data wires". Swapped, a 3.3 V push-pull output is tied straight to the Game Boy's 5 V push-pull output: above the ESP32 pin's absolute maximum and a driver fight on the console. | `backpack3-wiring.png` and `firmware-gb/src/config.h` ("direct, 3.3 V"). The printer-side wiring in README already uses 1 k on its outputs. | 1 k in series with GPIO 19, at the board. Costs nothing electrically at 8 kHz. Add it to the diagram, parts list (now six resistors) and config.h comment. |
| 7 | MAJOR | **Bench test would pass a setup that fails at the party, and can fail for the wrong reason.** (a) It says "cut a spare USB-C cable". A USB-A to C cable has no CC wire at all (the pull-up is inside the plug), so step 4 can never work; it must be a C-to-C cable. (b) 15 minutes after boot does not test the real idle state. The firmware sits waiting with a ping every 20 s; average current may fall below a power bank's keep-alive threshold much later than boot. (c) It does not test waking the battery after it has switched off. | BACKPACK_V3.md section 1; `config.h` `PING_INTERVAL_MS 20000`. | State "C-to-C cable". Run the final firmware idle for at least 2 hours on the pigtail, then print a picture. Unplug and replug after the battery has gone to sleep and confirm it wakes without a button press. Measure the 5V pin during wifi activity: 4.6 V or more. |
| 8 | MAJOR | **Plug bay length is on the limit and not checked against a real plug.** From the battery's skin to the fin's end wall is 33.0 mm. The model allows 29.8 mm for plug body plus strain relief and 3 mm for three wires to turn 180 degrees. Many USB-C plugs are 28..35 mm outside the socket, and wires cannot leave a strain relief and reverse in 3 mm unless the boot is cut back. | Fin end wall inner face y 86.35 (`misc.py`), battery skin y 53.35, `PLUG_L` 30, `YR_SOCK_END` +3. | Measure the plug from the socket face to the end of the boot before printing. Set `PLUG_L` to that and the turn allowance to 6 mm. Each mm costs 1 mm of fin. A plug over about 27 mm needs the longer fin. |
| 9 | MINOR | USB opening for flashing has no real margin. The stand-in board is 12.8 high, but the same model puts a 3.2 mm USB-C shell on an 8.5 + 1.6 mm stack (13.3). If the owner's 12.8 is right the connector is about 0.5 mm nearer the bar than assumed and the 4.4 mm slot has 0.1 mm left, in the first 1.8 mm of the print where elephant's foot narrows it. The connector is also recessed 0.2..0.8 mm behind a wall the plug's overmould cannot enter. | Slot y 60.7..65.1, z 9.15..19.75 at x -39.3 (`review/S_x-39.30.png`); `USB_YR`, `BOARD_H`, `PIN_LEN` in the script. | `USB_SLOT = (10.6, 5.6)`. Add a 13 x 7.5 mm counterbore 0.8 deep on the outside so the plug seats fully. |
| 10 | MINOR | Plug and its wires are exposed on the link side and underneath, hanging from the battery's socket, where the left hand is. The fin is a roof, an inner wall and an end wall only. | `review/P_z14.45.png`, `review/S_x+35.25.png`, designer's `backpack3-hero-link.png`. | Once the port's orientation is known: if its long side runs round the battery (plug 8 mm along x, ends at x 39.25), add an outer wall x 39.45..40.85 to the fin. It lies on the bed, improves adhesion, and the lid still lifts off. |
| 11 | MINOR | Link cable strain relief is a zip tie pulled against a 45 degree ramp, in an open-topped 4.8 mm slot with 2.75 mm of slack under the plug. A pull rides the tie up the ramp into the plug; a push feeds cable into the bay. | Slot y 51.2..56.0, z 1.2..6.6 at the +x end; plug underside z 7.95 (`review/S_x+39.90.png`, `review/P_z03.60.png`). | Narrow the last 3 mm of the slot to cable diameter minus 0.4 mm (measure the cable; 3.6 for a 4.0 mm cable) so it is pinched when pressed in. Keep the zip tie. |
| 12 | MINOR | Skirt clearance is tuned to exactly 3 mm of velcro. Independent result: minimum gap 1.35 mm on 3 mm, 0.35 on 2 mm, contact below 1.65 mm. Stuck on 2 mm sideways or 2 degrees crooked, the gap is 0.05 mm even on 3 mm velcro. | `review/fit2.py` output; map `review/F1_gapmap.png`. | `CLEAR` 1.3 to 1.8, `CLEAR_DOOR` 1.8 to 2.3. Invisible in use. Centre the pack by feeling the two 1.9 mm side overhangs before pressing it down. |
| 13 | MINOR | Skirt wraps 2.5 mm below the flat back and 1.9 mm beyond the console's edge directly over the link port (y 27.2..38.5). The scan shows the port surround at -5.3 mm, so there is 2.8 mm to the surround; a plug overmould is bigger than the socket. The stand-in plug top is at -7.0, lower than the surround it has to cover, so that check proves nothing. Same overhang sits 6 mm above the volume wheel and the power switch: usable, slightly hooded. | `review/misc.py` "link port" table; `hm.py` rows y 30..36 against y 41. | In `contour()`, limit the wrap to 0.5 mm for x > 36 and y < 40. Check wheel, switch and plug with the feel test. |
| 14 | MINOR | Edges where fingers go. Roof/face corner is a true 3 mm radius. But the toe ends in a 1.4 mm square face with two 90 degree corners and a 1.3 mm slot under it, across the full width at y 69.7, exactly where the pod meets bare console. The +x rims are broken by only 0.35 mm. The bar ends' lower corners (z -5.5, 1.9 mm outside the console) are square. | Toe outline from `review/clear.py`: (69.70, 1.65) to (69.70, 0.27). +x rim: (40.00, 29.30) to (40.85, 28.95). Picture `review/Z2_foot_x0.png`. | 0.8 mm radius on both toe corners; `END_R1` 1.2 to 2.5 (wall there is 1.5, so cap at what leaves 0.8); 1.5 mm chamfer on the skirt's outer lower edge at both ends. |
| 15 | MINOR | Board can rattle 0.4 mm front to back (pads at 13.2 mm, board 12.8), and the pad near the USB end (x -32.55..-29.55, 18 mm wide) lands on whatever parts are 6..9 mm from the board's USB end. | Pad faces y 64.40, lid face y 65.10 (`review/misc` probe); pocket is 49.0 x 26.5 as tested. | Leave the pads; put a 1 mm foam dot on each. Check the pad against the real board. |
| 16 | MINOR | BOOT/EN holes are 2.8 mm at +-8.5 mm from the centre line. On a 25.9 mm board with pin rows at +-11.4 and a 9 mm USB-C shell, the buttons have only 5.9 mm to live in and are more likely near +-7.5. Confidence without the board: within about 1.5 mm, which is half the hole. The LED grille (14 x 9 mm) is tolerant. | `BTN_OFF`, `BTN_HOLE`; hole and grille positions in `review/P_z14.45.png`. | Make each hole a 3 x 5 mm slot (long axis along z) until measured. Note that README says this board needs BOOT held to flash, and the build sheet says pull the battery plug first, so flashing is a lid-off job anyway. |
| 17 | MINOR | Flashing with the battery plugged in joins two 5 V sources unless the board has a series diode. | Build sheet "Re-flashing". | Put a Schottky (1N5817 or SS14) in the pigtail's VBUS wire. 0.3 V drop leaves the regulator plenty. Then it does not matter. |
| 18 | MINOR | The 16 mm push-out hole exposes the battery's bottom end on the outside of the pack. If that end carries the tool contacts, they are open to keys and coins. | `review/S_x-39.30.png`. | Look at the battery. If there is bare metal there, reduce `PUSH_D` to 8 and push with a pen. |
| 19 | MINOR | Velcro holds the weight with a large margin but is soft against prying. Assumptions: generic hook and loop, 4 N/cm2 in tension, 1.5 N/cm peel, pad 62.5 x 31 mm (19.4 cm2), 145 g. Weight alone: 0.07 N/cm2 in shear, 0.3 N/cm2 at the pad edge from its moment. Peel starts at the pad edge with about 13 N pulling back on the toe, 8 N on the fin tip, 13 N sideways on the roof along y, 26 N along x. A 50 g knock (71 N) is at the limit. | Edge stress = F/A + 6 F e / (b h^2), e = 26 mm (toe) or 45 mm (fin tip). | Acceptable. If it feels loose in the hand, a low-profile reclosable fastener of the same mated thickness is several times stiffer; check its thickness against #12 first. |
| 20 | MINOR | 43 % of the velcro face (843 mm2) is over the console's label recesses, 0.2..0.3 mm low; adhesive velcro there goes onto the serial label and will take it off if ever removed. Mechanically harmless. | `review/misc.py` pad statistics. | Owner's decision. |
| 21 | MINOR | The wifi antenna end of the board sits about 8 mm from the battery's cell, PCB between them. Range may suffer. | Board x -38.75..+9.65, pins towards the bar (`review/S_x+00.00.png`). | Check signal strength with the board held against the battery before closing up. |

## Answers to the six questions

**1. Will it print?** Body: yes, as exported, no supports. My layer-by-layer check finds no unsupported area at all
(0.2 mm layers, 0.3 mm overhang allowance); first layer 1014 mm2; nothing thinner than two perimeters. Lid: not without
supports (#1). Its other overhangs are fine: five 8.7 mm grille bridges, two 0.7 mm pad ends, a 45 degree stop rib. Lid
first layer is 173 mm2 under an 80 mm tall L-section, so the 5 mm brim is needed. Smallest features are the 0.67 mm
ridge and 0.5 mm bead; both print as single lines and their sharp profiles will come out rounded, which is why #2 and #3
matter. Debossed pixels (0.9 x 1.0 x 0.4) sit on a vertical wall and will read as texture more than text. Seam: keep it
out of the bore and off the lid's roof and face; the edge facing the console is right for both parts.

**2. Will it assemble and work?** Board: pocket is 49.0 x 26.5 x 13.2 in the mesh, same as the tested tray. Pin tips sit
on two flat ledges; the bar is 1.5 mm clear of the pins' inner faces and widens quickly, so soldering wires to the inner
faces is workable. Dupont connectors will not fit; solder only. Nothing conductive is near the pins. The board is
captive in x (end wall and a 1.45 mm stop rib on the lid) and z, loose 0.4 mm in y (#15). Battery: see #5; it stops on a
2.6 mm cap, is turned by sliding the port in along the slot, and comes out by fingertip through the hole. Anti-rotation
is the plug in a 13.4 mm slot: 0.2 mm per side if the plug's 13 mm is across the slot, 2.7 mm loose otherwise. Lid: see
#2, #3, #4. Strain relief: #11. LED/buttons: #16. Flashing: USB opening at the power-switch end, #9 and #17.

**3. Does it fit the console?** Yes at nominal. My own placement on the height map: footprint 3709 mm2, velcro face
1938 mm2 (x +-31.25, y 27.25..58.25) entirely on the flat zone, no interference anywhere, minimum gap outside the pad
1.35 mm on 3 mm velcro at (x -28.1, y 59.1). These agree with the script. Handedness is correct, proved without the
designer's matrices: (a) the raw lid STL drawn with a right-handed camera from outside its roof reads "PARTY PRINT"
left to right with the fin on the right, pointing down (`review/R01_raw_lid_from_outside_roof.png`), and looking at the
back of a Game Boy Color the link port is on the right; (b) on the raw body STL, open bore end = +Z, pocket-to-bar =
+X, velcro face normal = -Y, and Z x X = +Y, a right-handed set; (c) the scan has two side openings on +x (link, volume)
and one on -x (power), as the real console does. Cartridge: pack starts 0.7 mm below the keep-out line, a 32 mm wall
behind the cartridge well; a Game Boy Camera clears it, getting a thumb behind a cartridge is for the feel test. AA
door: pod ends 3.3 mm above it; the fin overlaps a 3 x 15 mm strip of the door's edge with 2.44 mm of air, so the door
can tilt 9.5 degrees (7.6 if the door is 0.5 mm prouder than estimated). Whether that unhooks the real door is unknown.
Link port, wheel, switch: #13.

**4. Is it good to hold?** Cannot be settled from geometry. Facts: console plus pack is 54.9 mm thick over y 27..70 for
the full width, which is where index fingers normally rest; below y 70 the back is bare except the 13.9 mm fin strip to
y 87.75. The left hand gets the fin, an exposed plug (#10), and a link plug and cable loop about 40 mm out from the
side, which no pack can remove. Edges: #14. 145 g at the top of the back makes the console top-heavy; the centre of
mass is over the pad, so the velcro itself is not being peeled by the weight (#19).

**5. Electrical.** The pigtail scheme is right: 5.1 k from CC to ground is what the ESP32 board's own socket presents,
and the owner has already run the board from this battery through a normal cable. Feeding the 5V pin is fine. The
10 k / 20 k dividers are correct for 5 V into 3.3 V pins and match `config.h`. Driving the Game Boy's input at 3.3 V is
below a 5 V CMOS input's guaranteed high level on paper and normally works in practice; if prints fail with checksum
errors, that is the first suspect. Problems: #6, #7, #17. With the Game Boy on and the ESP32 off, about 0.4 mA per line
flows into the ESP32's protection diodes through the 10 k resistors: tolerable.

**6. Are the designer's claims true?**

| Claim | Result |
|---|---|
| Body 25 g, lid 8 g, pod 82 x 43 x 30, fin 14 wide, 54.9 mm overall | True (22.2 and 7.4 cm3; 81.7 x 42.5 x 29.3) |
| Body needs no supports | True |
| Lid needs no supports; "one internal bridge 16 x 20" | False (#1) |
| "Everything else is 1.2 mm or more" | True for walls, but the check exempts whole regions (anything within 1 mm of the +x end, the whole floor, the whole snap strip) and says nothing about clearances |
| Battery grip "in two 8 mm bands" | False (#5); the assertion tests for material, not for the relief |
| Velcro face 1922 mm2, all on the flat zone | True (1938 by my count). "Console within 3 +-0.5 under 1921 mm2" is true but hides that 843 mm2 is over the 0.2..0.3 mm label recess |
| Minimum air 1.35 mm, median 1.5 | True (1.35; my median over a slightly different region is 1.74) |
| AA door can swing 9.4 degrees | Reproduced (9.5). The assertion thresholds (9.0 degrees, 2.3 mm) are set just under the achieved values, not derived from a door |
| Lid "cannot shift 0.5 mm in any direction" | True for a rigid lid; meaningless for retention (#3). The lid-removal check is run against a body with its bead deleted |
| Lid snap about 10 N | Agrees with my 13 N |
| Clearance checks all 0.00 | True, but the stand-ins are placed to pass: splice 0.05 mm off the bar and "0.3 low", pad 0.2 mm from the USB shell, link plug below the port surround (#13), plug 30 mm (#8). Zero overlap is not clearance |
| Handedness | True. Of the script's checks only the text test is independent; the frame assertions test constants against themselves, and the contour test cannot tell a mirror image (the script admits this) |

## Cannot be known without the owner's hardware

| Unknown | Cheapest test |
|---|---|
| Which way round the battery's USB-C port is | Look at it. Decides #10 and the anti-rotation fit |
| Plug length and how the wires leave it | Calipers on the cable to be cut (#8) |
| Battery force in a long bore; diameter along its length | In the slicer, cut the body STL at Z = 53 mm and print the top 29 mm (about 9 g, 40 minutes) after fix #5. Try the battery both ways round |
| Battery stays on at idle load and wakes by itself | Bench test as amended in #7 |
| Bare contacts on the battery's bottom end | Look (#18) |
| Board: button and LED positions, USB shell height above the pin tips, parts under the pad | Lay the board on a 1:1 print of `review/P_z14.45.png`, or measure: button centres from the USB end and from the centre line; pin tip to centre of the USB shell (model assumes 11.7 mm) |
| Mated velcro thickness under a firm squeeze | Calipers. Must be 2.0 mm or more as designed, 1.5 after fix #12 |
| Link plug under the skirt; wheel and switch access; AA door removal; thumb room behind a cartridge; finger comfort | Feel test print (with supports), on the console with the link cable plugged in. Add these to the build sheet's feel-test list; it currently omits the plug, wheel and switch |
| Lid ridge/groove and bead as printed | After fix #2, print a 15 mm slice of body and lid (cut both STLs at the same height) and try them together before the full parts |
| Wifi range next to the battery | Signal strength reading with the board held against the battery |
| Velcro under handling | Luggage scale on the toe: it should take more than 10 N before the edge lifts |

## Good, do not change

- Battery over the velcro, board on edge with pin rows straddling the bar. It is the reason the pack ends at y 70.
- Print orientation of both parts: round bore printed as a circle like the test ring, and every flexing member (roof,
  face) bends in the plane of its layers.
- Body: no supports, no thin walls, 1014 mm2 on the bed.
- Underside cut from the scan with the pad kept flat; the 45 degree easing along x that makes it printable on end.
- Pocket dimensions carried over exactly from the tested tray (49.0 x 26.5 x 13.2 measured in the mesh); bore 24.8.
- Lid comes off with the pack on the console and the plug in; plug slot open to the end so the port slides in aligned.
- Centre of mass over the pad; dividers on both 5 V lines that also hold the inputs low when unplugged.
- The handedness discipline (left-handed design frame, one explicit flip, text on the lid as a tell-tale).

## Review files

`enclosure/review/`: `rv.py` (loader, sections), `sections.py`, `plans.py`, `zoom.py`, `clear.py`, `printcheck.py`,
`thin.py`, `fit.py` + `fit2.py` (own rasteriser, gap statistics, misplacement study), `misc.py`, `hm.py`,
`chirality.py`, `finslab.py`; outputs `printcheck_output.txt`, `designer_script_output.txt`; images `S_x*.png` (sections
across the bar), `P_z*.png` (plans), `Q_y*.png` (lengthwise sections), `Z1_snap_x0.png`, `Z2_foot_x0.png`,
`P1_lid_fin_wall_unsupported.png`, `F1_gapmap.png`, `R01_raw_lid_from_outside_roof.png`. Run any of them from
`enclosure/review/` with `../../.venv/bin/python <script>`; they read the STLs and write only inside that folder
(`fit.py` first, it caches `lower_env.npy` for `fit2.py` and `misc.py`).
