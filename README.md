# Game Boy Printer over wifi

Phones print to a real Game Boy Printer. Guests scan a QR code, pick a photo on a
web page, and it comes out of the printer.

```
phone ──https──> relay on the Raspberry Pi <──http long-poll── ESP32 ──link cable──> printer
```

- `server/` — the relay: phone web page, print queue, photo conversion. Runs on the Pi.
- `firmware/` — ESP32 (NodeMCU ESP-32S) bridge that pulls jobs and drives the printer.

## Wiring

Buzz out the cut link cable with a multimeter first; wire colors are not standard.

| Printer line | Plug pin | ESP32 | Notes |
|---|---|---|---|
| Ground | 6 | GND | connect first |
| Clock | 5 | GPIO 18 | series resistor, 1k to 10k (10k tested) |
| Printer serial in | 3 | GPIO 23 | series resistor, 1k to 10k (10k tested) |
| Printer serial out | 2 | GPIO 19 | 10k in series, plus a 10k pull-up from the cable side to 3V3. No resistor to ground: the printer only pulls this line low, and a pull-down hides every reply |
| 5V (pin 1), pin 4, shield | | nothing | tape off individually |

The firmware drives clock and data low only (open drain); the printer's own pull-ups make the highs.
Diagram: `firmware/wiring-printer.png`. Serial keys: `s` status, `t` test print, `d` raw reply bytes.

Never connect the ESP32's 5V/VIN pin to the cable. Pins are set in `firmware/src/config.h`.

## Firmware

```sh
cp firmware/src/secrets.example.h firmware/src/secrets.h   # then fill in wifi + keys
PLATFORMIO_CORE_DIR="$PWD/.pio-core" .venv/bin/pio run -d firmware -t upload
PLATFORMIO_CORE_DIR="$PWD/.pio-core" .venv/bin/pio device monitor -d firmware
```

In the serial monitor: `s` asks the printer for its status (a wiring check that
prints nothing), `t` prints a test pattern. If `s` gets no answer, swap the two data wires.

## Relay

```sh
cd server && npm install
cp .env.example .env      # set GUEST_KEY and DEVICE_KEY
npm start
```

Guests open `https://<host>/?k=<GUEST_KEY>`. `gbprint.service` is the systemd unit for the Pi.
Waiting prints are kept on disk in `server/queue/`, so they survive a restart of the relay or the ESP32.
A failed print goes back to the front of the line and is retried every 20 s, up to 5 tries (`MAX_TRIES`, `RETRY_WAIT_MS`);
a printer that does not answer at all does not use up tries. Tapping a photo in the gallery offers "Print it again".
Flashing this board needs the BOOT button held, and it resets repeatedly while a serial monitor is attached.

`/device/*` is for the ESP32 only and refuses anything that arrives through the Cloudflare tunnel.

## iPhone share sheet ("AirDrop-style")

Create a Shortcut with "Show in Share Sheet" enabled, accepting images:

1. **Convert Image** to JPEG.
2. **Get Contents of URL**: `https://<host>/api/share?k=<GUEST_KEY>`, method POST,
   request body **File**, file = the converted image.

Then Photos → Share → your shortcut prints the photo.

## Measured parts (for the Game Boy-side enclosure)

Calipered by the owner, 2026-12-03:

- **Battery, Ryobi USB Lithium 2.0 Ah (FVB02):** round, 77.9 mm long, 24.5 mm diameter. USB-C port outputs 5 V and runs the ESP32.
- **ESP32, NodeMCU ESP-32S:** board 48.4 x 25.9 mm; header pins 24 mm outside to outside (the narrow 0.9 in row-spacing variant).

- **Battery USB-C port:** on the side wall of the cylinder (not the end face), centre about 4.4 mm from the top end. Confirmed by the owner.
- **ESP32 overall:** 50 mm from the tip of its USB connector to the far end of the board (connector overhangs about 1.6 mm); 12.8 mm high including pins.

Design constraints from the owner:

- The ESP32's connector is USB-C. Power cable is an ordinary 18 in (about 46 cm) USB-C to USB-C cable with straight plugs; no special cables.
- Leave room for the plugs at both ends, and include a compartment inside the case to stow the cable slack.
- The cut Game Boy link cable will be trimmed to whatever length the case needs.

## Fit-test prints

`enclosure/fit_tests.py` writes three small test pieces to `enclosure/stl/` (run with `.venv/bin/python enclosure/fit_tests.py`):
a battery ring gauge (1/2/3 nubs = 0.3/0.5/0.8 mm clearance), an ESP32 tray, and a clip that snaps round the
Game Boy Color just below the volume wheel. Print all three flat as exported, no supports.

## Game Boy Color geometry (from reference files)

Sources in `reference/`: `gbc-scan/` is a laser scan of the front and back shells (OBJ, millimetres, battery door not included);
`gbc-case-stls/` is a third-party carrying box whose floor follows the back contour. Rendered views: `gbc-back-outside-view.png`, `gbc-side-views.png`.

