#!/bin/sh
# Builds and runs the host tests on this computer (no ESP32 needed):
#   test_emu      the printer emulator core and its picture ring
#   test_printer  the printer driver, wired in software to the emulator
set -e
cd "$(dirname "$0")"
FLAGS="-std=c++17 -Wall -Wextra -O1 -fsanitize=address,undefined"
c++ $FLAGS -o test_emu test_emu.cpp ../src/printer_emu.cpp ../src/band_pool.cpp
./test_emu
if [ -f test_printer.cpp ]; then
c++ $FLAGS -Ishim -o test_printer test_printer.cpp ../src/gb_printer.cpp ../src/printer_emu.cpp ../src/band_pool.cpp
./test_printer
fi
