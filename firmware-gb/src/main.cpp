// Game Boy -> wifi bridge.
// Pretends to be a Game Boy Printer on the link cable. A real Game Boy (for
// example with a Game Boy Camera) "prints" to it, and every finished picture
// is forwarded to the relay on the Raspberry Pi.
//
// The whole printer protocol runs inside the clock interrupt (printer_emu.cpp),
// so the Game Boy is answered on time no matter what the main loop is doing.
// The main loop only logs, blinks and talks to the relay.
//
// Wifi: up to five saved networks plus the one in secrets.h. With none in
// reach for 30 s it starts the setup hotspot "GBPrinter-Setup-GB" (password
// SETUP_AP_PASSWORD); see shared/board_net/src/board_wifi.h. Scans, connection
// attempts, flash writes and restarts all wait for the link to go quiet.
//
// Serial console (115200 baud) for bring-up:
//   l = packet log on/off (one line per packet from the Game Boy)
//   i = show state (wifi, rows buffered, counters, last print parameters)
//   t = send a built-in test picture to the relay (no Game Boy needed)
//   r = retry sending the buffered picture now

#include <Arduino.h>
#include <HTTPClient.h>
#include <WiFi.h>
#include <soc/gpio_struct.h>

#include "board_wifi.h"
#include "config.h"
#include "printer_emu.h"
#include "relay_client.h"
#include "secrets.h"

#ifndef SETUP_AP_PASSWORD
#warning "SETUP_AP_PASSWORD is not set in secrets.h; the setup hotspot uses the default password from main.cpp"
#define SETUP_AP_PASSWORD "gameboy-printer"
#endif
static_assert(sizeof(SETUP_AP_PASSWORD) - 1 >= 8, "SETUP_AP_PASSWORD needs at least 8 characters (WPA2)");

static PrinterEmu emu;
static uint8_t* tiles = nullptr;

// Guards the emulator against the clock interrupt. The interrupt runs on the
// same core as loop(), so taking this in the main loop simply holds the
// interrupt off for the few microseconds a call takes.
static portMUX_TYPE emuMux = portMUX_INITIALIZER_UNLOCKED;

static bool packetLog = false;
static uint32_t picturesSent = 0, picturesFailed = 0;

// The picture currently waiting to go to the relay, if any.
static bool pending = false;
static uint32_t pendingGen = 0;
static size_t pendingBytes = 0;
static uint8_t pendingExposure = 0;
static int attempts = 0;
static bool gaveUp = false;
static uint32_t nextAttemptMs = 0;

static uint32_t ledOffAtMs = 0;

// ---------------------------------------------------------------------------
// Link cable: one interrupt per rising clock edge. The Game Boy changes its
// data line on the falling edge and samples ours on the rising edge, so on
// each rising edge we read its bit and immediately put our next bit out; that
// gives it a full clock period (~120 us) to settle before it is sampled.
// Nothing here blocks or allocates: two register accesses, a timestamp and the
// emulator's state machine.

// Wiring check: raw edge counts on all three wires, shown by the i key. The s
// key lets go of our output line so that wire can be watched too.
static volatile uint32_t clockEdges = 0, dataInEdges = 0, dataOutEdges = 0;
static bool sniffing = false;
static void IRAM_ATTR onDataInChange() { dataInEdges = dataInEdges + 1; }
static void IRAM_ATTR onDataOutChange() { dataOutEdges = dataOutEdges + 1; }

static void IRAM_ATTR onClockRise() {
  uint32_t in = (GPIO.in >> PIN_GB_DATA_IN) & 1;  // sample first, before anything else
  clockEdges = clockEdges + 1;
  uint32_t now = (uint32_t)esp_timer_get_time();
  portENTER_CRITICAL_ISR(&emuMux);
  uint8_t out = emu.clockBit((uint8_t)in, now);
  portEXIT_CRITICAL_ISR(&emuMux);
  if (out) GPIO.out_w1ts = (1UL << PIN_GB_DATA_OUT);
  else GPIO.out_w1tc = (1UL << PIN_GB_DATA_OUT);
}

static void emuInfo(PrinterEmu::Info* info) {
  portENTER_CRITICAL(&emuMux);
  emu.tick((uint32_t)micros());
  emu.getInfo(info);
  portEXIT_CRITICAL(&emuMux);
}

static uint32_t linkIdleMs() {
  return (uint32_t)(micros() - emu.lastEdgeUs()) / 1000;
}

