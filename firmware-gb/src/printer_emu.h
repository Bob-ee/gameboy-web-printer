#pragma once
// Game Boy Printer emulator core: packet parser and status state machine.
// Plain C++ with no Arduino dependencies, so test_host/ can run it on a PC.
//
// Protocol reference: Pan Docs, https://gbdev.io/pandocs/Gameboy_Printer.html
// RLE format: Shonumi, https://shonumi.github.io/articles/art2.html and the
// decoder in mofosyne/arduino-gameboy-printer-emulator (gbp_pkt.cpp).

#include <stddef.h>
#include <stdint.h>

// Everything reachable from clockBit() runs inside the clock interrupt.
// Put the attribute on definitions only (IRAM_ATTR makes a new section name each use).
#if defined(ARDUINO_ARCH_ESP32)
#include <esp_attr.h>
#define EMU_ISR IRAM_ATTR
#else
#define EMU_ISR
#endif

class PrinterEmu {
 public:
  enum : uint8_t { CMD_INIT = 0x01, CMD_PRINT = 0x02, CMD_DATA = 0x04, CMD_STATUS = 0x0F };

  enum : uint8_t {
    ST_CHECKSUM_ERROR = 0x01,
    ST_PRINTING = 0x02,
    ST_DATA_FULL = 0x04,
    ST_UNPROCESSED = 0x08,
    ST_PACKET_ERROR = 0x10,
  };

  static const uint16_t BAND_BYTES = 640;          // one data packet: 160x16 px of 2bpp tiles
  static const uint32_t BIT_TIMEOUT_US = 5000;     // clock quiet mid-byte: drop the partial byte
  static const uint32_t PACKET_TIMEOUT_US = 100000;  // printer forgets a half-received packet
  static const uint32_t CHAIN_TIMEOUT_US = 2000000;  // zero-margin print with nothing after it

  // One finished packet, queued for the main loop (logging, LED).
  struct PacketRecord {
    uint8_t cmd;
    uint8_t compression;
    uint16_t len;
    uint8_t checksumOk;
    uint8_t status;  // what we answered
  };

  struct Info {
    size_t bufferedBytes;  // received for the current picture, printed or not
    size_t printedBytes;   // covered by a print command: this is the picture
    bool complete;         // picture finished, waiting to be sent
    bool printing;
    uint32_t generation;   // changes whenever the picture buffer is reused
    uint8_t exposure;      // from the latest print command
    uint8_t lastPrint[4];  // sheets, margins, palette, exposure
    uint8_t lastStatus;
    uint32_t packets, dataPackets, prints, checksumErrors, packetErrors;
    uint32_t timeouts, resyncs, overflows, droppedPictures, logOverruns;
  };

  // `tiles` must stay valid forever; capacity must be a multiple of 640.
  void begin(uint8_t* tiles, size_t capacity);

  // --- interrupt side -------------------------------------------------------
  // Call on every rising clock edge with the bit sampled from the Game Boy.
  // Returns the level to put on the output line right away: it is the bit the
  // Game Boy will sample on the NEXT rising edge.
  uint8_t clockBit(uint8_t in, uint32_t nowUs);

  // --- main-loop side -------------------------------------------------------
  // All of these except popRecord() and lastEdgeUs() must be called with the
  // clock interrupt masked.

  // Housekeeping: ends the simulated print, applies the packet timeout, and
  // closes a zero-margin picture after 2 s of silence.
  void tick(uint32_t nowUs);
  void getInfo(Info* out) const;

  // Copies part of the finished picture. False if the buffer was reused since
  // `generation` was read (the copy must then be thrown away).
  bool copyOut(uint32_t generation, size_t offset, uint8_t* dst, size_t n) const;

  // Frees the buffer after the picture has been dealt with.
  void release(uint32_t generation);
  // Throws away everything buffered.
  void clear();

  // For the built-in test picture: same path a checked data packet / print takes.
  bool injectData(const uint8_t* data, uint16_t len);
  void injectPrint(uint8_t margins, uint8_t exposure);

  // Lock-free (single producer in the ISR, single consumer in the main loop).
  bool popRecord(PacketRecord* out);
  uint32_t lastEdgeUs() const { return lastEdgeUs_; }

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

  uint8_t onByte(uint8_t b, uint32_t nowUs);
  void payloadByte(uint8_t b);
  void finishPacket(uint32_t nowUs);
  bool commitData();
  void doPrint(uint32_t nowUs);
  void updatePrinting(uint32_t nowUs);
  uint8_t status() const;

  // Link layer.
  volatile uint32_t lastEdgeUs_ = 0;
  uint16_t shift_ = 0;
  uint8_t bits_ = 0;
  uint8_t txByte_ = 0;  // byte currently being shifted out
  State state_ = S_SYNC;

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

  // Picture buffer.
  uint8_t* tiles_ = nullptr;
  size_t capacity_ = 0;
  size_t used_ = 0;     // bytes received
  size_t printed_ = 0;  // bytes covered by print commands
  bool complete_ = false;
  volatile uint32_t generation_ = 1;

  // Printer state.
  bool printing_ = false;
  bool full_ = false;
  uint32_t printStartUs_ = 0, printDurUs_ = 0;
  uint32_t lastJobUs_ = 0;  // last init/data/print packet (status polls do not count)
  uint8_t exposure_ = 0;
  uint8_t lastPrint_[4] = {0, 0, 0, 0};

  // Counters.
  uint32_t packets_ = 0, dataPackets_ = 0, prints_ = 0, checksumErrors_ = 0, packetErrors_ = 0;
  uint32_t timeouts_ = 0, resyncs_ = 0, overflows_ = 0, dropped_ = 0, logOverruns_ = 0;

  static const uint8_t RING_SIZE = 32;  // power of two
  PacketRecord ring_[RING_SIZE];
  volatile uint8_t ringHead_ = 0, ringTail_ = 0;
};
