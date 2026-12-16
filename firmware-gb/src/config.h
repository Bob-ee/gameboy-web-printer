#pragma once

// Link-cable wiring (NodeMCU ESP-32S GPIO numbers). Here the Game Boy is the
// master and this board pretends to be the printer.
//
//   Game Boy clock (SCK)       --[22k]--+--> GPIO 16      5 V line: NEEDS THE DIVIDER
//                                       +--[47k]--> GND
//   Game Boy serial out (SOUT) --[15k]--+--> GPIO 25      5 V line: NEEDS THE DIVIDER
//                                       +--[22k]--> GND
//   Game Boy serial in (SIN)   <-[4.7k]---- GPIO 19      open drain: we only ever pull it low
//   Game Boy ground            ------------ GND
//
// Measured on a Game Boy Color (5.1 V logic):
//  - Clock: while idle it is only held high by a weak pull-up inside the Game
//    Boy (about 26k), so a heavy divider drags it to the pin's switching point
//    (15k/22k gave 1.77 V). 22k/47k gives 2.66 V idle and at most 3.5 V when
//    the Game Boy drives the line.
//  - Serial in: the Game Boy pulls it up itself (30k to 45k). GPIO 19 lets go
//    for a 1 and pulls low for a 0, the same way the printer build drives the
//    printer. Through 4.7k the low is 0.47 V; through 10k it would be about
//    1.2 V, too high.
// The dividers also hold both inputs low while the cable is unplugged, so no
// stray clock edges arrive, and the series resistors keep two outputs from
// fighting if the data wires get swapped.
// NEVER connect the ESP32's 5V/VIN pin to the cable: the cable's 5 V wire is the
// Game Boy's own supply. Leave that wire unconnected.
#define PIN_GB_CLOCK 16      // <- Game Boy clock, through 22k/47k divider (was 18; moved away from 19)
#define PIN_GB_DATA_IN 25    // <- Game Boy serial out, through 15k/22k divider (was 23; other header)
#define PIN_GB_DATA_OUT 19   // -> Game Boy serial in, through 4.7k, open drain

#define PIN_LED 2  // on-board blue LED

// Longest picture kept: 16 chained Game Boy frames (same limit as the printer bridge).
#define MAX_ROWS 2304
#define BYTES_PER_ROW 40  // 160 px, 2 bits per pixel
#define TILE_BUFFER_SIZE (MAX_ROWS * BYTES_PER_ROW)

// Exposure sent to the relay when the Game Boy gave none (0x40 is what games use).
#define DEFAULT_EXPOSURE 0x40

// Network work only starts once the link cable has been silent this long.
#define LINK_IDLE_MS 300

#define PING_INTERVAL_MS 20000
#define UPLOAD_ATTEMPTS 4
#define UPLOAD_RETRY_MS 5000
