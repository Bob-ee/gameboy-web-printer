// Game Boy Printer combo: both jobs on one ESP32.
//
//   Game Boy (Camera) --link cable--> [ this board ] --link cable--> Game Boy Printer
//                                          |  wifi
//                                    relay on the Raspberry Pi <-- phones
//
// Towards the Game Boy the board pretends to be a printer (printer_emu.cpp).
// Each picture the Game Boy "prints" is queued on the board and uploaded to
// the relay, where it joins the same print queue as the phones' photos.
// Towards the real printer the board plays the Game Boy (gb_printer.cpp): it
// fetches jobs from the relay one at a time and prints them. A Game Boy
// picture therefore goes board -> relay -> board -> paper; it is never printed
// directly, so the relay's ordering, gallery and reprint keep working.
//
// Who does what (nothing here waits for anything else):
//
//   clock interrupt  core 1, level 3   The whole Game Boy conversation: reads a
//                                      bit, answers a bit, stores checked
//                                      bands, reports status. Never waits.
//   loop()           core 1, prio 1    Serial keys, LED, emulator timeouts, log.
//   printer task     core 1, prio 1    The only user of the real printer.
//   poll task        core 0, prio 1    Long-polls the relay for print jobs,
//                                      downloads them, reports the result.
//   upload task      core 0, prio 1    Wifi upkeep, uploads queued Game Boy
//                                      pictures (with backoff), pings.
//
// The network is split over two tasks because the relay holds a job poll open
// for up to 25 s: one task could not also upload a picture during that time.
//
// Interrupt hygiene, because the Game Boy cannot wait:
//   - nothing in this firmware disables interrupts except the link lock
//     (linkMux), and that is only ever held for a few microseconds: a status
//     snapshot, handing over up to 16 band numbers, popping one picture;
//   - picture bytes are copied to and from the network WITHOUT the lock (a
//     finished picture's bands are not touched by the interrupt);
//   - the printer driver never masks interrupts: it is the clock master and
//     simply runs a little slow when interrupted;
//   - tasks on core 1 do not use the heap while running (say() formats on the
//     stack), so they never wait on the heap lock with interrupts off;
//   - wifi settings are never written to flash (flash writes stall both cores),
//     and the interrupt is registered as safe to run during one anyway.
//
// Serial console (115200 baud):
//   s = ask the real printer for its status (wiring check, prints nothing)
//   p = print a test pattern on the real printer (uses paper)
//   g = queue a built-in test picture as if a Game Boy had sent it
//   t = (was two different things in the two older firmwares: shows p and g)
//   l = packet log on/off (one line per packet from the Game Boy)
//   i = full state
//   q = queue depth, counters, interrupt timing, free memory
//   c = clear the timing maxima shown by q
//   r = retry uploads now (skip the backoff wait)

#include <Arduino.h>
#include <HTTPClient.h>
#include <WiFi.h>
#include <driver/gpio.h>
#include <esp_heap_caps.h>
#include <esp_timer.h>
#include <soc/gpio_struct.h>
#include <stdarg.h>

#include "band_pool.h"
#include "config.h"
#include "gb_printer.h"
#include "printer_emu.h"
#include "secrets.h"

static BandPool pool;
static PrinterEmu emu;
static GBPrinter printer;

// The link lock. The clock interrupt takes it around every bit; tasks take it
// for the short calls listed in printer_emu.h and band_pool.h. Taking it masks
// interrupts on the calling core, so it must never be held across anything slow.
static portMUX_TYPE linkMux = portMUX_INITIALIZER_UNLOCKED;

// ---------------------------------------------------------------------------
// Serial output without the heap (Serial.printf allocates for lines over 63
// characters) and one line at a time, whichever task is talking.

static void say(const char* fmt, ...) __attribute__((format(printf, 1, 2)));
static void say(const char* fmt, ...) {
  char buf[220];
  va_list ap;
  va_start(ap, fmt);
  int n = vsnprintf(buf, sizeof(buf), fmt, ap);
  va_end(ap);
  if (n <= 0) return;
  if (n >= (int)sizeof(buf)) n = sizeof(buf) - 1;
  Serial.write((const uint8_t*)buf, (size_t)n);
}

// ---------------------------------------------------------------------------
// Game Boy side: one interrupt per rising clock edge.
//
// The Game Boy changes its data line on the falling clock edge and samples
// ours on the rising edge. So on each rising edge we read its bit and put our
// next bit out; that bit then has a whole clock period to settle.
//
// Timing budget at the Game Boy's 8192 Hz (122 us per bit, 61 us per half):
//   - its bit is only valid until the next falling edge, so the pin must be
//     read within 61 us of the rising edge. It is read in the first few
//     instructions of the handler, so this is the interrupt latency;
//   - our reply bit must be out before the next rising edge: latency plus
//     the handler's run time must stay under 122 us.
// The handler measures both (see the q key): edges where the clock had
// already gone low again on entry (over 61 us late), and its own run time.
// The emulator adds the spread of the bit period it sees.

#define PIN_WORD_BIT(pin) (1UL << ((pin)&31))

static volatile uint32_t isrMaxUs = 0;      // longest run of the handler
static volatile uint32_t isrLateEdges = 0;  // entered with the clock already low
static int gbIntrLevel = 0;                 // 3 normally; 1 if no level-3 line was free
static int gbIntrCore = -1;

