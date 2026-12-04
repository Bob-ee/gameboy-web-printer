#include "printer_emu.h"

#include <string.h>

// Note for anyone editing the interrupt path (everything marked EMU_ISR):
// no heap, no printing, no blocking, and no `switch` (the compiler may turn a
// switch into a jump table that lives in flash instead of RAM).

namespace {
const uint16_t SYNC_WORD = 0x8833;
const uint8_t ACK_BYTE = 0x81;  // "a printer is here"
// Pretend printing takes this long: long enough that the Game Boy sees
// "printing" at least once, short enough that nobody waits for paper.
const uint32_t PRINT_BASE_US = 400000;
const uint32_t PRINT_PER_BAND_US = 100000;
const uint32_t PRINT_MAX_US = 2000000;
}  // namespace

void PrinterEmu::begin(uint8_t* tiles, size_t capacity) {
  tiles_ = tiles;
  capacity_ = capacity - capacity % BAND_BYTES;
  used_ = printed_ = 0;
  complete_ = false;
  state_ = S_SYNC;
  bits_ = 0;
  shift_ = 0;
  txByte_ = 0;
}

// ---------------------------------------------------------------------------
// Link layer: one call per rising clock edge.

uint8_t EMU_ISR PrinterEmu::clockBit(uint8_t in, uint32_t nowUs) {
  uint32_t gap = nowUs - lastEdgeUs_;
  lastEdgeUs_ = nowUs;
  if (gap > BIT_TIMEOUT_US) {
    // The Game Boy sends the 8 bits of a byte back to back. A pause this long
    // means whatever bits we hold are not part of the byte that starts now.
    if (state_ != S_SYNC && gap > PACKET_TIMEOUT_US) {
      state_ = S_SYNC;  // packet abandoned half way: forget it
      txByte_ = 0;
      ++timeouts_;
    } else if (bits_ != 0) {
      ++resyncs_;
    }
    bits_ = 0;
    shift_ = 0;
  }

  shift_ = (uint16_t)((shift_ << 1) | (in & 1));

  if (state_ == S_SYNC) {
    // Slide over the bit stream until the magic bytes line up, so a stray
    // clock pulse (cable plugged in mid-way) cannot leave us misaligned.
    if (shift_ == SYNC_WORD) {
      state_ = S_CMD;
      bits_ = 0;
      shift_ = 0;
      txByte_ = 0;
    }
    return 0;
  }

  if (++bits_ < 8) return (txByte_ >> (7 - bits_)) & 1;

  // Byte complete. Choose the reply for the next byte now: its first bit has
  // to be on the wire before the Game Boy's next rising edge.
  bits_ = 0;
  uint8_t b = (uint8_t)shift_;
  shift_ = 0;
  txByte_ = onByte(b, nowUs);
  return txByte_ >> 7;
}

// Returns the byte to send while the Game Boy clocks out its next byte.
uint8_t EMU_ISR PrinterEmu::onByte(uint8_t b, uint32_t nowUs) {
  if (state_ == S_DATA) {
    sum_ += b;
    payloadByte(b);
    if (--remaining_ == 0) state_ = S_SUM_LO;
    return 0;
  }
  if (state_ == S_CMD) {
    cmd_ = b;
    sum_ = b;
    state_ = S_COMPRESSION;
    return 0;
  }
  if (state_ == S_COMPRESSION) {
    compression_ = b;
    sum_ += b;
    state_ = S_LEN_LO;
    return 0;
  }
  if (state_ == S_LEN_LO) {
    len_ = b;
    sum_ += b;
    state_ = S_LEN_HI;
    return 0;
  }
  if (state_ == S_LEN_HI) {
    len_ |= (uint16_t)b << 8;
    sum_ += b;
    remaining_ = len_;
    stageLen_ = 0;
    printArgCount_ = 0;
    rleLeft_ = 0;
    rleRepeat_ = false;
    // Oversized payloads are still clocked through (to stay in step) but not stored.
    pktError_ = (cmd_ == CMD_DATA && len_ > BAND_BYTES) || (cmd_ == CMD_PRINT && len_ != 4);
    state_ = len_ ? S_DATA : S_SUM_LO;
    return 0;
  }
  if (state_ == S_SUM_LO) {
    rxSum_ = b;
    state_ = S_SUM_HI;
    return 0;
  }
  if (state_ == S_SUM_HI) {
    rxSum_ |= (uint16_t)b << 8;
    finishPacket(nowUs);  // works out the status byte too
    state_ = S_ACK;
    return ACK_BYTE;  // goes out during the first of the two trailing bytes
  }
  if (state_ == S_ACK) {
    state_ = S_STATUS;
    return replyStatus_;  // goes out during the second trailing byte
  }
  // S_STATUS: packet over, stay silent and hunt for the next sync word.
  state_ = S_SYNC;
  return 0;
}

