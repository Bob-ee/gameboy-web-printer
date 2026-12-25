#pragma once
// Wifi for both boards: saved networks, reconnecting, and a setup hotspot.
//
// Each board keeps up to MAX_SAVED networks in NVS, plus one built-in network
// (WIFI_SSID / WIFI_PASSWORD from secrets.h) that can never be removed. It
// scans and tries the visible ones strongest first, then the built-in one.
//
// If nothing connects within SETUP_AFTER_BOOT_MS of boot (or SETUP_AFTER_LOSS_MS
// after losing a working network), the board starts a password-protected
// hotspot with a small setup page: join it from a phone, pick a network, type
// the password, Save. The board stores it and restarts. With nobody on the
// hotspot it keeps looking for known networks, and every SETUP_RETRY_MS it
// leaves setup mode for a full try, so a router that was slow to boot is found.
// The hotspot only ever runs while the board has no working network.
//
// Nothing here blocks for long. Call BoardWifi::loop() from loop().

#include <Arduino.h>

struct BoardWifiConfig {
  const char* builtinSsid;
  const char* builtinPassword;
  const char* apSsid;      // setup hotspot name
  const char* apPassword;  // setup hotspot WPA2 password, at least 8 characters
  const char* boardName;   // shown on the setup page
  // Optional. While it returns true the module starts no scan, connection
  // attempt or flash write, and does not restart the board (the Game Boy side
  // uses it to keep all of that away from a print in progress).
  bool (*busy)() = nullptr;
};

namespace BoardWifi {

static const int MAX_SAVED = 5;
static const uint32_t SETUP_AFTER_BOOT_MS = 30000;
static const uint32_t SETUP_AFTER_LOSS_MS = 60000;
static const uint32_t SETUP_RETRY_MS = 5UL * 60 * 1000;

enum Result { OK, FULL, BUILTIN, NOT_FOUND, BAD };
const char* resultName(Result r);  // "ok", "full", "builtin", "notfound", "bad"

void begin(const BoardWifiConfig& config);
void loop();

bool connected();
bool inSetupMode();
String currentSsid();  // empty when not connected

// Saved networks (not counting the built-in one).
int savedCount();
String savedSsid(int i);
const char* builtinSsid();

// Saves a network for the next boot or the next lost connection. Never drops
// the current connection. Saving a name that is already there updates its
// password. Writes to flash: on the Game Boy side only call this while busy()
// is false.
Result add(const String& ssid, const String& password);
Result forget(const String& ssid);

}  // namespace BoardWifi
