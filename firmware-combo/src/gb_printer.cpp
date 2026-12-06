#include "gb_printer.h"

namespace {
const uint8_t CMD_INIT = 0x01;
const uint8_t CMD_PRINT = 0x02;
const uint8_t CMD_DATA = 0x04;
const uint8_t CMD_STATUS = 0x0F;

const int HALF_CLOCK_US = 62;    // ~8 kHz, same as a Game Boy
const int BYTE_GAP_US = 100;     // between bytes (300 worked too; 100 shortens the pause between pages, proven in firmware/)
const int PACKET_GAP_MS = 5;

const int BANDS_PER_PAGE = 9;    // printer buffer holds 160x144
const uint8_t PALETTE = 0xE4;    // 0=white ... 3=black
}  // namespace

void GBPrinter::begin(int pinClock, int pinToPrinter, int pinFromPrinter) {
  _clk = pinClock;
  _out = pinToPrinter;
  _in = pinFromPrinter;
  // Open drain: we only ever pull these two lines low. The printer is a 5 V device with its own
  // pull-ups on its inputs (measured 4.3 V on the open wires), and those make the highs. This is the
  // configuration that printed. Whether plain 3.3 V push-pull would also be taken as a high was never
  // isolated: the reply-line fault (see config.h) masked everything at the time.
  pinMode(_clk, OUTPUT_OPEN_DRAIN);
  pinMode(_out, OUTPUT_OPEN_DRAIN);
  pinMode(_in, INPUT);
  digitalWrite(_clk, HIGH);  // clock idles high
  digitalWrite(_out, LOW);
}

// One byte, MSB first. We change our bit on the falling edge and the printer
// samples it on the rising edge; the printer does the same in the other direction.
//
// Nothing here masks interrupts. If the task is interrupted (the Game Boy
// side's clock interrupt, the scheduler tick) the clock pulse in progress just
// gets longer; the printer is the slave and follows our clock.
uint8_t GBPrinter::xfer(uint8_t out) {
  uint32_t t = micros();
  if (_midPacket) {
    uint32_t took = t - _lastByteUs;
    if (took > _stats.maxByteUs) _stats.maxByteUs = took;
  }
  _lastByteUs = t;
  _midPacket = true;
  uint8_t in = 0;
  for (int bit = 7; bit >= 0; --bit) {
    digitalWrite(_out, (out >> bit) & 1);
    digitalWrite(_clk, LOW);
    delayMicroseconds(HALF_CLOCK_US);
    in = (in << 1) | (digitalRead(_in) ? 1 : 0);
    digitalWrite(_clk, HIGH);
    delayMicroseconds(HALF_CLOCK_US);
  }
  delayMicroseconds(BYTE_GAP_US);
  return in;
}

bool GBPrinter::packet(uint8_t cmd, const uint8_t* data, uint16_t len, uint8_t* status) {
  uint16_t sum = cmd + (len & 0xFF) + (len >> 8);  // compression byte is 0
  if (_midJob) {
    uint32_t gap = millis() - _lastPacketEndMs;
    if (gap > _stats.maxPacketGapMs) _stats.maxPacketGapMs = gap;
  }
  _midPacket = false;
  xfer(0x88);
  xfer(0x33);
  xfer(cmd);
  xfer(0x00);  // no compression
  xfer(len & 0xFF);
  xfer(len >> 8);
  for (uint16_t i = 0; i < len; ++i) {
    sum += data[i];
    xfer(data[i]);
  }
  xfer(sum & 0xFF);
  xfer(sum >> 8);
  uint8_t alive = xfer(0x00);
  uint8_t st = xfer(0x00);
  if (status) *status = st;
  _lastPacketEndMs = millis();
  ++_stats.packets;
  bool answered = (alive == 0x81 || alive == 0x80);
  if (!answered) ++_stats.noAnswer;
  delay(PACKET_GAP_MS);
  return answered;
}

void GBPrinter::resetStats() {
  _stats = {0, 0, 0, 0};
}

