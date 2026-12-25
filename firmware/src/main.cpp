// Game Boy Printer wifi bridge.
// Pulls print jobs from the relay on the Raspberry Pi and feeds them to a real
// Game Boy Printer over the link cable.
//
// Wifi: up to five saved networks plus the one in secrets.h. With none in
// reach for 30 s it starts the setup hotspot "GBPrinter-Setup-PRN" (password
// SETUP_AP_PASSWORD); see shared/board_net/src/board_wifi.h.
//
// Serial console (115200 baud) for bring-up:
//   s = ask the printer for its status (wiring check, prints nothing)
//   t = print a test pattern
//   d = wiring diagnostic: the reply pin's idle level, then the raw reply to a
//       status packet at half-clocks of 62, 250, 500, 1000 and 2000 us. A good
//       link ends each line with 81 00; all 00 or all FF means the reply line
//       is stuck (for all 00, check the 10k pull-up to 3V3, see config.h).
//   f = find the fastest link speed the printer takes (runs by itself once, the
//       first time a printer answers, and is remembered across restarts)
//   r = back to the normal Game Boy speed, and forget the saved one

#include <Arduino.h>
#include <HTTPClient.h>
#include <Preferences.h>
#include <WiFi.h>

#include "board_wifi.h"
#include "config.h"
#include "gb_printer.h"
#include "relay_client.h"
#include "secrets.h"

#ifndef SETUP_AP_PASSWORD
#warning "SETUP_AP_PASSWORD is not set in secrets.h; the setup hotspot uses the default password from main.cpp"
#define SETUP_AP_PASSWORD "gameboy-printer"
#endif
static_assert(sizeof(SETUP_AP_PASSWORD) - 1 >= 8, "SETUP_AP_PASSWORD needs at least 8 characters (WPA2)");

static GBPrinter printer;
static uint8_t* tiles = nullptr;

static void setPixel(int x, int y, uint8_t shade) {  // shade 0=white .. 3=black
  size_t off = ((size_t)(y / 8) * 20 + x / 8) * 16 + (y % 8) * 2;
  uint8_t mask = 0x80 >> (x % 8);
  if (shade & 1) tiles[off] |= mask;
  if (shade & 2) tiles[off + 1] |= mask;
}

static void led(bool on) { digitalWrite(PIN_LED, on ? HIGH : LOW); }

static void blink(int times, int ms) {
  for (int i = 0; i < times; ++i) {
    led(true);
    delay(ms);
    led(false);
    delay(ms);
  }
}

// The "got a job" flashes run on the other core, so the photo starts going to the printer at once.
static void blinkTask(void*) {
  blink(6, 60);
  led(true);  // on while printing
  vTaskDelete(nullptr);
}
static void blinkGotJob() { xTaskCreatePinnedToCore(blinkTask, "blink", 2048, nullptr, 1, nullptr, 0); }

// ---------- link speed ----------
// Pairs to try, slowest first: half-clock and gap between bytes, in microseconds.
static const int SPEEDS[][2] = {{40, 70}, {30, 50}, {20, 40}, {15, 30}, {10, 20}, {8, 16}, {6, 12}, {4, 8}};
static const int N_SPEEDS = sizeof(SPEEDS) / sizeof(SPEEDS[0]);
static Preferences prefs;
static bool speedChecked = false;  // a speed has been found (or tried) for this printer

static void useSpeed(int half, int gap, bool save) {
  printer.setSpeed(half, gap);
  if (save) {
    prefs.putInt("half", half);
    prefs.putInt("gap", gap);
  }
  Serial.printf("Link speed: %d us half-clock, %d us between bytes%s\n", half, gap,
                half >= GBPrinter::SAFE_HALF_US ? " (normal Game Boy speed)" : "");
}

static void backToSafeSpeed() {
  prefs.remove("half");
  prefs.remove("gap");
  useSpeed(GBPrinter::SAFE_HALF_US, GBPrinter::SAFE_GAP_US, false);
}

// Steps up through SPEEDS until a pair drops even one packet, then settles one step below the fastest
// clean one, for margin. Takes well under a minute and prints nothing.
static void findSpeed() {
  uint8_t st;
  if (!printer.probe(&st)) {
    Serial.println("No printer answering; speed test skipped.");
    return;
  }
  Serial.println("Finding the fastest link speed the printer takes...");
  int best = -1;
  for (int i = 0; i < N_SPEEDS; ++i) {
    int good = printer.speedTest(SPEEDS[i][0], SPEEDS[i][1], 10);
    Serial.printf("  %2d us / %2d us: %d of 10 clean\n", SPEEDS[i][0], SPEEDS[i][1], good);
    if (good < 10) break;
    best = i;
  }
  speedChecked = true;
  int pick = best - 1;  // one step back from the edge
  if (pick < 0) {
    Serial.println("Nothing faster than normal was reliable.");
    prefs.putInt("half", GBPrinter::SAFE_HALF_US);  // remembered, so the test does not rerun every boot
    prefs.putInt("gap", GBPrinter::SAFE_GAP_US);
    useSpeed(GBPrinter::SAFE_HALF_US, GBPrinter::SAFE_GAP_US, false);
    return;
  }
  useSpeed(SPEEDS[pick][0], SPEEDS[pick][1], true);
}