static void IRAM_ATTR onGbClock(void*) {
  // Sample first, before anything else.
  uint32_t lo = GPIO.in;
  uint32_t hi = GPIO.in1.val;
  uint32_t st = GPIO.status;
  uint32_t st1 = GPIO.status1.val;
  GPIO.status_w1tc = st;
  GPIO.status1_w1tc.val = st1;
  if (!((PIN_GB_CLOCK < 32 ? st : st1) & PIN_WORD_BIT(PIN_GB_CLOCK))) return;

  uint32_t now = (uint32_t)esp_timer_get_time();
  uint32_t in = ((PIN_GB_DATA_IN < 32 ? lo : hi) >> (PIN_GB_DATA_IN & 31)) & 1;
  if (!((PIN_GB_CLOCK < 32 ? lo : hi) & PIN_WORD_BIT(PIN_GB_CLOCK))) isrLateEdges = isrLateEdges + 1;

  portENTER_CRITICAL_ISR(&linkMux);
  uint8_t out = emu.clockBit((uint8_t)in, now);
  portEXIT_CRITICAL_ISR(&linkMux);

#if PIN_GB_DATA_OUT < 32
  if (out) GPIO.out_w1ts = PIN_WORD_BIT(PIN_GB_DATA_OUT);
  else GPIO.out_w1tc = PIN_WORD_BIT(PIN_GB_DATA_OUT);
#else
  if (out) GPIO.out1_w1ts.val = PIN_WORD_BIT(PIN_GB_DATA_OUT);
  else GPIO.out1_w1tc.val = PIN_WORD_BIT(PIN_GB_DATA_OUT);
#endif

  uint32_t took = (uint32_t)esp_timer_get_time() - now;
  if (took > isrMaxUs) isrMaxUs = took;
}

static void startGbLink() {
  pinMode(PIN_GB_CLOCK, INPUT);  // the dividers hold these low with no cable attached
  pinMode(PIN_GB_DATA_IN, INPUT);
  gpio_set_intr_type((gpio_num_t)PIN_GB_CLOCK, GPIO_INTR_POSEDGE);
  // Registered from setup(), which runs on core 1: the handler then lives on
  // core 1, away from wifi. Level 3 puts it above every ordinary interrupt on
  // that core (they are level 1). ESP_INTR_FLAG_IRAM keeps it running while the
  // flash cache is off; everything it calls is in RAM for that reason.
  gbIntrCore = xPortGetCoreID();
  gbIntrLevel = 3;
  esp_err_t err = gpio_isr_register(onGbClock, nullptr, ESP_INTR_FLAG_IRAM | ESP_INTR_FLAG_LEVEL3, nullptr);
  if (err != ESP_OK) {
    gbIntrLevel = 1;
    err = gpio_isr_register(onGbClock, nullptr, ESP_INTR_FLAG_IRAM | ESP_INTR_FLAG_LEVEL1, nullptr);
  }
  if (err != ESP_OK) {
    say("Could not attach the Game Boy clock interrupt (error %d); halting.\n", (int)err);
    for (;;) delay(1000);
  }
  gpio_intr_enable((gpio_num_t)PIN_GB_CLOCK);
}

// Ordinary heap only. (ESP.getFreeHeap() also counts a region that can hold
// code but not data, which makes things look roomier than they are.)
static size_t freeHeap() {
  return heap_caps_get_free_size(MALLOC_CAP_DEFAULT);
}

static void emuInfo(PrinterEmu::Info* info) {
  portENTER_CRITICAL(&linkMux);
  emu.getInfo(info);
  portEXIT_CRITICAL(&linkMux);
}

static uint32_t linkIdleMs() {
  return (uint32_t)(micros() - emu.lastEdgeUs()) / 1000;
}

// ---------------------------------------------------------------------------
// LED. One LED, so each activity has its own rhythm (strongest first):
//   fast flicker          receiving a picture from the Game Boy
//   6 quick blinks        a print job arrived from the relay
//   6 very quick blinks   a Game Boy picture reached the relay
//   2 slow blinks         an upload failed (it will be retried)
//   solid on              printing (winks off briefly at each new page)
//   slow even blinking    demo print (relay in demo mode, no printer)
//   short blip every 2 s  Game Boy pictures are waiting to be uploaded
//   double blip every 2 s ...and the ring is full: the Game Boy is being refused
//   off                   idle

enum Fx : uint8_t { FX_NONE, FX_JOB, FX_SENT, FX_FAILED };
enum PrintMode : uint8_t { PM_IDLE, PM_PRINTING, PM_DEMO };

static volatile uint8_t fxKind = FX_NONE;
static volatile uint32_t fxStartMs = 0;
static volatile uint8_t printMode = PM_IDLE;
static volatile uint32_t pageStartMs = 0;
static volatile uint8_t picturesWaiting = 0;
static volatile bool refusingNow = false;
static uint32_t gbRxUntilMs = 0;  // loop() only

static void startFx(Fx kind) {
  fxStartMs = millis();
  fxKind = kind;
}

static void serviceLed() {
  uint32_t now = millis();
  bool on = false;
  uint8_t kind = fxKind;
  uint32_t t = now - fxStartMs;
  if (gbRxUntilMs && (int32_t)(gbRxUntilMs - now) > 0) {
    on = (now / 30) & 1;
  } else if (kind == FX_JOB && t < 720) {
    on = (t / 60) % 2 == 0;
  } else if (kind == FX_SENT && t < 480) {
    on = (t / 40) % 2 == 0;
  } else if (kind == FX_FAILED && t < 1000) {
    on = (t / 250) % 2 == 0;
  } else if (printMode == PM_PRINTING) {
    on = (now - pageStartMs) >= 150;
  } else if (printMode == PM_DEMO) {
    on = (now / 150) & 1;
  } else if (picturesWaiting) {
    uint32_t phase = now % 2000;
    on = phase < 60 || (refusingNow && phase >= 200 && phase < 260);
  }
  digitalWrite(PIN_LED, on ? HIGH : LOW);
}

// ---------------------------------------------------------------------------
// Printer task: the only code that touches the real printer.

enum PrinterCmd : uint8_t { PC_PROBE, PC_PRINT_JOB, PC_KEY_STATUS, PC_KEY_TEST };

struct PrinterReply {
  bool ok;
  uint8_t status;
  char msg[96];
};