bool GBPrinter::fail(const char* what, uint8_t status) {
  const char* why = "printer reported an error";
  if (status & ST_LOW_BATTERY) why = "printer batteries are low";
  else if (status & ST_PAPER_JAM) why = "paper jam";
  else if (status & ST_OTHER_ERROR) why = "printer error (overheated or out of paper?)";
  else if (status & ST_PACKET_ERROR) why = "printer rejected a packet";
  else if (status & ST_CHECKSUM_ERROR) why = "checksum error on the link";
  snprintf(_error, sizeof(_error), "%s during %s (status 0x%02X)", why, what, status);
  _midJob = false;
  return false;
}

bool GBPrinter::checked(uint8_t cmd, const uint8_t* data, uint16_t len, const char* what) {
  uint8_t st = 0;
  if (!packet(cmd, data, len, &st)) {
    _midJob = false;
    snprintf(_error, sizeof(_error),
             "no answer from printer during %s (power on? wiring? try swapping data wires)", what);
    return false;
  }
  if (st & ST_ANY_ERROR) return fail(what, st);
  return true;
}

bool GBPrinter::probe(uint8_t* status) {
  return packet(CMD_STATUS, nullptr, 0, status);
}

// Protocol reference: Pan Docs, https://gbdev.io/pandocs/Gameboy_Printer.html
// After a print command: wait for the printer to start, then to finish.
// Status goes 0x08 (data waiting) -> 0x06 (printing) -> 0x04 (done).
bool GBPrinter::waitForPage() {
  uint8_t st = 0;
  bool started = false;
  uint32_t t0 = millis();
  for (;;) {
    delay(40);  // the printer drops the link if it hears nothing for 100 ms, so poll well inside that
    if (!packet(CMD_STATUS, nullptr, 0, &st)) {
      snprintf(_error, sizeof(_error), "printer stopped answering while printing");
      return false;
    }
    if (st & ST_ANY_ERROR) return fail("printing", st);
    if (st & ST_BUSY) started = true;
    else if (started) return true;
    uint32_t waited = millis() - t0;
    if (!started && waited > 3000) return true;  // very short page finished between polls
    if (waited > 60000) {
      snprintf(_error, sizeof(_error), "printer still busy after 60s (status 0x%02X)", st);
      return false;
    }
  }
}

bool GBPrinter::print(BandFn bandAt, void* ctx, int rows, uint8_t exposure, uint8_t feedAfter,
                      ProgressFn progress) {
  _error[0] = 0;
  _midJob = false;
  if (rows <= 0 || rows % ROWS_PER_BAND != 0) {
    snprintf(_error, sizeof(_error), "image height must be a multiple of 16 rows");
    return false;
  }
  int bands = rows / ROWS_PER_BAND;
  int pages = (bands + BANDS_PER_PAGE - 1) / BANDS_PER_PAGE;
  int band = 0;
  for (int page = 0; page < pages; ++page) {
    if (progress) progress(page + 1, pages);
    _midJob = false;  // the pause between pages is not a gap inside a job
    if (!checked(CMD_INIT, nullptr, 0, "init")) return false;
    _midJob = true;
    for (int i = 0; i < BANDS_PER_PAGE && band < bands; ++i, ++band) {
      const uint8_t* data = bandAt(band, ctx);
      if (!data) {
        snprintf(_error, sizeof(_error), "picture data missing (band %d)", band);
        _midJob = false;
        return false;
      }
      if (!checked(CMD_DATA, data, BAND_BYTES, "data transfer")) return false;
    }
    if (!checked(CMD_DATA, nullptr, 0, "end of data")) return false;
    bool last = (page == pages - 1);
    // Margins: high nibble = feed before, low nibble = feed after.
    // Zero between pages so chained pages form one continuous strip.
    uint8_t args[4] = {0x01, (uint8_t)(last ? (feedAfter & 0x0F) : 0x00), PALETTE,
                       (uint8_t)(exposure & 0x7F)};
    if (!checked(CMD_PRINT, args, sizeof(args), "print command")) return false;
    if (!waitForPage()) {
      _midJob = false;
      return false;
    }
  }
  _midJob = false;
  return true;
}