static void showProgress(int page, int pages) {
  led(page % 2);  // toggles once per page while printing
  Serial.printf("  page %d/%d\n", page, pages);
}

static void checkPrinter() {
  uint8_t st = 0;
  if (printer.probe(&st)) {
    Serial.printf("Printer answered. Status 0x%02X%s\n", st, st == 0 ? " (ready)" : "");
  } else {
    Serial.println("No answer. Check: printer on, ground wire, then swap the two data wires.");
  }
}

static void diagnose() {
  Serial.printf("Reply pin idle level: %d\n", digitalRead(PIN_GB_FROM_PRINTER));
  const int speeds[] = {62, 250, 500, 1000, 2000};
  for (int h : speeds) {
    uint8_t rx[10];
    printer.rawStatus(rx, h);
    Serial.printf("half clock %4d us:", h);
    for (int i = 0; i < 10; ++i) Serial.printf(" %02X", rx[i]);
    Serial.println();
    delay(150);
  }
}

static void testPrint() {
  const int rows = 144;
  memset(tiles, 0, (size_t)rows * BYTES_PER_ROW);
  for (int y = 0; y < rows; ++y) {
    for (int x = 0; x < 160; ++x) {
      uint8_t shade;
      if (y < 96) shade = x / 40;                       // four grey bars
      else if (y < 120) shade = ((x / 8 + y / 8) & 1) * 3;  // checkerboard
      else shade = ((x + y) & 1) * 3;                   // fine dither
      if (x == 0 || x == 159 || y == 0 || y == rows - 1) shade = 3;
      setPixel(x, y, shade);
    }
  }
  Serial.println("Printing test pattern...");
  bool ok = printer.print(tiles, rows, DEFAULT_EXPOSURE, 3, showProgress);
  Serial.println(ok ? "Done." : printer.lastError());
}

// Tried a few times: if the relay never hears about a finished print it hands the job out again.
static void reportDone(const String& jobId, bool ok, const char* msg) {
  for (int attempt = 1; attempt <= 3; ++attempt) {
    HTTPClient http;
    relayStart(http, "/device/done?id=" + jobId + "&ok=" + (ok ? "1" : "0") + "&msg=" + relayUrlEncode(msg), 15000);
    int code = http.POST("");
    http.end();
    if (code == 200) return;
    Serial.printf("Could not report result to relay (HTTP %d)%s\n", code, attempt < 3 ? ", trying again" : "");
    if (attempt < 3) delay(2000);
  }
}

