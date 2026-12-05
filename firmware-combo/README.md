# firmware-combo: one ESP32 for the Game Boy and the printer

```
Game Boy + Camera ──link lead──> ESP32 ──link lead──> Game Boy Printer
                                   │ wifi
                             relay on the Pi <── phones
```

One NodeMCU ESP-32S does both jobs of the two older firmwares:

- towards the **Game Boy** it pretends to be a printer (from `firmware-gb/`). Every picture the
  Game Boy "prints" is queued on the board and uploaded to the relay (`/device/photo`);
- towards the **real printer** it plays the Game Boy (from `firmware/`). It long-polls the relay
  (`/device/next`), prints one job at a time, and reports back (`/device/done`).

A Game Boy picture is not printed directly. It goes board, relay, board, paper, so it takes its
turn in the same queue as the phones' photos and shows up in the gallery with reprint. The relay
is used exactly as it is; `server/` needs no changes.

**This firmware has not run on real hardware yet.** It compiles, and the logic is covered by host
tests. What has been on hardware is the printer-side circuit and the printer driver's pin setup:
they were proven with `firmware/` (first real print) and are copied here. The Game Boy side has
never been near hardware; read the caution under Wiring before building it. The bench plan below
is how to find out the rest.

## Build and flash

```sh
cp firmware-combo/src/secrets.example.h firmware-combo/src/secrets.h   # if it is not there yet
PLATFORMIO_CORE_DIR="$PWD/.pio-core" .venv/bin/pio run -d firmware-combo              # build
PLATFORMIO_CORE_DIR="$PWD/.pio-core" .venv/bin/pio run -d firmware-combo -t upload    # flash: hold BOOT
PLATFORMIO_CORE_DIR="$PWD/.pio-core" .venv/bin/pio device monitor -d firmware-combo   # 115200 baud
firmware-combo/test_host/run.sh                                                       # host tests, no board
```

## Wiring

![wiring](wiring.png)

| Line | ESP32 | Resistors |
|---|---|---|
| **Printer lead** (same as `firmware/`, proven on the bench) | | |
| plug pin 5, printer clock | GPIO 18 | 10k in series (1k to 10k; 10k tested). Pin is open drain |
| plug pin 3, printer serial in | GPIO 23 | 10k in series (1k to 10k; 10k tested). Pin is open drain |
| plug pin 2, printer serial out | GPIO 19 | 10k in series, and 10k from the cable side of that resistor (node A) up to 3V3. Nothing to ground |
| plug pin 6, ground | GND | |
| plug pin 1 (5 V), pin 4, bare shield | nothing | tape off, each on its own |
| **Game Boy lead** (left-hand header, UNTESTED, see the caution) | | |
| Game Boy clock (assumed 5 V) | GPIO 34 | 10k in series, 20k from the GPIO to ground |
| Game Boy serial out (assumed 5 V) | GPIO 35 | 10k in series, 20k from the GPIO to ground |
| Game Boy serial in | GPIO 32 | 1k in series |
| ground | GND | |
| 5 V wire, spares | nothing | tape off, each on its own |

Nine resistors as drawn: four 10k on the printer lead; two 10k, two 20k and one 1k on the Game
Boy lead.

One link cable cut in half gives both leads. The two halves are not alike (a link cable swaps
its two data wires from one plug to the other), so buzz out each half. Why these pins: see
`src/config.h`. Redraw the picture with `.venv/bin/python firmware-combo/wiring.py`.

### Printer lead: what the bench showed

Measured with `firmware/` on a breadboard, the day the first page printed:

- On the cable that was used: pin 6 ground is red, pin 5 clock is blue, pin 3 printer serial in
  is green, pin 2 printer serial out is brown; pin 1 (5 V) is white and pin 4 is yellow, both
  unused, as is the bare shield wire. The pin numbers hold for any cable. The colours do not.
- The printer's clock and serial-in pins have weak pull-ups of their own: the open wires sit at
  4.3 V.
- The printer's serial out does not drive a high into a load. With the original circuit (10k in
  series, then 20k/22k from GPIO 19 to ground) the ESP32 read `0x00` for every byte and the
  printer looked dead. With that resistor to ground removed and a 10k pull-up from the cable
  side of the series resistor to the ESP32's 3V3 pin, the printer answered `81 00` at
  half-clocks of 62, 250, 500, 1000 and 2000 µs, and a full test page printed.
