#pragma once
// Copy this file to secrets.h and fill it in. secrets.h is git-ignored.

// The built-in network. The board always knows it and it cannot be removed. More networks (up to five) can be
// added from the host panel or from the board's setup hotspot; those are kept in the board's flash.
#define WIFI_SSID "your-wifi-name"
#define WIFI_PASSWORD "your-wifi-password"

// The relay, no trailing slash. Either the Raspberry Pi on the LAN over plain http:
#define SERVER_URL "http://192.168.1.50:8790"
// or the relay's public address through the Cloudflare tunnel, which works from any house with internet:
// #define SERVER_URL "https://your-relay.example.com"
// https checks the certificate against the root certificates built into the Arduino core.

// Must match DEVICE_KEY in the relay's .env file.
#define DEVICE_KEY "change-me"

// WPA2 password for the board's setup hotspot (GBPrinter-Setup-PRN on the printer side, GBPrinter-Setup-GB on
// the Game Boy side), at least 8 characters. It starts when no known network is in reach for 30 seconds.
#define SETUP_AP_PASSWORD "change-me-too"
