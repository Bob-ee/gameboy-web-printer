// Host test for the printer emulator core. No hardware, no PlatformIO:
//   ./run.sh        (from this directory)
// It plays the Game Boy: shifts bytes in bit by bit with realistic timing and
// reads the reply exactly as the Game Boy would sample it.

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>

#include "../src/printer_emu.h"

static const size_t CAP = 2304 * 40;
static PrinterEmu* emu;
static uint8_t* tiles;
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
  emu = new PrinterEmu();
  memset(tiles, 0xAA, CAP);
  emu->begin(tiles, CAP);
  now_us = 1000000;
  line_out = 0;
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

static bool bandStored(int slot, int n) {
  uint8_t band[640];
  makeBand(band, n);
  return memcmp(tiles + (size_t)slot * 640, band, 640) == 0;
}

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
  CHECK(!info().complete);

  Reply p = print(0x13, 0x40);
  CHECK_EQ(p.ack, 0x81);
  CHECK_EQ(p.status, 0x08);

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
  CHECK(i.complete);
  CHECK_EQ(i.printedBytes, 9 * 640);
  CHECK_EQ(i.exposure, 0x40);
  CHECK_EQ(i.lastPrint[1], 0x13);
  CHECK_EQ(i.lastPrint[2], 0xE4);
  for (int n = 0; n < 9; ++n) CHECK(bandStored(n, n));
  CHECK_EQ(tiles[9 * 640], 0xAA);  // nothing written past the picture

  // The main loop reads the picture out with copyOut(), then releases it.
  uint8_t chunk[640];
  uint8_t want[640];
  makeBand(want, 8);
  CHECK(emu->copyOut(i.generation, 8 * 640, chunk, 640));
  CHECK(memcmp(chunk, want, 640) == 0);
  CHECK(!emu->copyOut(i.generation, 9 * 640, chunk, 1));  // past the end
  emu->release(i.generation);
  CHECK_EQ(info().bufferedBytes, 0);
  CHECK(!info().complete);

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
  CHECK(info().complete);  // an init alone must not throw the unsent picture away
  CHECK_EQ(info().printedBytes, 640);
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
  CHECK_EQ(tiles[640], 0xAA);
  // The Game Boy sends it again; the error bit clears.
  CHECK_EQ(dataBand(1).status, 0x08);
  CHECK_EQ(info().bufferedBytes, 2 * 640);
  CHECK(bandStored(0, 0) && bandStored(1, 1));

  // A print with a bad checksum must not print.
  uint8_t args[4] = {0x01, 0x13, 0xE4, 0x40};
  r = packet(PrinterEmu::CMD_PRINT, 0, args, 4, true);
  CHECK_EQ(r.status, 0x09);
  CHECK_EQ(info().printedBytes, 0);
  CHECK(!info().complete);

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
  CHECK(!info().complete);  // zero feed after: more is coming
  CHECK_EQ(info().printedBytes, 9 * 640);

  CHECK_EQ(init().status, 0x00);  // init between pages must keep page one
  CHECK_EQ(info().printedBytes, 9 * 640);
  for (int n = 9; n < 14; ++n) CHECK_EQ(dataBand(n).status, 0x08);
  endData();
  CHECK_EQ(print(0x03, 0x55).status, 0x08);
  seen = pollUntil(0x04);
  CHECK_EQ(seen.size(), 2);

  PrinterEmu::Info i = info();
  CHECK(i.complete);
  CHECK_EQ(i.printedBytes, 14 * 640);
  CHECK_EQ(i.exposure, 0x55);
  for (int n = 0; n < 14; ++n) CHECK(bandStored(n, n));
  CHECK_EQ(i.prints, 2);
}

