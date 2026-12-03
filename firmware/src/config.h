#pragma once

// Link-cable wiring (NodeMCU ESP-32S GPIO numbers).
#define PIN_GB_CLOCK 18  // -> printer clock (via 1k series resistor)
#define PIN_GB_TO_PRINTER 23  // -> printer serial in (via 1k series resistor)
#define PIN_GB_FROM_PRINTER 19  // <- printer serial out, THROUGH THE 10k/20k DIVIDER (5V!)

#define PIN_LED 2  // on-board blue LED: flashes when a job arrives, on while printing

// Longest strip the device accepts: 16 chained Game Boy frames.
#define MAX_ROWS 2304
#define BYTES_PER_ROW 40  // 160 px, 2 bits per pixel
#define TILE_BUFFER_SIZE (MAX_ROWS * BYTES_PER_ROW)

// Exposure the printer accepts is 0x00-0x7F; 0x40 is what games use.
#define DEFAULT_EXPOSURE 0x40
