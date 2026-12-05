#include "printer_emu.h"

#include <string.h>

// Note for anyone editing the interrupt path (everything marked EMU_ISR):
// no heap, no printing, no blocking, no `switch` (the compiler may turn a
// switch into a jump table that lives in flash instead of RAM), and no calls
// to anything that is not itself marked EMU_ISR (inline helpers in headers
// included). The interrupt is registered as "runs with the flash cache off",
// so one stray call into flash is a crash. After a change, check with
//   xtensa-esp-elf-objdump -d firmware.elf   (see README.md, "After editing").

namespace {
const uint16_t SYNC_WORD = 0x8833;
const uint8_t ACK_BYTE = 0x81;  // "a printer is here"
// Pretend printing takes this long: long enough that the Game Boy sees
// "printing" at least once, short enough that nobody waits for paper.
const uint32_t PRINT_BASE_US = 400000;
const uint32_t PRINT_PER_BAND_US = 100000;
const uint32_t PRINT_MAX_US = 2000000;
}  // namespace

void PrinterEmu::begin(BandPool* pool, uint8_t fullStatus) {
  pool_ = pool;
  fullStatus_ = fullStatus;
  used_ = printed_ = 0;
  openBands_ = 0;
  head_ = ready_ = 0;
  refused_ = false;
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
  } else if (bits_ != 0) {
    // Second to eighth bit of a byte: the Game Boy sends these exactly one
    // clock period apart, so this gap shows how punctual the interrupt is.
    if (gap > gapMax_) gapMax_ = gap;
    if (gap < gapMin_) gapMin_ = gap;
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
  if (refused_) s |= fullStatus_;
  return s;
}

// The slot the arriving picture builds up in, or nullptr if the ring is full.
PrinterEmu::Slot* EMU_ISR PrinterEmu::openSlot() {
  if (ready_ >= SLOTS) return nullptr;
  return &slots_[(uint8_t)(head_ + ready_) & (SLOTS - 1)];
}

// True if one more printer page (9 bands, a Game Boy Camera picture) fits.
bool EMU_ISR PrinterEmu::roomForPage() const {
  return ready_ < SLOTS && pool_->room(BandPool::GB) >= PAGE_BANDS;
}

void EMU_ISR PrinterEmu::refuse() {
  if (!refused_) ++refusals_;
  refused_ = true;
}

// Gives back the bands of rows that were received but never printed.
void EMU_ISR PrinterEmu::trimOpen() {
  uint8_t keep = (uint8_t)(printed_ / BAND_BYTES);  // printed_ is always whole bands
  Slot* s = openSlot();
  while (s && openBands_ > keep) {
    --openBands_;
    pool_->give(BandPool::GB, s->band[openBands_]);
  }
  used_ = printed_;
}

// The arriving picture is complete: it joins the ring and the next slot opens.
void EMU_ISR PrinterEmu::finishPicture() {
  trimOpen();
  Slot* s = openSlot();
  if (!s || openBands_ == 0) return;
  s->count = openBands_;
  s->exposure = exposure_;
  s->seq = ++seq_;
  ++ready_;
  if (ready_ > readyMax_) readyMax_ = ready_;
  ++pictures_;
  used_ = printed_ = 0;
  openBands_ = 0;
}

void EMU_ISR PrinterEmu::updatePrinting(uint32_t nowUs) {
  if (printing_ && (uint32_t)(nowUs - printStartUs_) >= printDurUs_) printing_ = false;
}

