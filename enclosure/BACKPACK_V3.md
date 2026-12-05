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

## v4: ordinary USB-C cable, sliding lid, bayonet battery cover

New body, new lid, three battery end covers. Nothing from v3.x is reused in print; v3 files are untouched.
The battery is fed by one uncut 305 mm USB-C to USB-C cable. The battery's port faces up the console (towards the
cartridge slot), the ESP32 is turned end for end (USB towards the link-port end), the spare cable lies in a hairpin
under a taller lid.

Pictures: `backpack4-closed-back.png`, `backpack4-closed-link.png`, `backpack4-cable-route.png`,
`backpack4-lid-section.png`, `backpack4-cover-section.png`, `backpack4-exploded.png`, `backpack4-open.png`,
plate `backpack4-plate.png`.

Source and how to rebuild (from `enclosure/`, with `DO_NOT_TRACK=1` set):

    cad run backpack_v4.py parts asm          # B-rep parts (build123d) -> stl/backpack4-*.step, *-design.stl
    ../.venv/bin/python backpack_v4_check.py  # cuts the scan contour, writes print STLs, runs every check
    ../.venv/bin/python backpack_v4_images.py
    ../.venv/bin/python make_3mf.py --v4      # backpack4.3mf, backpack4-plate.png

All dimensions are named constants in `backpack_v4_params.py`. The parts are exact solids; only the underside that
faces the console is still the v3 scan height map, cut into the body as a mesh. So `stl/backpack4-body-brep.step`
is the body BEFORE that cut (flat-bottomed, 2.5 mm too deep); `stl/backpack4-body.stl` is the real part.

### What to print

Open `backpack4.3mf` in Bambu Studio and slice. P2S, 0.4 nozzle, PETG, 0.2 mm layers, 3 walls, no supports
anywhere. Sliced headless as a check: 2 h 38 min, 45.5 g, 428 layers, no support material.

| Part | How it lies | Why |
| --- | --- | --- |
| Body | on its power-switch end, bore vertical | every catch face is a top surface or a wall |
| Lid | ROOF DOWN, the text on the bed | rails, latch tab and catch print as walls and top faces; no supports |
| Covers A, B, C | inner face down | ears and latch arms lie in the layers |

PARTY PRINT is debossed 0.4 mm into the roof, so it prints on the bed face (it takes the plate's texture; it reads
the right way round on the finished part).

### Assembly

