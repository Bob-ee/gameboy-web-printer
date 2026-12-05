#include "band_pool.h"

// The Game Boy clock interrupt calls into this file. Same rules as
// printer_emu.cpp: no heap, no printing, no blocking, no `switch`.

bool BandPool::addChunk(uint8_t* mem, uint16_t bands) {
  if (!mem || total_ + bands > TOTAL) return false;
  for (uint16_t i = 0; i < bands; ++i) {
    band_[total_] = mem + (size_t)i * BAND_BYTES;
    stack_[free_++] = total_++;
  }
  return true;
}

uint8_t* EMU_ISR BandPool::ptr(uint8_t index) const {
  return band_[index];
}

uint8_t EMU_ISR BandPool::room(Owner who) const {
  uint8_t limit = (who == GB) ? gbLimit_ : PRINT_MAX;
  uint8_t mine = held_[who];
  if (mine >= limit) return 0;
  uint8_t left = (uint8_t)(limit - mine);
  return left < free_ ? left : free_;
}

uint8_t EMU_ISR BandPool::take(Owner who) {
  if (room(who) == 0) return NONE;
  held_[who] = (uint8_t)(held_[who] + 1);
  free_ = (uint8_t)(free_ - 1);
  return stack_[free_];
}

void EMU_ISR BandPool::give(Owner who, uint8_t index) {
  if (index >= total_ || free_ >= total_ || held_[who] == 0) return;  // never happens; keeps a bug from corrupting the pool
  stack_[free_] = index;
  free_ = (uint8_t)(free_ + 1);
  held_[who] = (uint8_t)(held_[who] - 1);
}