// The job handed from the poll task to the printer task. Written by the poll
// task only while the printer task is not printing it.
static struct {
  uint8_t band[BandPool::PRINT_MAX];
  int bands;
  uint8_t exposure;
  bool demo;
} job;

static QueueHandle_t printerQueue;  // PrinterCmd in
static QueueHandle_t printerReply;  // PrinterReply out, for PC_PROBE and PC_PRINT_JOB
static volatile bool printerAnswering = false;
static volatile uint8_t printerStatus = 0;
static volatile uint32_t jobsPrinted = 0, jobsFailed = 0;

static const uint8_t* jobBandAt(int index, void*) {
  return (index >= 0 && index < job.bands) ? pool.ptr(job.band[index]) : nullptr;
}

// The test pattern is drawn one band at a time into this, so a test print
// needs no picture memory and can run whatever the pool is doing.
static uint8_t testBand[GBPrinter::BAND_BYTES];

static void drawTestBand(uint8_t* band, int top) {
  const int rows = 144;
  memset(band, 0, GBPrinter::BAND_BYTES);
  for (int y = top; y < top + 16; ++y) {
    for (int x = 0; x < 160; ++x) {
      uint8_t shade;  // 0 = white .. 3 = black
      if (y < 96) shade = x / 40;                           // four grey bars
      else if (y < 120) shade = ((x / 8 + y / 8) & 1) * 3;  // checkerboard
      else shade = ((x + y) & 1) * 3;                       // fine dither
      if (x == 0 || x == 159 || y == 0 || y == rows - 1) shade = 3;
      size_t off = ((size_t)((y - top) / 8) * 20 + x / 8) * 16 + (y % 8) * 2;
      uint8_t mask = 0x80 >> (x % 8);
      if (shade & 1) band[off] |= mask;
      if (shade & 2) band[off + 1] |= mask;
    }
  }
}

static const uint8_t* testBandAt(int index, void*) {
  drawTestBand(testBand, index * 16);
  return testBand;
}

static void showProgress(int page, int pages) {
  pageStartMs = millis();  // the LED winks off for a moment
  say("  page %d/%d\n", page, pages);
}

static void printerTask(void*) {
  for (;;) {
    uint8_t cmd;
    if (xQueueReceive(printerQueue, &cmd, portMAX_DELAY) != pdTRUE) continue;
    PrinterReply reply;
    reply.ok = false;
    reply.status = 0;
    reply.msg[0] = 0;

    if (cmd == PC_PROBE || cmd == PC_KEY_STATUS) {
      reply.ok = printer.probe(&reply.status);
      printerAnswering = reply.ok;
      printerStatus = reply.status;
      if (cmd == PC_PROBE) {
        xQueueSend(printerReply, &reply, portMAX_DELAY);
      } else if (reply.ok) {
        say("Printer answered. Status 0x%02X%s\n", reply.status, reply.status == 0 ? " (ready)" : "");
      } else {
        say("No answer from the printer. Check: printer on, ground wire, then swap the two data wires.\n");
      }
    } else if (cmd == PC_KEY_TEST) {
      say("Printing test pattern...\n");
      pageStartMs = millis();
      printMode = PM_PRINTING;
      bool ok = printer.print(testBandAt, nullptr, 144, DEFAULT_EXPOSURE, 3, showProgress);
      printMode = PM_IDLE;
      say("%s\n", ok ? "Test print done." : printer.lastError());
    } else if (cmd == PC_PRINT_JOB) {
      int rows = job.bands * GBPrinter::ROWS_PER_BAND;
      if (job.demo) {
        // No printer attached and the relay is in demo mode: pretend, at roughly real speed.
        say("  demo print (no printer attached)\n");
        printMode = PM_DEMO;
        vTaskDelay(pdMS_TO_TICKS(2000 + (uint32_t)rows * 2500 / 144));
        reply.ok = true;
      } else {
        pageStartMs = millis();
        printMode = PM_PRINTING;
        reply.ok = printer.print(jobBandAt, nullptr, rows, job.exposure, 3, showProgress);
        if (!reply.ok) strlcpy(reply.msg, printer.lastError(), sizeof(reply.msg));
      }
      printMode = PM_IDLE;
      if (reply.ok) jobsPrinted = jobsPrinted + 1;
      else jobsFailed = jobsFailed + 1;
      xQueueSend(printerReply, &reply, portMAX_DELAY);
    }
  }
}

static void askPrinter(PrinterCmd what, PrinterReply* reply) {
  uint8_t cmd = what;
  xQueueSend(printerQueue, &cmd, portMAX_DELAY);
  xQueueReceive(printerReply, reply, portMAX_DELAY);
}

// ---------------------------------------------------------------------------
// Poll task: print jobs from the relay.

static String urlEncode(const char* s) {
  String out;
  char hex[4];
  for (; *s; ++s) {
    if (isalnum((unsigned char)*s)) out += *s;
    else {
      snprintf(hex, sizeof(hex), "%%%02X", (unsigned char)*s);
      out += hex;
    }
  }
  return out;
}

// Tells the relay how a job ended. Tried a few times: if this report is lost
// the relay only finds out at the next poll and prints the job again.
static void reportDone(const String& jobId, bool ok, const char* msg) {
  String url = String(SERVER_URL) + "/device/done?key=" + DEVICE_KEY + "&id=" + jobId + "&ok=" +
               (ok ? "1" : "0") + "&msg=" + urlEncode(msg);
  for (int attempt = 1; attempt <= 3; ++attempt) {
    HTTPClient http;
    http.setReuse(false);
    http.setConnectTimeout(4000);
    http.setTimeout(10000);
    http.begin(url);
    int code = http.POST("");
    http.end();
    if (code == 200) return;
    say("Could not report the result to the relay (HTTP %d), try %d/3\n", code, attempt);
    vTaskDelay(pdMS_TO_TICKS(2000));
  }
}

