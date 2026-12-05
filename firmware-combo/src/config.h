#pragma once
// Combined firmware: one NodeMCU ESP-32S with two link ports.
//
// ---------------------------------------------------------------------------
// Printer side: this board is the Game Boy (clock master), the cable goes to
// the real Game Boy Printer. Same pins and resistors as firmware/, so
// firmware/wiring-printer.png stays valid for this half. Right-hand header.
//
//   GPIO 18 ---[1k]---> printer clock
//   GPIO 23 ---[1k]---> printer serial in
//   GPIO 19 <--+--[10k]--- printer serial out      5 V line: NEEDS THE DIVIDER
//              +--[20k]--- GND
#define PIN_PRN_CLOCK 18
#define PIN_PRN_DATA_OUT 23
#define PIN_PRN_DATA_IN 19

// ---------------------------------------------------------------------------
// Game Boy side: this board is the printer (clock slave), the cable goes to
// the Game Boy. Three pins next to each other on the LEFT-hand header, so the
// two cables cannot be mixed up.
//
//   Game Boy clock      --[10k]--+--> GPIO 34      5 V line: NEEDS THE DIVIDER
//                                +--[20k]--> GND
//   Game Boy serial out --[10k]--+--> GPIO 35      5 V line: NEEDS THE DIVIDER
//                                +--[20k]--> GND
//   Game Boy serial in  <--[1k]------ GPIO 32      driven by us at 3.3 V
//
// Why these three:
//   - 34 and 35 are input-only pins. Nothing in software can ever turn them
//     into outputs, so a bug cannot make the board fight the Game Boy on its
//     clock or data line. They have no internal pull resistors, which does not
//     matter here: the 20k leg of each divider holds the pin low when the
//     cable is unplugged or the Game Boy is off, so no stray clock edges.
//   - 36 and 39 are input-only too but were avoided: the chip is known to
//     pull them low for a few tens of nanoseconds when wifi powers its
//     analogue parts up, which on a clock input would be a false edge.
//   - 32 is an ordinary pin with no start-up job. During reset and boot it
//     is a floating input (no pull, no boot messages, no PWM burst, unlike
//     1, 3, 5, 14 and 15), so until setup() drives it low the Game Boy just
//     sees its own pull-up, which reads as "no printer". No glitch risk.
//   - None of them is a strapping pin (0, 2, 5, 12, 15) or a flash pin (6-11),
//     and none is shared with the printer side or the LED.
//
// NEVER connect the ESP32's 5V/VIN pin to either cable. Each cable's 5 V wire
// is the other device's own supply. Tape both off.
#define PIN_GB_CLOCK 34
#define PIN_GB_DATA_IN 35
#define PIN_GB_DATA_OUT 32

#define PIN_LED 2  // on-board blue LED (see README.md for what it shows)

// ---------------------------------------------------------------------------
// Picture memory. The sizes themselves live in band_pool.h and printer_emu.h
// (plain C++, shared with the host tests):
//   one band            640 bytes (160x16 px, 2 bits per pixel)
//   longest picture     144 bands = 2304 rows, both for a print job and for a
//                       picture from the Game Boy (same limit as the relay)
//   pool                216 bands = 138,240 bytes, allocated at boot in 24
//                       pieces of 5,760 bytes (no big contiguous block needed)
//   Game Boy ring       16 pictures at most; 8 Game Boy Camera pictures are
//                       guaranteed whatever the printer side is doing
#define BYTES_PER_ROW 40
#define MAX_ROWS 2304
#define POOL_CHUNK_BANDS 9

// Memory that must stay free for everything else when the pool has been
// allocated (measured in setup(), before wifi and the tasks start): about
// 50 KB for wifi, 20 KB of task stacks, the rest for network traffic. If the
// full pool would leave less than this, the pool gets fewer pieces (never
// fewer than POOL_MIN_CHUNKS) and the boot log says how many pictures are
// still guaranteed. Nobody has measured this on the real board yet: read the
// boot log and the q key, then adjust if needed.
#define HEAP_RESERVE_BYTES 100000
#define POOL_MIN_CHUNKS 20  // 180 bands: a 2304-row job plus 4 Camera pictures

// Status bit the Game Boy gets when the ring is full. 0x40 is the real
// printer's "other error" (it uses it for an overheated print head, where the
// advice is also "wait a moment and try again"). See README.md.
#define GB_FULL_STATUS 0x40

// Exposure used when none was given (0x40 is what games use).
#define DEFAULT_EXPOSURE 0x40

// ---------------------------------------------------------------------------
// Timing.

// An upload or ping starts once the Game Boy has been silent this long...
#define LINK_IDLE_MS 300
// ...but a finished picture never waits for silence longer than this.
#define UPLOAD_MAX_HOLD_MS 10000

#define PING_INTERVAL_MS 20000

// Wait after a failed upload: 2 s, 4 s, 8 s, 15 s, then every 30 s, for ever.
#define UPLOAD_BACKOFF_MS {2000, 4000, 8000, 15000, 30000}
// A picture the relay itself refuses (HTTP 400/413: "not a size the printer
// accepts") can never succeed. After this many refusals it is dropped so it
// cannot block the pictures behind it.
#define UPLOAD_REJECT_LIMIT 3

// How long a downloaded print job waits for pool memory that Game Boy
// pictures are still using, before it is handed back to the relay to retry.
#define PRINT_MEMORY_WAIT_MS 20000

// ---------------------------------------------------------------------------
// Tasks. Core 0 is where wifi and the network stack run; core 1 is kept for
// the two link cables.
#define CORE_LINK 1
#define CORE_NET 0
#define STACK_PRINTER 4096
#define STACK_NET 8192