// ---------------------------------------------------------------------------
// LED

static void led(bool on) { digitalWrite(PIN_LED, on ? HIGH : LOW); }

static void blink(int times, int onMs, int offMs) {
  for (int i = 0; i < times; ++i) {
    led(true);
    delay(onMs);
    led(false);
    delay(offMs);
  }
}

static void blinkSent() { blink(6, 40, 40); }     // quick burst: picture reached the relay
static void blinkFailed() { blink(2, 250, 250); }  // slow double blink: it did not

// ---------------------------------------------------------------------------
// Packet log. The interrupt queues one small record per packet; printing
// happens here, never in the interrupt.

static const char* commandName(uint8_t cmd) {
  switch (cmd) {
    case PrinterEmu::CMD_INIT: return "INIT";
    case PrinterEmu::CMD_PRINT: return "PRINT";
    case PrinterEmu::CMD_DATA: return "DATA";
    case PrinterEmu::CMD_STATUS: return "STATUS";
    default: return "?";
  }
}

static void drainPacketLog() {
  PrinterEmu::PacketRecord rec;
  while (emu.popRecord(&rec)) {
    if (rec.cmd == PrinterEmu::CMD_DATA && rec.len > 0) {
      led(!digitalRead(PIN_LED));  // flicker while a picture comes in
      ledOffAtMs = millis() + 400;
    }
    if (packetLog) {
      Serial.printf("pkt %-6s (0x%02X) len=%-3u%s checksum=%s -> status 0x%02X\n",
                    commandName(rec.cmd), rec.cmd, rec.len, rec.compression ? " rle" : "",
                    rec.checksumOk ? "ok" : "BAD", rec.status);
    }
  }
  if (ledOffAtMs && (int32_t)(millis() - ledOffAtMs) > 0) {
    led(false);
    ledOffAtMs = 0;
  }
}

// ---------------------------------------------------------------------------
// Wifi (shared/board_net). The Game Boy half works without it. Anything that
// could hold up the loop or write to flash waits while the link is busy.

static bool linkBusy() { return linkIdleMs() < LINK_IDLE_MS; }

// ---------------------------------------------------------------------------
// Relay

// Feeds the picture to HTTPClient in small pieces. Each piece is copied out
// with the interrupt held off and checked against the picture's generation, so
// if the Game Boy starts a new picture mid-upload we stop instead of sending a
// mix of old and new rows (the request then ends short and the relay drops it).
class PictureStream : public Stream {
 public:
  PictureStream(uint32_t generation, size_t size) : _gen(generation), _size(size) {}
  bool aborted() const { return _aborted; }

  int available() override { return _aborted ? -1 : (int)(_size - _pos); }
  int read() override {
    char b;
    return readBytes(&b, 1) == 1 ? (uint8_t)b : -1;
  }
  int peek() override { return -1; }
  size_t readBytes(char* buffer, size_t length) override {
    if (_aborted) return 0;
    if (length > _size - _pos) length = _size - _pos;
    if (length > 1460) length = 1460;  // keeps the interrupt-off copy to a few microseconds
    portENTER_CRITICAL(&emuMux);
    bool ok = emu.copyOut(_gen, _pos, (uint8_t*)buffer, length);
    portEXIT_CRITICAL(&emuMux);
    if (!ok) {
      _aborted = true;
      return 0;
    }
    _pos += length;
    return length;
  }
  size_t write(uint8_t) override { return 0; }
  void flush() override {}

 private:
  uint32_t _gen;
  size_t _size, _pos = 0;
  bool _aborted = false;
};

static const int UPLOAD_ABORTED = -1000;

// Returns the HTTP status (200 = stored), a negative HTTPClient error, or UPLOAD_ABORTED.
static int postPicture(uint32_t generation, size_t bytes, uint8_t exposure) {
  int exp = exposure;  // relay wants 1..127
  if (exp < 1) exp = 1;
  if (exp > 127) exp = 127;
  HTTPClient http;
  http.setReuse(false);  // close after each request, so a cut-short upload cannot be mistaken for a whole one
  http.setConnectTimeout(4000);
  relayStart(http, "/device/photo?exposure=" + String(exp), 15000);
  http.addHeader("Content-Type", "application/octet-stream");
  PictureStream body(generation, bytes);
  int code = http.sendRequest("POST", &body, bytes);
  http.end();
  return body.aborted() ? UPLOAD_ABORTED : code;
}