1. Body on the console with velcro as before (2 or 3 mm).
2. ESP32 with its link wires soldered on: slide it into its pocket FROM THE LINK-PORT END, pins in the two
   channels, USB socket last. It cannot be dropped in from the side any more (the lid's foot rail is in the way).
   Glue it: nothing else stops it sliding back out, and the lid no longer presses on it.
3. Battery in from the power-switch end, top (tapered) end first, port facing up the console, until it stops on
   the lip at the link end. Fit cover A, B or C: the one that locks with the least end play. B (2.8 mm) is the
   nominal; A is 0.6 mm thinner, C 0.6 mm thicker.
4. Cable: plug into the board, turn it round outside the link end, lay the spare in a hairpin on top of the bar,
   bring it out over the bar next to the battery's port, loop it down into the battery.
5. Slide the lid on from the power-switch end until the tab clicks over the post.

### Open and close

Lid: thumbnail in the scoop under the tip of the tab (on the roof edge near the link end), lift 2 to 3 mm, slide
the lid towards the power-switch end. It comes off after 85 mm; for flashing 40 mm is enough to get at the plug.
To close, push it home: the tab climbs a ramp and drops over the post. Flush with the roof = locked.

Battery: pinch the two nubs on the end cover together, turn it 34 degrees anticlockwise, pull. Push the battery
out through the hole at the link end. The lid stays on. To refit: push the cover in, turn clockwise to the click.

Flashing: lid back 40 mm, pull the cable's plug out of the board towards the link end, plug the computer in.

### How it is held (numbers from `backpack_v4_check.py`)

Lid. Two 45 degree dovetails run the length of the pack, so the lid can only slide along the battery: a rail on
the bar's shoulder gripped by two jaws (1.95 mm under each), and a toe under a rail at the foot of the front
wall (1.6 mm) with a curb outside it. Rigid-body play before it meets the body: 0.35 mm off the back, 0.25 down
and 0.21 up the console; turning it 1.5 to 2 degrees about any edge is blocked. Sliding is stopped one way by
the jaws' ends on a 45 degree step of the rail, the other way by the latch: a 9.1 x 2.0 mm tab cut in the
roof edge, with a window that sits over a 4 mm wide post. Catch 2.05 mm deep, 8.2 mm2, both faces square to the
pull, 0.35 mm apart at rest. The pull runs along the middle of the tab, so load cannot lever it open (that is how
the v3.2 tongues let go). Release: lift 2.2 mm, about 6.5 N, root strain 1.2 %. Weakest point: the post shearing
off the rail across its layers, estimated 250 N; count on half.

Cover. Two ears (1.5 mm, 5.6 mm wide each) sit behind a 2.6 mm ledge of solid collar. Turning back is blocked
by two teeth on flat spring arms that drop into the empty entry channels; the arms are relaxed when locked.
0.5 degrees of free turn. Weakest point: the 2.8 mm disc bending between the ears, estimated 100 N. It does not
touch the lid and holds with the lid off.

With every catch 0.4 mm short: jaws 1.55, toe 1.2, latch 1.65, ears 1.1 mm.

### Size and fit

85.6 x 45.3 mm, roof 35.2 mm above the velcro face (v3.2: 81.7 x 42.5 x 29.3). The extra 5.9 mm of height is
the cable space. The pack ends at y 70.8, 2.2 mm short of the AA door (estimated). The old fin over the USB
plug is gone. Clearances to the console: 1.6 mm on 3 mm velcro, 0.85 mm on 2 mm.

Cable (assumed plug 38 x 13 x 8 mm, cable 4 mm, 10 mm bend radius): 131 mm inside the lid, 31 mm in a loop
outside the link end (10 mm past the pack), 67 mm in the loop to the battery. The battery's plug lies along the
link-port edge from the bar up to 2.6 mm PAST THE CONSOLE'S TOP EDGE; the cable loop beyond it reaches 14.6 mm
past the top edge and 36 mm above the velcro face. Both are 5.9 mm or more outside a 57 mm cartridge and 10 mm
above the console's back, so a cartridge goes in and out; a Game Boy Camera has not been checked against a
real one.

### Not verified (v4)

- Nothing has been printed. Every fit is a model number.
- Plug size, cable thickness and bend radius are assumed (see above); `PLUG_L`, `PLUG_W`, `PLUG_T`, `CABLE_D`,
  `BEND_R` in the params file. A longer plug body reaches further past the console's top edge.
- Which way the battery's port faces when the battery is pushed home, and whether the plug sits with its wide
  or narrow side along the battery: both were tried in the model, the slot takes either.
- The battery's top diameter (assumed 20.75 mm) sets where it stops on the lip: that is why there are three covers.
- Board: positions of BOOT, EN, the LED and the USB socket height are as assumed in v3, mirrored for the flip.
- The 2.2 mm tab lift and 6.5 N are beam theory. If the tab feels too stiff, make it narrower
  (`TAB_U`) and reprint the lid only.
- `cad` DFM on the body reports three "thin wall" errors: the two top edges of the dovetail rail (0.45 and
  0.64 mm lands on a 7.2 mm wide rail) and the curb's top edge. They are edges of solid features, not walls,
  and are left as they are. Lid and covers pass.
- The link-cable sill of v3 is gone (the board has to slide in there): hold the link wires with a dab of glue.
- Strength figures are hand estimates with PETG at 15 to 35 MPa, not FEA and not a test.
- Option if the lid latch ever worries you: a 2.5 mm self-tapping screw down through the tab into the rail.
  Not modelled.

## v3.3 (ordinary USB-C cable, board flipped): NOT designed yet, needs a decision

Asked for: a 305 mm USB-C to USB-C cable with straight plugs from the battery into the ESP32's own port, the board
flipped so its port is at the link-port end. I checked it on the model before drawing anything
(`.venv/bin/python enclosure/backpack_v3_3_feasibility.py`, picture `backpack33-feasibility.png`). It does not fit,
and not by a little. **No v3.3 parts exist. v3.2 below is still the latest printable design** (it is the pigtail
version).

What the check found, with the plug sizes the model already uses (30 x 13 x 8 mm):

- The board is already hard against the power-switch end (0.3 mm of play). Flipped, its port faces the link end at
  x = 11.25 and its plug is rigid to x = 41.25: 2.0 mm longer than the inside of the pack and 0.4 mm past its
  outside, before the cable has turned.
- The battery's plug leaves the battery sideways at x 28.75..41.75 and runs down the console under the fin. Both
  ports are on the same centre plane, so the two **plug bodies** occupy the same 12.5 x 8 mm at the same height.
  That is what you felt. They are rigid; cables can cross, these cannot. Any straight plug longer than 17 mm in the
  board's port reaches the battery's plug.
- End to end the pocket would need 106 mm (board 50, plug 30, cable turn 12, battery plug 13). It has 78.
- The battery can be turned in its bore so its plug leaves at an angle and passes over the board's plug. That
  needs 36 degrees if the battery's port has its long side along the battery, 44 degrees if across, and puts the
  plug's tip 13 or 19 mm above the roof.
- Slack: 245 mm of cable between the plugs, about 65 mm used by the shortest route, 180 mm left. Inside the pod
  there is no room for it (the only free space is the wiring bay and the board's plug now runs through it).

Ways out, plainly:

| | What it is | Cost |
|---|---|---|
| A | Keep power on the pins (v3.2 as it is) | None. Nothing to redesign |
| B | Cable with a **right-angle** plug at the board end, 15 to 20 cm long | Removes the collision. Needs a design pass for the wiring bay (26.5 mm high, tight for a 10 mm bend) and for 60 to 100 mm of slack. Not checked yet; I need the plug's head size and which way its cable leaves |
| C | Straight plugs, battery turned 36 degrees, raised fin | A faired hump on the link side, 13 to 15 mm above the roof (19+ if the port is the other way round). The board's plug pokes 0.4 mm out of the link end, so that cable leaves the pack there. Almost all 245 mm is outside unless a drum is added on the bar's end (+14 mm of pack length over the link port and volume wheel) |
| D | Straight plugs, battery moved 13 mm out of the link end, fin beside the console's edge and angled 20 to 28 degrees | Pack 15 mm longer at the link end (17 mm past the console, over the link port and volume wheel), fin hanging off the side under the left hand. Slack as in C |

My recommendation is A or B. C and D can be built, but neither is a small change to how it sits in the hands, so
I did not build one unasked. To choose between them I need: which way round the battery's USB-C port is (long side
along or across the battery), and for B the right-angle plug's dimensions.

## v3.2: a latch at each end (body, lid and plug)

**Print this one.** v3.1 below explains the plug and the first latch; v3.2 adds the second latch that v3.1 could
not have without changing the body. The body is reprinted with three small cuts in its seat; nothing else on it
changes.

Open `backpack3-2.3mf` and slice (picture `backpack32-plate.png`): body bore-vertical without supports, lid roof-up
on supports, plugs A, B, C on their flat face. Sliced headless as a check: 3 h 12 min, 48 g including supports.
Model and checks: `.venv/bin/python enclosure/backpack_v3_2.py`; plate: `.venv/bin/python enclosure/make_3mf.py --v32`.
The v3 and v3.1 files are not overwritten.

Pictures: `backpack32-closed.png`, `backpack32-latch2-section.png`, `backpack32-lid-inside.png`,
`backpack32-body-cuts.png`.

| Print | File | Notes |
|---|---|---|
| Body | `stl/backpack32-body.stl` | 24 g. The v3 body with a catch pocket and a thumbnail scoop at the power-switch end of the seat, and without the bead |
| Lid | `stl/backpack32-lid.stl` | 9 g. The v3.1 lid plus a second tongue along its power-switch edge; no bead groove |
| Plug A, B, C | `stl/backpack31-plug-A/B/C.stl` | Unchanged from v3.1. If you already printed them, keep them |

### What changed from v3.1

- **Second latch, power-switch end.** A tongue along the lid's edge (10.9 long, 1.3 thick, 2.3 wide: the text
  starts 3.3 mm from that edge, so it cannot be as wide as the first) with the same 1.35 mm saw tooth. The tooth
  drops 1.20 mm behind a wall in the body's seat that leans 8 degrees into the load, like the first. The wall is
  1.9 mm thick and tied to the end wall. The tongue's tip stands 1 mm past the roof's edge, over a new scoop in
  the body, so a thumbnail runs down the scoop and under the tip.
