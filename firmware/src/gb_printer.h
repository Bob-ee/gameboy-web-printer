#pragma once
#include <Arduino.h>

// Drives a real Game Boy Printer by acting as the Game Boy (link master).
class GBPrinter {
 public:
  // Status byte bits reported by the printer.
  enum : uint8_t {
    ST_CHECKSUM_ERROR = 0x01,
    ST_BUSY = 0x02,
    ST_DATA_FULL = 0x04,
    ST_UNPROCESSED = 0x08,
    ST_PACKET_ERROR = 0x10,
    ST_PAPER_JAM = 0x20,
    ST_OTHER_ERROR = 0x40,  // includes head temperature
    ST_LOW_BATTERY = 0x80,
    ST_ANY_ERROR = 0xF1,
  };

  typedef void (*ProgressFn)(int page, int pages);

  void begin(int pinClock, int pinToPrinter, int pinFromPrinter);

  // True if a printer answered. *status receives its status byte.
  bool probe(uint8_t* status = nullptr);

  // Prints `rows` pixel rows (multiple of 16) of 2bpp Game Boy tile data,
  // 40 bytes per pixel row, as one continuous strip. Returns false on failure;
  // lastError() then describes it.
  bool print(const uint8_t* tiles, int rows, uint8_t exposure, uint8_t feedAfter,
             ProgressFn progress = nullptr);

  const char* lastError() const { return _error; }

  // Link speed. The printer is a link slave, so it follows whatever clock we give it; the Game Boy's own
  // speed (62 us half-clock, 100 us between bytes) is the safe default. A faster pair is only used after
  // speedTest() has shown the printer takes it without errors.
  static const int SAFE_HALF_US = 62, SAFE_GAP_US = 100;
  void setSpeed(int halfClockUs, int byteGapUs);
  int halfClockUs() const;
  int byteGapUs() const;
  bool isSafeSpeed() const { return halfClockUs() >= SAFE_HALF_US; }

  // Sends `rounds` full-size data packets of noise at this speed, each followed by a status check, then
  // clears the printer's buffer with init. Prints nothing. Returns how many rounds came back clean.
  int speedTest(int halfClockUs, int byteGapUs, int rounds);

 void rawStatus(uint8_t* rx, int halfClockUs);  // wiring diagnostic

 private:
  uint8_t xfer(uint8_t out);
  // Sends one packet. Returns false if no printer answered.
  bool packet(uint8_t cmd, const uint8_t* data, uint16_t len, uint8_t* status);
  bool checked(uint8_t cmd, const uint8_t* data, uint16_t len, const char* what);
  bool waitForPage();
  bool fail(const char* what, uint8_t status);

  int _clk = -1, _out = -1, _in = -1;
  char _error[96] = "";
};