// Returns true when the relay handed over a wifi command, so the next ping
// (which acknowledges it) can go out straight away.
static bool pingRelay() {
  static int lastCode = 200;
  HTTPClient http;
  http.setReuse(false);
  http.setConnectTimeout(3000);
  // The relay also reports this board's saved networks to the host's panel, and may answer with a new one.
  relayStart(http, "/device/ping?who=gameboy&rssi=" + String(WiFi.RSSI()) + "&up=" + (millis() / 1000) +
                       relayWifiQuery(),
             relaySecure() ? 10000 : 4000);
  const char* wanted[] = {"X-Wifi"};
  http.collectHeaders(wanted, 1);
  int code = http.GET();
  String wifiCmd = http.header("X-Wifi");
  http.end();
  if (code != lastCode) {  // only report changes, not every 20 s
    if (code == 200) Serial.println("Relay is answering pings again.");
    else if (code == 404) Serial.println("Relay refused the ping (HTTP 404): check DEVICE_KEY and SERVER_URL.");
    else Serial.printf("Relay ping failed (HTTP %d)\n", code);
    lastCode = code;
  }
  return code == 200 && relayWifiCommand(wifiCmd);  // saved for next time; the link is quiet (see servicePing)
}

// Notices pictures finishing (or being replaced) and sends them when it is safe.
static void servicePicture() {
  PrinterEmu::Info info;
  emuInfo(&info);

  if (pending && info.generation != pendingGen) {
    Serial.println("Dropped the unsent picture: a new one started arriving.");
    pending = false;
  }
  if (!pending && info.complete) {
    pending = true;
    pendingGen = info.generation;
    pendingBytes = info.printedBytes;
    pendingExposure = info.exposure;
    attempts = 0;
    gaveUp = false;
    nextAttemptMs = millis();
    Serial.printf("Picture complete: %u rows (%u bytes), exposure 0x%02X\n",
                  (unsigned)(pendingBytes / BYTES_PER_ROW), (unsigned)pendingBytes, pendingExposure);
  }
  if (!pending || gaveUp) return;
  if ((int32_t)(millis() - nextAttemptMs) < 0) return;
  // Wait until the Game Boy has gone quiet (it polls status while we "print").
  if (info.printing || linkIdleMs() < LINK_IDLE_MS) return;
  if (!BoardWifi::connected()) {
    static uint32_t lastNoteMs = 0;
    if (millis() - lastNoteMs > 10000) {
      Serial.println("Picture waiting: no wifi yet.");
      lastNoteMs = millis();
    }
    return;
  }

  ++attempts;
  Serial.printf("Sending picture to relay (try %d/%d)...\n", attempts, UPLOAD_ATTEMPTS);
  uint32_t t0 = millis();
  int code = postPicture(pendingGen, pendingBytes, pendingExposure);
  if (code == 200) {
    Serial.printf("  sent in %u ms.\n", (unsigned)(millis() - t0));
    portENTER_CRITICAL(&emuMux);
    emu.release(pendingGen);
    portEXIT_CRITICAL(&emuMux);
    pending = false;
    ++picturesSent;
    blinkSent();
    return;
  }
  if (code == UPLOAD_ABORTED) return;  // replaced mid-upload; reported at the top next time round
  ++picturesFailed;
  if (attempts >= UPLOAD_ATTEMPTS) {
    gaveUp = true;
    Serial.printf("  failed (HTTP %d). Giving up; the picture stays buffered until the next "
                  "one arrives. Press r to try again.\n", code);
  } else {
    nextAttemptMs = millis() + UPLOAD_RETRY_MS;
    Serial.printf("  failed (HTTP %d), trying again in %d s.\n", code, UPLOAD_RETRY_MS / 1000);
  }
  blinkFailed();
}

static void servicePing() {
  static uint32_t lastPingMs = 0;
  if (millis() - lastPingMs < PING_INTERVAL_MS) return;
  if (!BoardWifi::connected() || linkBusy()) return;
  lastPingMs = millis();
  if (pingRelay()) lastPingMs = millis() - PING_INTERVAL_MS + 1000;  // acknowledge it in a second
}

// ---------------------------------------------------------------------------
// Serial console

