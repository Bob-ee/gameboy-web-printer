#pragma once
// Shared picture memory for the combined firmware.
//
// Everything the board stores is Game Boy tile data in 640-byte "bands"
// (160x16 px, one printer data packet). One fixed pool of bands, allocated
// once at boot, serves two owners:
//
//   PRINT  the job downloaded from the relay for the real printer
//          (up to 144 bands = 2304 rows, the relay's maximum)
//   GB     pictures received from the Game Boy that wait to be uploaded
//          (up to 144 bands held at once)
//
// The full pool is 216 bands (138,240 bytes), not 288: 144 for the biggest
// print job plus 72 that only the Game Boy side can ever use. So:
//   - the Game Boy side always has room for 8 Game Boy Camera pictures
//     (9 bands each), whatever the printer side is doing;
//   - it can hold up to 16 of them, or one 2304-row chained picture, while
//     the print job in memory is 1152 rows or shorter;
//   - a print job always gets its bands, at worst after the uploader has sent
//     a few waiting pictures (see takeJobBands() in main.cpp).
// The board may give the pool less than 216 bands if memory is short at boot
// (main.cpp, setup()). The rules stay the same; only the guaranteed share
// shrinks: it is always "whatever the biggest print job cannot use",
// total - 144 bands.
//
// Plain C++ with no Arduino dependencies, so test_host/ can run it on a PC.
// The pool does no locking: every call except ptr() must be made with the
// link lock held (the interrupt holds it already).

#include <stddef.h>
#include <stdint.h>

// Everything the clock interrupt can reach must live in RAM, not flash.
// Put the attribute on definitions only (IRAM_ATTR makes a new section name each use).
#if defined(ARDUINO_ARCH_ESP32)
#include <esp_attr.h>
#define EMU_ISR IRAM_ATTR
#else
#define EMU_ISR
#endif

class BandPool {
 public:
  static const uint16_t BAND_BYTES = 640;
  static const uint8_t PRINT_MAX = 144;      // 2304 rows
  static const uint8_t GB_MAX = 144;         // most the Game Boy side may hold
  static const uint8_t GB_GUARANTEED = 72;   // with a full pool: never available to the print side
  static const uint8_t TOTAL = PRINT_MAX + GB_GUARANTEED;  // 216, a full pool
  static const uint8_t NONE = 0xFF;

  enum Owner : uint8_t { GB = 0, PRINT = 1 };

  // Setup: hands the pool memory for `bands` more bands, up to TOTAL in all.
  bool addChunk(uint8_t* mem, uint16_t bands);
  uint8_t total() const { return total_; }
  // Bands the Game Boy side can count on even with a 2304-row print job in memory.
  uint8_t guaranteed() const { return total_ > PRINT_MAX ? (uint8_t)(total_ - PRINT_MAX) : 0; }

  // Address of a band. Safe without the lock: the table never changes after setup.
  uint8_t* ptr(uint8_t index) const;

  // Takes one band, or returns NONE if this owner may not have another.
  uint8_t take(Owner who);
  void give(Owner who, uint8_t index);

  // How many more bands this owner could take right now.
  uint8_t room(Owner who) const;
  uint8_t held(Owner who) const { return held_[who]; }
  uint8_t freeBands() const { return free_; }

  // While a print job is waiting for memory the Game Boy side is held to its
  // guaranteed share (setGbLimit(guaranteed())), so the bands the uploader
  // frees go to the job. Back to GB_MAX afterwards.
  void setGbLimit(uint8_t bands) { gbLimit_ = bands; }
  uint8_t gbLimit() const { return gbLimit_; }

 private:
  uint8_t* band_[TOTAL] = {};
  uint8_t stack_[TOTAL] = {};  // free band numbers; the top is at free_ - 1
  uint8_t total_ = 0;
  uint8_t free_ = 0;
  uint8_t held_[2] = {0, 0};
  uint8_t gbLimit_ = GB_MAX;
};