- The driver sets the clock and data-out pins to `OUTPUT_OPEN_DRAIN`, so the ESP32 only pulls
  them low and the printer's pull-ups make the highs. That is what printed. Whether plain 3.3 V
  push-pull outputs would have worked too was never isolated, because the reply-line fault
  masked everything while it was being tried.
- The series resistors on clock and data out were 10k (no 1k to hand), and that works at the
  normal 62 µs half-clock. Anything from 1k to 10k should do; only 10k has been tested.

### Game Boy lead: caution, untested

Nothing on the Game Boy side has been on hardware: not the circuit, not the pins, not the
timing. It was designed with the same kind of assumptions that turned out wrong on the printer
side:

- that the Game Boy's clock and serial out are push-pull 5 V outputs that can drive a 10k/20k
  divider;
- that the Game Boy will accept the ESP32 answering at 3.3 V through 1k into its serial in.

Neither has been measured. Before connecting the Game Boy lead to the ESP32, switch the Game Boy
on with the lead plugged in and measure every open wire of the lead against ground with a meter
(the way the printer's open wires were found to sit at 4.3 V). Write the voltages down. The
circuit, and the reasoning about pins 34/35 in `src/config.h`, may have to change the way the
printer side did. The code and circuit for this side are deliberately left as they were until
that has been done.

## Serial keys and LED

| Key | Does |
|---|---|
| `s` | asks the real printer for its status (wiring check, prints nothing) |
| `p` | prints a test pattern on paper |
| `g` | queues a built-in test picture as if a Game Boy had sent it (goes to the relay, then prints) |
| `t` | meant different things in the two older firmwares; here it only reminds you of `p` and `g` |
| `l` | packet log on/off: one line per packet from the Game Boy |
| `i` | full state |
| `q` | queue depth, counters, interrupt timing, printer link timing, free memory |
| `c` | clears the timing maxima shown by `q` |
| `r` | retries a failed upload now |

| LED | Means |
|---|---|
| fast flicker | receiving a picture from the Game Boy |
| solid on, winks off at each page | printing |
| slow even blinking | demo print (relay in demo mode, no printer attached) |
| 6 quick blinks | a print job arrived |
| 6 very quick blinks | a Game Boy picture reached the relay |
| 2 slow blinks | an upload failed; it will be retried |
| short blip every 2 s | Game Boy pictures are waiting to upload |
| double blip every 2 s | waiting, and the ring is full: the Game Boy is being refused |
| fast even blinking for ever | halted at boot (out of memory); see the serial log |

## How it avoids traffic jams

- **The Game Boy is answered by an interrupt, never by a task.** The whole printer conversation
  (read a bit, answer a bit, check the checksum, store the band, report status) runs in the clock
  interrupt on core 1, at interrupt level 3, from RAM. Wifi and the network stack run on core 0.
  The Game Boy gets "printing" then "done" on the emulator's own 0.4 to 2 s schedule, whatever
  the real printer is doing, so the Camera is back at its menu in a couple of seconds.
- **Pictures queue on the board.** A finished picture joins a ring; a new one never replaces an
  unsent one. The ring holds up to 16 pictures. Room for 8 Game Boy Camera pictures is
  guaranteed even while the longest possible print job (2304 rows) is in memory.
- **If the ring really is full the Game Boy is told, not ignored.** Every reply of that print
  attempt, from the first packet on, carries printer status `0x40` ("other error", the bit a real
  printer uses for an overheated head). The Camera should stop and show its printer error screen
  (believed to be error 4; write down what it really says). Nothing queued is touched. Once a
  picture has uploaded, printing again works. `GB_FULL_STATUS` in `src/config.h` changes the bit.
- **Uploads retry for ever**: after 2, 4, 8, 15 s, then every 30 s, and at once when wifi returns.
- **Four independent workers.** The printer task drives the printer. The poll task waits on the
  relay for jobs. The upload task sends Game Boy pictures and pings. `loop()` does keys and LED.
  An upload happens while a print is running, and while the poll is parked at the relay.
- **The printer side cannot disturb the Game Boy side.** The printer driver never switches
  interrupts off; it is the clock master, so an interruption only stretches one clock pulse.

Limits worth knowing: the queue is in RAM, so a power cut or reset loses pictures that had not
uploaded yet. And a picture only prints once the relay has it, so with wifi down nothing from the
Game Boy prints until wifi is back.

### Timing

The Game Boy clocks at 8192 Hz: 122 µs per bit, 61 µs per half. It changes its data line on the
falling edge and reads ours on the rising edge. The interrupt fires on the rising edge, so:

- its bit must be read within **61 µs** (before the next falling edge). That is the first thing
  the handler does, so this is the interrupt latency;
- our next bit must be out within **122 µs**: latency plus the handler's run time.

What the design gives: the handler takes a few µs per bit. The only thing that can delay it is
code on core 1 with interrupts off. This firmware's own such sections are a few µs each (a
status snapshot, handing over at most 16 band numbers, popping one picture; the longest, freeing
a 2304-row picture, is about 15 µs). FreeRTOS adds short ones of its own (the 1 ms tick). So
expect well under 20 µs against the 61 µs limit, but **that is an estimate until `q` has been read
on the board**: it shows the spread of the bit period the interrupt saw, the handler's longest
run, and a count of edges that arrived more than 61 µs late. A late bit cannot corrupt a picture
silently: every packet is checksummed and a bad one is answered with a checksum error.

