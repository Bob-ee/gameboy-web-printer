"""Draws firmware/wiring-printer.png: how the printer-side ESP32 is wired to the cut link cable.
Pins as in firmware/src/config.h. Run: .venv/bin/python firmware/wiring.py"""
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1360, 1330
INK, INK2, PAPER = (28, 30, 36), (96, 100, 110), (246, 245, 242)
C_PCB, C_PIN = (30, 90, 160), (212, 175, 55)
# Wire colours of the one cable this was built with (yours may differ: buzz it out).
RED, BLUE, GREEN, BROWN, WHITE = (220, 50, 50), (60, 120, 220), (70, 160, 80), (140, 90, 50), (252, 252, 252)

def font(sz, bold=False):
    for path, idx in (('/System/Library/Fonts/Avenir Next.ttc', 0 if bold else 5), ('/System/Library/Fonts/HelveticaNeue.ttc', 1 if bold else 0)):
        try:
            return ImageFont.truetype(path, sz, index=idx)
        except Exception:
            pass
    return ImageFont.load_default(size=sz)

img = Image.new('RGB', (W, H), PAPER)
dr = ImageDraw.Draw(img)
fb, fs = font(27, True), font(23)
dr.text((48, 40), 'Wiring (printer side)', fill=INK, font=font(50, True))
dr.text((50, 108), 'ESP32 pins as in firmware/src/config.h. Powered from a USB wall charger.', fill=INK2, font=font(29))
dr.text((50, 146), 'Proven on the bench: this circuit printed the first real page.', fill=INK2, font=font(29))
ex0, ex1, bx = 980, 1300, 50
RX, NA = 830, 680   # series resistors, node A on the printer's serial out line

def wire(x0, y0, x1, y1, col, label=None):
    dr.line([(x0, y0), (x1, y1)], fill=INK, width=9); dr.line([(x0, y0), (x1, y1)], fill=col, width=5)
    if label:
        dr.text((x0 + 10, y0 - 38), label, fill=INK, font=fs)

def resistor(xc, yc, val, vertical=False):
    w2, h2 = (20, 30) if vertical else (62, 22)
    dr.rounded_rectangle([xc - w2, yc - h2, xc + w2, yc + h2], 7, fill=(238, 222, 180), outline=INK, width=3)
    if vertical:
        dr.text((xc + 32, yc - 18), val, fill=INK, font=fb)
    else:
        dr.text((xc - dr.textlength(val, font=fb) / 2, yc - 19), val, fill=INK, font=fb)

top = 250
dr.text((48, top), 'Link cable', fill=INK, font=font(31, True))
dr.text((220, top + 6), 'cut Game Boy link cable, plug end goes in the printer', fill=INK2, font=fs)
rows = ['GPIO 18', 'GPIO 23', '3V3', 'GPIO 19', 'GND']
p = {n: top + 146 + k * 118 for k, n in enumerate(rows)}
dr.rounded_rectangle([ex0, top + 60, ex1, p['GND'] + 54], 16, fill=(225, 233, 245), outline=C_PCB, width=4)
dr.text((ex0 + 24, top + 72), 'ESP32', fill=INK, font=fb)
for n, y in p.items():
    dr.rounded_rectangle([ex0 - 14, y - 16, ex0 + 14, y + 16], 6, fill=C_PIN, outline=INK, width=2)
    dr.text((ex0 + 30, y - 18), n, fill=INK, font=fb)
y5 = p['GND'] + 96
dr.rounded_rectangle([bx, top + 60, bx + 200, y5 + 40], 16, fill=(228, 225, 236), outline=(110, 100, 140), width=4)
dr.text((bx + 16, top + 72), 'printer\nlink plug', fill=INK, font=fb)

wire(bx + 200, p['GPIO 18'], ex0 - 14, p['GPIO 18'], BLUE, 'pin 5  clock  (blue)')
resistor(RX, p['GPIO 18'], '10 k')
wire(bx + 200, p['GPIO 23'], ex0 - 14, p['GPIO 23'], GREEN, 'pin 3  printer serial in  (green)')
resistor(RX, p['GPIO 23'], '10 k')
# Printer serial out: node A on the cable side, 10 k on to GPIO 19, 10 k pull-up to 3V3.
y, y3 = p['GPIO 19'], p['3V3']
wire(NA, y3, ex0 - 14, y3, (230, 150, 40))
dr.line([(NA, y), (NA, y3)], fill=INK, width=9); dr.line([(NA, y), (NA, y3)], fill=(230, 150, 40), width=5)
wire(bx + 200, y, ex0 - 14, y, BROWN, 'pin 2  printer serial out  (brown)')
resistor(RX, y, '10 k')
resistor(NA, (y + y3) // 2, '10 k', vertical=True)
dr.ellipse([NA - 10, y - 10, NA + 10, y + 10], fill=INK)
dr.text((NA - 96, y + 14), 'node A', fill=INK2, font=fs)
t = 'pull-up to 3V3'
dr.text((ex0 - 30 - dr.textlength(t, font=fs), y3 - 38), t, fill=INK, font=fs)
wire(bx + 200, p['GND'], ex0 - 14, p['GND'], RED, 'pin 6  ground  (red on this cable!)')
wire(bx + 200, y5, 770, y5, WHITE, 'pin 1  5 V (white),  pin 4 (yellow),  bare shield')
dr.line([(770, y5 - 18), (770, y5 + 18)], fill=INK, width=7)
dr.text((790, y5 - 19), 'NOT connected: tape off', fill=INK, font=fb)
notes = (
    'Pin numbers hold for any link cable. The colours are this one cable\'s: buzz yours out before trusting them.\n'
    'The printer\'s serial out cannot drive a high into a load. It needs the 10 k pull-up from node A (the cable side\n'
    'of the series resistor) to the ESP32\'s 3V3 pin. No resistor to ground on that line: with the old 10 k / 20 k\n'
    'divider the ESP32 read 0x00 for every byte and the printer looked dead.\n'
    'Clock and serial in: the ESP32 only ever pulls these low (open drain). The printer\'s own pull-ups make the\n'
    'highs; the open wires sit at 4.3 V. Plain 3.3 V push-pull was never tried on its own, so it may or may not work.\n'
    'Series resistors: 1 k to 10 k, 10 k tested. Four 10 k in all. Never join the cable\'s 5 V wire to the ESP32.\n'
    'Check: serial monitor, press s (status), or d (raw reply at five clock speeds: a good link ends 81 00).\n'
    'All 00 or all FF on d: the reply line is stuck. No answer at all: printer on? ground? then swap the two data wires.'
)
dr.text((50, y5 + 66), notes, fill=INK2, font=fs, spacing=6)
img.save(os.path.join(HERE, 'wiring-printer.png'))
