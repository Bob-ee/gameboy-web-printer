# gameboy-web-printer

A networked Game Boy Printer, built for a Christmas party. Guests print photos from their phones through a web
page, and a Game Boy Color with the Game Boy Camera prints to the same printer over WiFi, with no link cable
between the console and the printer. Two ESP32s handle the link protocol on either end, and a small Node relay
on a Raspberry Pi sits in the middle and owns the queue.

<img src="enclosure/backpack4-closed-link.png" width="420" alt="Backpack on the back of a Game Boy Color">

## What it looks like

These screenshots are from the relay running locally with the demo printer and sample photos, not from the
party.

<img src="docs/screens/wall.png" alt="Party wall on a TV">

The party wall, meant for a TV. The newest print sits on the left as it comes out of the printer, with a
"printing now" label while the job is on the printer. Older prints fill the grid, and the QR code in the corner
opens the guest page with the code already filled in.

<img src="docs/screens/phone.png" alt="Guest home page, photo editor and host panel on a phone">

The phone pages. Left: the guest home page with recent prints. Middle: the editor with a frame and a prop on
the preview, shown in the four shades it will print in. Right: the host panel, here with printing
paused and three jobs in line, one of them from the Game Boy.

<img src="docs/screens/themes.png" alt="Title bars for four party themes">

Four of the nine party themes, as the title on the guest page.

<img src="docs/screens/printer.jpg" width="420" alt="A print coming out of the Game Boy Printer">

A real print. The top photo came from the Game Boy Camera. The bottom one was sent from a phone, with a frame
and a prop added in the editor.

## Architecture

```
Game Boy + Camera --link--> ESP32 (backpack) --wifi--+
                                                     v
phones --https--> Node relay on a Pi (queue, image pipeline, gallery) ---> /wall on a TV
                                                     |
                     Game Boy Printer <--link-- ESP32 (printer) <--wifi
```

The link cable is cut in half and each half goes to its own board.

