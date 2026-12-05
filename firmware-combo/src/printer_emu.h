#pragma once
// Game Boy Printer emulator core: packet parser, status state machine and a
// queue ("ring") of finished pictures waiting to be uploaded.
// Plain C++ with no Arduino dependencies, so test_host/ can run it on a PC.
//
// Based on firmware-gb/src/printer_emu.*. What changed for the combined
// firmware: pictures are stored as lists of 640-byte bands from a BandPool,
// a finished picture joins a ring instead of sitting in the one buffer, and a
// new picture never replaces an unsent one. When there is no room the Game
// Boy is told so with a printer error status.
//
// Protocol reference: Pan Docs, https://gbdev.io/pandocs/Gameboy_Printer.html
// RLE format: Shonumi, https://shonumi.github.io/articles/art2.html and the
// decoder in mofosyne/arduino-gameboy-printer-emulator (gbp_pkt.cpp).

#include <stddef.h>
#include <stdint.h>

#include "band_pool.h"

class PrinterEmu {
 public:
  enum : uint8_t { CMD_INIT = 0x01, CMD_PRINT = 0x02, CMD_DATA = 0x04, CMD_STATUS = 0x0F };

  enum : uint8_t {
    ST_CHECKSUM_ERROR = 0x01,
    ST_PRINTING = 0x02,
    ST_DATA_FULL = 0x04,
    ST_UNPROCESSED = 0x08,
    ST_PACKET_ERROR = 0x10,
    ST_PAPER_JAM = 0x20,
    ST_OTHER_ERROR = 0x40,
    ST_LOW_BATTERY = 0x80,
  };

  static const uint16_t BAND_BYTES = BandPool::BAND_BYTES;  // one data packet: 160x16 px of 2bpp tiles
  static const uint8_t SLOTS = 16;       // finished pictures the ring can hold
  static const uint8_t PAGE_BANDS = 9;   // a real printer's buffer: 160x144, one Game Boy Camera picture
  static const uint8_t MAX_BANDS = BandPool::GB_MAX;  // longest picture: 2304 rows
  static const uint32_t BIT_TIMEOUT_US = 5000;       // clock quiet mid-byte: drop the partial byte
  static const uint32_t PACKET_TIMEOUT_US = 100000;  // printer forgets a half-received packet
  static const uint32_t CHAIN_TIMEOUT_US = 2000000;  // zero-margin print with nothing after it
  static const uint32_t REFUSAL_HOLD_US = 1000000;   // see finishPacket()

  // One finished packet, queued for the main loop (logging, LED).
  struct PacketRecord {
    uint8_t cmd;
    uint8_t compression;
    uint16_t len;
    uint8_t checksumOk;
    uint8_t status;  // what we answered
  };

  // A finished picture at the front of the ring.
  struct Picture {
    uint32_t seq;         // 1, 2, 3... in the order the Game Boy sent them
    uint16_t bands;       // 640 bytes each
    uint8_t exposure;
    const uint8_t* band;  // pool band numbers, top of the picture first
  };

  struct Info {
    size_t bufferedBytes;  // received for the picture now arriving, printed or not
    size_t printedBytes;   // of those, covered by a print command
    uint8_t queued;        // finished pictures waiting in the ring
    uint8_t queuedMax;     // most that ever waited at once
    bool refusing;         // the Game Boy is currently being told "no room"
    bool printing;         // pretending to print
    uint8_t exposure;      // from the latest print command
    uint8_t lastPrint[4];  // sheets, margins, palette, exposure
    uint8_t lastStatus;
    uint32_t packets, dataPackets, prints, checksumErrors, packetErrors;
    uint32_t timeouts, resyncs, logOverruns;
    uint32_t pictures;     // finished pictures accepted into the ring
    uint32_t refusals;     // print attempts turned away because there was no room
    // Shortest and longest time between two clock edges inside one byte. The
    // Game Boy's clock is crystal-steady, so the spread is how late (or early)
    // the interrupt ran. 0xFFFFFFFF / 0 until a byte has been seen.
    uint32_t bitGapMinUs, bitGapMaxUs;
  };

  // `fullStatus` is the status bit the Game Boy gets when there is no room.
  void begin(BandPool* pool, uint8_t fullStatus = ST_OTHER_ERROR);

  // --- interrupt side -------------------------------------------------------
  // Call on every rising clock edge with the bit sampled from the Game Boy.
  // Returns the level to put on the output line right away: it is the bit the
  // Game Boy will sample on the NEXT rising edge.
  uint8_t clockBit(uint8_t in, uint32_t nowUs);

  // --- task side ------------------------------------------------------------
  // All of these except popRecord() and lastEdgeUs() must be called with the
  // clock interrupt locked out (the link lock in main.cpp).

