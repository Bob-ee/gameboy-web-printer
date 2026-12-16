#include "gb_printer.h"

namespace {
const uint8_t CMD_INIT = 0x01;
const uint8_t CMD_PRINT = 0x02;
const uint8_t CMD_DATA = 0x04;
const uint8_t CMD_STATUS = 0x0F;

const int HALF_CLOCK_US = 62;    // ~8 kHz, same as a Game Boy
const int BYTE_GAP_US = 100;     // between bytes (was 300; shortens the pause between pages)
const int PACKET_GAP_MS = 5;

const int ROWS_PER_BAND = 16;    // one data packet = 160x16 px = 640 bytes
const int BAND_BYTES = 640;
const int BANDS_PER_PAGE = 9;    // printer buffer holds 160x144
const uint8_t PALETTE = 0xE4;    // 0=white ... 3=black
int g_half = HALF_CLOCK_US;
int g_gap = BYTE_GAP_US;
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
uint8_t GBPrinter::xfer(uint8_t out) {
  uint8_t in = 0;
  for (int bit = 7; bit >= 0; --bit) {
    digitalWrite(_out, (out >> bit) & 1);
    digitalWrite(_clk, LOW);
    delayMicroseconds(g_half);
    in = (in << 1) | (digitalRead(_in) ? 1 : 0);
    digitalWrite(_clk, HIGH);
    delayMicroseconds(g_half);
  }
  delayMicroseconds(g_gap);
  return in;
}

bool GBPrinter::packet(uint8_t cmd, const uint8_t* data, uint16_t len, uint8_t* status) {
  uint16_t sum = cmd + (len & 0xFF) + (len >> 8);  // compression byte is 0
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
  delay(PACKET_GAP_MS);
  return alive == 0x81 || alive == 0x80;
}

// Wiring diagnostic: one status packet, every byte the printer sent back.
// A working link ends in 0x81 then the status; all 0xFF or all 0x00 means the
// reply line is stuck high or low.
void GBPrinter::rawStatus(uint8_t* rx, int halfClockUs) {
  static const uint8_t tx[10] = {0x88, 0x33, CMD_STATUS, 0x00, 0x00, 0x00, 0x0F, 0x00, 0x00, 0x00};
  int keep = g_half;
  g_half = halfClockUs;
  for (int i = 0; i < 10; ++i) rx[i] = xfer(tx[i]);
  g_half = keep;
  delay(PACKET_GAP_MS);
}

void GBPrinter::setSpeed(int halfClockUs, int byteGapUs) {
  g_half = halfClockUs;
  g_gap = byteGapUs;
}
int GBPrinter::halfClockUs() const { return g_half; }
int GBPrinter::byteGapUs() const { return g_gap; }

int GBPrinter::speedTest(int halfClockUs, int byteGapUs, int rounds) {
  static uint8_t noise[BAND_BYTES];
  int keepHalf = g_half, keepGap = g_gap, good = 0;
  uint32_t seed = 0x2545F491u;
  setSpeed(halfClockUs, byteGapUs);
  for (int r = 0; r < rounds; ++r) {
    for (int i = 0; i < BAND_BYTES; ++i) {  // fresh bytes each round, so every bit pattern gets a go
      seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5;
      noise[i] = (uint8_t)seed;
    }
    uint8_t st = 0xFF;
    bool ok = packet(CMD_INIT, nullptr, 0, &st) && !(st & ST_ANY_ERROR);
    ok = ok && packet(CMD_DATA, noise, BAND_BYTES, &st) && !(st & ST_ANY_ERROR);
    ok = ok && packet(CMD_STATUS, nullptr, 0, &st) && !(st & ST_ANY_ERROR);
    if (ok) ++good;
  }
  delay(150);  // a printer that lost its place in a packet starts over after ~100 ms of silence
  setSpeed(SAFE_HALF_US, SAFE_GAP_US);
  uint8_t st;
  packet(CMD_INIT, nullptr, 0, &st);  // drop the noise from the printer's buffer
  setSpeed(keepHalf, keepGap);
  return good;
}

bool GBPrinter::fail(const char* what, uint8_t status) {
  const char* why = "printer reported an error";
  if (status & ST_LOW_BATTERY) why = "printer batteries are low";
  else if (status & ST_PAPER_JAM) why = "paper jam";
  else if (status & ST_OTHER_ERROR) why = "printer error (overheated or out of paper?)";
  else if (status & ST_PACKET_ERROR) why = "printer rejected a packet";
  else if (status & ST_CHECKSUM_ERROR) why = "checksum error on the link";
  snprintf(_error, sizeof(_error), "%s during %s (status 0x%02X)", why, what, status);
  return false;
}

bool GBPrinter::checked(uint8_t cmd, const uint8_t* data, uint16_t len, const char* what) {
  uint8_t st = 0;
  if (!packet(cmd, data, len, &st)) {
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

bool GBPrinter::print(const uint8_t* tiles, int rows, uint8_t exposure, uint8_t feedAfter,
                      ProgressFn progress) {
  _error[0] = 0;
  if (rows <= 0 || rows % ROWS_PER_BAND != 0) {
    snprintf(_error, sizeof(_error), "image height must be a multiple of 16 rows");
    return false;
  }
  int bands = rows / ROWS_PER_BAND;
  int pages = (bands + BANDS_PER_PAGE - 1) / BANDS_PER_PAGE;
  int band = 0;
  for (int page = 0; page < pages; ++page) {
    if (progress) progress(page + 1, pages);
    if (!checked(CMD_INIT, nullptr, 0, "init")) return false;
    for (int i = 0; i < BANDS_PER_PAGE && band < bands; ++i, ++band) {
      if (!checked(CMD_DATA, tiles + (size_t)band * BAND_BYTES, BAND_BYTES, "data transfer"))
        return false;
    }
    if (!checked(CMD_DATA, nullptr, 0, "end of data")) return false;
    bool last = (page == pages - 1);
    // Margins: high nibble = feed before, low nibble = feed after.
    // Zero between pages so chained pages form one continuous strip.
    uint8_t args[4] = {0x01, (uint8_t)(last ? (feedAfter & 0x0F) : 0x00), PALETTE,
                       (uint8_t)(exposure & 0x7F)};
    if (!checked(CMD_PRINT, args, sizeof(args), "print command")) return false;
    if (!waitForPage()) return false;
  }
  return true;
}
