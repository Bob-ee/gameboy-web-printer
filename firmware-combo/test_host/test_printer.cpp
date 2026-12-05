// Host test for the printer driver (gb_printer.cpp), with no hardware.
//   ./run.sh        (from this directory)
//
// firmware/ has no simulated printer, so this uses the one we do have: the
// printer emulator core. The driver's clock and data pins are wired, in
// software, to PrinterEmu::clockBit(), so the two halves of the combined
// firmware talk to each other exactly as the ESP32 talks to a real printer:
// bit by bit, with the driver's own timing on a fake clock.
//
// What this can show: the driver sends well-formed packets and pages, reads
// the replies on the right clock edge, copes with being interrupted, and fails
// cleanly. What it cannot show: that a real printer agrees with the emulator.

#include <cstdio>
#include <cstdlib>
#include <cstring>

#include "../src/gb_printer.h"
#include "../src/printer_emu.h"

static const int PIN_CLK = 18, PIN_OUT = 23, PIN_IN = 19;

static PrinterEmu* emu;
static BandPool* pool;
static uint8_t* mem;
static uint64_t now_us;
static int level[40];
static uint8_t printer_line;     // what the "printer" holds on its serial out
static bool printer_attached;
static bool line_stuck_high;     // nothing connected, input floating high

// Disturbances, to imitate the task being interrupted.
static uint32_t stretch_every;   // every Nth half clock period...
static uint32_t stretch_us;      // ...takes this much longer
static uint32_t stretch_count;
static uint32_t delay_extra_ms;  // every delay() oversleeps by this much
static uint32_t stall_at_call;   // one long stall at this half clock period (0 = never)
static uint32_t stall_us;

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
      printf("    FAIL line %d: %s = %lld, expected %lld\n", __LINE__, #a, va, vb); \
    }                                                                      \
  } while (0)

// --- the Arduino functions the driver uses ---------------------------------

void pinMode(int, int) {}

void digitalWrite(int pin, int lvl) {
  bool rising = (pin == PIN_CLK && lvl && !level[pin]);
  level[pin] = lvl ? 1 : 0;
  // A printer samples our data line on the rising clock edge and shifts its
  // own next bit out.
  if (rising && printer_attached) {
    printer_line = emu->clockBit((uint8_t)level[PIN_OUT], (uint32_t)now_us);
  }
}

int digitalRead(int pin) {
  if (pin != PIN_IN) return level[pin];
  if (line_stuck_high) return 1;
  return printer_attached ? printer_line : 0;
}

void delayMicroseconds(uint32_t us) {
  now_us += us + 1;  // + a little for the code around it
  ++stretch_count;
  if (stretch_every && stretch_count % stretch_every == 0) now_us += stretch_us;
  if (stall_at_call && stretch_count == stall_at_call) now_us += stall_us;
}

void delay(uint32_t ms) {
  for (uint32_t i = 0; i < ms + delay_extra_ms; ++i) {
    now_us += 1000;
    emu->tick((uint32_t)now_us);  // the emulator's housekeeping runs every few ms on the board
  }
}

uint32_t millis() { return (uint32_t)(now_us / 1000); }
uint32_t micros() { return (uint32_t)now_us; }

// ---------------------------------------------------------------------------

static GBPrinter* drv;
static uint8_t* job;  // the picture being printed
static int pagesSeen;

static void makeJob(int rows, int seed) {
  for (int i = 0; i < rows * 40; ++i) job[i] = (uint8_t)(i * 13 + (i >> 7) * 5 + seed);
}

static const uint8_t* jobBand(int index, void*) { return job + (size_t)index * 640; }
static void progress(int page, int pages) {
  (void)pages;
  pagesSeen = page;
}

static void fresh() {
  delete emu;
  delete pool;
  delete drv;
  emu = new PrinterEmu();
  pool = new BandPool();
  drv = new GBPrinter();
  memset(mem, 0xAA, (size_t)BandPool::TOTAL * 640);
  for (int b = 0; b < BandPool::TOTAL; b += 9) pool->addChunk(mem + (size_t)b * 640, 9);
  emu->begin(pool);
  now_us = 5000000;
  memset(level, 0, sizeof(level));
  printer_line = 0;
  printer_attached = true;
  line_stuck_high = false;
  stretch_every = stretch_us = stretch_count = delay_extra_ms = 0;
  stall_at_call = stall_us = 0;
  pagesSeen = 0;
  drv->begin(PIN_CLK, PIN_OUT, PIN_IN);
}

