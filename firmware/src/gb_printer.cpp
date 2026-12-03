#include "gb_printer.h"

namespace {
const uint8_t CMD_INIT = 0x01;
const uint8_t CMD_PRINT = 0x02;
const uint8_t CMD_DATA = 0x04;
const uint8_t CMD_STATUS = 0x0F;

const int HALF_CLOCK_US = 62;    // ~8 kHz, same as a Game Boy
const int BYTE_GAP_US = 300;     // breathing room between bytes
const int PACKET_GAP_MS = 5;

const int ROWS_PER_BAND = 16;    // one data packet = 160x16 px = 640 bytes
const int BAND_BYTES = 640;
const int BANDS_PER_PAGE = 9;    // printer buffer holds 160x144
const uint8_t PALETTE = 0xE4;    // 0=white ... 3=black
}  // namespace

void GBPrinter::begin(int pinClock, int pinToPrinter, int pinFromPrinter) {
  _clk = pinClock;
  _out = pinToPrinter;
  _in = pinFromPrinter;
  pinMode(_clk, OUTPUT);
  pinMode(_out, OUTPUT);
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