// Long-polls the relay. It holds the request open until a job arrives or ~25s pass.
static void pollRelay() {
  // Tell the relay whether a printer is answering, so it keeps photos queued until one is.
  static int lastReady = -1;
  uint8_t st = 0;
  int ready = printer.probe(&st) ? 1 : 0;
  if (ready != lastReady) {
    Serial.println(ready ? "Printer found." : "No printer answering; photos wait on the relay.");
    lastReady = ready;
  }
  HTTPClient http;
  // The extras (wifi signal, uptime, printer status byte, saved networks) are for the host's panel.
  // The relay holds the request for up to 25 s, so the timeout has to be longer than that.
  relayStart(http, "/device/next?ready=" + String(ready) + "&rssi=" + WiFi.RSSI() + "&up=" + (millis() / 1000) +
                       "&st=" + st + relayWifiQuery(),
             35000);
  const char* wanted[] = {"X-Job-Id", "X-Exposure", "X-Demo", "X-Wifi"};
  http.collectHeaders(wanted, 4);
  int code = http.GET();
  String wifiCmd = http.header("X-Wifi");  // a network from the host's panel, saved for next time

  if (code == 204) {  // nothing queued
    http.end();
    relayWifiCommand(wifiCmd);
    return;
  }
  if (code != 200) {
    if (code == 404) Serial.println("Relay refused the request (HTTP 404): check DEVICE_KEY and SERVER_URL.");
    else Serial.printf("Relay poll failed (HTTP %d)\n", code);
    http.end();
    // A wrong key counts toward the relay's lockout for this address, which at a party is everyone's.
    delay(code == 404 ? 30000 : 5000);
    return;
  }

  String jobId = http.header("X-Job-Id");
  bool demo = http.header("X-Demo") == "1";
  int exposure = http.header("X-Exposure").toInt();
  if (exposure <= 0 || exposure > 0x7F) exposure = DEFAULT_EXPOSURE;
  int len = http.getSize();

  if (len <= 0 || len > TILE_BUFFER_SIZE || len % 640 != 0) {
    http.end();
    Serial.printf("Job %s has a bad size (%d bytes)\n", jobId.c_str(), len);
    reportDone(jobId, false, "image size not accepted by the printer bridge");
    return;
  }

  WiFiClient* stream = http.getStreamPtr();
  int got = 0;
  uint32_t lastData = millis();
  while (got < len && millis() - lastData < 10000) {
    int n = stream->read(tiles + got, len - got);
    if (n > 0) {
      led(!digitalRead(PIN_LED));  // flicker while data arrives
      got += n;
      lastData = millis();
    } else {
      delay(2);
    }
  }
  http.end();
  led(false);
  relayWifiCommand(wifiCmd);
  if (got != len) {
    reportDone(jobId, false, "download from relay was cut short");
    return;
  }

  int rows = len / BYTES_PER_ROW;
  Serial.printf("Job %s: %d rows, exposure %d\n", jobId.c_str(), rows, exposure);
  blinkGotJob();  // "got a job" - the download itself is too quick to see
  uint32_t t0 = millis();
  bool ok;
  if (demo) {  // no printer attached and the relay is in demo mode: pretend, at roughly real speed
    Serial.println("  demo print (no printer attached)");
    uint32_t until = millis() + 2000 + (uint32_t)rows * 2500 / 144;
    while (millis() < until) {
      led(!digitalRead(PIN_LED));
      delay(150);
    }
    ok = true;
  } else {
    ok = printer.print(tiles, rows, (uint8_t)exposure, 3, showProgress);
    // A failure at a fast speed might be the speed. Drop back to normal; the relay retries the job.
    if (!ok && !printer.isSafeSpeed()) {
      Serial.println("  failed at a fast link speed; going back to normal speed for good");
      backToSafeSpeed();
      prefs.putInt("half", GBPrinter::SAFE_HALF_US);
      prefs.putInt("gap", GBPrinter::SAFE_GAP_US);
    }
  }
  Serial.printf("  took %lu ms\n", (unsigned long)(millis() - t0));
  led(false);
  Serial.println(ok ? "  printed." : printer.lastError());
  reportDone(jobId, ok, ok ? "" : printer.lastError());
}

void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.println("\nGame Boy Printer bridge. Keys: s = printer status, t = test print");
  pinMode(PIN_LED, OUTPUT);
  led(false);
  printer.begin(PIN_GB_CLOCK, PIN_GB_TO_PRINTER, PIN_GB_FROM_PRINTER);
  tiles = (uint8_t*)malloc(TILE_BUFFER_SIZE);  // grab the big block before wifi fragments the heap
  if (!tiles) {
    Serial.println("Out of memory for the image buffer; halting.");
    for (;;) delay(1000);
  }
  prefs.begin("gbprint");
  int half = prefs.getInt("half", 0), gap = prefs.getInt("gap", 0);
  if (half > 0 && gap > 0) {
    speedChecked = true;
    useSpeed(half, gap, false);
  }
  checkPrinter();
  BoardWifiConfig wifi;
  wifi.builtinSsid = WIFI_SSID;
  wifi.builtinPassword = WIFI_PASSWORD;
  wifi.apSsid = "GBPrinter-Setup-PRN";
  wifi.apPassword = SETUP_AP_PASSWORD;
  wifi.boardName = "Printer side";
  BoardWifi::begin(wifi);
  relayBegin(SERVER_URL, DEVICE_KEY);
  Serial.printf("Free heap %u bytes, largest block %u\n", (unsigned)ESP.getFreeHeap(), (unsigned)ESP.getMaxAllocHeap());
}

void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == 's') checkPrinter();
    if (c == 't') testPrint();
    if (c == 'd') diagnose();
    if (c == 'f') findSpeed();
    if (c == 'r') backToSafeSpeed();
  }
  if (!speedChecked) {  // first time a printer answers on a fresh board: find its speed once
    uint8_t st;
    if (printer.probe(&st)) findSpeed();
  }
  BoardWifi::loop();
  if (!BoardWifi::connected()) {
    delay(5);
    return;
  }
  pollRelay();
}