static void showInfo() {
  PrinterEmu::Info info;
  emuInfo(&info);
  Serial.println("--- state ---");
  if (BoardWifi::connected()) {
    Serial.printf("wifi: connected to \"%s\", IP %s, RSSI %d dBm\n", WiFi.SSID().c_str(),
                  WiFi.localIP().toString().c_str(), WiFi.RSSI());
  } else if (BoardWifi::inSetupMode()) {
    Serial.println("wifi: no network, setup hotspot \"GBPrinter-Setup-GB\" is on (http://192.168.4.1)");
  } else {
    Serial.printf("wifi: not connected (status %d)\n", (int)WiFi.status());
  }
  Serial.printf("wifi: %d saved network%s", BoardWifi::savedCount(), BoardWifi::savedCount() == 1 ? "" : "s");
  for (int i = 0; i < BoardWifi::savedCount(); ++i)
    Serial.printf("%s\"%s\"", i ? ", " : ": ", BoardWifi::savedSsid(i).c_str());
  Serial.printf(", built in \"%s\"\n", BoardWifi::builtinSsid());
  Serial.printf("relay: %s\n", SERVER_URL);
  Serial.printf("link: last clock edge %u ms ago, clock pin reads %d (1 = Game Boy on and idle)\n",
                (unsigned)linkIdleMs(), digitalRead(PIN_GB_CLOCK));
  Serial.printf("wires: %u clock rises, %u changes on data in, %u changes on data out%s; now clock %d, in %d, out %d\n",
                (unsigned)clockEdges, (unsigned)dataInEdges, (unsigned)dataOutEdges,
                sniffing ? " (listening only)" : " (not watched)", digitalRead(PIN_GB_CLOCK),
                digitalRead(PIN_GB_DATA_IN), digitalRead(PIN_GB_DATA_OUT));
  Serial.printf("picture: %u rows buffered, %u rows printed, %s%s\n",
                (unsigned)(info.bufferedBytes / BYTES_PER_ROW),
                (unsigned)(info.printedBytes / BYTES_PER_ROW),
                info.complete ? "complete" : "not complete", info.printing ? ", \"printing\"" : "");
  if (pending) {
    Serial.printf("upload: waiting, %d tries so far%s\n", attempts, gaveUp ? " (gave up)" : "");
  }
  Serial.printf("packets: %u total, %u data, %u print, last status sent 0x%02X\n",
                (unsigned)info.packets, (unsigned)info.dataPackets, (unsigned)info.prints,
                info.lastStatus);
  Serial.printf("errors: %u checksum, %u packet, %u packet timeouts, %u bit resyncs, "
                "%u buffer full\n",
                (unsigned)info.checksumErrors, (unsigned)info.packetErrors,
                (unsigned)info.timeouts, (unsigned)info.resyncs, (unsigned)info.overflows);
  Serial.printf("last print: sheets %u, margins 0x%02X (before %u, after %u), palette 0x%02X, "
                "exposure 0x%02X\n",
                info.lastPrint[0], info.lastPrint[1], info.lastPrint[1] >> 4,
                info.lastPrint[1] & 0x0F, info.lastPrint[2], info.lastPrint[3]);
  Serial.printf("pictures: %u sent, %u failed tries, %u dropped unsent\n", (unsigned)picturesSent,
                (unsigned)picturesFailed, (unsigned)info.droppedPictures);
  Serial.printf("packet log: %s (%u lines lost while busy), free heap %u (largest block %u, lowest %u), up %u s\n",
                packetLog ? "on" : "off", (unsigned)info.logOverruns, (unsigned)ESP.getFreeHeap(),
                (unsigned)ESP.getMaxAllocHeap(), (unsigned)ESP.getMinFreeHeap(), (unsigned)(millis() / 1000));
}