// Appends the staged payload to the arriving picture. False if there is no
// room: ring full, pool share used up, or the picture would pass 2304 rows.
// Nothing is stored in that case and no finished picture is ever touched.
bool EMU_ISR PrinterEmu::commitData() {
  Slot* s = openSlot();
  if (!s) return false;
  size_t end = used_ + stageLen_;
  size_t need = (end + BAND_BYTES - 1) / BAND_BYTES;
  if (need > MAX_BANDS) return false;
  if (need > openBands_ && need - openBands_ > pool_->room(BandPool::GB)) return false;
  while (openBands_ < need) s->band[openBands_++] = pool_->take(BandPool::GB);

  const uint8_t* src = stage_;
  size_t left = stageLen_;
  size_t at = used_;
  while (left) {
    size_t inBand = at % BAND_BYTES;
    size_t n = BAND_BYTES - inBand;
    if (n > left) n = left;
    memcpy(pool_->ptr(s->band[at / BAND_BYTES]) + inBand, src, n);
    src += n;
    at += n;
    left -= n;
  }
  used_ = end;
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
    size_t inBand = used_ % BAND_BYTES;
    Slot* s = openSlot();
    if (inBand && s) {
      memset(pool_->ptr(s->band[openBands_ - 1]) + inBand, 0, BAND_BYTES - inBand);
      used_ += BAND_BYTES - inBand;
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
  // A finished picture goes straight into the ring; the pretend printing
  // above carries on for the Game Boy's benefit only.
  if (feedAfter != 0 && printed_ > 0) finishPicture();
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
      trimOpen();
      printing_ = false;
      full_ = false;
      // Every print starts with an init, so this is where a full ring is
      // reported: before the Game Boy has sent six kilobytes for nothing.
      refused_ = false;
      if (!roomForPage()) refuse();
      st = status();
    } else if (cmd_ == CMD_DATA) {
      // An empty data packet only marks "end of data"; nothing to store.
      // After a refusal the rest of that print is ignored, so half a picture
      // can never be queued.
      if (!bad && stageLen_ != 0 && !refused_ && !commitData()) refuse();
      st = status();
    } else if (cmd_ == CMD_PRINT) {
      st = status();  // still "data waiting" in this reply; "printing" shows on the next poll
      if (!bad && !refused_) doPrint(nowUs);
    } else {
      // Status inquiry, or a command we do not know. A game that asks for the
      // status before it dares to start (no init first) must not see a stale
      // "no room" for ever, so the refusal lifts once room has appeared and
      // the refused print has been over for a second.
      if (refused_ && cmd_ == CMD_STATUS && (uint32_t)(nowUs - lastJobUs_) > REFUSAL_HOLD_US &&
          roomForPage()) {
        refused_ = false;
      }
      st = status();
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
  if (printed_ > 0 && !printing_ && (uint32_t)(nowUs - lastJobUs_) > CHAIN_TIMEOUT_US) {
    finishPicture();  // zero-margin print and then silence: that was the whole picture
  }
}

void PrinterEmu::getInfo(Info* out) const {
  out->bufferedBytes = used_;
  out->printedBytes = printed_;
  out->queued = ready_;
  out->queuedMax = readyMax_;
  out->refusing = refused_;
  out->printing = printing_;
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
  out->logOverruns = logOverruns_;
  out->pictures = pictures_;
  out->refusals = refusals_;
  out->bitGapMinUs = gapMin_;
  out->bitGapMaxUs = gapMax_;
}

void PrinterEmu::resetBitGaps() {
  gapMin_ = 0xFFFFFFFF;
  gapMax_ = 0;
}

bool PrinterEmu::peekPicture(Picture* out) const {
  if (ready_ == 0) return false;
  const Slot& s = slots_[head_];
  out->seq = s.seq;
  out->bands = s.count;
  out->exposure = s.exposure;
  out->band = s.band;
  return true;
}

bool PrinterEmu::popPicture(uint32_t seq) {
  if (ready_ == 0 || slots_[head_].seq != seq) return false;
  Slot& s = slots_[head_];
  for (uint8_t i = 0; i < s.count; ++i) pool_->give(BandPool::GB, s.band[i]);
  s.count = 0;
  // Head moves on and the count drops together, so the slot the interrupt is
  // filling (head + count) stays where it is.
  head_ = (uint8_t)(head_ + 1) & (SLOTS - 1);
  --ready_;
  return true;
}

bool PrinterEmu::injectData(const uint8_t* data, uint16_t len) {
  if (len <= BAND_BYTES) {
    memcpy(stage_, data, len);
    stageLen_ = len;
    if (commitData()) return true;
  }
  printed_ = 0;  // no room: throw the half-built picture away
  trimOpen();
  return false;
}

bool PrinterEmu::injectPrint(uint8_t margins, uint8_t exposure) {
  if (used_ == 0) return false;
  printArgs_[0] = 1;
  printArgs_[1] = margins;
  printArgs_[2] = 0xE4;
  printArgs_[3] = exposure;
  doPrint(lastEdgeUs_);
  printing_ = false;  // nobody is polling, no need to pretend
  full_ = false;
  return true;
}

const uint8_t* PrinterEmu::openBand(uint16_t i) const {
  if (ready_ >= SLOTS || i >= openBands_) return nullptr;
  return pool_->ptr(slots_[(uint8_t)(head_ + ready_) & (SLOTS - 1)].band[i]);
}

bool PrinterEmu::popRecord(PacketRecord* out) {
  uint8_t tail = ringTail_;
  if (tail == ringHead_) return false;
  *out = ring_[tail];
  ringTail_ = (uint8_t)((tail + 1) & (RING_SIZE - 1));
  return true;
}
