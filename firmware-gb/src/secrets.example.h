#pragma once
// Copy this file to secrets.h and fill it in. secrets.h is git-ignored.

#define WIFI_SSID "your-wifi-name"
#define WIFI_PASSWORD "your-wifi-password"

// The relay on the Raspberry Pi, reached over the LAN (plain http, no trailing slash).
#define SERVER_URL "http://192.168.0.91:8790"

// Must match DEVICE_KEY in the relay's .env file.
#define DEVICE_KEY "change-me"