- **The v3.1 limit is closed.** Swinging the power-switch end down the console about the first tooth is now
  blocked by the second (script: 1.0 / 1.7 / 1.9 mm3 in the way at 0.5 / 1.0 / 1.4 mm, where v3.1 had nothing).
  Swinging the link end about the second tooth is blocked by the first.
- **Bead and its groove are gone.** They were the lock that failed, and the lid's side of them printed on support.
  With a tooth at each end nothing needs them: the body's seat is flat and the underside of the lid's roof is
  plain. The lid has one less thing to climb when it is slid home. The ridge at the foot is unchanged (it went in
  after scraping and still holds the foot down).
- **Body, as printed bore-vertical without supports:** the pocket's floor, catch wall and back wall are upright;
  it starts on the end wall (which prints first) and ends in a 45 degree slope. The scoop starts on the end wall
  and ends in a 45 degree slope like the two existing notches. No bridges, nothing past 45 degrees; the script's
  layer check finds no more unsupported area than on the body you printed.
- Bore, board pocket, floor, underside, openings, outside surface: identical to the printed body (the script
  compares the two solids; all removed material is in the seat strip next to the bar). The bar's wall under the
  new pocket is 1.3 mm at its thinnest.

### Opening and closing

Both latches are positive: a pull does not open them. **To open:** one thumbnail under each tongue tip (the notch in
the roof at the link end, the scoop in the body at the power-switch end, 73 mm apart), lift both about 1.5 mm
(3 N and 6 N), pull the lid 2 mm down the console, lift it off. They cannot be opened one after the other: with
one tooth still in, the lid cannot swing far enough to free the other end (checked). I kept both positive rather
than making the second one let go by itself, because a catch that releases under a pull is what failed in v3.