void EMU_ISR PrinterEmu::payloadByte(uint8_t b) {
  if (cmd_ == CMD_PRINT) {
    if (printArgCount_ < 4) printArgs_[printArgCount_++] = b;
    return;
  }
  if (cmd_ != CMD_DATA || pktError_) return;

  if (!compression_) {
    if (stageLen_ < BAND_BYTES) stage_[stageLen_++] = b;
    else pktError_ = true;
    return;
  }

  // RLE. Control byte with bit 7 set: repeat the next byte (low 7 bits + 2)
  // times. Bit 7 clear: (low 7 bits + 1) literal bytes follow.
  if (rleLeft_ == 0) {
    rleRepeat_ = (b & 0x80) != 0;
    rleLeft_ = rleRepeat_ ? (uint8_t)((b & 0x7F) + 2) : (uint8_t)(b + 1);
    return;
  }
  if (rleRepeat_) {
    if (stageLen_ + rleLeft_ > BAND_BYTES) {
      pktError_ = true;
    } else {
      memset(stage_ + stageLen_, b, rleLeft_);
      stageLen_ += rleLeft_;
    }
    rleLeft_ = 0;
    return;
  }
  if (stageLen_ < BAND_BYTES) stage_[stageLen_++] = b;
  else pktError_ = true;
  --rleLeft_;
}

uint8_t EMU_ISR PrinterEmu::status() const {
  uint8_t s = 0;
  if (printing_) s |= ST_PRINTING;
  if (full_) s |= ST_DATA_FULL;
  if (used_ > printed_) s |= ST_UNPROCESSED;
  return s;
}

void EMU_ISR PrinterEmu::updatePrinting(uint32_t nowUs) {
  if (printing_ && (uint32_t)(nowUs - printStartUs_) >= printDurUs_) printing_ = false;
}

// Appends the staged payload to the picture. False if it does not fit.
bool EMU_ISR PrinterEmu::commitData() {
  if (complete_) {
    // A finished picture is still waiting to be sent and a new one is arriving:
    // the new one wins. Bumping the generation tells the main loop to stop reading.
    generation_ = generation_ + 1;  // (not ++: deprecated on volatile)
    ++dropped_;
    complete_ = false;
    used_ = printed_ = 0;
  }
  if (used_ + stageLen_ > capacity_) {
    ++overflows_;
    return false;
  }
  memcpy(tiles_ + used_, stage_, stageLen_);
  used_ += stageLen_;
  ++dataPackets_;
  return true;
}

void EMU_ISR PrinterEmu::doPrint(uint32_t nowUs) {
  memcpy(lastPrint_, printArgs_, 4);
  ++prints_;
  uint8_t sheets = printArgs_[0];
  uint8_t feedAfter = printArgs_[1] & 0x0F;
  size_t pending = used_ - printed_;
  // Sheets = 0 means "feed paper only", so the data stays unprinted.
  if (sheets != 0 && pending != 0) {
    // Keep the picture a whole number of 640-byte bands (white padding).
    size_t pad = (BAND_BYTES - used_ % BAND_BYTES) % BAND_BYTES;
    if (pad) {
      memset(tiles_ + used_, 0, pad);  // capacity is a multiple of 640, so this fits
      used_ += pad;
    }
    uint32_t bands = (uint32_t)((used_ - printed_) / BAND_BYTES);
    printed_ = used_;
    exposure_ = printArgs_[3] & 0x7F;
    printing_ = true;
    full_ = true;
    printStartUs_ = nowUs;
    printDurUs_ = PRINT_BASE_US + bands * PRINT_PER_BAND_US;
    if (printDurUs_ > PRINT_MAX_US) printDurUs_ = PRINT_MAX_US;
  }
  // Paper fed after the print = end of the picture. With no feed, the game is
  // chaining prints into one tall image and more will follow.
  if (feedAfter != 0 && printed_ > 0) complete_ = true;
}