Read off the scan (distances measured down from the top edge of the console):

- Outline 78.6 x 133.5 mm. Back shell stands 20.7 mm off the shell seam at its thickest; front shell 10.2 mm.
- 0-24 mm: cartridge well (the Game Boy Camera lives here). Slot gap at about 22-26 mm.
- 28-60 mm: flat back, 15.5 mm off the seam.
- 62-110 mm: battery compartment. Its side rails stand 18-20.7 mm off the seam, so the hump is roughly 2.5-5 mm proud of the flat back. The carrying box puts the door's peak about 45 mm above the bottom edge and 4.6 mm proud.
- 110-133 mm: bottom edge rounding off; battery door latch at about 110-117 mm.
- Side notch in the back shell at about 28-40 mm on one side: probably the link port (not yet confirmed against a real console).

## Backpack enclosure

`enclosure/backpack.py` (run with `.venv/bin/python enclosure/backpack.py`) writes `enclosure/stl/backpack-body.stl` and
`backpack-lid.stl`, checks clearances against stand-in solids, and renders `enclosure/backpack-preview-{top,under,sections}.png`.

- Layout: battery and ESP32 both lie lengthwise down the console's back, side by side (battery on the power-switch side,
  electronics bay on the link-port side). The ESP32 plus a straight USB-C plug is about 80 mm long before the cable can bend,
  which is wider than the console, so it cannot lie across it.
- Size 78.6 x 100.1 x 31.5 mm, covering 27.5-127.6 mm down from the console's top. With 3 mm of velcro it stands 34.5 mm off the back.
- Velcro goes on the 78.6 x 32.5 mm pad at the top of the underside; the rest of the underside is stepped up 3.5 mm to clear the battery hump.
- Battery slides in from the bottom end, port end last; its last 15 mm stays bare. Turn it so the port faces into the bay. Push it out through the 18 mm hole at the top end.
- Both USB-C plugs sit at the bottom of the bay; the cable slack coils round the bay above the board. Link cable threads through the 4.8 mm hole
  in the side wall near the link port; put a zip tie on it inside as a stop, and tie it to the slotted rib in the wiring bay.
- Print the body standing on its top end and the lid outer face down, both as exported, no supports. Lid takes two M3 x 8 screws into 2.6 mm pilot holes.
- To reach the console's own AA batteries, peel the backpack off the velcro.

## Fit check against the scan (2026-12-03)

`enclosure/fitcheck*.py` level the back-shell scan on its seam plane, resample it on a 0.5 mm grid in `backpack.py`'s frame and place the
current STLs on it. Outputs: `enclosure/gbc-back-heightmap.npy` (+ `.json` note, `-source.npy`: 1 = measured, 2 = estimated battery door),
`enclosure/fitcheck-back-heightmap.png`, `fitcheck-gap-map.png`, `fitcheck-silhouettes.png`. Run order is in the docstring of `fitcheck.py`.
These figures replace the rough ones under "Game Boy Color geometry" (Y = mm down from the top edge, X = mm from the centreline):

- Flat back is 15.0 mm off the seam (not 15.5), flat to +-0.1 mm over X -32.5..+32, Y 26.5..60, apart from two label recesses
  (25 x 5 mm, 0.15 deep, at Y 33-38; 57 mm wide, 0.2-0.3 deep, from Y 45 to 71). Usable flat is about 65 x 33 mm, not the full 78 mm width.
- Sides: the surface starts to fall 6.5 mm in from each edge; down 1 mm at 4.8 mm in, 3 mm at 2.8 mm in. Body width is 77.9 mm here
  (78.6 is only across the grip ribs beside the cartridge well).
- Hump is a smooth swell, not a step: rise starts at Y 59, +0.3 at Y 62-64, +1 at 67.5, crest +4.3 (19.3 off the seam) at Y 91, back to
  flat level at Y 116. Flat across the width between X +-31, same shoulder roll-off as the flat zone.
- Battery door (not in the scan, estimated): 60 x 37-40 mm, X -30..+30, Y 73..110 at the sides and 113 in the middle, latch scoop below
  it to Y 118. Assumed flush with the shell either side; the carrying box suggests it could be up to 0.3 mm prouder.