static void freeJobBands(int count) {
  int at = 0;
  while (at < count) {  // a few at a time: the lock is never held for long
    portENTER_CRITICAL(&linkMux);
    for (int n = 0; n < 16 && at < count; ++n, ++at) pool.give(BandPool::PRINT, job.band[at]);
    portEXIT_CRITICAL(&linkMux);
  }
}

// Gets pool bands for a job of `want` bands into job.band[]. Normally instant.
// If Game Boy pictures are using more than their guaranteed share (more than
// eight waited while wifi was down), this waits for the uploader to send some;
// meanwhile the Game Boy side is held to its share so the freed bands come here.
static bool takeJobBands(int want) {
  int have = 0;
  bool waiting = false;
  uint32_t t0 = millis();
  for (;;) {
    bool short_ = false;
    while (have < want && !short_) {
      portENTER_CRITICAL(&linkMux);
      for (int n = 0; n < 16 && have < want; ++n) {
        uint8_t b = pool.take(BandPool::PRINT);
        if (b == BandPool::NONE) {
          short_ = true;
          break;
        }
        job.band[have++] = b;
      }
      if (short_ && !waiting) pool.setGbLimit(pool.guaranteed());
      portEXIT_CRITICAL(&linkMux);
    }
    if (have == want) break;
    if (!waiting) {
      waiting = true;
      say("Job needs %d bands of memory, %d free: waiting for Game Boy pictures to upload.\n", want, have);
    }
    if (millis() - t0 > PRINT_MEMORY_WAIT_MS) break;
    vTaskDelay(pdMS_TO_TICKS(50));
  }
  if (waiting) {
    portENTER_CRITICAL(&linkMux);
    pool.setGbLimit(BandPool::GB_MAX);
    portEXIT_CRITICAL(&linkMux);
  }
  if (have == want) return true;
  freeJobBands(have);
  return false;
}

static volatile uint32_t pollFailures = 0;

// One long poll. The relay holds the request open until a job arrives or ~25 s pass.
static void pollRelay() {
  // Tell the relay whether a printer is answering, so it keeps photos queued until one is.
  static int lastReady = -1;
  PrinterReply probe;
  askPrinter(PC_PROBE, &probe);
  int ready = probe.ok ? 1 : 0;
  if (ready != lastReady) {
    say(ready ? "Printer found.\n" : "No printer answering; photos wait on the relay.\n");
    lastReady = ready;
  }

  HTTPClient http;
  http.setReuse(false);
  // The extras (wifi signal, uptime, printer status byte) are only for the host's diagnostics page.
  http.begin(String(SERVER_URL) + "/device/next?key=" + DEVICE_KEY + "&ready=" + ready + "&rssi=" +
             WiFi.RSSI() + "&up=" + (millis() / 1000) + "&st=" + probe.status);
  http.setConnectTimeout(4000);
  http.setTimeout(35000);
  const char* wanted[] = {"X-Job-Id", "X-Exposure", "X-Demo"};
  http.collectHeaders(wanted, 3);
  int code = http.GET();

  if (code == 204) {  // nothing queued
    http.end();
    return;
  }
  if (code != 200) {
    pollFailures = pollFailures + 1;
    say("Relay poll failed (HTTP %d)\n", code);
    http.end();
    vTaskDelay(pdMS_TO_TICKS(5000));
    return;
  }

  String jobId = http.header("X-Job-Id");
  bool demo = http.header("X-Demo") == "1";
  int exposure = http.header("X-Exposure").toInt();
  if (exposure <= 0 || exposure > 0x7F) exposure = DEFAULT_EXPOSURE;
  int len = http.getSize();

  if (len <= 0 || len > MAX_ROWS * BYTES_PER_ROW || len % GBPrinter::BAND_BYTES != 0) {
    http.end();
    say("Job %s has a bad size (%d bytes)\n", jobId.c_str(), len);
    reportDone(jobId, false, "image size not accepted by the printer bridge");
    return;
  }
  int bands = len / GBPrinter::BAND_BYTES;
  if (!takeJobBands(bands)) {
    http.end();
    say("Job %s: no memory free after %d s, handing it back to the relay.\n", jobId.c_str(),
        PRINT_MEMORY_WAIT_MS / 1000);
    reportDone(jobId, false, "printer bridge memory is full of Game Boy pictures; will retry");
    return;
  }

  // Straight from the socket into the pool bands. No lock: these bands are ours.
  WiFiClient* stream = http.getStreamPtr();
  int got = 0;
  uint32_t lastData = millis();
  while (got < len && millis() - lastData < 10000) {
    int inBand = got % GBPrinter::BAND_BYTES;
    int n = stream->read(pool.ptr(job.band[got / GBPrinter::BAND_BYTES]) + inBand,
                         GBPrinter::BAND_BYTES - inBand);
    if (n > 0) {
      got += n;
      lastData = millis();
    } else {
      vTaskDelay(pdMS_TO_TICKS(2));
    }
  }
  http.end();
  if (got != len) {
    freeJobBands(bands);
    say("Job %s: download cut short (%d of %d bytes)\n", jobId.c_str(), got, len);
    reportDone(jobId, false, "download from relay was cut short");
    return;
  }

  say("Job %s: %d rows, exposure %d\n", jobId.c_str(), bands * GBPrinter::ROWS_PER_BAND, exposure);
  startFx(FX_JOB);
  job.bands = bands;
  job.exposure = (uint8_t)exposure;
  job.demo = demo;
  PrinterReply result;
  askPrinter(PC_PRINT_JOB, &result);  // minutes for a long strip; uploads carry on meanwhile
  freeJobBands(bands);
  say("%s\n", result.ok ? "  printed." : result.msg);
  reportDone(jobId, result.ok, result.ok ? "" : result.msg);
}

