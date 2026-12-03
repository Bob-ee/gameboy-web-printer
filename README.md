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

| Printer line | ESP32 | Notes |
|---|---|---|
| Ground | GND | connect first |
| Clock | GPIO 18 | 1k series resistor |
| Printer serial in | GPIO 23 | 1k series resistor |
| Printer serial out | GPIO 19 | **5V!** 10k in series, then 20k from the GPIO to ground |
| 5V, spare wire | nothing | tape off individually |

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

- **Battery USB-C port:** centre is about 4.4 mm from the top end of the battery.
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