static PrinterEmu::Info info() {
  PrinterEmu::Info i;
  emu->getInfo(&i);
  return i;
}

// The emulator received exactly the job: one picture, same bytes.
static bool receivedJob(int rows) {
  PrinterEmu::Picture p;
  if (!emu->peekPicture(&p)) return false;
  if (p.bands != rows / 16) return false;
  for (int b = 0; b < p.bands; ++b)
    if (memcmp(pool->ptr(p.band[b]), job + (size_t)b * 640, 640) != 0) return false;
  return true;
}

static void section(const char* name) { printf("%s\n", name); }

static void testProbe() {
  section("driver: status probe");
  fresh();
  uint8_t st = 0xEE;
  CHECK(drv->probe(&st));
  CHECK_EQ(st, 0x00);
  CHECK_EQ(info().packets, 1);
  CHECK_EQ(info().checksumErrors, 0);

  printer_attached = false;  // printer off: its line reads low
  CHECK(!drv->probe(&st));
  line_stuck_high = true;    // nothing on the pin at all
  CHECK(!drv->probe(&st));
  CHECK_EQ(drv->stats().noAnswer, 2);
}

static void testOnePage() {
  section("driver: one 144-row page");
  fresh();
  makeJob(144, 1);
  CHECK(drv->print(jobBand, nullptr, 144, 0x55, 3, progress));
  CHECK_EQ(drv->lastError()[0], 0);
  CHECK_EQ(pagesSeen, 1);
  CHECK(receivedJob(144));
  PrinterEmu::Info i = info();
  CHECK_EQ(i.queued, 1);
  CHECK_EQ(i.dataPackets, 9);
  CHECK_EQ(i.prints, 1);
  CHECK_EQ(i.checksumErrors, 0);
  CHECK_EQ(i.packetErrors, 0);
  CHECK_EQ(i.timeouts, 0);
  CHECK_EQ(i.resyncs, 0);
  CHECK_EQ(i.lastPrint[0], 1);     // one sheet
  CHECK_EQ(i.lastPrint[1], 0x03);  // no feed before, 3 after
  CHECK_EQ(i.lastPrint[2], 0xE4);
  CHECK_EQ(i.lastPrint[3], 0x55);
  CHECK_EQ(i.lastStatus, 0x04);    // the driver polled until "done"

  // Undisturbed timing: a byte every ~1.3 ms, and never close to the
  // printer's 100 ms silence limit between packets.
  GBPrinter::Stats s = drv->stats();
  printf("    byte period %u us, longest gap between packets %u ms, bit period seen by the printer %u..%u us\n",
         (unsigned)s.maxByteUs, (unsigned)s.maxPacketGapMs, (unsigned)i.bitGapMinUs,
         (unsigned)i.bitGapMaxUs);
  CHECK(s.maxByteUs >= 1200 && s.maxByteUs <= 1400);
  CHECK(s.maxPacketGapMs <= 45);
  CHECK(i.bitGapMinUs >= 120 && i.bitGapMaxUs <= 130);
  CHECK_EQ(s.noAnswer, 0);
}

static void testManyPages() {
  section("driver: 160 rows (two pages) and 2304 rows (sixteen pages) arrive as one strip");
  fresh();
  makeJob(160, 2);
  CHECK(drv->print(jobBand, nullptr, 160, 0x40, 3, progress));
  CHECK_EQ(pagesSeen, 2);
  CHECK(receivedJob(160));
  CHECK_EQ(info().prints, 2);
  CHECK_EQ(info().queued, 1);  // zero feed between pages: the printer side sees one picture

  fresh();
  makeJob(2304, 3);
  CHECK(drv->print(jobBand, nullptr, 2304, 0x40, 3, progress));
  CHECK_EQ(pagesSeen, 16);
  CHECK(receivedJob(2304));
  PrinterEmu::Info i = info();
  CHECK_EQ(i.prints, 16);
  CHECK_EQ(i.dataPackets, 144);
  CHECK_EQ(i.queued, 1);
  CHECK_EQ(i.checksumErrors + i.packetErrors + i.timeouts + i.resyncs, 0);
  CHECK(drv->stats().maxPacketGapMs <= 45);
}

