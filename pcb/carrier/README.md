# Link cable carrier board

A small 2-layer board that a NodeMCU-32S (38-pin ESP32 dev board, pin rows 22.86 mm apart) plugs or solders onto.
It replaces the hand-soldered resistors on the two soldering sheets (`firmware/wiring-printer.png`,
`firmware-gb/wiring-gameboy.png`). One design does both jobs: which resistors you fit decides whether a board is
the printer side or the Game Boy side.

Board: 35.7 x 49.5 mm, 2 layers, 1.6 mm. Pictures: `carrier-top.png`, `carrier-bottom.png`.

Not built or ordered yet. It's routed for the original pins (clock GPIO 18, data GPIO 23). The firmware has since
moved those to GPIO 16 and 25, so if you build this board, set them back to 18 and 23 in `config.h`.

## Which resistors to fit

| | Printer side | Game Boy side | What it does |
| --- | --- | --- | --- |
| R1 | 10k | 22k | blue (clock) to GPIO 18 |
| R2 | empty | 47k | GPIO 18 to ground |
| R3 | 10k | 15k | green to GPIO 23 |
| R4 | empty | 22k | GPIO 23 to ground |
| R5 | 10k | 4.7k | brown to GPIO 19 |
| R6 | 10k | **empty** | brown wire to 3V3 |
| R7 | 10k, optional | 10k, optional | EN to 3V3 (only needed if a board will not boot or flash by itself) |

Never fit R6 on a Game Boy side board: the Game Boy's line is 5 V and R6 would tie it to the 3.3 V rail.
The same table is printed on the back of the board.

## Building one

1. Tick the PRINTER or GAME BOY box on the board with a marker.
2. Fit the resistors for that side. They sit between the two pin rows. If the dev board will be soldered straight
   onto the carrier, fit the resistors on the back (the labels are on both sides); with socket strips there is room
   for them on the front, under the dev board.
3. Mount the dev board with its antenna over the "ANTENNA END" mark and its USB socket at "USB END". The square pad
   is 3V3.
4. Link cable wires go in the pads marked by colour: GRN, RED, BRN, BLU. White, yellow and the shield stay unconnected.
   A zip tie through the two plain holes holds the cable.
5. `+5V` and `GND` at the bottom are a power input wired to the dev board's 5V pin, for a battery in the backpack.
   Do not feed them while USB is plugged in unless the supply is the same 5 V.

## Ordering

Upload `carrier-gerbers.zip` to JLCPCB, PCBWay or OSH Park. Settings: 2 layers, 1.6 mm thick, 1 oz copper, HASL
finish, any colour, quantity 5. No assembly service is needed.

## Files

- `carrier.kicad_sch`, `carrier.kicad_pcb`, `carrier.kicad_pro`: the design. They were saved by a KiCad nightly
  (10.99), so a stable KiCad release may refuse to open them.
- `parts.kicad_sym`, `parts.pretty/`: the project's own symbols and footprints.
- `fab/`: gerbers and drill files; `carrier-gerbers.zip` is the same files in one upload.
- `scripts/`: how it was built. From this folder: `python3 scripts/make_libs.py`, `cad run scripts/schematic.py`,
  `cad run scripts/board.py` (rebuilds the board from nothing), `cad run scripts/check.py`.

## Not yet checked on hardware

The pin order and row spacing come from a public NodeMCU-32S pinout and the measured board width (25.9 mm), not
from a caliper on the pin rows. Before ordering, measure that the two pin rows of your dev board are 22.86 mm
apart, centre to centre (0.9 inch: on a breadboard the rows sit nine holes apart).