The printer side is checked the other way round. The printer forgets a job after 100 ms of
silence, and the driver polls it every 40 ms (45 ms packet to packet). `q` shows the longest gap
that really occurred and the slowest byte (1.3 ms when undisturbed). The host test stretches the
clock by 1.5 ms at random points and oversleeps every wait by 20 ms, and prints still succeed.

### Memory

All picture memory is one pool of 640-byte bands, allocated once at boot in 24 pieces of
5,760 bytes: 216 bands, **138,240 bytes**. 144 bands cover the longest print job; the other 72
belong to the Game Boy side alone (8 Camera pictures). The Game Boy side may use up to 144 bands
(16 Camera pictures, or one 2304-row picture) while the print job in memory leaves them free.

Estimated heap, to be confirmed on the board: about 230 KB free at boot, minus the pool
(138 KB), three task stacks (20 KB) and wifi (about 50 KB) leaves roughly 20 to 40 KB. That is
tight, so the board checks at boot: if the full pool would leave under 100 KB for everything
else, it allocates fewer pieces (never fewer than 20) and says so. The boot log prints the heap
before and after the pool and how many pictures are guaranteed; `q` prints free heap and its
lowest point. If the lowest point drops under about 15 KB, raise `HEAP_RESERVE_BYTES`.

## Bench test plan

Keep the serial monitor open throughout. After each step press `q` and note anything that is
not zero in the error counts.

**0a. Game Boy lead, before it touches the ESP32.** This side is untested (see the caution
above). Game Boy on, lead plugged in, the cut end connected to nothing: measure each wire
against the lead's ground and write the voltages down. Only then decide whether the dividers as
drawn are right for it.

**0b. Wiring, before any power.** Buzz out both leads. Check with a meter: no connection between
either 5 V wire and anything; ground of both plugs to ESP32 GND. Printer lead: 10k between
node A and the 3V3 pin, 10k between node A and GPIO 19, and no resistor from that line to GND.
Game Boy lead, if step 0a agreed with the design: each 20k from its GPIO to GND; then power the
Game Boy alone (lead plugged in, ESP32 unpowered) and measure GPIO 34 to GND. The design expects
about 3.3 V; this has never been measured.
*Failure:* anything near 5 V on GPIO 34 or 35: a divider is missing or wired the wrong way
round. Any other surprise on the Game Boy lead: stop and say so.

**1. Printer status.** Printer on, power the ESP32.
*Expect:* the banner, the two pin lines, `Heap: ... free at boot, ... after the picture pool (216
bands, 138240 bytes)`, `Game Boy pictures guaranteed room during the biggest print job: 8`,
`Printer answered. Status 0x00 (ready)`, then `Wifi connected, IP ...` and `Printer found.` Press
`s` any time for the same check. LED off.
*Failure:* `No answer from the printer...`: printer off, ground missing, the 10k pull-up from
node A to 3V3 missing (the reply line then reads all zeros), or swap the printer lead's two data
wires. The plain `firmware/` build has a `d` key that shows the raw reply bytes; this one does not. A guaranteed count below 8 or a `**` line: memory is shorter than
estimated; send the boot log.

