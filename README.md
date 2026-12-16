# Game Boy Printer over WiFi

I put a real Game Boy Printer on WiFi for our Christmas party. Guests scan a QR code, pick a photo on their
phone, and it rolls out of a 1998 thermal printer. A Game Boy Color with a Game Boy Camera
prints to the same printer over WiFi too, through a little 3D-printed backpack on the back of the console.
Every print also pops up on the TV.

All of it runs on real hardware now. Here's how it fits together and how to build your own.

<img src="enclosure/backpack4-closed-link.png" width="420" alt="Render of the backpack on the back of a Game Boy Color">

## How it works

```
Game Boy + Camera ──link cable──> ESP32 in the backpack ──wifi──┐
                                                                 v
phones ──https──> relay on a Raspberry Pi (web page, print queue, gallery) ──> party wall on the TV
                                                                 │
                                 ESP32 on the printer <──wifi────┘
                                        │ link cable
                                        v
                                 Game Boy Printer
```

There are two ESP32 boards and one cut-in-half link cable.

The printer-side board plays the part of a Game Boy. It long-polls the relay for the next job and feeds it
to the printer over the link cable.

The Game Boy-side board does the opposite and pretends to be a printer. When you hit print in the Game Boy
Camera, it answers the Game Boy the way a real printer would, collects the picture and uploads it to the relay.
So a Game Boy picture goes Game Boy, relay, printer, which means it waits its turn in the same line as the
phone photos and lands in the gallery with everything else.

The relay is a small Node server on a Raspberry Pi. It serves the guest page, converts photos into Game Boy
tile data (160 px wide, 4 shades), keeps the queue on disk and talks to both boards.

## What guests get

- A phone page behind a party code. Take a photo or pick one, then crop it, pick a dither style (Smooth, Game
  Boy Camera, Flat, Negative), set the darkness, and add frames, props and text before printing. A photo can
  also go out 2, 3 or 4 strips wide, to tape together as a poster.
- A photo booth mode: four shots with a countdown, printed as one strip.
- A gallery of everything printed that night, with "Print it again".
- A zip download of all the photos at the end, behind a name and phone number form.
- An iPhone share sheet shortcut, so you can print straight from Photos (setup is below).

The frames, props and wording are Christmas themed because that's what I built it for. They live in
`server/public/index.html`.

For me as the host there's a second code that opens a host panel. From there I can pause printing, print a
test page, clear the queue, remove photos, and see how both boards are doing (WiFi signal, uptime, printer
status, recent events). It also has a demo printer switch that fakes printing when no board is connected,
which is how I tested the page without burning paper.

The party wall at `/wall` is meant for a TV or an iPad. The newest print feeds out of a drawing of the
printer, recent prints fill a grid and the older ones take turns, and there's a QR code on screen so people
can join.

## What you need

- Game Boy Printer and thermal paper
- Game Boy Color and a Game Boy Camera (the Game Boy side has only been tested on a GBC)
- One Game Boy link cable. It gets cut in half, one half per board.
- 2x NodeMCU ESP-32S dev boards (38-pin, the narrow version with pin rows 0.9 in apart)
- Resistors. Printer side: four 10k. Game Boy side: 4.7k, 15k, two 22k, 47k.
- Heat shrink, a multimeter, a soldering iron
- A Raspberry Pi (I used a Pi 5) with Node 18 or newer
- For the backpack: a Ryobi USB Lithium 2.0 Ah battery (FVB02), a 305 mm USB-C to USB-C cable, velcro, and
  a 3D printer
- A USB wall adapter for the printer-side board

## Building it

### 1. Cut and buzz out the link cable

Cut the link cable in the middle and check every wire with a multimeter before soldering anything. Wire colors
are not standard between cables, and the two halves are **not** interchangeable: a link cable swaps the two
data wires from one end to the other, so green and brown do different jobs on each half. The soldering sheets
call out which half is which.

### 2. Printer side

Soldering sheet: [firmware/wiring-printer.png](firmware/wiring-printer.png)