- Screw pockets 6 x 5 mm, 5-9 mm deep, at Y 56.5-61.5, |X| 30.5-36.5 (under the corners of the current pad). Cartridge slot Y 21.5-26.5.
- Side openings: link port Y 28-38.5 and volume wheel Y 43.5-52 on the +X side, power switch Y 29.5-43 on the -X side (confirmed
  against the front shell's D-pad side).
- Current backpack: no interference; smallest gap 2.2 mm on the hump crest. 2150 of the 2420 mm2 pad face (89%) sits within 0.5 mm of
  the 3 mm velcro gap; the outer 6.5 mm on each side hangs over the rounded shoulders. Overall thickness with the console 57.1 mm.

## Backpack v2 (2026-12-03): battery bar on the flat zone, thin shelf below

`enclosure/backpack_v2.py` (run with `.venv/bin/python enclosure/backpack_v2.py`; pictures come from `backpack_v2_images.py`, which it calls)
replaces the first backpack. It is built and checked against `gbc-back-heightmap.npy`, not against boxes. It writes
`enclosure/stl/backpack2-body.stl`, `backpack2-lid.stl`, `backpack2-feel-test.stl` and `enclosure/backpack2-{views,loaded,gapmap,profile}.png`.
**Print `backpack2-feel-test.stl` first** and hold it on the console before printing the real parts: comfort has only been checked in numbers and renders.

- Layout: the battery lies crosswise in a round bar (27.2 mm across) over the flat zone, axis 44.3 mm from the top edge, directly over the velcro.
  The ESP32 lies flat, pins down, crosswise in a shelf just below the bar, tilted 7 degrees so it follows the hump with a 1.5-5 mm gap.
  Nothing below 100.5 mm from the top edge. Overall 79.9 wide x 73.1 long x 33.1 high.
- Link-port side is the cable side: battery port end, both USB-C plugs, the cable spool, the splice hood and the link cable are all there.
  The power-switch side and the middle have only the bar and the flat lid.
- Battery: slides in from the link-port side until it meets the stop; push it out with a finger through the 16 mm hole at the other end.
  Its end stands 2 mm past the console edge. The USB-C port is on the battery's side wall; turn the battery so the port looks down the
  console and 24 degrees up from the back. The plug sits in the slot in the collar, which keeps the port lined up. It has to rise because
  it crosses over the ESP32's plug: tip of the plug is about 60-64 mm from the console front (the worst point of the design).
- USB cable: ESP32 plug lies in the open bay at the link-port end of the shelf (a 30 mm plug ends 4 mm past the console edge), the cable
  loops outside the edge up to the bar, three turns in the groove beside the collar (it passes under the bar through a channel, so the
  velcro must not cover x 13.6-29), then to the battery plug. One turn has to cross the others because both ends leave on the same side.
- Lid slides in from the link-port side along two tongues (friction only, no screws). Its hood covers the ESP32 plug and holds the splice
  (15 x 25 x 10 mm above the plug); wires reach the board through the notch in the pocket's end wall. Tie the link cable down with a
  zip tie through the two slots in the bay floor.
- Thickness with the console (first design: 57.1 everywhere from 27.5 to 127.6): bar 54.3; wound cable 57.8 (15 mm band); shelf 42-46 at the
  centre and on the power-switch side (about 18 mm above the console); hood 55-57 on the link side (x 13-30); bare console (24.5 and less)
  below 100.5.
- Velcro: about 1630 mm2 of pad faces the flat zone (1770 mm2 within 0.5 mm of the 3 mm gap), from the power-switch edge to x 13.6 plus a
  strip to the link side. Loaded centre of mass (assumed: battery 90 g, board 10 g, cable 25 g, print 30 g) is at x +3, y 51: over the pad,
  10 mm towards the link side of its centroid and 9 mm inside its lower edge.
- Not on velcro: the shelf (61-100 mm). It is part of the same rigid body, 1.5 mm off the hump at the closest point; stick a 1.5-2 mm felt
  dot in each of the two dimples underneath so it cannot rock when pressed.
- AA door: the shelf covers its upper 27 mm, so peel the pack off to change the AAs.
- Printing: body and lid both stand on their power-switch end, as exported, no supports (one 27 mm bridge over the board pocket's end wall).
  The STL export mirrors the model once because the design frame is left-handed (x right, y down, z towards the viewer). `backpack.py` (v1)
  exports without that mirror, so its STLs are probably mirror images; check before ever printing them.
- Hardware: velcro, two felt dots, one or two small zip ties. No screws.

## Backpack v3 (2026-12-03): compact pod, contoured underside, hard-wired pigtail

`enclosure/backpack_v3.py` (run with `.venv/bin/python enclosure/backpack_v3.py`; pictures come from `backpack_v3_images.py`)
replaces v2. **Build sheet, bench test and the list of what is still unverified: `enclosure/BACKPACK_V3.md`.**
It writes `enclosure/stl/backpack3-body.stl`, `backpack3-lid.stl`, `backpack3-feel-test.stl` and `enclosure/backpack3-*.png`.

- Battery bar over the flat zone as in v2; the ESP32 now stands on edge against the bar, so the pack ends 70 mm from the top edge
  (v2: 100.5, v1: 127.6). 54.9 mm thick with the console at most (v1 57.1, v2 54.3 to 57.8).
- One USB-C plug: a cut cable soldered to the board with 5.1 k from CC to ground. Test this on the bench before printing.
- The underside is cut from `gbc-back-heightmap.npy` with 1.8 mm of air (2.3 over the estimated battery door).
- Two parts, no screws, both printed standing on end as exported (lid and feel test need support under the fin wall only).
  Do the four pre-print checks in the build sheet, ending with the feel test.
- Reviewed in `enclosure/BACKPACK_V3_REVIEW.md`; the build sheet and script are the revised design.
