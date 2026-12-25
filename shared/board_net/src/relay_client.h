#pragma once
// The boards' side of talking to the relay, shared by both.
//
// SERVER_URL may be plain http (the relay on the LAN) or https (the relay's
// public address through the Cloudflare tunnel, for taking the boards to
// another house). https checks the server's certificate against the Mozilla
// root bundle built into the Arduino core, so it keeps working when Cloudflare
// rotates certificates. The device key goes in the X-Device-Key header.
//
// It also carries the host's wifi commands: each request reports this board's
// wifi (relayWifiQuery), and a reply may carry one command in an X-Wifi header
// (relayWifiCommand), which is applied and acknowledged on the next request.

#include <Arduino.h>
#include <HTTPClient.h>

void relayBegin(const char* serverUrl, const char* deviceKey);
bool relaySecure();

// Starts a request to SERVER_URL + path (path starts with "/"). Sets the
// device key header and the timeouts. Call http.end() as usual.
bool relayStart(HTTPClient& http, const String& path, uint16_t timeoutMs);

// "&wv=1&wnet=...&wsaved=...&wbuiltin=...&wack=...&wres=..." for a request's query string.
String relayWifiQuery();

// Hand it the X-Wifi response header (empty is fine). Returns true when a
// command was applied, so the caller can check back in soon to acknowledge it.
// Writes to flash: on the Game Boy side only call it while the link is quiet.
bool relayWifiCommand(const String& header);

String relayUrlEncode(const String& s);