The printer-side ESP32 acts as the link master, the role a Game Boy normally plays. It long-polls the relay,
so a job reaches it within a second of being queued, and it streams the job to the printer as standard
printer packets: init, 640-byte data packets (one 160x16 band each, nine to a page because that's the size of
the printer's buffer), an empty data packet, then a print command with margins, palette and exposure. While the
page prints it polls status inside the printer's ~100 ms link timeout.

The Game Boy-side ESP32 runs the opposite role. It emulates the printer as a link slave, with the bit clock
driven by the Game Boy and handled in an interrupt. The packet parser and status state machine are plain C++
with no Arduino dependencies, so the same code runs in a host-side test harness (`firmware-gb/test_host/`). It
decodes RLE-compressed data packets, answers with the status sequence the Camera expects, and once the link has
been idle for 300 ms it uploads the assembled image. A Game Boy print is then an ordinary job on the relay and
queues behind any phone photos already waiting.

The relay converts phone photos to 2bpp Game Boy tile data (160 px wide, four shades, Floyd-Steinberg
dithering, with other dither modes available in the editor), keeps the queue on disk so it survives restarts,
and retries failed prints. A printer that isn't answering doesn't count against a job's retry budget. The
device endpoints only accept requests from the LAN; the public site goes through a Cloudflare tunnel.

Guests get a photo editor (crop, dither style, darkness, frames and text), a four-shot photo booth, a gallery
with reprints, multi-strip prints for posters, and a zip of the night's photos. The host gets a separate key
with pause, queue control and a diagnostics view of both boards (online state, wifi signal, uptime, photos
received from the Game Boy). `/wall` is a display for a TV or iPad.

The party theme can be changed from the host panel without a restart: nine presets (Christmas, New Year's Eve,
birthday, wedding, Halloween, game night, baby shower, graduation, plain) that set the title colors, a
background particle effect and the default wording, plus a free-text headline. The relay writes the current
theme into the page as it serves it, so the right title shows before a guest has entered the code, and the
wall picks up a change on its next poll.

## Performance

A standard 160x144 print takes about 16.5 s end to end. A two-page 208-row print takes about 22 s, which scales
with the number of rows, so the remaining time is the print head itself rather than transfer. In a stress test
with 7 jobs (4 from the Game Boy, 3 from a phone) submitted within 49 s, all 7 printed in order with no
failures, back to back, in 2 min 6 s.

At the party itself it printed 18 photos: 9 from the Game Boy Camera, 7 from phones and 2 reprints. One print
was cut off when the printer stopped answering partway through. The relay put it back in line and it printed on
the next attempt, so nothing was lost and nothing needed attention.

Most of the improvement from the first working version came from the link clock. The Game Boy clocks the
serial link at about 8 kHz (a 62 us half-period), and the first firmware copied that. The printer is a link
slave and turned out to tolerate much faster clocks. On first contact the printer board now searches for the
fastest reliable speed. At each step it sends ten full-size data packets of pseudo-random bytes and checks the
printer's checksum and packet-error bits, then backs off one step from the fastest clean setting and saves the
result to NVS. If a print ever fails at an elevated speed, it drops to the stock speed permanently and the
relay's retry reprints the job. That cut about 5 s from every print.

## Electrical

Both lead halves should be checked with a meter before soldering. Wire colors aren't standardized, and a link
cable crosses its two data lines, so the same color does a different job on each half.

### Printer side

Soldering sheet: [firmware/wiring-printer.png](firmware/wiring-printer.png)

| Printer | Plug pin | ESP32 | |
|---|---|---|---|
| Ground | 6 | GND | |
| Clock | 5 | GPIO 16 | 10k series, open drain |
| Serial in | 3 | GPIO 25 | 10k series, open drain |
| Serial out | 2 | GPIO 19 | 10k series, 10k pull-up to 3V3 on the cable side |
| 5V, pin 4, shield | | | not connected |

The printer is a 5 V part with its own pull-ups on its inputs (the open lines measure 4.3 V). The ESP32 drives
clock and serial in as open drain, so it only ever pulls them low and never pushes 3.3 V against those
pull-ups. The printer's serial out works the same way in reverse: it only pulls low and never drives a high.
My first circuit put a divider on that line, 10k in series and 20k to ground. With nothing pulling the line up,
every reply byte read 0x00 and the printer appeared dead. A 10k pull-up to 3V3 on the cable side of the series
resistor fixed it.

### Game Boy side

Soldering sheet: [firmware-gb/wiring-gameboy.png](firmware-gb/wiring-gameboy.png)

| Game Boy | ESP32 | |
|---|---|---|
| Clock (SCK) | GPIO 16 | 22k series, 47k to GND |
| Serial out (SOUT) | GPIO 25 | 15k series, 22k to GND |
| Serial in (SIN) | GPIO 19 | 4.7k series, open drain |
| Ground | GND | |
| 5V, spare, shield | | not connected |

The divider values come from measurements on a Game Boy Color (5.1 V logic). The clock line is only held high
by a weak internal pull-up, about 26k, when idle. A 15k/22k divider loaded it down to 1.77 V, which is right at
the ESP32's switching threshold. 22k/47k gives 2.66 V idle and at most about 3.5 V when the Game Boy actively
drives it. The Game Boy pulls SIN up itself (30k to 45k), so the reply line is open drain too. Through 4.7k a
low reads 0.47 V. Through 10k it would sit around 1.2 V, which is too high to be reliable. The dividers also
hold both inputs low when the cable is unplugged, so no stray clock edges reach the interrupt. More detail is
in [firmware-gb/src/config.h](firmware-gb/src/config.h).

The ESP32's 5V pin shouldn't be connected to the cable's 5 V wire on either side. On the Game Boy side that wire
is the console's own supply.

## Firmware

PlatformIO, installed in a venv in the repo:

```sh
cp firmware/src/secrets.example.h firmware/src/secrets.h        # wifi, relay address, DEVICE_KEY
cp firmware-gb/src/secrets.example.h firmware-gb/src/secrets.h

PLATFORMIO_CORE_DIR="$PWD/.pio-core" .venv/bin/pio run -d firmware -t upload      # printer side
PLATFORMIO_CORE_DIR="$PWD/.pio-core" .venv/bin/pio run -d firmware-gb -t upload   # Game Boy side
PLATFORMIO_CORE_DIR="$PWD/.pio-core" .venv/bin/pio device monitor -d firmware     # 115200 baud
```

Pin assignments are in each `src/config.h`. Clock and data were originally on GPIO 18 and 23. I moved them to 16
and 25 to put more distance between the clock and the reply line on GPIO 19, since a solder bridge between those
two is an easy mistake to make.

One of my early boards was unreliable in a way that looked like a dead chip: it would boot-loop and then stop
producing any serial output at all. The EN (reset) line measured 1.6 V, and an external 10k from EN to 3V3 fixed
it. The boards I'm using now hold EN at 3.3 V on their own. If a board won't boot or only flashes with BOOT held,
measure EN first.

Printer side serial console: `s` reads printer status without printing (if there's no answer, the data wires are
probably swapped), `t` prints a test pattern, `d` dumps the raw reply bytes at several clock rates, `f` reruns
the link speed search, and `r` reverts to stock speed.

Game Boy side: `i` reports state and edge counts on each line, `l` enables per-packet logging, `t` uploads a test
image with no console attached, `s` releases the reply line, `r` retries a pending upload. With the console on,
GPIO 16 should read about 2.7 V and GPIO 25 about 0 V.

## Enclosures

The backpack ([enclosure/backpack4.3mf](enclosure/backpack4.3mf), PLA, no supports) is the fourth revision.
Its underside is generated from a height map taken from a 3D scan of a GBC back shell, so it follows the
console's contour instead of approximating it. It has a sliding dovetail lid with a snap latch and a bayonet
battery cover, and it holds a Ryobi USB Lithium 2.0Ah pack (FVB02) on a 305 mm USB-C cable. It ships with three
battery covers at slightly different thicknesses to absorb print tolerance. The geometry is parametric
build123d Python, and the design notes and earlier revisions are in [enclosure/README.md](enclosure/README.md).

![Backpack open](enclosure/backpack4-open.png)

The printer-side board sits in a two-part snap-fit box mounted to the printer with foam tape
([enclosure/printer-case/](enclosure/printer-case/)).

## Relay setup

```sh
cd server && npm install
cp .env.example .env      # GUEST_KEY, DEVICE_KEY, and HOST_KEY for host mode
npm start
```

Generate keys with `openssl rand -hex 12`. `DEVICE_KEY` has to match the boards. Guests use
`https://<host>/?k=<GUEST_KEY>`, and the display is `https://<host>/wall`. A systemd unit is included
([server/gbprint.service](server/gbprint.service); set the user and paths). Retry timing, attempt limits and the
rest are in [server/.env.example](server/.env.example).

iOS share sheet: a Shortcut with "Show in Share Sheet" on for images that runs Convert Image (JPEG), then Get
Contents of URL to `https://<host>/api/share?k=<GUEST_KEY>`, POST, request body File, with the converted image.

## Parts

- Game Boy Printer and thermal paper
- Game Boy Color and Game Boy Camera (the Game Boy side has only been validated on a GBC)
- One link cable
- 2x NodeMCU ESP-32S (38-pin, 0.9 in row spacing)
- Resistors: 4x 10k (printer side); 4.7k, 15k, 2x 22k, 47k (Game Boy side)
- Raspberry Pi with Node 18 or newer (a Pi 5 here)
- Ryobi FVB02 battery, 305 mm USB-C cable and velcro for the backpack

## Untested

- [firmware-combo/](firmware-combo/) runs both roles on one ESP32. It builds and passes its host tests but hasn't
  been on hardware. Its Game Boy half predates the GBC measurements above and uses different pins and divider
  values from `firmware-gb/`.
- [pcb/carrier/](pcb/carrier/) is a carrier board that replaces the hand-soldered resistors. It hasn't been
  fabricated, and it's still routed for the original GPIO 18/23 assignment.

## Credits

- Printer protocol: [Pan Docs](https://gbdev.io/pandocs/Gameboy_Printer.html) and
  [Shonumi's write-up](https://shonumi.github.io/articles/art2.html). The RLE decoding follows
  [mofosyne/arduino-gameboy-printer-emulator](https://github.com/mofosyne/arduino-gameboy-printer-emulator).
- GBC scan: [Game Boy Color](https://sketchfab.com/3d-models/game-boy-color-03c6fe28d45244d2acd55486e3cfee19) by
  [Wikiti](https://sketchfab.com/wikiti), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The height
  map (`enclosure/gbc-back-heightmap*.npy`) and renders that include the console are derived from it and are CC
  BY 4.0 as well. The scan itself isn't redistributed here.

## License

MIT ([LICENSE](LICENSE)), except the scan-derived files above, which are CC BY 4.0.