// Runs once the second checksum byte is in: checks the packet, acts on it and
// decides the status byte that goes out two bytes later.
void EMU_ISR PrinterEmu::finishPacket(uint32_t nowUs) {
  ++packets_;
  updatePrinting(nowUs);
  bool ok = (rxSum_ == sum_);
  uint8_t st;

  if (!ok) {
    // Ignore the packet completely; the Game Boy is expected to send it again.
    ++checksumErrors_;
    st = status() | ST_CHECKSUM_ERROR;
  } else {
    bool bad = pktError_;
    if (cmd_ == CMD_DATA && compression_ && rleLeft_ != 0) bad = true;  // run cut short

    if (cmd_ == CMD_INIT) {
      // Clears what has not been printed. Rows already printed stay: games send
      // an init before each page of a chained print.
      used_ = printed_;
      printing_ = false;
      full_ = false;
      st = status();
    } else if (cmd_ == CMD_DATA) {
      // An empty data packet only marks "end of data"; nothing to store.
      if (!bad && stageLen_ != 0 && !commitData()) bad = true;
      st = status();
    } else if (cmd_ == CMD_PRINT) {
      st = status();  // still "data waiting" in this reply; "printing" shows on the next poll
      if (!bad) doPrint(nowUs);
    } else {
      st = status();  // status inquiry, or a command we do not know
    }
    if (bad) {
      ++packetErrors_;
      st |= ST_PACKET_ERROR;
    }
    if (cmd_ != CMD_STATUS) lastJobUs_ = nowUs;
  }
  replyStatus_ = st;

  uint8_t next = (uint8_t)((ringHead_ + 1) & (RING_SIZE - 1));
  if (next == ringTail_) {
    ++logOverruns_;  // main loop is busy (uploading); the log line is lost, nothing else
  } else {
    PacketRecord& r = ring_[ringHead_];
    r.cmd = cmd_;
    r.compression = compression_;
    r.len = len_;
    r.checksumOk = ok ? 1 : 0;
    r.status = st;
    ringHead_ = next;
  }
}

// ---------------------------------------------------------------------------
// Main-loop side.

void PrinterEmu::tick(uint32_t nowUs) {
  updatePrinting(nowUs);
  if (state_ != S_SYNC && (uint32_t)(nowUs - lastEdgeUs_) > PACKET_TIMEOUT_US) {
    state_ = S_SYNC;
    bits_ = 0;
    shift_ = 0;
    txByte_ = 0;
    ++timeouts_;
  }
  if (!complete_ && printed_ > 0 && !printing_ &&
      (uint32_t)(nowUs - lastJobUs_) > CHAIN_TIMEOUT_US) {
    complete_ = true;  // zero-margin print and then silence: that was the whole picture
  }
}

void PrinterEmu::getInfo(Info* out) const {
  out->bufferedBytes = used_;
  out->printedBytes = printed_;
  out->complete = complete_;
  out->printing = printing_;
  out->generation = generation_;
  out->exposure = exposure_;
  memcpy(out->lastPrint, lastPrint_, 4);
  out->lastStatus = replyStatus_;
  out->packets = packets_;
  out->dataPackets = dataPackets_;
  out->prints = prints_;
  out->checksumErrors = checksumErrors_;
  out->packetErrors = packetErrors_;
  out->timeouts = timeouts_;
  out->resyncs = resyncs_;
  out->overflows = overflows_;
  out->droppedPictures = dropped_;
  out->logOverruns = logOverruns_;
}

bool PrinterEmu::copyOut(uint32_t generation, size_t offset, uint8_t* dst, size_t n) const {
  if (generation != generation_ || !complete_ || offset + n > printed_) return false;
  memcpy(dst, tiles_ + offset, n);
  return true;
}

void PrinterEmu::release(uint32_t generation) {
  if (generation != generation_) return;  // already replaced by a newer picture
  clear();
}

void PrinterEmu::clear() {
  generation_ = generation_ + 1;
  used_ = printed_ = 0;
  complete_ = false;
  printing_ = false;
  full_ = false;
}

bool PrinterEmu::injectData(const uint8_t* data, uint16_t len) {
  if (len > BAND_BYTES) return false;
  memcpy(stage_, data, len);
  stageLen_ = len;
  return commitData();
}

void PrinterEmu::injectPrint(uint8_t margins, uint8_t exposure) {
  printArgs_[0] = 1;
  printArgs_[1] = margins;
  printArgs_[2] = 0xE4;
  printArgs_[3] = exposure;
  doPrint(lastEdgeUs_);
  printing_ = false;  // nobody is polling, no need to pretend
  full_ = false;
}

bool PrinterEmu::popRecord(PacketRecord* out) {
  uint8_t tail = ringTail_;
  if (tail == ringHead_) return false;
  *out = ring_[tail];
  ringTail_ = (uint8_t)((tail + 1) & (RING_SIZE - 1));
  return true;
}