static void testBadInput() {
  section("driver: refuses bad sizes, reports a missing printer and printer errors");
  fresh();
  makeJob(144, 4);
  CHECK(!drv->print(jobBand, nullptr, 150, 0x40, 3));
  CHECK(strstr(drv->lastError(), "multiple of 16") != nullptr);
  CHECK(!drv->print(jobBand, nullptr, 0, 0x40, 3));
  CHECK_EQ(info().packets, 0);  // nothing was sent

  printer_attached = false;
  CHECK(!drv->print(jobBand, nullptr, 144, 0x40, 3));
  CHECK(strstr(drv->lastError(), "no answer from printer during init") != nullptr);

  // A printer that answers with an error bit (here: the emulator with its
  // ring full, which answers 0x40 like an overheated printer).
  fresh();
  makeJob(144, 5);
  for (int k = 0; k < 16; ++k) CHECK(drv->print(jobBand, nullptr, 144, 0x40, 3));
  CHECK_EQ(info().queued, 16);
  CHECK(!drv->print(jobBand, nullptr, 144, 0x40, 3));
  CHECK(strstr(drv->lastError(), "status 0x40") != nullptr);
  CHECK(strstr(drv->lastError(), "during init") != nullptr);
  CHECK_EQ(info().queued, 16);
}

static void testInterrupted() {
  section("driver: clock stretched by interruptions, print still good");
  // Every 50th half clock period takes 1.5 ms longer (a higher-priority task
  // ran), and every delay() oversleeps by 20 ms.
  fresh();
  makeJob(288, 6);
  stretch_every = 50;
  stretch_us = 1500;
  delay_extra_ms = 20;
  CHECK(drv->print(jobBand, nullptr, 288, 0x40, 3, progress));
  CHECK(receivedJob(288));
  PrinterEmu::Info i = info();
  CHECK_EQ(i.checksumErrors + i.packetErrors + i.timeouts + i.resyncs, 0);
  GBPrinter::Stats s = drv->stats();
  printf("    stretched: byte period up to %u us, longest gap between packets %u ms\n",
         (unsigned)s.maxByteUs, (unsigned)s.maxPacketGapMs);
  CHECK(s.maxByteUs >= 2700);       // the stretching really happened and was measured
  CHECK(s.maxPacketGapMs >= 60);    // 40 ms poll + 20 ms oversleep
  CHECK(s.maxPacketGapMs < 100);    // still inside the printer's limit
  drv->resetStats();
  CHECK_EQ(drv->stats().maxByteUs, 0);

  section("driver: a 150 ms stall in the middle of a packet fails cleanly");
  fresh();
  makeJob(144, 7);
  stall_at_call = 9000;  // inside the first data packet
  stall_us = 150000;
  CHECK(!drv->print(jobBand, nullptr, 144, 0x40, 3));
  CHECK(strstr(drv->lastError(), "no answer from printer during data transfer") != nullptr);
  CHECK_EQ(info().timeouts, 1);  // the printer gave up on the packet, as a real one would
  CHECK_EQ(info().queued, 0);    // and no partial picture was printed
  CHECK(drv->stats().maxByteUs >= 150000);
  // The relay sends the job again; the second try works.
  stall_at_call = 0;
  CHECK(drv->print(jobBand, nullptr, 144, 0x40, 3));
  CHECK(receivedJob(144));
  CHECK_EQ(info().queued, 1);
}

int main() {
  mem = (uint8_t*)malloc((size_t)BandPool::TOTAL * 640);
  job = (uint8_t*)malloc(2304 * 40);
  testProbe();
  testOnePage();
  testManyPages();
  testBadInput();
  testInterrupted();
  printf("\n%d checks, %d failed\n", checks, failures);
  return failures ? 1 : 0;
}