  // Housekeeping: ends the simulated print, applies the packet timeout, and
  // closes a zero-margin picture after 2 s of silence.
  void tick(uint32_t nowUs);
  void getInfo(Info* out) const;
  void resetBitGaps();

  // The oldest finished picture, if any. Its bands do not change until
  // popPicture(), so they can be read afterwards WITHOUT the lock.
  bool peekPicture(Picture* out) const;
  // Removes that picture and frees its memory. False if `seq` is not the oldest.
  bool popPicture(uint32_t seq);

  // For the built-in test picture: same path a checked data packet / print takes.
  // False means no room (anything half-built has been thrown away again).
  bool injectData(const uint8_t* data, uint16_t len);
  bool injectPrint(uint8_t margins, uint8_t exposure);

  // Lock-free (single producer in the interrupt, single consumer in a task).
  bool popRecord(PacketRecord* out);
  uint32_t lastEdgeUs() const { return lastEdgeUs_; }

  // For tests: band `i` of the picture now arriving (nullptr if there is none).
  const uint8_t* openBand(uint16_t i) const;

 private:
  enum State : uint8_t {
    S_SYNC,  // hunting bit by bit for 0x88 0x33
    S_CMD,
    S_COMPRESSION,
    S_LEN_LO,
    S_LEN_HI,
    S_DATA,
    S_SUM_LO,
    S_SUM_HI,
    S_ACK,     // the 0x81 byte is going out
    S_STATUS,  // the status byte is going out
  };

  struct Slot {
    uint32_t seq;
    uint8_t exposure;
    uint8_t count;            // bands
    uint8_t band[MAX_BANDS];  // pool band numbers
  };

  uint8_t onByte(uint8_t b, uint32_t nowUs);
  void payloadByte(uint8_t b);
  void finishPacket(uint32_t nowUs);
  bool commitData();
  void doPrint(uint32_t nowUs);
  void updatePrinting(uint32_t nowUs);
  uint8_t status() const;
  Slot* openSlot();
  bool roomForPage() const;
  void trimOpen();
  void finishPicture();
  void refuse();

  // Link layer.
  volatile uint32_t lastEdgeUs_ = 0;
  uint16_t shift_ = 0;
  uint8_t bits_ = 0;
  uint8_t txByte_ = 0;  // byte currently being shifted out
  State state_ = S_SYNC;
  uint32_t gapMin_ = 0xFFFFFFFF, gapMax_ = 0;

  // Packet being received.
  uint8_t cmd_ = 0, compression_ = 0;
  uint16_t len_ = 0, remaining_ = 0;
  uint16_t sum_ = 0, rxSum_ = 0;
  bool pktError_ = false;
  uint8_t replyStatus_ = 0;
  uint8_t printArgs_[4] = {0, 0, 0, 0};
  uint8_t printArgCount_ = 0;
  // Payload is staged here and only copied to the picture once the checksum matched.
  uint8_t stage_[BAND_BYTES];
  uint16_t stageLen_ = 0;
  uint8_t rleLeft_ = 0;
  bool rleRepeat_ = false;

  // Picture storage. Finished pictures are slots head_ .. head_+ready_-1
  // (wrapping); the picture now arriving builds up in the slot after them.
  BandPool* pool_ = nullptr;
  Slot slots_[SLOTS];
  uint8_t head_ = 0;
  uint8_t ready_ = 0;
  uint8_t readyMax_ = 0;
  uint32_t seq_ = 0;
  size_t used_ = 0;       // bytes received for the picture now arriving
  size_t printed_ = 0;    // bytes of it covered by print commands
  uint8_t openBands_ = 0; // pool bands it holds

  // Printer state.
  bool printing_ = false;
  bool full_ = false;
  bool refused_ = false;  // no room: answer with fullStatus_ until there is
  uint8_t fullStatus_ = ST_OTHER_ERROR;
  uint32_t printStartUs_ = 0, printDurUs_ = 0;
  uint32_t lastJobUs_ = 0;  // last init/data/print packet (status polls do not count)
  uint8_t exposure_ = 0;
  uint8_t lastPrint_[4] = {0, 0, 0, 0};

  // Counters.
  uint32_t packets_ = 0, dataPackets_ = 0, prints_ = 0, checksumErrors_ = 0, packetErrors_ = 0;
  uint32_t timeouts_ = 0, resyncs_ = 0, logOverruns_ = 0, pictures_ = 0, refusals_ = 0;

  static const uint8_t RING_SIZE = 32;  // power of two
  PacketRecord ring_[RING_SIZE];
  volatile uint8_t ringHead_ = 0, ringTail_ = 0;
};