static void pollTask(void*) {
  for (;;) {
    if (WiFi.status() != WL_CONNECTED) {
      vTaskDelay(pdMS_TO_TICKS(500));
      continue;
    }
    pollRelay();
  }
}

// ---------------------------------------------------------------------------
// Upload task: wifi upkeep, queued Game Boy pictures to the relay, pings.

static volatile uint32_t picturesSent = 0, uploadsFailed = 0, picturesRejected = 0;
static volatile bool retryNow = false;
static volatile uint32_t nextUploadMs = 0;  // for the i key
static volatile int uploadFailStreak = 0;

// Never blocks: the rest of the board works without wifi.
static void serviceWifi() {
  static bool wasConnected = false;
  static uint32_t lastBeginMs = 0;
  static bool begun = false;
  bool connected = WiFi.status() == WL_CONNECTED;
  if (connected != wasConnected) {
    if (connected) say("Wifi connected, IP %s\n", WiFi.localIP().toString().c_str());
    else say("Wifi lost, reconnecting.\n");
    wasConnected = connected;
  }
  if (connected) return;
  if (begun && millis() - lastBeginMs < 15000) return;
  if (!begun) say("Joining wifi \"%s\"...\n", WIFI_SSID);
  WiFi.disconnect();
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  begun = true;
  lastBeginMs = millis();
}

// Feeds a finished picture to HTTPClient straight from the pool bands. No lock
// and no copy of the whole picture: its bands stay as they are until this task
// pops it, however many new pictures arrive meanwhile.
class PictureStream : public Stream {
 public:
  explicit PictureStream(const PrinterEmu::Picture& pic)
      : _pic(pic), _size((size_t)pic.bands * BandPool::BAND_BYTES) {}

  int available() override { return (int)(_size - _pos); }
  int read() override {
    char b;
    return readBytes(&b, 1) == 1 ? (uint8_t)b : -1;
  }
  int peek() override { return -1; }
  size_t readBytes(char* buffer, size_t length) override {
    if (length > _size - _pos) length = _size - _pos;
    size_t done = 0;
    while (done < length) {
      size_t inBand = _pos % BandPool::BAND_BYTES;
      size_t n = BandPool::BAND_BYTES - inBand;
      if (n > length - done) n = length - done;
      memcpy(buffer + done, pool.ptr(_pic.band[_pos / BandPool::BAND_BYTES]) + inBand, n);
      done += n;
      _pos += n;
    }
    return done;
  }
  size_t write(uint8_t) override { return 0; }
  void flush() override {}

 private:
  PrinterEmu::Picture _pic;
  size_t _size, _pos = 0;
};

// Returns the HTTP status (200 = stored) or a negative HTTPClient error.
static int postPicture(const PrinterEmu::Picture& pic) {
  int exp = pic.exposure;  // relay wants 1..127
  if (exp < 1) exp = DEFAULT_EXPOSURE;
  if (exp > 127) exp = 127;
  HTTPClient http;
  http.setReuse(false);  // close after each request, so a cut-short upload cannot be mistaken for a whole one
  http.setConnectTimeout(4000);
  http.setTimeout(10000);
  http.begin(String(SERVER_URL) + "/device/photo?key=" + DEVICE_KEY + "&exposure=" + exp);
  http.addHeader("Content-Type", "application/octet-stream");
  PictureStream body(pic);
  int code = http.sendRequest("POST", &body, (size_t)pic.bands * BandPool::BAND_BYTES);
  http.end();
  return code;
}

// The combined board still checks in as the Game Boy bridge, so the relay's
// diagnostics page shows both halves.
static void pingRelay() {
  static int lastCode = 200;
  HTTPClient http;
  http.setReuse(false);
  http.setConnectTimeout(3000);
  http.setTimeout(4000);
  http.begin(String(SERVER_URL) + "/device/ping?key=" + DEVICE_KEY + "&who=gameboy&rssi=" + WiFi.RSSI() +
             "&up=" + (millis() / 1000));
  int code = http.GET();
  http.end();
  if (code != lastCode) {  // only report changes, not every 20 s
    if (code == 200) say("Relay is answering pings again.\n");
    else say("Relay ping failed (HTTP %d)\n", code);
    lastCode = code;
  }
}