| Printer line | Plug pin | ESP32 | Notes |
|---|---|---|---|
| Ground | 6 | GND | connect first |
| Clock | 5 | GPIO 16 | 10k in series (anything from 1k to 10k works, 10k is what I tested) |
| Printer serial in | 3 | GPIO 25 | 10k in series (same range) |
| Printer serial out | 2 | GPIO 19 | 10k in series, plus a 10k pull-up from the cable side to 3V3. No resistor to ground |
| 5V (pin 1), pin 4, shield | | nothing | tape off each one |

The firmware only ever pulls clock and data low (open drain) and the printer's own pull-ups make the highs.
The printer also only pulls its serial out low, which is why that line needs the pull-up. A pull-down there hides
every reply and makes the printer look dead.

### 3. Game Boy side

Soldering sheet: [firmware-gb/wiring-gameboy.png](firmware-gb/wiring-gameboy.png)

| Game Boy line | ESP32 | Resistors |
|---|---|---|
| Clock (blue on my cable) | GPIO 16 | 22k in series, 47k from GPIO 16 to GND |
| Game Boy serial out (green) | GPIO 25 | 15k in series, 22k from GPIO 25 to GND |
| Game Boy serial in (brown) | GPIO 19 | 4.7k in series, open drain |
| Ground (red) | GND | direct |
| 5V wire, spares, shield | nothing | tape off each one |

The Game Boy's lines are 5 V, so the two inputs go through dividers. The values came from measuring a real
Game Boy Color: the clock is only held high by a weak pull-up inside the console, so a heavier divider drags it
down to the ESP32's switching point. With 22k/47k it sits around 2.7 V idle. The full reasoning is in
[firmware-gb/src/config.h](firmware-gb/src/config.h).

On both boards: **never connect the ESP32's 5V/VIN pin to the cable.** On the Game Boy side the cable's 5 V wire
is the console's own supply.

### 4. Flash the firmware

Both boards use PlatformIO. I keep PlatformIO in a venv inside the repo, which is what these commands assume.

```sh
cp firmware/src/secrets.example.h firmware/src/secrets.h        # WiFi, relay address, DEVICE_KEY
cp firmware-gb/src/secrets.example.h firmware-gb/src/secrets.h

PLATFORMIO_CORE_DIR="$PWD/.pio-core" .venv/bin/pio run -d firmware -t upload      # printer side
PLATFORMIO_CORE_DIR="$PWD/.pio-core" .venv/bin/pio run -d firmware-gb -t upload   # Game Boy side
PLATFORMIO_CORE_DIR="$PWD/.pio-core" .venv/bin/pio device monitor -d firmware     # 115200 baud
```

Right after a flash my boards restart a bunch of times and then settle down, so give them a few seconds.
If a board sits silent, boot-loops, or only flashes with BOOT held, look at the EN line first. My first board
needed a 10k from EN to 3V3. My current boards hold EN up on their own, so it's not on the sheets.

Pins are set in each `src/config.h`.

For bench checks, the printer side has these serial keys: `s` asks the printer for its status (a wiring
check that prints nothing), `t` prints a test pattern, `d` shows the raw reply bytes at five clock speeds, `f` finds the fastest link speed the printer takes (it also runs by itself once, the first time a printer answers), and `r` goes back to normal Game Boy speed. If `s` gets no answer,
swap the two data wires.

Game Boy side keys: `i` shows state and raw edge counts on all three wires, `l` turns on a per-packet log, `t`
sends a test picture to the relay with no Game Boy attached, `s` releases the reply line so you can watch it,
`r` retries a stuck upload. With the Game Boy on, GPIO 16 should read about 2.7 V and GPIO 25 should read 0 V.

The Game Boy side's protocol code has a host test that runs on a computer, no board needed:
`firmware-gb/test_host/run.sh`.

### 5. Print the cases

The Game Boy-side backpack: open [enclosure/backpack4.3mf](enclosure/backpack4.3mf) in Bambu Studio and slice.
No supports. I printed mine in PLA. It prints three battery end covers (A, B, C) of slightly different
thickness. Use whichever locks with the least play; B was the one for me. The body goes on the console with
velcro, the lid slides on two dovetail rails and clicks over a post, and the battery cover is a bayonet.

The build sheet, print settings and assembly steps are the v4 half of
[enclosure/BACKPACK_V3.md](enclosure/BACKPACK_V3.md). The underside of the body is cut from a 3D scan of a real
Game Boy Color, so it hugs the back of the console. All the design notes and older versions are in
[enclosure/README.md](enclosure/README.md).

