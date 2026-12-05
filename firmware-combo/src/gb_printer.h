#pragma once
#include <Arduino.h>

// Drives a real Game Boy Printer by acting as the Game Boy (link master).
// From firmware/src/gb_printer.*, with two changes for the combined firmware:
// the picture is fetched one 640-byte band at a time through a callback (it
// lives in pool bands, not one long buffer), and the driver measures how much
// its own timing gets stretched by whatever else the board is doing.
//
// It never masks interrupts and takes no locks: it is the clock master, so
// being interrupted only stretches a clock pulse. Only one task may use it.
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

  static const int BAND_BYTES = 640;   // one data packet = 160x16 px
  static const int ROWS_PER_BAND = 16;

  typedef void (*ProgressFn)(int page, int pages);
  // Returns the 640 bytes of band `index` (0 = top of the picture).
  typedef const uint8_t* (*BandFn)(int index, void* ctx);

  struct Stats {
    uint32_t packets;
    uint32_t noAnswer;        // packets the printer did not acknowledge
    // Longest time from the start of one byte to the start of the next inside
    // a packet. About 1.3 ms when nothing interrupts.
    uint32_t maxByteUs;
    // Longest silence between two packets of one print. The printer forgets
    // the job after 100 ms of silence.
    uint32_t maxPacketGapMs;
  };

  void begin(int pinClock, int pinToPrinter, int pinFromPrinter);

  // True if a printer answered. *status receives its status byte.
  bool probe(uint8_t* status = nullptr);

  // Prints `rows` pixel rows (multiple of 16) of 2bpp Game Boy tile data as
  // one continuous strip. Returns false on failure; lastError() then describes it.
  bool print(BandFn bandAt, void* ctx, int rows, uint8_t exposure, uint8_t feedAfter,
             ProgressFn progress = nullptr);

  const char* lastError() const { return _error; }
  Stats stats() const { return _stats; }
  void resetStats();

 private:
  uint8_t xfer(uint8_t out);
  // Sends one packet. Returns false if no printer answered.
  bool packet(uint8_t cmd, const uint8_t* data, uint16_t len, uint8_t* status);
  bool checked(uint8_t cmd, const uint8_t* data, uint16_t len, const char* what);
  bool waitForPage();
  bool fail(const char* what, uint8_t status);

  int _clk = -1, _out = -1, _in = -1;
  char _error[96] = "";
  Stats _stats = {0, 0, 0, 0};
  uint32_t _lastByteUs = 0;
  bool _midPacket = false;
  uint32_t _lastPacketEndMs = 0;
  bool _midJob = false;
};