// Same pattern as the printer bridge's test print, built one 16-row band at a
// time and fed through the path a real data packet takes.
static void testPicture() {
  if (linkIdleMs() < 1000) {
    Serial.println("The Game Boy is talking; try again when it is quiet.");
    return;
  }
  portENTER_CRITICAL(&emuMux);
  emu.clear();
  portEXIT_CRITICAL(&emuMux);
  if (pending) {
    Serial.println("Dropped the unsent picture to make room for the test picture.");
    pending = false;
  }

  const int rows = 144;
  uint8_t band[PrinterEmu::BAND_BYTES];
  bool ok = true;
  for (int top = 0; top < rows && ok; top += 16) {
    memset(band, 0, sizeof(band));
    for (int y = top; y < top + 16; ++y) {
      for (int x = 0; x < 160; ++x) {
        uint8_t shade;  // 0 = white .. 3 = black
        if (y < 96) shade = x / 40;                              // four grey bars
        else if (y < 120) shade = ((x / 8 + y / 8) & 1) * 3;     // checkerboard
        else shade = ((x + y) & 1) * 3;                          // fine dither
        if (x == 0 || x == 159 || y == 0 || y == rows - 1) shade = 3;
        size_t off = ((size_t)((y - top) / 8) * 20 + x / 8) * 16 + (y % 8) * 2;
        uint8_t mask = 0x80 >> (x % 8);
        if (shade & 1) band[off] |= mask;
        if (shade & 2) band[off + 1] |= mask;
      }
    }
    portENTER_CRITICAL(&emuMux);
    ok = emu.injectData(band, sizeof(band));
    portEXIT_CRITICAL(&emuMux);
  }
  if (!ok) {
    Serial.println("Could not build the test picture.");
    return;
  }
  portENTER_CRITICAL(&emuMux);
  emu.injectPrint(0x03, DEFAULT_EXPOSURE);
  portEXIT_CRITICAL(&emuMux);
  Serial.println("Test picture queued.");  // servicePicture() sends it
}

static void handleSerial() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == 'l') {
      packetLog = !packetLog;
      Serial.printf("Packet log %s.\n", packetLog ? "on" : "off");
    }
    if (c == 'i') showInfo();
    if (c == 's' && !sniffing) {
      sniffing = true;  // until the next reset: answer nothing, just watch all three wires
      pinMode(PIN_GB_DATA_OUT, INPUT);
      attachInterrupt(digitalPinToInterrupt(PIN_GB_DATA_OUT), onDataOutChange, CHANGE);
      Serial.println("Listening only: data out released and watched. Reset to go back.");
    }
    if (c == 't') testPicture();
    if (c == 'r') {
      if (pending) {
        attempts = 0;
        gaveUp = false;
        nextAttemptMs = millis();
        Serial.println("Retrying.");
      } else {
        Serial.println("No picture waiting.");
      }
    }
  }
}

// ---------------------------------------------------------------------------

void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.println();
  Serial.println("==============================================");
  Serial.println(" Game Boy -> wifi bridge (printer emulator)");
  Serial.println(" Keys: l = packet log, i = state,");
  Serial.println("       t = send test picture, r = retry send");
  Serial.println("==============================================");

  pinMode(PIN_LED, OUTPUT);
  led(false);

  tiles = (uint8_t*)malloc(TILE_BUFFER_SIZE);  // grab the big block before wifi fragments the heap
  if (!tiles) {
    Serial.println("Out of memory for the image buffer; halting.");
    for (;;) delay(1000);
  }
  emu.begin(tiles, TILE_BUFFER_SIZE);

  pinMode(PIN_GB_CLOCK, INPUT);     // the dividers hold these low with no cable attached
  pinMode(PIN_GB_DATA_IN, INPUT);
  pinMode(PIN_GB_DATA_OUT, OUTPUT_OPEN_DRAIN);  // low or let go; the Game Boy's own pull-up makes the 1
  digitalWrite(PIN_GB_DATA_OUT, LOW);
  // Attached from setup(), so the interrupt lives on the Arduino core, away
  // from the wifi stack's own interrupts on the other core.
  attachInterrupt(digitalPinToInterrupt(PIN_GB_CLOCK), onClockRise, RISING);
  attachInterrupt(digitalPinToInterrupt(PIN_GB_DATA_IN), onDataInChange, CHANGE);
  Serial.printf("Listening for a Game Boy: clock GPIO %d, data in GPIO %d, data out GPIO %d\n",
                PIN_GB_CLOCK, PIN_GB_DATA_IN, PIN_GB_DATA_OUT);

  // The wifi module turns off the wifi driver's own flash writes (they stall interrupts); its own saved
  // networks are only written while the link is quiet.
  BoardWifiConfig wifi;
  wifi.builtinSsid = WIFI_SSID;
  wifi.builtinPassword = WIFI_PASSWORD;
  wifi.apSsid = "GBPrinter-Setup-GB";
  wifi.apPassword = SETUP_AP_PASSWORD;
  wifi.boardName = "Game Boy side";
  wifi.busy = linkBusy;
  BoardWifi::begin(wifi);
  relayBegin(SERVER_URL, DEVICE_KEY);
}

void loop() {
  handleSerial();
  drainPacketLog();
  BoardWifi::loop();
  servicePicture();
  servicePing();
  delay(2);
}
