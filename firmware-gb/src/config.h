#pragma once

// Link-cable wiring (NodeMCU ESP-32S GPIO numbers). Here the Game Boy is the
// master and this board pretends to be the printer.
//
//   Game Boy clock (SCK)       --[10k]--+--> GPIO 18      5 V line: NEEDS THE DIVIDER
//                                       +--[20k]--> GND
//   Game Boy serial out (SOUT) --[10k]--+--> GPIO 23      5 V line: NEEDS THE DIVIDER
//                                       +--[20k]--> GND
//   Game Boy serial in (SIN)   <---[1k]---- GPIO 19      driven by us at 3.3 V; the 1k keeps two
//                                                     outputs from fighting if the data wires get swapped
//   Game Boy ground            ------------ GND
//
// The two dividers bring the Game Boy's 5 V down to 3.3 V (ESP32 pins are not
// 5 V tolerant). They also hold both inputs low while the cable is unplugged,
// so no stray clock edges arrive.
// NEVER connect the ESP32's 5V/VIN pin to the cable: the cable's 5 V wire is the
// Game Boy's own supply. Leave that wire unconnected.
#define PIN_GB_CLOCK 18      // <- Game Boy clock, through 10k/20k divider
#define PIN_GB_DATA_IN 23    // <- Game Boy serial out, through 10k/20k divider
#define PIN_GB_DATA_OUT 19   // -> Game Boy serial in, through a 1k series resistor (3.3 V)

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