**To close:** battery, USB-C plug, battery plug (A, B or C as in v3.1); lower the lid on about 2 mm low, press it
down, slide it up the console until both tongues click down flush. Slide force about 8 to 12 N.

Estimated strength down the console: first latch 42 to 84 N, second 20 to 41 N (its tooth is half as wide),
together roughly 60 to 125 N before a tooth shears.

### Not verified (v3.2)

- Nothing of v3.2 is printed. Forces and strengths are beam estimates, +-50 %.
- The second tongue is 2.3 mm wide with a 0.5 mm slot and 0.5 mm of roof between that slot and the letter P.
  Its tooth's tip and the tongue's underside print on support, as on the first.
- The catch faces are 0.10 mm apart at both ends. If a tongue does not drop fully, scrape the tooth's upright
  face, not the body.
- Everything listed under v3.1 for the plug still applies: battery taper, seating depth, port orientation.

## v3.1, after the first print: lid latch and battery plug

First print (PETG, P2S): the lid popped off at the slightest movement, and the battery slid out of the open end of
its bore. Everything else was fine. **The body is not reprinted.** Print one new lid and three small plugs; one
plug is used.

Open `backpack3-1.3mf` and slice (picture `backpack31-plate.png`): lid roof-up on supports exactly as before, plugs
A, B, C standing on their flat outside face without supports. Sliced headless as a check: 1 h 34 min, 26 g including
supports. Model and checks: `.venv/bin/python enclosure/backpack_v3_1.py` (`NOIMG=1` skips pictures); plate:
`.venv/bin/python enclosure/make_3mf.py --v31`. `backpack_v3.py` and `backpack3.3mf` are unchanged, and the printed
body is kept as `stl/backpack3-body-printed.stl` (the script checks every new part against that file).

Pictures: `backpack31-closed.png`, `backpack31-latch-section.png`, `backpack31-lid-inside.png`,
`backpack31-exploded.png`, `backpack31-plug.png`.

| Print | File | Notes |
|---|---|---|
| Lid, once | `stl/backpack31-lid.stl` | 9 g. Same outside as before. New: a latch tongue in the roof at the link-port end with a thumbnail notch in front of it. Its end wall over the plug bay is gone (the plug has it now) |
| Plug A, B, C, once each | `stl/backpack31-plug-A/B/C.stl` | 1 g each. 1, 2, 3 dimples on the outside face. They differ only in the collar that goes round the battery's narrow top |

### What changed and why

- **Why the old lid let go.** To come off, the lid first slides 2 mm down the console. Nothing on the body stops
  that except a 0.55 mm bead, and the lid's side of that bead is printed on support. The script now lists every
  face of the printed body that could stop a sliding lid: the bead, the back of the curb (the board's edge is
  against it), the sill (the link cable is against it), and the inside of the battery bore. So the catch has to
  come from the bore, and the bore is where the battery plug goes anyway.