**2. Test print.** Press `p`.
*Expect:* `Printing test pattern...`, `page 1/1`, the printer runs with the LED solid, then
`Test print done.` Grey bars, checkerboard, dither, black border. `q` afterwards: printer link
`0 unanswered`, slowest byte near 1300 µs, longest gap under 60 ms.
*Failure:* a line such as `no answer from printer during data transfer` or `paper jam during
printing (status 0x20)`; a print with a shifted or torn band means a byte was lost: note the `q`
line.

**3. Game Boy Camera print, printer idle.** Game Boy on with the lead in. Press `i`: `clock pin
reads 1`. Press `l` for the packet log, `c` to clear the maxima. Print one photo from the Camera.
*Expect:* `pkt INIT ... -> status 0x00`, nine `pkt DATA ... len=640 ... -> status 0x08`, one with
`len=0`, `pkt PRINT ... -> status 0x08`, then `pkt STATUS` lines going `0x06` and ending `0x04`.
The LED flickers fast while the picture transfers (about 6 s). The Camera shows it is printing
for a second or two more, then returns to its menu. Then:
`Game Boy picture #1 received. 1 waiting to upload.`, `Uploading Game Boy picture #1 (144
rows)...`, `sent in ... ms.` (6 very quick blinks), and a few seconds later `Job ...: 144 rows`
and the photo prints (LED solid). `q`: all link errors 0, bit period within a few µs of 122,
`0 edges arrived over 61 us late`.
*Failure:* Camera error straight away and no `pkt` lines: swap the Game Boy lead's two data
wires. `checksum=BAD` lines or late edges: timing or a poor connection; send the `q` output.
`failed (HTTP ...)` on upload: relay address or `DEVICE_KEY`.

**4. Game Boy print during a phone job.** Send a photo from a phone. While it prints (LED solid),
print from the Camera.
*Expect:* the LED flickers during the transfer and goes back to solid; the Camera returns to its
menu as fast as in step 3; `Uploading...` and `sent in` appear before the phone job's
`printed.`; the phone print has no gap or band out of place; then the Game Boy picture prints.
`q`: Game Boy link errors still 0; printer link `0 unanswered`, longest gap under 100 ms.
*Failure:* the phone print fails (`printer stopped answering while printing`) or the Camera shows
an error: the two sides are disturbing each other. Send the `q` output from right afterwards.

**5. Three Game Boy prints back to back.** Print three different photos as fast as the Camera
allows.
*Expect:* `picture #1`, `#2`, `#3 received`; three uploads in that order; three prints in that
order; never `REFUSED`. `q`: `most ever` between 1 and 3.
*Failure:* a missing or repeated photo, or the wrong order.

**6. Wifi off, then on.** Switch the wifi off (router, or stop the relay on the Pi for the other
flavour of the same test). Print three or four photos.
*Expect:* each is accepted as normal; `N Game Boy picture(s) waiting: no wifi.` every 10 s (with
the relay stopped instead: `failed (HTTP -1), trying again in ... s`); the LED blips every 2 s.
Switch wifi back on: `Wifi connected`, the uploads go one after another in order, then they print
in order. Optional: with wifi off keep printing until the Camera shows a printer error (the 17th
photo); the log says `Game Boy print REFUSED, no room`, the LED double-blips, and the 16 queued
photos still all arrive once wifi is back.
*Failure:* a lost photo, the banner appearing again (the board reset: copy the lines above it),
or uploads that never resume.

## After editing

- `firmware-combo/test_host/run.sh` must pass. `test_emu` plays the Game Boy and the uploader
  against the emulator and the ring; `test_printer` wires the printer driver to the emulator in
  software.
- Everything the clock interrupt calls must live in RAM. Check after a build:
  `python3 firmware-combo/check_isr.py .pio-core/packages/toolchain-xtensa-esp-elf/bin/xtensa-esp32-elf-objdump firmware-combo/.pio/build/nodemcu-32s/firmware.elf`
  It must end with `RESULT: ok, nothing in flash`.
