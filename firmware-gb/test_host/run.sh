#!/bin/sh
# Builds and runs the emulator core test on this computer (no ESP32 needed).
set -e
cd "$(dirname "$0")"
c++ -std=c++17 -Wall -Wextra -O1 -fsanitize=address,undefined -o test_emu test_emu.cpp ../src/printer_emu.cpp
./test_emu