static void uploadTask(void*) {
  static const uint32_t backoff[] = UPLOAD_BACKOFF_MS;
  const int backoffSteps = sizeof(backoff) / sizeof(backoff[0]);
  uint32_t nextAttemptMs = 0, lastPingMs = 0, lastNoteMs = 0;
  uint32_t seenSeq = 0, seenAtMs = 0;  // when the front picture was first noticed
  int rejects = 0;                     // times the relay itself refused the front picture
  bool wifiWasDown = true;

  for (;;) {
    vTaskDelay(pdMS_TO_TICKS(50));
    serviceWifi();

    PrinterEmu::Picture pic;
    portENTER_CRITICAL(&linkMux);
    bool have = emu.peekPicture(&pic);
    portEXIT_CRITICAL(&linkMux);
    uint32_t now = millis();
    if (have && pic.seq != seenSeq) {
      seenSeq = pic.seq;
      seenAtMs = now;
      rejects = 0;
      if (uploadFailStreak == 0) nextAttemptMs = now;  // nothing to wait for
    }
    if (retryNow) {
      retryNow = false;
      nextAttemptMs = now;
    }

    if (WiFi.status() != WL_CONNECTED) {
      if (have && now - lastNoteMs > 10000) {
        say("%u Game Boy picture(s) waiting: no wifi.\n", (unsigned)picturesWaiting);
        lastNoteMs = now;
      }
      wifiWasDown = true;
      continue;
    }
    if (wifiWasDown) {  // wifi is back: do not sit out the rest of a backoff wait
      wifiWasDown = false;
      nextAttemptMs = now;
      uploadFailStreak = 0;
    }

    // Start network work while the Game Boy is quiet if that is possible; a
    // finished picture does not wait for quiet longer than UPLOAD_MAX_HOLD_MS.
    bool quiet = linkIdleMs() >= LINK_IDLE_MS;
    if (have && (int32_t)(now - nextAttemptMs) >= 0 && (quiet || now - seenAtMs > UPLOAD_MAX_HOLD_MS)) {
      say("Uploading Game Boy picture #%u (%u rows)...\n", (unsigned)pic.seq, (unsigned)pic.bands * 16);
      uint32_t t0 = millis();
      int code = postPicture(pic);
      if (code == 200) {
        portENTER_CRITICAL(&linkMux);
        emu.popPicture(pic.seq);
        portEXIT_CRITICAL(&linkMux);
        picturesSent = picturesSent + 1;
        uploadFailStreak = 0;
        nextAttemptMs = millis();
        say("  sent in %u ms.\n", (unsigned)(millis() - t0));
        startFx(FX_SENT);
        continue;
      }
      uploadsFailed = uploadsFailed + 1;
      if ((code == 400 || code == 413) && ++rejects >= UPLOAD_REJECT_LIMIT) {
        // The relay answered and said this picture is not acceptable. Sending
        // it again cannot help, and it must not block the ones behind it.
        portENTER_CRITICAL(&linkMux);
        emu.popPicture(pic.seq);
        portEXIT_CRITICAL(&linkMux);
        picturesRejected = picturesRejected + 1;
        say("  the relay refused picture #%u %d times (HTTP %d): dropped.\n", (unsigned)pic.seq, rejects, code);
        startFx(FX_FAILED);
        continue;
      }
      int step = uploadFailStreak < backoffSteps ? uploadFailStreak : backoffSteps - 1;
      uploadFailStreak = uploadFailStreak + 1;
      nextAttemptMs = millis() + backoff[step];
      nextUploadMs = nextAttemptMs;
      say("  failed (HTTP %d%s), trying again in %u s. The picture stays queued.\n", code,
          code == 404 ? ": wrong DEVICE_KEY?" : "", (unsigned)(backoff[step] / 1000));
      startFx(FX_FAILED);
      continue;
    }

    if (now - lastPingMs >= PING_INTERVAL_MS && quiet) {
      lastPingMs = now;
      pingRelay();
    }
  }
}

// ---------------------------------------------------------------------------
// loop(): housekeeping and the serial console.

static bool packetLog = false;

static const char* commandName(uint8_t cmd) {
  if (cmd == PrinterEmu::CMD_INIT) return "INIT";
  if (cmd == PrinterEmu::CMD_PRINT) return "PRINT";
  if (cmd == PrinterEmu::CMD_DATA) return "DATA";
  if (cmd == PrinterEmu::CMD_STATUS) return "STATUS";
  return "?";
}

// The interrupt queues one small record per packet; printing happens here.
static void drainPacketLog() {
  PrinterEmu::PacketRecord rec;
  while (emu.popRecord(&rec)) {
    if (rec.cmd == PrinterEmu::CMD_DATA && rec.len > 0) gbRxUntilMs = (millis() + 400) | 1;
    if (packetLog) {
      say("pkt %-6s (0x%02X) len=%-3u%s checksum=%s -> status 0x%02X\n", commandName(rec.cmd), rec.cmd,
          rec.len, rec.compression ? " rle" : "", rec.checksumOk ? "ok" : "BAD", rec.status);
    }
  }
}

// Emulator timeouts, and news about the ring.
static void housekeeping() {
  static uint32_t lastPictures = 0, lastRefusals = 0;
  PrinterEmu::Info info;
  portENTER_CRITICAL(&linkMux);
  emu.tick((uint32_t)micros());
  emu.getInfo(&info);
  portEXIT_CRITICAL(&linkMux);
  picturesWaiting = info.queued;
  refusingNow = info.refusing;
  if (info.pictures != lastPictures) {
    lastPictures = info.pictures;
    say("Game Boy picture #%u received. %u waiting to upload.\n", (unsigned)info.pictures, info.queued);
  }
  if (info.refusals != lastRefusals) {
    lastRefusals = info.refusals;
    say("Game Boy print REFUSED, no room: %u pictures waiting. It was shown printer error status 0x%02X.\n",
        info.queued, GB_FULL_STATUS);
  }
}

static void showQueue() {
  PrinterEmu::Info info;
  portENTER_CRITICAL(&linkMux);
  emu.getInfo(&info);
  uint8_t gbHeld = pool.held(BandPool::GB), prHeld = pool.held(BandPool::PRINT);
  uint8_t freeBands = pool.freeBands(), gbRoom = pool.room(BandPool::GB);
  portEXIT_CRITICAL(&linkMux);
  GBPrinter::Stats ps = printer.stats();

  say("--- queue ---\n");
  say("Game Boy pictures waiting: %u (most ever %u, ring holds %u)%s\n", info.queued, info.queuedMax,
      PrinterEmu::SLOTS, info.refusing ? "  ** refusing the Game Boy: no room **" : "");
  say("memory bands (640 B each): Game Boy side %u (%u guaranteed), print job %u, free %u of %u; room for %u more Camera pictures\n",
      gbHeld, pool.guaranteed(), prHeld, freeBands, pool.total(),
      (unsigned)min((int)(gbRoom / PrinterEmu::PAGE_BANDS), (int)(PrinterEmu::SLOTS - info.queued)));
  say("pictures: %u received, %u uploaded, %u refused (no room), %u dropped (relay said no); %u failed upload tries\n",
      (unsigned)info.pictures, (unsigned)picturesSent, (unsigned)info.refusals, (unsigned)picturesRejected,
      (unsigned)uploadsFailed);
  say("print jobs: %u printed, %u failed, %u failed polls\n", (unsigned)jobsPrinted, (unsigned)jobsFailed,
      (unsigned)pollFailures);
  say("Game Boy link: %u packets, errors: %u checksum, %u packet, %u timeouts, %u bit resyncs\n",
      (unsigned)info.packets, (unsigned)info.checksumErrors, (unsigned)info.packetErrors,
      (unsigned)info.timeouts, (unsigned)info.resyncs);
  if (info.bitGapMaxUs) {
    say("interrupt timing: bit period seen %u..%u us (Game Boy sends 122; the spread is lateness, limit 61)\n",
        (unsigned)info.bitGapMinUs, (unsigned)info.bitGapMaxUs);
  } else {
    say("interrupt timing: no Game Boy bytes seen yet\n");
  }
  say("interrupt: longest run %u us, %u edges arrived over 61 us late, core %d, level %d\n",
      (unsigned)isrMaxUs, (unsigned)isrLateEdges, gbIntrCore, gbIntrLevel);
  say("printer link: %u packets, %u unanswered, slowest byte %u us (1300 normal), longest gap between packets %u ms (limit 100)\n",
      (unsigned)ps.packets, (unsigned)ps.noAnswer, (unsigned)ps.maxByteUs, (unsigned)ps.maxPacketGapMs);
  say("heap: %u free, %u at its lowest, biggest block %u; up %u s\n", (unsigned)freeHeap(),
      (unsigned)heap_caps_get_minimum_free_size(MALLOC_CAP_DEFAULT),
      (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_DEFAULT), (unsigned)(millis() / 1000));
}

