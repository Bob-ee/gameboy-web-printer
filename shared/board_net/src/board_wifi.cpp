#include "board_wifi.h"

#include <DNSServer.h>
#include <Preferences.h>
#include <WebServer.h>
#include <WiFi.h>

namespace BoardWifi {

namespace {

struct Net {
  String ssid, pass;
};

struct Seen {  // a network from the last scan, for the setup page
  String ssid;
  int rssi;
  bool open;
};

enum State { S_IDLE, S_SCANNING, S_TRYING, S_CONNECTED, S_SETUP };

const uint32_t TRY_MS = 12000;            // per network
const uint32_t SCAN_MS = 10000;           // give up on a scan that never finishes
const uint32_t SETUP_SCAN_EVERY_MS = 60000;  // background look for known networks while the hotspot is idle
const int MAX_SEEN = 20;

BoardWifiConfig cfg;
Preferences prefs;
Net saved[MAX_SAVED];
int nSaved = 0;

State state = S_IDLE;
Net cands[MAX_SAVED + 1];
int nCands = 0, tryIndex = 0;
uint32_t tryStartMs = 0, scanStartMs = 0;
uint32_t downSinceMs = 0;      // when the board last had no working network
uint32_t setupAfterMs = SETUP_AFTER_BOOT_MS;
int passes = 0;                // full rounds of tries since downSinceMs

Seen seen[MAX_SEEN];
int nSeen = 0;

// Setup hotspot
DNSServer dns;
WebServer web(80);
bool webRoutes = false;
uint32_t setupStartMs = 0, lastClientMs = 0, lastSetupScanMs = 0;
bool setupScanning = false;
uint32_t restartAtMs = 0;      // nonzero: restart once this time has passed (and not busy)
String lastTried;              // shown on the setup page

bool isBusy() { return cfg.busy && cfg.busy(); }

// ---------- storage ----------

void load() {
  nSaved = 0;
  int n = prefs.getInt("n", 0);
  for (int i = 0; i < n && i < MAX_SAVED; ++i) {
    String s = prefs.getString(("s" + String(i)).c_str(), "");
    if (!s.length()) continue;
    saved[nSaved].ssid = s;
    saved[nSaved].pass = prefs.getString(("p" + String(i)).c_str(), "");
    ++nSaved;
  }
}

void store() {
  for (int i = 0; i < MAX_SAVED; ++i) {
    String sk = "s" + String(i), pk = "p" + String(i);
    if (i < nSaved) {
      prefs.putString(sk.c_str(), saved[i].ssid);
      prefs.putString(pk.c_str(), saved[i].pass);
    } else if (prefs.isKey(sk.c_str())) {
      prefs.remove(sk.c_str());
      prefs.remove(pk.c_str());
    }
  }
  prefs.putInt("n", nSaved);
}

int findSaved(const String& ssid) {
  for (int i = 0; i < nSaved; ++i)
    if (saved[i].ssid == ssid) return i;
  return -1;
}

bool hasBuiltin() { return cfg.builtinSsid && cfg.builtinSsid[0]; }

// ---------- scanning and connecting ----------

// Keeps the strongest entry per name, strongest first, for the setup page.
void keepScan(int n) {
  nSeen = 0;
  for (int i = 0; i < n; ++i) {
    String s = WiFi.SSID(i);
    if (!s.length()) continue;  // hidden
    int rssi = WiFi.RSSI(i);
    int at = -1;
    for (int j = 0; j < nSeen; ++j)
      if (seen[j].ssid == s) at = j;
    if (at >= 0) {
      if (rssi > seen[at].rssi) seen[at].rssi = rssi;
      continue;
    }
    if (nSeen < MAX_SEEN) seen[nSeen++] = {s, rssi, WiFi.encryptionType(i) == WIFI_AUTH_OPEN};
  }
  for (int i = 1; i < nSeen; ++i)  // insertion sort, strongest first
    for (int j = i; j > 0 && seen[j].rssi > seen[j - 1].rssi; --j) std::swap(seen[j], seen[j - 1]);
}

int seenRssi(const String& ssid) {
  for (int i = 0; i < nSeen; ++i)
    if (seen[i].ssid == ssid) return seen[i].rssi;
  return -1000;
}

// Saved networks first, then the built-in one; only the visible ones, strongest first. With none of them
// visible (or no scan), all of them, in case one is a hidden network.
void buildCandidates(bool scanned) {
  Net all[MAX_SAVED + 1];
  int n = 0;
  for (int i = 0; i < nSaved; ++i) all[n++] = saved[i];
  if (hasBuiltin()) {
    bool dup = false;  // saved under the same name with the same password: try it once
    for (int i = 0; i < nSaved; ++i) dup |= saved[i].ssid == cfg.builtinSsid && saved[i].pass == cfg.builtinPassword;
    if (!dup) all[n++] = {cfg.builtinSsid, cfg.builtinPassword ? cfg.builtinPassword : ""};
  }
  nCands = 0;
  if (scanned) {
    for (int i = 0; i < n; ++i)
      if (seenRssi(all[i].ssid) > -1000) cands[nCands++] = all[i];
    for (int i = 1; i < nCands; ++i)  // stable: same name keeps saved before built-in
      for (int j = i; j > 0 && seenRssi(cands[j].ssid) > seenRssi(cands[j - 1].ssid); --j) std::swap(cands[j], cands[j - 1]);
  }
  if (!nCands) {
    for (int i = 0; i < n; ++i) cands[nCands++] = all[i];
  }
}

void startTry() {
  const Net& c = cands[tryIndex];
  lastTried = c.ssid;
  Serial.printf("Wifi: trying \"%s\"", c.ssid.c_str());
  int rssi = seenRssi(c.ssid);
  if (rssi > -1000) Serial.printf(" (%d dBm)", rssi);
  Serial.println();
  WiFi.disconnect();
  WiFi.begin(c.ssid.c_str(), c.pass.length() ? c.pass.c_str() : nullptr);
  tryStartMs = millis();
  state = S_TRYING;
}

void startScan() {
  WiFi.scanDelete();
  if (WiFi.scanNetworks(true) == WIFI_SCAN_FAILED) {
    keepScan(0);
    buildCandidates(false);
    if (!nCands) return;
    tryIndex = 0;
    startTry();
    return;
  }
  scanStartMs = millis();
  state = S_SCANNING;
}

// ---------- setup hotspot ----------

String esc(const String& s) {
  String o;
  o.reserve(s.length() + 8);
  for (size_t i = 0; i < s.length(); ++i) {
    char c = s[i];
    if (c == '&') o += "&amp;";
    else if (c == '<') o += "&lt;";
    else if (c == '>') o += "&gt;";
    else if (c == '"') o += "&quot;";
    else if (c == '\'') o += "&#39;";
    else o += c;
  }
  return o;
}

const char PAGE_HEAD[] PROGMEM = R"(<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Printer wifi setup</title><style>
body{font:16px/1.4 system-ui,sans-serif;margin:0;padding:16px;background:#e8ecd8;color:#1f2a1a;max-width:480px}
h1{font-size:20px;margin:0 0 4px}h2{font-size:15px;margin:20px 0 6px;letter-spacing:.05em}
p{margin:6px 0}.m{color:#5a6450;font-size:14px}
.n{display:flex;justify-content:space-between;align-items:center;width:100%;margin:4px 0;padding:10px;border:2px solid #306230;border-radius:8px;background:#fff;font:inherit;text-align:left;color:inherit}
label{display:block;font-weight:700;margin-top:10px}input{display:block;box-sizing:border-box;width:100%;margin-top:3px;padding:10px;font:inherit;border:2px solid #306230;border-radius:8px}
button.go{margin-top:12px;width:100%;padding:12px;font:inherit;font-weight:700;border:0;border-radius:8px;background:#306230;color:#fff}
form.f{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:8px 0;border-top:1px dashed #0003}
form.f button{padding:6px 12px;font:inherit;border:2px solid #306230;border-radius:8px;background:#fff}
.e{color:#b3261e;font-weight:700}
</style></head><body>)";

void sendPage(const String& body) {
  String html = FPSTR(PAGE_HEAD);
  html += body;
  html += "</body></html>";
  web.sendHeader("Cache-Control", "no-store");
  web.send(200, "text/html; charset=utf-8", html);
}

void pageMain(const String& note = "") {
  String b;
  b.reserve(3000);
  b += "<h1>Game Boy Printer wifi</h1><p class=m>";
  b += esc(cfg.boardName);
  b += ". This board could not join a wifi network";
  if (lastTried.length()) b += " (last tried \"" + esc(lastTried) + "\")";
  b += ".</p>";
  if (note.length()) b += "<p class=e>" + note + "</p>";
  b += "<h2>NETWORKS NEARBY</h2>";
  if (!nSeen) b += "<p class=m>None found.</p>";
  for (int i = 0; i < nSeen; ++i) {
    b += "<button class=n type=button data-s=\"" + esc(seen[i].ssid) + "\"><span>" + esc(seen[i].ssid) +
         "</span><span class=m>" + String(seen[i].rssi) + " dBm" + (seen[i].open ? ", open" : "") + "</span></button>";
  }
  b += "<p><a href=\"/scan\">Look again</a></p>";
  b += "<form method=post action=\"/save\"><label for=s>Network name</label>"
       "<input id=s name=ssid maxlength=32 autocapitalize=off autocorrect=off spellcheck=false required>"
       "<label for=p>Password</label><input id=p name=pass type=password maxlength=64 autocapitalize=off autocorrect=off spellcheck=false>"
       "<button class=go type=submit>Save and restart</button></form>"
       "<p class=m>2.4 GHz networks only. A network that needs a sign-in page in a browser (hotel or guest wifi) will not work.</p>";
  b += "<h2>SAVED ON THIS BOARD</h2>";
  for (int i = 0; i < nSaved; ++i) {
    b += "<form class=f method=post action=\"/forget\"><span>" + esc(saved[i].ssid) +
         "</span><input type=hidden name=ssid value=\"" + esc(saved[i].ssid) + "\"><button type=submit>Forget</button></form>";
  }
  if (hasBuiltin()) b += "<form class=f><span>" + esc(cfg.builtinSsid) + "</span><span class=m>built in</span></form>";
  if (!nSaved && !hasBuiltin()) b += "<p class=m>None.</p>";
  b += "<script>document.querySelectorAll('[data-s]').forEach(function(b){b.onclick=function(){"
       "document.getElementById('s').value=b.getAttribute('data-s');document.getElementById('p').focus();};});</script>";
  sendPage(b);
}

void redirectHome() {
  web.sendHeader("Location", "http://" + WiFi.softAPIP().toString() + "/", true);
  web.send(302, "text/plain", "");
}

void handleSave() {
  String ssid = web.arg("ssid"), pass = web.arg("pass");
  if (isBusy()) return pageMain("The Game Boy is printing. Wait for it to finish, then save again.");
  Result r = add(ssid, pass);
  if (r == FULL) return pageMain("Five networks are saved already. Forget one first.");
  if (r != OK) return pageMain("A network name is 1 to 32 characters and a password 8 to 63 (or none for an open network).");
  sendPage("<h1>Saved</h1><p>This board now restarts and joins \"" + esc(ssid) +
           "\". Put your phone back on your normal wifi.</p><p class=m>If it cannot join, this hotspot comes back in about a minute.</p>");
  restartAtMs = millis() + 1500;
}

void handleForget() {
  if (isBusy()) return pageMain("The Game Boy is printing. Wait for it to finish, then try again.");
  Result r = forget(web.arg("ssid"));
  pageMain(r == OK ? "" : r == BUILTIN ? "The built-in network cannot be removed." : "That network was not saved.");
}

void handleScan() {
  if (!isBusy()) {
    int n = WiFi.scanNetworks(false);  // a few seconds; the page waits
    keepScan(n > 0 ? n : 0);
    WiFi.scanDelete();
  }
  redirectHome();
}

void enterSetup() {
  Serial.printf("Wifi: no network. Starting the setup hotspot \"%s\" (open http://192.168.4.1 if no page appears).\n",
                cfg.apSsid);
  WiFi.disconnect();
  WiFi.mode(WIFI_AP_STA);
  WiFi.softAP(cfg.apSsid, cfg.apPassword);
  delay(100);
  dns.setErrorReplyCode(DNSReplyCode::NoError);
  dns.start(53, "*", WiFi.softAPIP());
  if (!webRoutes) {
    web.on("/", HTTP_GET, []() { pageMain(); });
    web.on("/save", HTTP_POST, handleSave);
    web.on("/forget", HTTP_POST, handleForget);
    web.on("/scan", HTTP_GET, handleScan);
    web.onNotFound(redirectHome);  // every other address (phones' captive-portal checks) lands on the page
    webRoutes = true;
  }
  web.begin();
  setupStartMs = lastClientMs = lastSetupScanMs = millis();
  setupScanning = false;
  state = S_SETUP;
}

void leaveSetup() {
  Serial.println("Wifi: leaving setup mode to try the known networks again.");
  if (setupScanning) WiFi.scanDelete();
  setupScanning = false;
  web.stop();
  dns.stop();
  WiFi.softAPdisconnect(false);
  WiFi.mode(WIFI_STA);
  // One full round of tries, then straight back to the hotspot if none works.
  passes = 0;
  downSinceMs = millis() - setupAfterMs;
  state = S_IDLE;
}

bool knownVisible() {
  for (int i = 0; i < nSaved; ++i)
    if (seenRssi(saved[i].ssid) > -1000) return true;
  return hasBuiltin() && seenRssi(cfg.builtinSsid) > -1000;
}

void serviceSetup() {
  dns.processNextRequest();
  web.handleClient();
  uint32_t now = millis();
  if (restartAtMs && (int32_t)(now - restartAtMs) > 0 && !isBusy()) {
    Serial.println("Wifi: restarting to join the new network.");
    delay(100);
    ESP.restart();
  }
  if (WiFi.softAPgetStationNum() > 0) {
    lastClientMs = now;
    return;
  }
  // Nobody on the hotspot: look around now and then, and go back to trying if a known network shows up.
  if (setupScanning) {
    int n = WiFi.scanComplete();
    if (n == WIFI_SCAN_RUNNING && now - lastSetupScanMs < SCAN_MS) return;
    setupScanning = false;
    keepScan(n > 0 ? n : 0);
    WiFi.scanDelete();
    if (knownVisible()) return leaveSetup();
  } else if (now - lastSetupScanMs > SETUP_SCAN_EVERY_MS && now - lastClientMs > SETUP_SCAN_EVERY_MS && !isBusy()) {
    lastSetupScanMs = now;
    setupScanning = WiFi.scanNetworks(true) != WIFI_SCAN_FAILED;
  }
  if (now - lastClientMs > SETUP_RETRY_MS && now - setupStartMs > SETUP_RETRY_MS && !isBusy()) leaveSetup();
}

}  // namespace

const char* resultName(Result r) {
  switch (r) {
    case OK: return "ok";
    case FULL: return "full";
    case BUILTIN: return "builtin";
    case NOT_FOUND: return "notfound";
    default: return "bad";
  }
}

void begin(const BoardWifiConfig& config) {
  cfg = config;
  prefs.begin("wifi");
  load();
  Serial.printf("Wifi: %d saved network%s", nSaved, nSaved == 1 ? "" : "s");
  for (int i = 0; i < nSaved; ++i) Serial.printf("%s\"%s\"", i ? ", " : ": ", saved[i].ssid.c_str());
  if (hasBuiltin()) Serial.printf(", built in \"%s\"", cfg.builtinSsid);
  Serial.println();
  WiFi.persistent(false);  // this module keeps the networks; no flash writes from the wifi driver
  WiFi.setAutoReconnect(false);
  WiFi.mode(WIFI_STA);
  downSinceMs = millis();
  setupAfterMs = SETUP_AFTER_BOOT_MS;
  passes = 0;
  state = S_IDLE;
}

void loop() {
  uint32_t now = millis();
  switch (state) {
    case S_CONNECTED:
      if (WiFi.status() == WL_CONNECTED) return;
      Serial.println("Wifi: lost the network, looking again.");
      downSinceMs = now;
      setupAfterMs = SETUP_AFTER_LOSS_MS;
      passes = 0;
      state = S_IDLE;
      return;

    case S_IDLE:
      if (isBusy()) return;
      if (passes > 0 && now - downSinceMs >= setupAfterMs) return enterSetup();
      startScan();
      return;

    case S_SCANNING: {
      int n = WiFi.scanComplete();
      if (n == WIFI_SCAN_RUNNING && now - scanStartMs < SCAN_MS) return;
      keepScan(n > 0 ? n : 0);
      WiFi.scanDelete();
      buildCandidates(n >= 0);
      if (!nCands) {  // nothing to try at all: no built-in network and none saved
        passes++;
        state = S_IDLE;
        return;
      }
      tryIndex = 0;
      if (isBusy()) {  // try once the link is quiet
        state = S_TRYING;
        tryStartMs = now - TRY_MS;
        tryIndex = -1;
        return;
      }
      startTry();
      return;
    }

    case S_TRYING: {
      wl_status_t st = WiFi.status();
      if (tryIndex >= 0 && st == WL_CONNECTED) {
        Serial.printf("Wifi: connected to \"%s\", IP %s, %d dBm\n", WiFi.SSID().c_str(),
                      WiFi.localIP().toString().c_str(), (int)WiFi.RSSI());
        state = S_CONNECTED;
        return;
      }
      if (tryIndex >= 0 && now - tryStartMs < TRY_MS && st != WL_CONNECT_FAILED) return;
      if (isBusy()) return;
      if (tryIndex + 1 >= nCands) {
        Serial.println("Wifi: none of the known networks answered.");
        passes++;
        state = S_IDLE;
        return;
      }
      ++tryIndex;
      startTry();
      return;
    }

    case S_SETUP:
      serviceSetup();
      return;
  }
}

bool connected() { return state == S_CONNECTED && WiFi.status() == WL_CONNECTED; }
bool inSetupMode() { return state == S_SETUP; }
String currentSsid() { return connected() ? WiFi.SSID() : String(); }

int savedCount() { return nSaved; }
String savedSsid(int i) { return i >= 0 && i < nSaved ? saved[i].ssid : String(); }
const char* builtinSsid() { return hasBuiltin() ? cfg.builtinSsid : ""; }

Result add(const String& ssid, const String& password) {
  if (!ssid.length() || ssid.length() > 32) return BAD;
  if (password.length() && (password.length() < 8 || password.length() > 64)) return BAD;
  if (hasBuiltin() && ssid == cfg.builtinSsid && password == (cfg.builtinPassword ? cfg.builtinPassword : "")) {
    return OK;  // that one is built in already
  }
  int i = findSaved(ssid);
  if (i < 0) {
    if (nSaved >= MAX_SAVED) return FULL;
    i = nSaved++;
    saved[i].ssid = ssid;
  } else if (saved[i].pass == password) {
    return OK;  // nothing changed
  }
  saved[i].pass = password;
  store();
  Serial.printf("Wifi: saved \"%s\" for next time.\n", ssid.c_str());
  return OK;
}

Result forget(const String& ssid) {
  int i = findSaved(ssid);
  if (i < 0) return hasBuiltin() && ssid == cfg.builtinSsid ? BUILTIN : NOT_FOUND;
  for (int j = i; j + 1 < nSaved; ++j) saved[j] = saved[j + 1];
  --nSaved;
  saved[nSaved] = Net();
  store();
  Serial.printf("Wifi: forgot \"%s\".\n", ssid.c_str());
  return OK;
}

}  // namespace BoardWifi