![How the backpack opens](enclosure/backpack4-open.png)

The printer side gets a simple two-part box with a snap lid and a flat bottom for foam tape or velcro, so it sticks to
the printer and opens without coming off. STL, STEP and 3MF files are in
[enclosure/printer-case/](enclosure/printer-case/).

## Setting up the relay

```sh
cd server && npm install
cp .env.example .env      # set GUEST_KEY, DEVICE_KEY, and HOST_KEY if you want host mode
npm start
```

Generate the keys with `openssl rand -hex 12`. `DEVICE_KEY` has to match what you put in both boards'
`secrets.h`. Guests open `https://<host>/?k=<GUEST_KEY>`, and the party wall is `https://<host>/wall`.

On the Pi I run it as a systemd service, [server/gbprint.service](server/gbprint.service) (edit the user and
paths), and put it on the internet through a Cloudflare tunnel. The boards
talk to the relay over the LAN. Everything under `/device/*` is for the boards only and refuses any request that
comes in through the tunnel.

Waiting prints are kept on disk in `server/queue/`, so they survive a restart of the relay or either board. A
failed print goes back to the front of the line and is retried every 20 s, up to 5 tries (`MAX_TRIES`,
`RETRY_WAIT_MS`). A printer that doesn't answer at all doesn't use up tries. Other settings are in
[server/.env.example](server/.env.example).

### iPhone share sheet

Make a Shortcut with "Show in Share Sheet" turned on, accepting images:

1. **Convert Image** to JPEG.
2. **Get Contents of URL**: `https://<host>/api/share?k=<GUEST_KEY>`, method POST, request body **File**, file =
   the converted image.

Then Photos, Share, your shortcut, and it prints.

## Status

Working on real hardware:

- Printer side: `firmware/` on its board, printing from the web page and from the Game Boy
- Game Boy side: `firmware-gb/` in the v4 backpack on a Game Boy Color with a Game Boy Camera
- The relay on the Pi, with the guest page, host mode, photo booth and party wall

Not tested on hardware:

- [firmware-combo/](firmware-combo/) runs both jobs on one ESP32 with both cable halves on the same board.
  It compiles and passes its host tests but has never been flashed. Its Game Boy side was written before I
  measured the real link port, so it uses different pins and resistor values than the proven `firmware-gb/`.
  Read its README before you build one.
- [pcb/carrier/](pcb/carrier/) is a small carrier board that replaces the hand-soldered resistors. One
  board works for either side depending on which resistors you fit. I never ordered it, and it's routed for
  the old pins (clock 18, data 23), so you'd have to change `config.h` back.

## What's in here

| Folder | What it is |
|---|---|
| [server/](server/) | Node relay, guest page (`public/index.html`), party wall (`public/wall.html`) |
| [firmware/](firmware/) | Printer-side ESP32: drives the real printer |
| [firmware-gb/](firmware-gb/) | Game Boy-side ESP32: pretends to be a printer |
| [firmware-combo/](firmware-combo/) | Both jobs on one board (untested) |
| [enclosure/](enclosure/) | Backpack v1 to v4 scripts, STLs, 3MF, renders, and the printer-side case |
| [pcb/carrier/](pcb/carrier/) | KiCad carrier board and gerbers (never ordered) |

## Credits

- The printer protocol came from the [Pan Docs Game Boy Printer page](https://gbdev.io/pandocs/Gameboy_Printer.html)
  and [Shonumi's write-up on the Game Boy Printer](https://shonumi.github.io/articles/art2.html).
- The backpack's underside is shaped from [Game Boy Color](https://sketchfab.com/3d-models/game-boy-color-03c6fe28d45244d2acd55486e3cfee19)
  by [Wikiti](https://sketchfab.com/wikiti) on Sketchfab, a 3D scan licensed
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The height map (`enclosure/gbc-back-heightmap*.npy`)
  and the renders that show the console are made from that scan and stay under CC BY 4.0. The scan itself isn't
  in this repo. Early on I also used the STLs from a Game Boy Color snap-lock carrying case as a rough reference
  for the back's shape. Those aren't in here either.

## License

MIT, see [LICENSE](LICENSE).
