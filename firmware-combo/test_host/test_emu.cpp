// Host test for the printer emulator core and its picture ring. No hardware,
// no PlatformIO:
//   ./run.sh        (from this directory)
// It plays the Game Boy: shifts bytes in bit by bit with realistic timing and
// reads the reply exactly as the Game Boy would sample it. It also plays the
// uploader (peekPicture / popPicture) and the print side of the band pool.
//
// Started from firmware-gb/test_host/test_emu.cpp; every scenario of that file
// is still here, adapted to the ring, followed by the ring's own scenarios.

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

#include "../src/printer_emu.h"

static const size_t POOL_BYTES = (size_t)BandPool::TOTAL * 640;
static const uint8_t FULL = PrinterEmu::ST_OTHER_ERROR;  // 0x40: what "no room" looks like
static PrinterEmu* emu;
static BandPool* pool;
static uint8_t* mem;  // the pool's memory, 0xAA where nothing was ever written
static uint32_t now_us;     // fake clock
static uint8_t line_out;    // level the emulator is holding on the Game Boy's input
static int checks = 0, failures = 0;

#define CHECK(cond)                                                        \
  do {                                                                     \
    ++checks;                                                              \
    if (!(cond)) {                                                         \
      ++failures;                                                          \
      printf("    FAIL line %d: %s\n", __LINE__, #cond);                   \
    }                                                                      \
  } while (0)

#define CHECK_EQ(a, b)                                                     \
  do {                                                                     \
    ++checks;                                                              \
    long long va = (long long)(a), vb = (long long)(b);                    \
    if (va != vb) {                                                        \
      ++failures;                                                          \
      printf("    FAIL line %d: %s = 0x%llX, expected 0x%llX\n", __LINE__, #a, va, vb); \
    }                                                                      \
  } while (0)

static void fresh() {
  delete emu;
  delete pool;
  emu = new PrinterEmu();
  pool = new BandPool();
  memset(mem, 0xAA, POOL_BYTES);
  // Handed over in pieces of 9 bands, as the firmware does.
  for (int b = 0; b < BandPool::TOTAL; b += 9) pool->addChunk(mem + (size_t)b * 640, 9);
  emu->begin(pool, FULL);
  now_us = 1000000;
  line_out = 0;
}

// Bands of pool memory that have never been written.
static int untouchedBands() {
  int n = 0;
  for (int b = 0; b < BandPool::TOTAL; ++b) {
    bool clean = true;
    for (int i = 0; i < 640 && clean; ++i) clean = mem[(size_t)b * 640 + i] == 0xAA;
    n += clean;
  }
  return n;
}

static void waitMs(uint32_t ms) {
  now_us += ms * 1000;
}

// One rising clock edge: the Game Boy samples our line, we sample its bit and
// then put our next bit out.
static uint8_t clockBit(uint8_t bit) {
  uint8_t sampled = line_out;
  line_out = emu->clockBit(bit, now_us);
  now_us += 122;  // ~8 kHz
  return sampled;
}

static uint8_t xfer(uint8_t out) {
  uint8_t in = 0;
  for (int bit = 7; bit >= 0; --bit) in = (uint8_t)((in << 1) | clockBit((out >> bit) & 1));
  now_us += 300;  // gap between bytes
  return in;
}

struct Reply {
  uint8_t ack, status;
  bool quietBefore;  // every byte before the two trailers was answered with 0x00
};

static Reply packet(uint8_t cmd, uint8_t compression, const uint8_t* data, uint16_t len,
                    bool breakChecksum = false) {
  Reply r;
  r.quietBefore = true;
  uint16_t sum = (uint16_t)(cmd + compression + (len & 0xFF) + (len >> 8));
  uint8_t head[6] = {0x88, 0x33, cmd, compression, (uint8_t)(len & 0xFF), (uint8_t)(len >> 8)};
  for (uint8_t b : head)
    if (xfer(b) != 0) r.quietBefore = false;
  for (uint16_t i = 0; i < len; ++i) {
    sum = (uint16_t)(sum + data[i]);
    if (xfer(data[i]) != 0) r.quietBefore = false;
  }
  if (breakChecksum) sum = (uint16_t)(sum + 1);
  if (xfer((uint8_t)(sum & 0xFF)) != 0) r.quietBefore = false;
  if (xfer((uint8_t)(sum >> 8)) != 0) r.quietBefore = false;
  r.ack = xfer(0x00);
  r.status = xfer(0x00);
  waitMs(5);  // gap between packets
  emu->tick(now_us);
  return r;
}

static Reply init() { return packet(PrinterEmu::CMD_INIT, 0, nullptr, 0); }
static Reply status() { return packet(PrinterEmu::CMD_STATUS, 0, nullptr, 0); }
static Reply endData() { return packet(PrinterEmu::CMD_DATA, 0, nullptr, 0); }
static Reply print(uint8_t margins, uint8_t exposure = 0x40) {
  uint8_t args[4] = {0x01, margins, 0xE4, exposure};
  return packet(PrinterEmu::CMD_PRINT, 0, args, 4);
}

// Band n of a recognisable fake picture.
static void makeBand(uint8_t* band, int n) {
  for (int i = 0; i < 640; ++i) band[i] = (uint8_t)(n * 31 + i * 7 + (i >> 8));
}

static Reply dataBand(int n) {
  uint8_t band[640];
  makeBand(band, n);
  return packet(PrinterEmu::CMD_DATA, 0, band, 640);
}

// Band `slot` of the picture now arriving holds fake band n.
static bool bandStored(int slot, int n) {
  uint8_t band[640];
  makeBand(band, n);
  const uint8_t* p = emu->openBand((uint16_t)slot);
  return p && memcmp(p, band, 640) == 0;
}

// Band `slot` of a finished picture holds fake band n.
static bool pictureBand(const PrinterEmu::Picture& pic, int slot, int n) {
  uint8_t band[640];
  makeBand(band, n);
  return slot < pic.bands && memcmp(pool->ptr(pic.band[slot]), band, 640) == 0;
}

static PrinterEmu::Picture front() {
  PrinterEmu::Picture p = {0, 0, 0, nullptr};
  emu->peekPicture(&p);
  return p;
}

// Sends one whole Game Boy Camera style picture (9 bands starting at fake
// band `base`) the way the Camera does. Returns true if every reply was the
// normal one.
static bool sendPicture(int base, uint8_t exposure = 0x40, bool waitForDone = true);

static PrinterEmu::Info info() {
  PrinterEmu::Info i;
  emu->getInfo(&i);
  return i;
}

// Polls like the Game Boy does after a print. Returns the statuses seen in order
// (without repeats) until `until` shows up or 5 s pass.
static std::vector<uint8_t> pollUntil(uint8_t until) {
  std::vector<uint8_t> seen;
  for (int i = 0; i < 100; ++i) {
    Reply r = status();
    CHECK_EQ(r.ack, 0x81);
    if (seen.empty() || seen.back() != r.status) seen.push_back(r.status);
    if (r.status == until) break;
    waitMs(50);
  }
  return seen;
}

static void section(const char* name) { printf("%s\n", name); }

// ---------------------------------------------------------------------------

static void testInit() {
  section("init packet");
  fresh();
  Reply r = init();
  CHECK(r.quietBefore);
  CHECK_EQ(r.ack, 0x81);
  CHECK_EQ(r.status, 0x00);
  r = status();
  CHECK_EQ(r.ack, 0x81);
  CHECK_EQ(r.status, 0x00);
  CHECK_EQ(info().packets, 2);
  CHECK_EQ(info().bufferedBytes, 0);
}

static void testFullPicture() {
  section("full picture: init, 9 data packets, empty packet, print, status polling");
  fresh();
  CHECK_EQ(init().status, 0x00);
  for (int n = 0; n < 9; ++n) {
    Reply r = dataBand(n);
    CHECK(r.quietBefore);
    CHECK_EQ(r.ack, 0x81);
    CHECK_EQ(r.status, 0x08);
  }
  CHECK_EQ(status().status, 0x08);
  CHECK_EQ(endData().status, 0x08);
  CHECK_EQ(info().bufferedBytes, 9 * 640);
  CHECK_EQ(info().printedBytes, 0);
  CHECK_EQ(info().queued, 0);
  for (int n = 0; n < 9; ++n) CHECK(bandStored(n, n));

  Reply p = print(0x13, 0x40);
  CHECK_EQ(p.ack, 0x81);
  CHECK_EQ(p.status, 0x08);
  // The picture is in the ring the moment the print command is checked: the
  // uploader does not have to wait for the pretend printing.
  CHECK_EQ(info().queued, 1);

  uint32_t t0 = now_us;
  std::vector<uint8_t> seen = pollUntil(0x04);
  uint32_t printMs = (now_us - t0) / 1000;
  printf("    statuses after print:");
  for (uint8_t s : seen) printf(" 0x%02X", s);
  printf("  (simulated print took ~%u ms)\n", (unsigned)printMs);
  CHECK_EQ(seen.size(), 2);
  if (seen.size() == 2) {
    CHECK_EQ(seen[0], 0x06);
    CHECK_EQ(seen[1], 0x04);
  }
  CHECK(printMs >= 500 && printMs <= 2500);

  PrinterEmu::Info i = info();
  CHECK_EQ(i.queued, 1);
  CHECK_EQ(i.pictures, 1);
  CHECK_EQ(i.bufferedBytes, 0);  // the next picture starts empty
  CHECK_EQ(i.exposure, 0x40);
  CHECK_EQ(i.lastPrint[1], 0x13);
  CHECK_EQ(i.lastPrint[2], 0xE4);
  CHECK_EQ(untouchedBands(), BandPool::TOTAL - 9);  // nothing written outside the picture
  CHECK_EQ(pool->held(BandPool::GB), 9);

  // The uploader reads the picture band by band, then pops it.
  PrinterEmu::Picture pic;
  CHECK(emu->peekPicture(&pic));
  CHECK_EQ(pic.seq, 1);
  CHECK_EQ(pic.bands, 9);
  CHECK_EQ(pic.exposure, 0x40);
  for (int n = 0; n < 9; ++n) CHECK(pictureBand(pic, n, n));
  CHECK(!emu->popPicture(pic.seq + 1));  // not the oldest: refused
  CHECK(emu->popPicture(pic.seq));
  CHECK(!emu->peekPicture(&pic));
  CHECK_EQ(info().queued, 0);
  CHECK_EQ(pool->held(BandPool::GB), 0);
  CHECK_EQ(pool->freeBands(), BandPool::TOTAL);

  CHECK_EQ(init().status, 0x00);  // next job starts clean
}

static void testInitClearsStatus() {
  section("status goes back to 0x00 on the next init");
  fresh();
  init();
  dataBand(0);
  endData();
  print(0x13);
  pollUntil(0x04);
  CHECK_EQ(status().status, 0x04);
  CHECK_EQ(init().status, 0x00);
  CHECK_EQ(status().status, 0x00);
  CHECK_EQ(info().queued, 1);  // an init alone must not throw the unsent picture away
  CHECK_EQ(front().bands, 1);
  CHECK(pictureBand(front(), 0, 0));
}

static void testBadChecksum() {
  section("bad checksum");
  fresh();
  init();
  CHECK_EQ(dataBand(0).status, 0x08);
  uint8_t band[640];
  makeBand(band, 1);
  Reply r = packet(PrinterEmu::CMD_DATA, 0, band, 640, true);
  CHECK_EQ(r.ack, 0x81);
  CHECK_EQ(r.status, 0x09);  // checksum error, plus the earlier good band still waiting
  CHECK_EQ(info().bufferedBytes, 640);  // the bad band was not stored
  CHECK_EQ(info().checksumErrors, 1);
  CHECK_EQ(untouchedBands(), BandPool::TOTAL - 1);
  // The Game Boy sends it again; the error bit clears.
  CHECK_EQ(dataBand(1).status, 0x08);
  CHECK_EQ(info().bufferedBytes, 2 * 640);
  CHECK(bandStored(0, 0) && bandStored(1, 1));

  // A print with a bad checksum must not print.
  uint8_t args[4] = {0x01, 0x13, 0xE4, 0x40};
  r = packet(PrinterEmu::CMD_PRINT, 0, args, 4, true);
  CHECK_EQ(r.status, 0x09);
  CHECK_EQ(info().printedBytes, 0);
  CHECK_EQ(info().queued, 0);

  // Bad checksum on the very first packet after power-up.
  fresh();
  r = packet(PrinterEmu::CMD_INIT, 0, nullptr, 0, true);
  CHECK_EQ(r.ack, 0x81);
  CHECK_EQ(r.status, 0x01);
}

static void testChainedPrint() {
  section("two prints chained with zero margins make one picture");
  fresh();
  init();
  for (int n = 0; n < 9; ++n) dataBand(n);
  endData();
  CHECK_EQ(print(0x00, 0x30).status, 0x08);
  std::vector<uint8_t> seen = pollUntil(0x04);
  CHECK_EQ(seen.size(), 2);
  CHECK_EQ(info().queued, 0);  // zero feed after: more is coming
  CHECK_EQ(info().printedBytes, 9 * 640);

  CHECK_EQ(init().status, 0x00);  // init between pages must keep page one
  CHECK_EQ(info().printedBytes, 9 * 640);
  for (int n = 9; n < 14; ++n) CHECK_EQ(dataBand(n).status, 0x08);
  endData();
  CHECK_EQ(print(0x03, 0x55).status, 0x08);
  seen = pollUntil(0x04);
  CHECK_EQ(seen.size(), 2);

  PrinterEmu::Info i = info();
  CHECK_EQ(i.queued, 1);
  CHECK_EQ(i.prints, 2);
  PrinterEmu::Picture pic = front();
  CHECK_EQ(pic.bands, 14);
  CHECK_EQ(pic.exposure, 0x55);
  for (int n = 0; n < 14; ++n) CHECK(pictureBand(pic, n, n));
}

static void testChainTimeout() {
  section("zero-margin print followed by silence finishes after ~2 s");
  fresh();
  init();
  dataBand(0);
  endData();
  print(0x00);
  pollUntil(0x04);
  CHECK_EQ(info().queued, 0);
  waitMs(1000);
  emu->tick(now_us);
  CHECK_EQ(info().queued, 0);
  waitMs(1500);
  emu->tick(now_us);
  CHECK_EQ(info().queued, 1);
  CHECK_EQ(front().bands, 1);
  CHECK(pictureBand(front(), 0, 0));

  // Same, but the game had already sent rows for a next page that it never
  // printed: they are dropped, the printed page still becomes a picture.
  fresh();
  init();
  dataBand(0);
  endData();
  print(0x00);
  pollUntil(0x04);
  init();
  dataBand(1);
  dataBand(2);
  CHECK_EQ(pool->held(BandPool::GB), 3);
  waitMs(2500);
  emu->tick(now_us);
  CHECK_EQ(info().queued, 1);
  CHECK_EQ(front().bands, 1);
  CHECK_EQ(pool->held(BandPool::GB), 1);
  CHECK_EQ(info().bufferedBytes, 0);
}

static void testPacketTimeout() {
  section("100 ms packet timeout");
  fresh();
  // Half a data packet, then the Game Boy goes away.
  uint8_t head[6] = {0x88, 0x33, 0x04, 0x00, 0x80, 0x02};
  for (uint8_t b : head) xfer(b);
  for (int i = 0; i < 100; ++i) xfer(0x55);
  waitMs(150);
  // No tick() here: the reset has to happen inside clockBit too, because the
  // main loop may be busy when the next packet starts.
  Reply r = init();
  CHECK_EQ(r.ack, 0x81);
  CHECK_EQ(r.status, 0x00);
  CHECK_EQ(info().timeouts, 1);
  CHECK_EQ(info().bufferedBytes, 0);
  CHECK_EQ(info().packets, 1);

  // Same again, but this time the main loop notices first.
  for (uint8_t b : head) xfer(b);
  waitMs(150);
  emu->tick(now_us);
  CHECK_EQ(info().timeouts, 2);
  CHECK_EQ(status().ack, 0x81);

  // A pause shorter than 100 ms between bytes does not kill the packet.
  for (uint8_t b : head) xfer(b);
  waitMs(50);
  uint8_t band[640];
  makeBand(band, 3);
  uint16_t sum = 0x04 + 0x80 + 0x02;
  for (int i = 0; i < 640; ++i) {
    xfer(band[i]);
    sum = (uint16_t)(sum + band[i]);
  }
  xfer((uint8_t)sum);
  xfer((uint8_t)(sum >> 8));
  CHECK_EQ(xfer(0), 0x81);
  CHECK_EQ(xfer(0), 0x08);
  CHECK(bandStored(0, 3));
}

static void testResync() {
  section("bit resynchronisation");
  fresh();
  // Three stray clock pulses (cable plugged in), then a normal packet a while later.
  clockBit(1);
  clockBit(0);
  clockBit(1);
  waitMs(20);
  Reply r = init();
  CHECK_EQ(r.ack, 0x81);
  CHECK_EQ(r.status, 0x00);

  // Stray bits immediately before the sync word, with no pause at all: the
  // sliding search still finds the packet.
  clockBit(1);
  clockBit(1);
  clockBit(0);
  r = status();
  CHECK_EQ(r.ack, 0x81);
  CHECK_EQ(r.status, 0x00);

  // Clock stops in the middle of a byte inside a packet, resumes 10 ms later
  // with the byte sent again from its first bit.
  uint8_t head[4] = {0x88, 0x33, 0x0F, 0x00};
  for (uint8_t b : head) xfer(b);
  clockBit(0);
  clockBit(0);
  clockBit(0);  // 3 bits of the length byte, then silence
  waitMs(10);
  xfer(0x00);
  xfer(0x00);
  xfer(0x0F);
  xfer(0x00);
  CHECK_EQ(xfer(0), 0x81);
  CHECK_EQ(xfer(0), 0x00);
  CHECK_EQ(info().resyncs, 1);
}

static void testRle() {
  section("RLE compressed data packet");
  fresh();
  init();
  // Shonumi's example: FF FF FF FF FE 02 55 33 90  ->  82 FF | 04 FE 02 55 33 90
  // followed by a long white run and literals to fill the band to 640 bytes.
  std::vector<uint8_t> raw, packed;
  auto repeat = [&](uint8_t v, int n) {  // n in 2..129
    packed.push_back((uint8_t)(0x80 | (n - 2)));
    packed.push_back(v);
    raw.insert(raw.end(), (size_t)n, v);
  };
  auto literal = [&](std::initializer_list<uint8_t> bytes) {  // 1..128 bytes
    packed.push_back((uint8_t)(bytes.size() - 1));
    for (uint8_t b : bytes) {
      packed.push_back(b);
      raw.push_back(b);
    }
  };
  repeat(0xFF, 4);
  literal({0xFE, 0x02, 0x55, 0x33, 0x90});
  repeat(0x00, 129);  // longest run
  repeat(0x3C, 2);    // shortest run
  literal({0x81});    // single literal that looks like a control byte
  while (raw.size() + 129 <= 640) repeat((uint8_t)raw.size(), 129);
  while (raw.size() < 640) literal({(uint8_t)(raw.size() * 3)});
  CHECK_EQ(raw.size(), 640);
  CHECK(packed.size() < 640);
  CHECK_EQ(packed[0], 0x82);
  CHECK_EQ(packed[2], 0x04);

  Reply r = packet(PrinterEmu::CMD_DATA, 1, packed.data(), (uint16_t)packed.size());
  CHECK_EQ(r.ack, 0x81);
  CHECK_EQ(r.status, 0x08);
  CHECK_EQ(info().bufferedBytes, 640);
  CHECK(emu->openBand(0) && memcmp(emu->openBand(0), raw.data(), 640) == 0);
  CHECK_EQ(untouchedBands(), BandPool::TOTAL - 1);
  printf("    %u compressed bytes -> 640\n", (unsigned)packed.size());

  // A run that would overflow the band is refused, not written past the end.
  std::vector<uint8_t> tooBig;
  for (int i = 0; i < 6; ++i) {
    tooBig.push_back(0xFF);  // 129 x
    tooBig.push_back(0x11);
  }
  r = packet(PrinterEmu::CMD_DATA, 1, tooBig.data(), (uint16_t)tooBig.size());
  CHECK_EQ(r.status, 0x18);  // packet error; the first band is still waiting
  CHECK_EQ(info().bufferedBytes, 640);
  CHECK_EQ(untouchedBands(), BandPool::TOTAL - 1);

  // A literal run cut short by the end of the packet is refused too.
  uint8_t cut[3] = {0x05, 0x01, 0x02};
  r = packet(PrinterEmu::CMD_DATA, 1, cut, 3);
  CHECK_EQ(r.status, 0x18);
  CHECK_EQ(info().packetErrors, 2);
  CHECK_EQ(dataBand(1).status, 0x08);  // and the link carries on
  CHECK(bandStored(1, 1));
}

static void testOverflowAndOddSizes() {
  section("picture length limit, short packets, bad lengths");
  fresh();
  init();
  for (int n = 0; n < 2304 / 16; ++n) {
    if (dataBand(n & 7).status != 0x08) {
      CHECK(false);
      break;
    }
  }
  CHECK_EQ(info().bufferedBytes, 2304 * 40);
  Reply r = dataBand(0);
  CHECK_EQ(r.ack, 0x81);
  CHECK_EQ(r.status, 0x08 | FULL);  // 2304 rows is the limit: "no room", nothing written
  CHECK_EQ(info().refusals, 1);
  CHECK_EQ(info().bufferedBytes, 2304 * 40);
  CHECK_EQ(untouchedBands(), BandPool::TOTAL - 144);

  // A short data packet is padded with white up to a whole band at print time.
  fresh();
  init();
  uint8_t half[320];
  memset(half, 0x77, sizeof(half));
  CHECK_EQ(packet(PrinterEmu::CMD_DATA, 0, half, 320).status, 0x08);
  endData();
  print(0x13);
  CHECK_EQ(front().bands, 1);
  const uint8_t* padded = pool->ptr(front().band[0]);
  CHECK_EQ(padded[319], 0x77);
  CHECK_EQ(padded[320], 0x00);
  CHECK_EQ(padded[639], 0x00);
  CHECK_EQ(untouchedBands(), BandPool::TOTAL - 1);

  // Two short packets share a band; the second crosses into the next band.
  fresh();
  init();
  uint8_t part[400];
  memset(part, 0x11, sizeof(part));
  CHECK_EQ(packet(PrinterEmu::CMD_DATA, 0, part, 400).status, 0x08);
  memset(part, 0x22, sizeof(part));
  CHECK_EQ(packet(PrinterEmu::CMD_DATA, 0, part, 400).status, 0x08);
  CHECK_EQ(info().bufferedBytes, 800);
  CHECK_EQ(pool->held(BandPool::GB), 2);
  CHECK_EQ(emu->openBand(0)[399], 0x11);
  CHECK_EQ(emu->openBand(0)[400], 0x22);
  CHECK_EQ(emu->openBand(0)[639], 0x22);
  CHECK_EQ(emu->openBand(1)[0], 0x22);
  CHECK_EQ(emu->openBand(1)[159], 0x22);
  CHECK_EQ(emu->openBand(1)[160], 0xAA);
  print(0x13);
  CHECK_EQ(front().bands, 2);
  CHECK_EQ(pool->ptr(front().band[1])[159], 0x22);
  CHECK_EQ(pool->ptr(front().band[1])[160], 0x00);
  CHECK_EQ(pool->ptr(front().band[1])[639], 0x00);

  // Print with the wrong number of parameter bytes: packet error, no print.
  fresh();
  init();
  dataBand(0);
  uint8_t args[3] = {1, 0x13, 0xE4};
  r = packet(PrinterEmu::CMD_PRINT, 0, args, 3);
  CHECK_EQ(r.status, 0x18);
  CHECK_EQ(info().printedBytes, 0);

  // Data packet longer than 640: clocked through, refused, link stays in step.
  static uint8_t big[700];
  memset(big, 0x11, sizeof(big));
  r = packet(PrinterEmu::CMD_DATA, 0, big, 700);
  CHECK_EQ(r.ack, 0x81);
  CHECK_EQ(r.status, 0x18);
  CHECK_EQ(info().bufferedBytes, 640);
  CHECK_EQ(status().status, 0x08);

  // Print with nothing buffered: nothing to send, no fake printing.
  fresh();
  init();
  CHECK_EQ(print(0x13).status, 0x00);
  CHECK_EQ(status().status, 0x00);
  CHECK_EQ(info().queued, 0);
}

static void testPacketLog() {
  section("packet records for the main loop");
  fresh();
  init();
  dataBand(0);
  uint8_t band[640];
  makeBand(band, 1);
  packet(PrinterEmu::CMD_DATA, 0, band, 640, true);
  PrinterEmu::PacketRecord rec;
  CHECK(emu->popRecord(&rec));
  CHECK_EQ(rec.cmd, 0x01);
  CHECK_EQ(rec.len, 0);
  CHECK_EQ(rec.checksumOk, 1);
  CHECK_EQ(rec.status, 0x00);
  CHECK(emu->popRecord(&rec));
  CHECK_EQ(rec.cmd, 0x04);
  CHECK_EQ(rec.len, 640);
  CHECK_EQ(rec.status, 0x08);
  CHECK(emu->popRecord(&rec));
  CHECK_EQ(rec.checksumOk, 0);
  CHECK_EQ(rec.status, 0x09);
  CHECK(!emu->popRecord(&rec));
  // If the main loop is away the ring overruns without disturbing the protocol.
  for (int i = 0; i < 40; ++i) CHECK_EQ(status().ack, 0x81);
  int n = 0;
  while (emu->popRecord(&rec)) ++n;
  CHECK_EQ(n, 31);
  CHECK_EQ(info().logOverruns, 9);
}

static void testInject() {
  section("built-in test picture path");
  fresh();
  uint8_t band[640];
  for (int n = 0; n < 9; ++n) {
    makeBand(band, n);
    CHECK(emu->injectData(band, 640));
  }
  CHECK(emu->injectPrint(0x03, 0x40));
  PrinterEmu::Info i = info();
  CHECK_EQ(i.queued, 1);
  CHECK(!i.printing);
  CHECK_EQ(front().bands, 9);
  CHECK(pictureBand(front(), 8, 8));
  CHECK(!emu->injectPrint(0x03, 0x40));  // nothing built: nothing queued
  CHECK_EQ(info().queued, 1);

  // With no room the half-built test picture is thrown away again.
  fresh();
  for (int k = 0; k < 15; ++k) CHECK(sendPicture(k * 10));
  for (int n = 0; n < 9; ++n) {
    makeBand(band, n);
    CHECK(emu->injectData(band, 640));
  }
  makeBand(band, 9);
  CHECK(!emu->injectData(band, 640));  // the tenth band has nowhere to go
  CHECK_EQ(info().bufferedBytes, 0);
  CHECK_EQ(info().queued, 15);
  CHECK_EQ(pool->held(BandPool::GB), 135);
}


// ---------------------------------------------------------------------------
// The picture ring.

static bool sendPicture(int base, uint8_t exposure, bool waitForDone) {
  bool ok = init().status == 0x00;
  for (int n = 0; n < 9 && ok; ++n) ok = dataBand(base + n).status == 0x08;
  ok = ok && endData().status == 0x08;
  ok = ok && print(0x13, exposure).status == 0x08;
  if (ok && waitForDone) {
    std::vector<uint8_t> seen = pollUntil(0x04);
    ok = seen.size() == 2 && seen[0] == 0x06 && seen[1] == 0x04;
  }
  return ok;
}

// A finished 9-band picture whose bands are fake bands base .. base+8.
static bool pictureIs(const PrinterEmu::Picture& pic, int base) {
  if (pic.bands != 9 || !pic.band) return false;
  for (int n = 0; n < 9; ++n)
    if (!pictureBand(pic, n, base + n)) return false;
  return true;
}

static void testBandPool() {
  section("band pool: shares and limits");
  fresh();
  CHECK_EQ(pool->total(), 216);
  CHECK_EQ(pool->freeBands(), 216);
  uint8_t extra[640];
  CHECK(!pool->addChunk(extra, 1));  // already complete
  CHECK_EQ(pool->room(BandPool::GB), 144);
  CHECK_EQ(pool->room(BandPool::PRINT), 144);
  CHECK_EQ(pool->guaranteed(), 72);

  // The Game Boy side stops at 144, leaving 72 for a print job.
  std::vector<uint8_t> gb, pr;
  bool seen[216] = {};
  for (int i = 0; i < 144; ++i) {
    uint8_t b = pool->take(BandPool::GB);
    CHECK(b != BandPool::NONE && !seen[b]);
    if (b != BandPool::NONE) seen[b] = true;
    gb.push_back(b);
  }
  CHECK_EQ(pool->take(BandPool::GB), BandPool::NONE);
  CHECK_EQ(pool->room(BandPool::PRINT), 72);
  for (int i = 0; i < 72; ++i) {
    uint8_t b = pool->take(BandPool::PRINT);
    CHECK(b != BandPool::NONE && !seen[b]);  // never a band somebody already holds
    if (b != BandPool::NONE) seen[b] = true;
    pr.push_back(b);
  }
  CHECK_EQ(pool->take(BandPool::PRINT), BandPool::NONE);
  CHECK_EQ(pool->freeBands(), 0);

  // The Game Boy side gives 72 back; the print side can now reach its 144.
  for (int i = 0; i < 72; ++i) {
    pool->give(BandPool::GB, gb.back());
    gb.pop_back();
  }
  CHECK_EQ(pool->held(BandPool::GB), 72);
  for (int i = 0; i < 72; ++i) pr.push_back(pool->take(BandPool::PRINT));
  CHECK_EQ(pool->held(BandPool::PRINT), 144);
  CHECK_EQ(pool->take(BandPool::PRINT), BandPool::NONE);
  // ...and the print side at its maximum still cannot touch the other 72.
  CHECK_EQ(pool->held(BandPool::GB) + pool->freeBands(), 72);

  // The limit used while a print job waits for memory.
  for (uint8_t b : pr) pool->give(BandPool::PRINT, b);
  CHECK_EQ(pool->room(BandPool::GB), 72);
  pool->setGbLimit(BandPool::GB_GUARANTEED);
  CHECK_EQ(pool->room(BandPool::GB), 0);
  pool->give(BandPool::GB, gb.back());
  gb.pop_back();
  CHECK_EQ(pool->room(BandPool::GB), 1);
  pool->setGbLimit(BandPool::GB_MAX);
  CHECK_EQ(pool->room(BandPool::GB), 73);

  // Giving back more than was taken changes nothing.
  for (uint8_t b : gb) pool->give(BandPool::GB, b);
  CHECK_EQ(pool->freeBands(), 216);
  pool->give(BandPool::GB, 3);
  pool->give(BandPool::PRINT, 3);
  CHECK_EQ(pool->freeBands(), 216);
  CHECK_EQ(pool->held(BandPool::GB), 0);
}

static void testSmallerPool() {
  section("band pool: cut short at boot (180 bands), same rules, smaller guaranteed share");
  delete emu;
  delete pool;
  emu = new PrinterEmu();
  pool = new BandPool();
  memset(mem, 0xAA, POOL_BYTES);
  for (int b = 0; b < 180; b += 9) pool->addChunk(mem + (size_t)b * 640, 9);
  emu->begin(pool, FULL);
  now_us = 1000000;
  line_out = 0;
  CHECK_EQ(pool->total(), 180);
  CHECK_EQ(pool->guaranteed(), 36);

  // Biggest print job in memory: 4 Camera pictures fit, the 5th is refused.
  std::vector<uint8_t> job;
  for (int n = 0; n < 144; ++n) job.push_back(pool->take(BandPool::PRINT));
  CHECK(job.back() != BandPool::NONE);
  CHECK_EQ(pool->take(BandPool::PRINT), BandPool::NONE);
  for (int k = 0; k < 4; ++k) CHECK(sendPicture(k * 10));
  CHECK_EQ(init().status, FULL);
  // An ordinary one-page job instead: 16 fit, as with the full pool.
  for (uint8_t b : job) pool->give(BandPool::PRINT, b);
  for (int n = 0; n < 9; ++n) CHECK(pool->take(BandPool::PRINT) != BandPool::NONE);
  for (int k = 4; k < 16; ++k) CHECK(sendPicture(k * 10));
  CHECK_EQ(info().queued, 16);
  CHECK_EQ(init().status, FULL);
  for (int k = 0; k < 16; ++k) {
    CHECK(pictureIs(front(), k * 10));
    CHECK(emu->popPicture(front().seq));
  }
  CHECK_EQ(pool->freeBands(), 180 - 9);
}

static void testBackToBack() {
  section("ring: three pictures back to back, none lost, oldest first");
  fresh();
  CHECK(sendPicture(0, 0x40));
  CHECK(sendPicture(20, 0x30, false));  // the third starts while the second is still "printing"
  CHECK(sendPicture(40, 0x7F));
  PrinterEmu::Info i = info();
  CHECK_EQ(i.queued, 3);
  CHECK_EQ(i.queuedMax, 3);
  CHECK_EQ(i.pictures, 3);
  CHECK_EQ(i.refusals, 0);
  CHECK_EQ(pool->held(BandPool::GB), 27);
  CHECK_EQ(untouchedBands(), BandPool::TOTAL - 27);

  PrinterEmu::Picture p = front();
  CHECK_EQ(p.seq, 1);
  CHECK_EQ(p.exposure, 0x40);
  CHECK(pictureIs(p, 0));
  CHECK(emu->popPicture(1));
  p = front();
  CHECK_EQ(p.seq, 2);
  CHECK_EQ(p.exposure, 0x30);
  CHECK(pictureIs(p, 20));
  CHECK(emu->popPicture(2));
  p = front();
  CHECK_EQ(p.seq, 3);
  CHECK_EQ(p.exposure, 0x7F);
  CHECK(pictureIs(p, 40));
  CHECK(emu->popPicture(3));
  CHECK(!emu->peekPicture(&p));
  CHECK(!emu->popPicture(4));
  CHECK_EQ(pool->freeBands(), BandPool::TOTAL);
}

static void testRingFull() {
  section("ring full: 16 Camera pictures wait, the 17th is refused with status 0x40");
  fresh();
  for (int k = 0; k < 16; ++k) CHECK(sendPicture(k * 10, (uint8_t)(0x40 + k)));
  CHECK_EQ(info().queued, 16);
  CHECK_EQ(pool->held(BandPool::GB), 144);
  CHECK_EQ(untouchedBands(), 72);

  // The 17th print: every reply carries the error, from the init onwards.
  Reply r = init();
  CHECK_EQ(r.ack, 0x81);  // still "a printer is here"
  CHECK_EQ(r.status, FULL);
  CHECK(info().refusing);
  for (int n = 0; n < 9; ++n) CHECK_EQ(dataBand(200 + n).status, FULL);  // not stored: no "data waiting" bit
  CHECK_EQ(endData().status, FULL);
  r = print(0x13);
  CHECK_EQ(r.ack, 0x81);
  CHECK_EQ(r.status, FULL);
  CHECK_EQ(status().status, FULL);  // and it never claims to be printing
  PrinterEmu::Info i = info();
  CHECK_EQ(i.queued, 16);
  CHECK_EQ(i.refusals, 1);
  CHECK_EQ(i.pictures, 16);
  CHECK_EQ(i.prints, 16);
  CHECK_EQ(i.bufferedBytes, 0);
  CHECK_EQ(untouchedBands(), 72);  // nothing of the refused picture was written anywhere
  CHECK_EQ(i.packetErrors, 0);

  // Trying again while still full: refused again, the 16 are untouched.
  CHECK_EQ(init().status, FULL);
  CHECK_EQ(info().refusals, 2);
  PrinterEmu::Picture p = front();
  CHECK_EQ(p.seq, 1);
  CHECK(pictureIs(p, 0));

  // The uploader gets the oldest one out. A status poll right after the
  // refused attempt still shows the error; a second later it has cleared.
  CHECK(emu->popPicture(1));
  CHECK_EQ(status().status, FULL);
  waitMs(1100);
  CHECK_EQ(status().status, 0x00);
  CHECK(!info().refusing);
  CHECK(sendPicture(170));
  CHECK_EQ(info().queued, 16);

  // Without waiting for a status poll the next init clears it just the same.
  CHECK_EQ(init().status, FULL);
  CHECK(emu->popPicture(2));
  CHECK_EQ(init().status, 0x00);
  CHECK(sendPicture(190));

  // All of them come out in the order they went in, intact.
  for (int k = 2; k < 18; ++k) {
    p = front();
    CHECK_EQ(p.seq, k + 1);
    int base = k < 16 ? k * 10 : (k == 16 ? 170 : 190);
    CHECK(pictureIs(p, base));
    if (k < 16) CHECK_EQ(p.exposure, 0x40 + k);
    CHECK(emu->popPicture(p.seq));
  }
  CHECK_EQ(info().queued, 0);
  CHECK_EQ(info().queuedMax, 16);
  CHECK_EQ(pool->freeBands(), BandPool::TOTAL);
}

static void testGuaranteedShare() {
  section("ring: 8 Camera pictures fit even with the biggest print job in memory");
  fresh();
  std::vector<uint8_t> job;
  for (int n = 0; n < 144; ++n) job.push_back(pool->take(BandPool::PRINT));
  CHECK_EQ(pool->held(BandPool::PRINT), 144);
  memset(pool->ptr(job[0]), 0x5A, 640);  // the job's own data
  for (int k = 0; k < 8; ++k) CHECK(sendPicture(k * 10));
  CHECK_EQ(info().queued, 8);
  CHECK_EQ(info().refusals, 0);
  CHECK_EQ(init().status, FULL);  // the 9th has to wait
  CHECK_EQ(info().queued, 8);
  CHECK_EQ(pool->ptr(job[0])[0], 0x5A);
  CHECK_EQ(pool->ptr(job[0])[639], 0x5A);

  // The print job ends and its memory comes back: room for 8 more.
  for (uint8_t b : job) pool->give(BandPool::PRINT, b);
  for (int k = 8; k < 16; ++k) CHECK(sendPicture(k * 10));
  CHECK_EQ(info().queued, 16);
  for (int k = 0; k < 16; ++k) {
    PrinterEmu::Picture p = front();
    CHECK(pictureIs(p, k * 10));
    CHECK(emu->popPicture(p.seq));
  }
}

static void testRefusedMidPicture() {
  section("ring: memory runs out in the middle of a picture");
  fresh();
  for (int k = 0; k < 8; ++k) CHECK(sendPicture(k * 10));
  CHECK_EQ(init().status, 0x00);
  for (int n = 0; n < 3; ++n) CHECK_EQ(dataBand(100 + n).status, 0x08);
  // A print job starts waiting for memory: the Game Boy side is held to its share.
  pool->setGbLimit(BandPool::GB_GUARANTEED);
  CHECK_EQ(dataBand(103).status, 0x08 | FULL);
  CHECK_EQ(info().refusals, 1);
  pool->setGbLimit(BandPool::GB_MAX);
  // Room is back, but the rest of this print stays refused: no half pictures.
  CHECK_EQ(dataBand(104).status, 0x08 | FULL);
  CHECK_EQ(endData().status, 0x08 | FULL);
  CHECK_EQ(print(0x13).status, 0x08 | FULL);
  CHECK_EQ(status().status, 0x08 | FULL);
  CHECK_EQ(info().queued, 8);
  CHECK_EQ(info().prints, 8);
  CHECK_EQ(info().refusals, 1);
  CHECK_EQ(pool->held(BandPool::GB), 75);
  waitMs(2500);
  emu->tick(now_us);
  CHECK_EQ(info().queued, 8);  // silence does not turn the three bands into a picture

  // The next attempt starts clean and goes through.
  CHECK(sendPicture(120));
  CHECK_EQ(info().queued, 9);
  CHECK_EQ(pool->held(BandPool::GB), 81);
  for (int k = 0; k < 8; ++k) {
    CHECK(pictureIs(front(), k * 10));
    CHECK(emu->popPicture(front().seq));
  }
  CHECK(pictureIs(front(), 120));
}

static void testMidUpload() {
  section("ring: pictures arrive while the oldest is being uploaded");
  fresh();
  CHECK(sendPicture(0));
  // The uploader starts reading picture 1 (no lock while it reads).
  PrinterEmu::Picture up = front();
  static uint8_t copy[9][640];
  for (int n = 0; n < 4; ++n) memcpy(copy[n], pool->ptr(up.band[n]), 640);
  // A second picture starts arriving in the middle of that.
  CHECK_EQ(init().status, 0x00);
  for (int n = 0; n < 5; ++n) CHECK_EQ(dataBand(50 + n).status, 0x08);
  for (int n = 4; n < 9; ++n) memcpy(copy[n], pool->ptr(up.band[n]), 640);
  for (int n = 5; n < 9; ++n) CHECK_EQ(dataBand(50 + n).status, 0x08);
  endData();
  CHECK_EQ(print(0x13).status, 0x08);
  pollUntil(0x04);
  uint8_t want[640];
  for (int n = 0; n < 9; ++n) {
    makeBand(want, n);
    CHECK(memcmp(copy[n], want, 640) == 0);  // the upload got picture 1, whole
  }
  CHECK_EQ(info().queued, 2);

  // The upload failed (wifi): asking again gives the same picture, same bands.
  PrinterEmu::Picture again = front();
  CHECK_EQ(again.seq, 1);
  CHECK(again.band == up.band);
  CHECK(pictureIs(again, 0));

  // The retry works; it is popped while a third picture is half received.
  CHECK_EQ(init().status, 0x00);
  for (int n = 0; n < 4; ++n) CHECK_EQ(dataBand(90 + n).status, 0x08);
  CHECK(emu->popPicture(1));
  for (int n = 0; n < 4; ++n) CHECK(bandStored(n, 90 + n));  // the arriving picture did not move
  for (int n = 4; n < 9; ++n) CHECK_EQ(dataBand(90 + n).status, 0x08);
  endData();
  CHECK_EQ(print(0x13).status, 0x08);
  pollUntil(0x04);
  CHECK_EQ(info().queued, 2);
  CHECK_EQ(front().seq, 2);
  CHECK(pictureIs(front(), 50));
  CHECK(emu->popPicture(2));
  CHECK_EQ(front().seq, 3);
  CHECK(pictureIs(front(), 90));
  CHECK(emu->popPicture(3));
  CHECK_EQ(info().refusals, 0);
  CHECK_EQ(pool->freeBands(), BandPool::TOTAL);
}

static void testWrapAround() {
  section("ring: 60 pictures through, slots wrapping, first in first out");
  fresh();
  int sent = 0, got = 0;
  auto drain = [&](int n) {
    PrinterEmu::Picture p;
    for (int d = 0; d < n && emu->peekPicture(&p); ++d) {
      CHECK_EQ(p.seq, got + 1);
      CHECK(pictureIs(p, (got * 10) % 240));
      CHECK(emu->popPicture(p.seq));
      ++got;
    }
  };
  for (int step = 0; sent < 60; ++step) {
    int burst = 1 + step % 5;
    for (int b = 0; b < burst && sent < 60 && info().queued < 16; ++b) {
      CHECK(sendPicture((sent * 10) % 240, 0x40, sent % 2 == 0));
      ++sent;
    }
    drain(1 + (step * 7) % 4);
  }
  drain(100);
  CHECK_EQ(got, 60);
  CHECK_EQ(info().pictures, 60);
  CHECK_EQ(info().refusals, 0);
  CHECK(info().queuedMax >= 4);
  printf("    deepest queue on the way: %u\n", (unsigned)info().queuedMax);
  CHECK_EQ(pool->freeBands(), BandPool::TOTAL);
  CHECK_EQ(pool->held(BandPool::GB), 0);
}

static void sendPage(int page, uint8_t margins) {
  CHECK_EQ(init().status, 0x00);
  for (int n = 0; n < 9; ++n) CHECK_EQ(dataBand(page * 9 + n).status, 0x08);
  endData();
  CHECK_EQ(print(margins).status, 0x08);
  pollUntil(0x04);
}

static void testLongPicture() {
  section("ring: a 2304-row chained picture, alone and behind a waiting Camera picture");
  fresh();
  for (int page = 0; page < 16; ++page) sendPage(page, page == 15 ? 0x03 : 0x00);
  CHECK_EQ(info().queued, 1);
  PrinterEmu::Picture p = front();
  CHECK_EQ(p.bands, 144);
  bool same = true;
  for (int n = 0; n < 144; ++n) same = same && pictureBand(p, n, n);
  CHECK(same);
  CHECK_EQ(init().status, FULL);  // the Game Boy side's memory is all in that one picture
  CHECK(emu->popPicture(p.seq));
  CHECK_EQ(pool->freeBands(), BandPool::TOTAL);

  // With one Camera picture still waiting, 15 pages fit and the 16th does not.
  fresh();
  CHECK(sendPicture(200));
  for (int page = 0; page < 15; ++page) sendPage(page, 0x00);
  CHECK_EQ(init().status, FULL);
  CHECK_EQ(dataBand(135).status, FULL);
  CHECK_EQ(info().queued, 1);
  // The game stops. The 15 pages it did print are kept as a picture, not lost.
  waitMs(2500);
  emu->tick(now_us);
  CHECK_EQ(info().queued, 2);
  CHECK(pictureIs(front(), 200));
  CHECK(emu->popPicture(front().seq));
  p = front();
  CHECK_EQ(p.bands, 135);
  same = true;
  for (int n = 0; n < 135; ++n) same = same && pictureBand(p, n, n);
  CHECK(same);
}

static void testPrintJobWaiting() {
  section("pool: a print job waiting for memory gets the bands the uploader frees");
  fresh();
  for (int k = 0; k < 12; ++k) CHECK(sendPicture(k * 10));
  CHECK_EQ(pool->freeBands(), 108);
  // A 144-band job arrives from the relay: 108 bands now, 36 short.
  int have = 0;
  while (pool->take(BandPool::PRINT) != BandPool::NONE) ++have;
  CHECK_EQ(have, 108);
  pool->setGbLimit(BandPool::GB_GUARANTEED);
  CHECK_EQ(init().status, FULL);  // the Game Boy cannot take what the uploader frees
  for (int k = 0; k < 4; ++k) {
    CHECK(pictureIs(front(), k * 10));
    CHECK(emu->popPicture(front().seq));
    CHECK_EQ(init().status, FULL);
  }
  while (pool->take(BandPool::PRINT) != BandPool::NONE) ++have;
  CHECK_EQ(have, 144);
  pool->setGbLimit(BandPool::GB_MAX);
  // The job has its memory. The Game Boy side holds exactly its 72: full until the next upload.
  CHECK_EQ(init().status, FULL);
  CHECK(emu->popPicture(front().seq));
  CHECK(sendPicture(200));
  CHECK_EQ(info().queued, 8);
}

static void testBitGaps() {
  section("interrupt punctuality measurement");
  fresh();
  CHECK_EQ(info().bitGapMaxUs, 0);
  CHECK(sendPicture(0));
  // Gaps between bytes and between packets are not counted, only bit to bit.
  CHECK_EQ(info().bitGapMinUs, 122);
  CHECK_EQ(info().bitGapMaxUs, 122);
  // One interrupt runs 35 us late in the middle of a byte (the command byte
  // of a status packet), so the next one looks 35 us early.
  xfer(0x88);
  xfer(0x33);
  clockBit(0);
  clockBit(0);
  now_us += 35;
  clockBit(0);
  now_us -= 35;
  clockBit(0);
  for (int n = 0; n < 4; ++n) clockBit(1);
  now_us += 300;
  xfer(0x00);
  xfer(0x00);
  xfer(0x00);
  xfer(0x0F);
  xfer(0x00);
  CHECK_EQ(xfer(0x00), 0x81);  // the packet itself was still understood
  CHECK_EQ(xfer(0x00), 0x04);
  CHECK_EQ(info().bitGapMaxUs, 157);
  CHECK_EQ(info().bitGapMinUs, 87);
  emu->resetBitGaps();
  CHECK_EQ(info().bitGapMaxUs, 0);
}

int main() {
  mem = (uint8_t*)malloc(POOL_BYTES);
  testInit();
  testFullPicture();
  testInitClearsStatus();
  testBadChecksum();
  testChainedPrint();
  testChainTimeout();
  testPacketTimeout();
  testResync();
  testRle();
  testOverflowAndOddSizes();
  testPacketLog();
  testInject();
  testBandPool();
  testSmallerPool();
  testBackToBack();
  testRingFull();
  testGuaranteedShare();
  testRefusedMidPicture();
  testMidUpload();
  testWrapAround();
  testLongPicture();
  testPrintJobWaiting();
  testBitGaps();
  printf("\n%d checks, %d failed\n", checks, failures);
  return failures ? 1 : 0;
}
