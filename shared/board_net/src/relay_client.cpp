#include "relay_client.h"

#include <NetworkClientSecure.h>
#include <WiFi.h>

#include "board_wifi.h"

namespace {

const char* baseUrl = "";
const char* key = "";
bool secure = false;
NetworkClient plainClient;
NetworkClientSecure* tlsClient = nullptr;  // created only for an https SERVER_URL

String lastAckId, lastAckResult;

int hexVal(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  return -1;
}

String urlDecode(const String& s) {
  String out;
  out.reserve(s.length());
  for (size_t i = 0; i < s.length(); ++i) {
    char c = s[i];
    if (c == '+') out += ' ';
    else if (c == '%' && i + 2 < s.length() && hexVal(s[i + 1]) >= 0 && hexVal(s[i + 2]) >= 0) {
      out += (char)(hexVal(s[i + 1]) * 16 + hexVal(s[i + 2]));
      i += 2;
    } else out += c;
  }
  return out;
}

// One field of "a=1&b=2", decoded.
String field(const String& form, const char* name) {
  String want = String(name) + "=";
  int start = 0;
  while (start <= (int)form.length()) {
    int end = form.indexOf('&', start);
    if (end < 0) end = form.length();
    if (form.substring(start, start + want.length()) == want) return urlDecode(form.substring(start + want.length(), end));
    start = end + 1;
  }
  return String();
}

}  // namespace

String relayUrlEncode(const String& s) {
  String out;
  char hex[4];
  for (size_t i = 0; i < s.length(); ++i) {
    unsigned char c = s[i];
    if (isalnum(c) || c == '-' || c == '_' || c == '.' || c == '~') out += (char)c;
    else {
      snprintf(hex, sizeof(hex), "%%%02X", c);
      out += hex;
    }
  }
  return out;
}

void relayBegin(const char* serverUrl, const char* deviceKey) {
  baseUrl = serverUrl;
  key = deviceKey;
  secure = strncmp(serverUrl, "https://", 8) == 0;
  if (secure && !tlsClient) {
    tlsClient = new NetworkClientSecure();
    tlsClient->useBuiltinCACertBundle();
    tlsClient->setHandshakeTimeout(15);  // seconds
  }
  Serial.printf("Relay: %s (%s)\n", serverUrl, secure ? "https, certificate checked" : "plain http");
}

bool relaySecure() { return secure; }

bool relayStart(HTTPClient& http, const String& path, uint16_t timeoutMs) {
  NetworkClient& client = secure ? (NetworkClient&)*tlsClient : plainClient;
  // Over https every request gets a fresh connection: a kept-alive TLS connection the far end has quietly
  // closed is not reliably noticed before the next request is written into it.
  if (secure) http.setReuse(false);
  if (!http.begin(client, String(baseUrl) + path)) return false;
  http.setTimeout(timeoutMs);
  http.addHeader("X-Device-Key", key);
  return true;
}

String relayWifiQuery() {
  String q = "&wv=1&wnet=" + relayUrlEncode(BoardWifi::currentSsid());
  for (int i = 0; i < BoardWifi::savedCount(); ++i) q += "&wsaved=" + relayUrlEncode(BoardWifi::savedSsid(i));
  q += "&wbuiltin=" + relayUrlEncode(BoardWifi::builtinSsid());
  if (lastAckId.length()) q += "&wack=" + relayUrlEncode(lastAckId) + "&wres=" + lastAckResult;
  return q;
}

bool relayWifiCommand(const String& header) {
  if (!header.length()) return false;
  String id = field(header, "id");
  if (!id.length() || id == lastAckId) return false;  // already done (the ack is on its way)
  String op = field(header, "op"), ssid = field(header, "ssid");
  BoardWifi::Result r = BoardWifi::BAD;
  if (op == "add") r = BoardWifi::add(ssid, field(header, "pass"));
  else if (op == "forget") r = BoardWifi::forget(ssid);
  Serial.printf("Relay: wifi command %s \"%s\": %s\n", op.c_str(), ssid.c_str(), BoardWifi::resultName(r));
  lastAckId = id.substring(0, 16);
  lastAckResult = BoardWifi::resultName(r);
  return true;
}
