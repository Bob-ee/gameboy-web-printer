#pragma once
// Just enough of the Arduino API to compile gb_printer.cpp on a PC.
// test_printer.cpp provides the functions: they move a fake clock and wire the
// driver's three pins to the printer emulator.
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define HIGH 1
#define LOW 0
#define INPUT 0
#define OUTPUT 1
#define OUTPUT_OPEN_DRAIN 0x11  // the driver's clock and data-out pins; the test wiring ignores the mode

void pinMode(int pin, int mode);
void digitalWrite(int pin, int level);
int digitalRead(int pin);
void delayMicroseconds(uint32_t us);
void delay(uint32_t ms);
uint32_t millis();
uint32_t micros();