static TaskHandle_t printerTaskHandle, pollTaskHandle, uploadTaskHandle;

static void showInfo() {
  PrinterEmu::Info info;
  emuInfo(&info);
  say("--- state ---\n");
  if (WiFi.status() == WL_CONNECTED) {
    say("wifi: connected, IP %s, RSSI %d dBm\n", WiFi.localIP().toString().c_str(), WiFi.RSSI());
  } else {
    say("wifi: not connected (status %d)\n", (int)WiFi.status());
  }
  say("relay: %s\n", SERVER_URL);
  say("printer: %s, last status 0x%02X, %s\n", printerAnswering ? "answering" : "not answering",
      printerStatus, printMode == PM_PRINTING ? "PRINTING" : printMode == PM_DEMO ? "demo printing" : "idle");
  say("Game Boy link: last clock edge %u ms ago, clock pin reads %d (1 = Game Boy on and idle)\n",
      (unsigned)linkIdleMs(), digitalRead(PIN_GB_CLOCK));
  say("picture arriving: %u rows received, %u rows printed%s\n", (unsigned)(info.bufferedBytes / BYTES_PER_ROW),
      (unsigned)(info.printedBytes / BYTES_PER_ROW), info.printing ? ", \"printing\" for the Game Boy" : "");
  say("last print command: sheets %u, margins 0x%02X (before %u, after %u), palette 0x%02X, exposure 0x%02X\n",
      info.lastPrint[0], info.lastPrint[1], info.lastPrint[1] >> 4, info.lastPrint[1] & 0x0F,
      info.lastPrint[2], info.lastPrint[3]);
  say("last status sent to the Game Boy: 0x%02X; %u data packets, %u print commands\n", info.lastStatus,
      (unsigned)info.dataPackets, (unsigned)info.prints);
  if (info.queued && uploadFailStreak) {
    int32_t wait = (int32_t)(nextUploadMs - millis());
    say("upload: %d failed in a row, next try in %d s (r = now)\n", (int)uploadFailStreak,
        wait > 0 ? (int)(wait / 1000) : 0);
  }
  say("packet log: %s (%u lines lost while busy)\n", packetLog ? "on" : "off", (unsigned)info.logOverruns);
  say("stack never used: loop %u, printer %u, poll %u, upload %u bytes\n",
      (unsigned)uxTaskGetStackHighWaterMark(nullptr), (unsigned)uxTaskGetStackHighWaterMark(printerTaskHandle),
      (unsigned)uxTaskGetStackHighWaterMark(pollTaskHandle), (unsigned)uxTaskGetStackHighWaterMark(uploadTaskHandle));
  showQueue();
}

// Same pattern as the test print, queued as if the Game Boy had sent it. Each
// band goes in under its own short lock; if the Game Boy starts talking in the
// middle, we stop (its init packet clears what we put in).
static void testPicture() {
  PrinterEmu::Info info;
  emuInfo(&info);
  if (linkIdleMs() < 1000 || info.bufferedBytes != 0) {
    say("The Game Boy is talking; try again when it is quiet.\n");
    return;
  }
  uint32_t edge = emu.lastEdgeUs();
  static uint8_t band[BandPool::BAND_BYTES];
  bool ok = true, interrupted = false;
  for (int top = 0; top < 144 && ok && !interrupted; top += 16) {
    drawTestBand(band, top);
    portENTER_CRITICAL(&linkMux);
    if (emu.lastEdgeUs() != edge) interrupted = true;
    else ok = emu.injectData(band, sizeof(band));
    portEXIT_CRITICAL(&linkMux);
  }
  if (ok && !interrupted) {
    portENTER_CRITICAL(&linkMux);
    if (emu.lastEdgeUs() != edge) interrupted = true;
    else ok = emu.injectPrint(0x03, DEFAULT_EXPOSURE);
    portEXIT_CRITICAL(&linkMux);
  }
  if (interrupted) say("The Game Boy started talking; test picture dropped.\n");
  else if (!ok) say("No room for a test picture: the ring is full.\n");
  else say("Test picture queued.\n");  // the upload task sends it
}

static void sendPrinterCmd(PrinterCmd what, const char* busyText) {
  uint8_t cmd = what;
  if (printMode != PM_IDLE) say("%s\n", busyText);
  if (xQueueSend(printerQueue, &cmd, 0) != pdTRUE) say("Printer task is busy; try again in a moment.\n");
}

