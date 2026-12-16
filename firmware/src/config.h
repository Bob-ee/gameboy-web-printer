#pragma once

// Link-cable wiring (NodeMCU ESP-32S GPIO numbers). Drawing: firmware/wiring-printer.png.
//
// Printer-side circuit, as proven on the bench (first real print). Pin numbers
// are the link plug's; the colours are the one cable it was built with.
//
//   pin 6 ground             (red)   ------------------- GND
//   pin 5 clock              (blue)  ---[10k]----------- GPIO 16   open drain
//   pin 3 printer serial in  (green) ---[10k]----------- GPIO 25   open drain
//   pin 2 printer serial out (brown) ---A---[10k]------- GPIO 19   input
//                                       A---[10k]------- 3V3       pull-up
//   pin 1 5 V (white), pin 4 (yellow), bare shield: not connected, tape off.
//
// - The printer's serial out does not drive a high into a load. It needs the
//   10k pull-up from node A (the cable side of the series resistor) to 3V3.
//   NO resistor to ground on that line: with the old 10k series + 20k to
//   ground divider every reply byte read 0x00 and the printer looked dead.
// - Clock and serial in are driven low only (OUTPUT_OPEN_DRAIN, see
//   GBPrinter::begin). The printer's own pull-ups make the highs: the open
//   wires sit at 4.3 V. Whether plain 3.3 V push-pull would also work was
//   never isolated, because the reply-line fault masked everything.
// - Series resistors: 1k to 10k, 10k tested.
#define PIN_GB_CLOCK 16  // -> printer clock, 10k in series, open drain (was 18; moved to keep it away from GPIO 19)
#define PIN_GB_TO_PRINTER 25  // -> printer serial in, 10k in series, open drain (was 23; moved to the other header)
#define PIN_GB_FROM_PRINTER 19  // <- printer serial out, 10k in series, 10k pull-up to 3V3 on the cable side

#define PIN_LED 2  // on-board blue LED: flashes when a job arrives, on while printing

// Longest strip the device accepts: 16 chained Game Boy frames.
#define MAX_ROWS 2304
#define BYTES_PER_ROW 40  // 160 px, 2 bits per pixel
#define TILE_BUFFER_SIZE (MAX_ROWS * BYTES_PER_ROW)

// Exposure the printer accepts is 0x00-0x7F; 0x40 is what games use.
#define DEFAULT_EXPOSURE 0x40