static void testChainTimeout() {
  section("zero-margin print followed by silence finishes after ~2 s");
  fresh();
  init();
  dataBand(0);
  endData();
  print(0x00);
  pollUntil(0x04);
  CHECK(!info().complete);
  waitMs(1000);
  emu->tick(now_us);
  CHECK(!info().complete);
  waitMs(1500);
  emu->tick(now_us);
  CHECK(info().complete);
  CHECK_EQ(info().printedBytes, 640);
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
  CHECK(memcmp(tiles, raw.data(), 640) == 0);
  CHECK_EQ(tiles[640], 0xAA);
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
  CHECK_EQ(tiles[640], 0xAA);

  // A literal run cut short by the end of the packet is refused too.
  uint8_t cut[3] = {0x05, 0x01, 0x02};
  r = packet(PrinterEmu::CMD_DATA, 1, cut, 3);
  CHECK_EQ(r.status, 0x18);
  CHECK_EQ(info().packetErrors, 2);
  CHECK_EQ(dataBand(1).status, 0x08);  // and the link carries on
  CHECK(bandStored(1, 1));
}

static void testNewPictureDropsOld() {
  section("a new picture replaces an unsent one");
  fresh();
  init();
  for (int n = 0; n < 9; ++n) dataBand(n);
  endData();
  print(0x13);
  pollUntil(0x04);
  PrinterEmu::Info old = info();
  CHECK(old.complete);
  uint8_t chunk[640];
  CHECK(emu->copyOut(old.generation, 0, chunk, 640));

  init();
  CHECK_EQ(dataBand(20).status, 0x08);
  PrinterEmu::Info cur = info();
  CHECK(cur.generation != old.generation);
  CHECK(!cur.complete);
  CHECK_EQ(cur.bufferedBytes, 640);
  CHECK_EQ(cur.droppedPictures, 1);
  CHECK(bandStored(0, 20));
  CHECK(!emu->copyOut(old.generation, 0, chunk, 640));  // the upload in flight must stop
  emu->release(old.generation);                         // and a late release is harmless
  CHECK_EQ(info().bufferedBytes, 640);
}

static void testOverflowAndOddSizes() {
  section("buffer limit, short packets, bad lengths");
  fresh();
  init();
  for (int n = 0; n < 2304 / 16; ++n) {
    if (dataBand(n & 7).status != 0x08) {
      CHECK(false);
      break;
    }
  }
  CHECK_EQ(info().bufferedBytes, CAP);
  Reply r = dataBand(0);
  CHECK_EQ(r.status, 0x18);  // no room: packet error, nothing written
  CHECK_EQ(info().overflows, 1);
  CHECK_EQ(info().bufferedBytes, CAP);

  // A short data packet is padded with white up to a whole band at print time.
  fresh();
  init();
  uint8_t half[320];
  memset(half, 0x77, sizeof(half));
  CHECK_EQ(packet(PrinterEmu::CMD_DATA, 0, half, 320).status, 0x08);
  endData();
  print(0x13);
  CHECK_EQ(info().printedBytes, 640);
  CHECK_EQ(tiles[319], 0x77);
  CHECK_EQ(tiles[320], 0x00);
  CHECK_EQ(tiles[639], 0x00);
  CHECK_EQ(tiles[640], 0xAA);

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
  CHECK(!info().complete);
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
  emu->injectPrint(0x03, 0x40);
  PrinterEmu::Info i = info();
  CHECK(i.complete);
  CHECK(!i.printing);
  CHECK_EQ(i.printedBytes, 9 * 640);
  CHECK(bandStored(8, 8));
}

int main() {
  tiles = (uint8_t*)malloc(CAP + 1);
  testInit();
  testFullPicture();
  testInitClearsStatus();
  testBadChecksum();
  testChainedPrint();
  testChainTimeout();
  testPacketTimeout();
  testResync();
  testRle();
  testNewPictureDropsOld();
  testOverflowAndOddSizes();
  testPacketLog();
  testInject();
  printf("\n%d checks, %d failed\n", checks, failures);
  return failures ? 1 : 0;
}