- **The plug** slides into the open end of the bore after the battery. It is a disc in front of the battery's top
  end (the battery cannot slide out; the other end is the body's own cap with the 16 mm push-out hole), a collar
  round the battery's tapered top, a notch for the USB-C plug, and, reaching out through the open end of the plug
  slot, the wall that closes the pocket's end and a block under the lid's roof with a pocket in it. Nothing sticks
  out past the end of the pack. Two small lugs sit against the edges of the plug slot so it cannot turn.
- **The latch.** The tongue in the lid's roof (4.5 wide, 10.9 long, 1.3 thick) has a 1.35 mm saw tooth under its
  tip. When the lid is slid home the tooth drops into the plug's pocket, 1.15 mm behind an upright wall that leans
  8 degrees into the load. Lid and plug now hold each other: the lid cannot slide back, the plug cannot come out.
  Opening needs the tongue lifted; a pull alone does not cam it out. Estimated strength 40 to 80 N (the tooth
  shears off the tongue first); lifting the tongue takes about 6 N at 2.6 % strain.
- **Printing directions.** The tongue lies flat in the roof-up print, so its layers run along it. The tooth's
  catch face is an upright wall; only its tip touches support. On the plug, the catch is also an upright wall and
  nothing needs support; the block that carries it stands up from the end wall, so it has a buttress behind it.
- Foot ridge, bead groove, fin, grille, BOOT/EN slots, pads, text and the way the lid goes on are as before.

**Honest limit.** The positive lock is at the link-port end only. The power-switch end is held as before (ridge in
the curb's groove, bead), now with the other end pinned so the lid can no longer slide or pivot off as a whole. A
finger prying at the power-switch end can still spring that end open (the script says so: only the bead is in the way there). The printed body has nothing at that
end for a latch to hold. If that turns out to matter, the fix needs a small pocket in the body's seat next to the
end wall (a cut in the existing body, or a body reprint); say so and it can be added.

### Putting it together

1. Battery in from the link-port end, port facing down the console, pushed fully home. USB-C plug in.
2. Plug: start with **A** (1 dimple, thickest collar). Notch over the USB-C plug, push it into the bore until its
   face is flush with the end of the pack. If it stops short or has to be forced, the collar is too fat for your
   battery: use B, then C. The right one goes in flush with light thumb pressure and does not rock.
3. Lid: lower it on about 2 mm towards the bottom of the console, press it down (the tongue springs up on the
   plug's block), push it up the console until the tongue **clicks** down flush.
4. **To open:** thumbnail into the notch at the link-port end of the roof seam, under the tip of the tongue, lift
   the tip 1.5 mm and pull the lid 2 mm down the console; lift it off. Then pull the plug out with a nail in its
   9 mm hole. Works with the pack on the console and the USB-C plug in. If the tongue will not lift, push the lid
   up the console a touch first (that unloads the catch).

The plug can also go in last, with the lid already on: it clicks under the tongue.

### If none of the plugs fit: measure the battery

The collars are built on a description, not a measurement: top end narrower, reaching full diameter about 9.5 mm
down. Measure with calipers and set the constants at the top of `backpack_v3_1.py`:

- diameter at the very top of the battery -> `TOP_D` (A takes up to 20.0, B 21.5, C 23.0 mm)
- length of the taper, top end to where it reaches 24.5 mm -> `TAPER_L` (9.5)
- with the battery pushed home, how far its top end sits inside the rim of the bore -> the model says 1.0 to
  1.2 mm, and the disc is 0.9 thick (`DISC_X0`). If it is less, the plug cannot sit flush and the latch will not
  drop in: tell me the number.
- which way round the USB-C port is. Both ways are clear in the model.
- anything on the battery's top face you need to see or press: the disc covers it except for the 9 mm hole.

### Numbers (from `backpack_v3_1.py`)

- New lid against the printed body: no overlap, smallest gap 0.15 mm. Plug: 0.15 to the body, 0.10 to the lid
  (the catch faces), 0.25 to the assumed battery taper.
- Catch overlap 1.15 mm. Lid pushed 0.6 mm down the console: blocked by the tooth. Plug pulled out: blocked by the
  tooth. Plug in the body: blocked every way but out, and against turning.
- Lid on and off (2 mm slide, then straight off the back) and plug in and out checked step by step against body,
  board, USB plug either way round, wires, and the console on 2 and 3 mm velcro.
- Outside shape: no material outside the v3 outer surface; overall size unchanged.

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
| `stl/backpack3-lid.stl` | 9 g. Roof, face, toe and the fin over the plug. **Replaced by `stl/backpack31-lid.stl` plus one `stl/backpack31-plug-*.stl`, see v3.1 above** |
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

Open `backpack3.3mf` in Bambu Studio and slice: both parts are already placed, turned and set up (picture:
`backpack3-plate.png`). It is built by `.venv/bin/python enclosure/make_3mf.py` from the two STLs, which are not
changed, and from the settings of an existing P2S project (0.4 mm nozzle, Textured PEI, "0.20mm Standard @BBL P2S",
PETG Basic in slot 1; pick another filament in the slicer if you like). Sliced headless as a check: 763 layers,
about 3 h, 44 g including about 12 g of support.

| Part | How it stands | Supports | Why |
|---|---|---|---|
| Body | bore vertical, on its power-switch end, as exported; turned half a turn so the velcro side faces the back of the plate | none (switched off for this object) | The bore prints as a true circle, the way the test ring did. Bead and groove for the lid run straight up the print, so they come out the same on every layer. 910 mm2 on the bed. Nothing overhangs: automatic supports would add one sliver at the USB counterbore and nothing else |
| Lid | roof up, PARTY PRINT is the top surface; 0.12 mm layers | **automatic, normal type, everywhere** | Text on top prints as text instead of texture on a wall. The price is below |

Changed from the usual preset, plate-wide: supports on, 3 walls (the lid's 1.6-2.2 mm walls become solid), seam
"back" (on the body that is the velcro side and the wall of the bore nearest it; on the lid the inside of the face).
Lid only: 0.12 mm layers, normal supports with 3 interface layers, 5 mm outer brim. Body only: no supports, no brim.

What roof-up costs the lid, plainly:

- **It stands on supports.** Its lower edge follows the console, so only one corner tab and the fin's end wall
  reach the bed; the toe sits up to 5 mm above the bed on support, the roof 32 mm up on a block that fills the space
  where the body goes, the fin's roof on a block in the plug bay. All scars are on faces you do not see: under the
  roof, under the fin, and the edge that faces the console. Roof top, face and fin outside carry none.
- **The two mating faces are supported faces.** The roof's underside sits 0.15 mm above the body and the hold-down
  ridge (0.67 mm thick, 0.15 mm clear each side in its groove) is a small ledge printed on support. Expect to
  scrape both before the lid slides on and clicks. If the lid sits proud or will not close, that is where to look.
- **The face now bends across its layers.** Opening and closing only flexes the roof (0.4 mm, along its layers,
  fine). But the foot is held by the face's stiffness, and prying the toe outwards loads the face across the layer
  lines, the weak direction; as exported, both bent along their layers. The stresses are small, so it should hold,
  but it is less forgiving: do not lever the toe off, and prefer PETG (better layer bond) for the lid.

The old way still works if the text does not matter: load the lid STL as it is (standing on its link-port end, fin
on the bed), paint support under the fin's inboard wall only, 5 mm brim; the text is then on an upright wall.

Smallest features: snap bead 0.55 mm high, hold-down ridge 0.7 mm in a 1.1 mm groove, debossed pixels
0.9 x 1.0 x 0.4 mm (two nozzle widths: strokes will be clean, corners rounded). Walls are 1.2 mm or more except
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
7. Battery plug, then lid: see "Putting it together" under v3.1 above. (The v3 lid was pushed open from the two
   thumbnail notches at the seam; the v3.1 lid is locked until its tongue is lifted. The two notches are still a
   good place to push from.)
8. Velcro on the flat face under the bar, the other half on the console's flat zone below the cartridge slot. Note
   that part of that zone is the console's label; adhesive velcro will take it off if ever removed. Centre the pack
   by feeling the two side overhangs before pressing it down.

Charging: lid off, pull the battery plug out of the bore, pull the USB-C plug, push the battery out through the
hole in the power-switch end. (The plug cannot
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
- **Lid forces (v3).** Printed: too loose, the lid popped off. v3.1 replaces the bead as the lock with the tongue
  and plug described at the top; that latch is calculated and checked on the meshes, not printed yet.
- **Battery top end** (v3.1 plug): taper and top diameter are the owner's description, not measured; hence three
  collars. Battery length 77.9 and its seating depth decide whether the plug sits flush.
- **Battery grip** in a 78 mm tube (the test was an 8 mm ring), and the battery's diameter along its length.
- **AA door removal**, link plug under the pack's end (plug body assumed 3 mm proud of the port's surround), wheel
  and switch access: feel test.
- **Link-cable pinch**: assumes a 4.0 mm cable. Measure it; `LINK_PINCH` sets the mouth.
- **Wifi range** next to the battery. **Velcro** under prying: it holds the weight with a large margin but peels
  with about 13 N pulling back on the toe.
- Handedness is checked in the script and was confirmed independently by the reviewer; not yet against a print.
- The link plug and its cable loop still stick out of the console's side: that is the Game Boy's connector.