static void handleSerial() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == 's') sendPrinterCmd(PC_KEY_STATUS, "Printing now; the status check runs when the print ends.");
    if (c == 'p') sendPrinterCmd(PC_KEY_TEST, "Printing now; the test pattern prints after it.");
    if (c == 'g') testPicture();
    if (c == 't') say("t is two keys here: p = test PRINT on paper, g = test picture as if from a Game Boy.\n");
    if (c == 'l') {
      packetLog = !packetLog;
      say("Packet log %s.\n", packetLog ? "on" : "off");
    }
    if (c == 'i') showInfo();
    if (c == 'q') showQueue();
    if (c == 'c') {
      portENTER_CRITICAL(&linkMux);
      emu.resetBitGaps();
      portEXIT_CRITICAL(&linkMux);
      isrMaxUs = 0;
      isrLateEdges = 0;
      printer.resetStats();
      say("Timing maxima cleared.\n");
    }
    if (c == 'r') {
      retryNow = true;
      say(picturesWaiting ? "Retrying the upload now.\n" : "No picture waiting.\n");
    }
  }
}

// ---------------------------------------------------------------------------

static void halt(const char* why) {
  say("%s Halting.\n", why);
  for (;;) {
    digitalWrite(PIN_LED, (millis() / 100) & 1);
    delay(20);
  }
}

void setup() {
  Serial.begin(115200);
  delay(200);
  say("\n==================================================\n");
  say(" Game Boy Printer combo: Game Boy <-> relay <-> printer\n");
  say(" Keys: s printer status   p test PRINT (paper)\n");
  say("       g test picture     l packet log\n");
  say("       i state   q queue   c clear maxima   r retry upload\n");
  say("==================================================\n");

  pinMode(PIN_LED, OUTPUT);
  digitalWrite(PIN_LED, LOW);
  // First thing after boot: stop floating and hold our line to the Game Boy low.
  pinMode(PIN_GB_DATA_OUT, OUTPUT);
  digitalWrite(PIN_GB_DATA_OUT, LOW);

  // All picture memory, once, before wifi starts using the heap. In pieces of
  // one Game Boy Camera picture each, so no large free block is needed. The
  // pool stops short of its full size rather than leave wifi too little.
  const size_t chunkBytes = (size_t)POOL_CHUNK_BANDS * BandPool::BAND_BYTES;
  size_t heapAtBoot = freeHeap();
  int chunks = 0;
  while (pool.total() < BandPool::TOTAL) {
    if (chunks >= POOL_MIN_CHUNKS && freeHeap() < HEAP_RESERVE_BYTES + chunkBytes) break;
    uint8_t* chunk = (uint8_t*)malloc(chunkBytes);
    if (!chunk || !pool.addChunk(chunk, POOL_CHUNK_BANDS)) break;
    ++chunks;
  }
  if (chunks < POOL_MIN_CHUNKS) halt("Out of memory for the picture pool.");
  emu.begin(&pool, GB_FULL_STATUS);
  printer.begin(PIN_PRN_CLOCK, PIN_PRN_DATA_OUT, PIN_PRN_DATA_IN);

  startGbLink();
  say("Game Boy side: clock GPIO %d, data in GPIO %d, data out GPIO %d (interrupt on core %d, level %d)\n",
      PIN_GB_CLOCK, PIN_GB_DATA_IN, PIN_GB_DATA_OUT, gbIntrCore, gbIntrLevel);
  say("Printer side:  clock GPIO %d, data out GPIO %d, data in GPIO %d\n", PIN_PRN_CLOCK, PIN_PRN_DATA_OUT,
      PIN_PRN_DATA_IN);
  say("Heap: %u free at boot, %u after the picture pool (%u bands, %u bytes).\n", (unsigned)heapAtBoot,
      (unsigned)freeHeap(), pool.total(), (unsigned)pool.total() * BandPool::BAND_BYTES);
  say("Game Boy pictures guaranteed room during the biggest print job: %u%s\n",
      pool.guaranteed() / PrinterEmu::PAGE_BANDS,
      pool.total() < BandPool::TOTAL ? "  ** pool cut short to leave memory for wifi, see config.h **" : "");
  if (freeHeap() < HEAP_RESERVE_BYTES) {
    say("** Only %u bytes left for wifi and tasks (want %u). Watch 'q' for the lowest heap. **\n",
        (unsigned)freeHeap(), (unsigned)HEAP_RESERVE_BYTES);
  }

  WiFi.persistent(false);  // no flash writes for wifi settings: flash writes stall interrupts
  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);

  printerQueue = xQueueCreate(4, sizeof(uint8_t));
  printerReply = xQueueCreate(1, sizeof(PrinterReply));
  if (!printerQueue || !printerReply) halt("Out of memory for the task queues.");
  // The printer task shares core 1 and priority 1 with loop(): loop() only
  // runs for microseconds at a time, so the printer's clock is barely stretched,
  // and neither can starve the other.
  BaseType_t ok = xTaskCreatePinnedToCore(printerTask, "printer", STACK_PRINTER, nullptr, 1, &printerTaskHandle, CORE_LINK);
  ok = ok == pdPASS ? xTaskCreatePinnedToCore(pollTask, "poll", STACK_NET, nullptr, 1, &pollTaskHandle, CORE_NET) : ok;
  ok = ok == pdPASS ? xTaskCreatePinnedToCore(uploadTask, "upload", STACK_NET, nullptr, 1, &uploadTaskHandle, CORE_NET) : ok;
  if (ok != pdPASS) halt("Out of memory for the tasks.");

  uint8_t cmd = PC_KEY_STATUS;  // wiring check at boot, as the printer bridge did
  xQueueSend(printerQueue, &cmd, 0);
}

void loop() {
  handleSerial();
  drainPacketLog();
  housekeeping();
  serviceLed();
  delay(5);
}
