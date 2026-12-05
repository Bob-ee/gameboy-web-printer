"""Draws firmware/wiring-printer.png: how the printer-side ESP32 is wired to the cut link cable.
Pins as in firmware/src/config.h. Run: .venv/bin/python firmware/wiring.py"""
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1200, 1060
INK, INK2, PAPER = (28, 30, 36), (96, 100, 110), (246, 245, 242)
C_PCB, C_PIN, C_RED, BLK = (30, 90, 160), (212, 175, 55), (220, 50, 50), (45, 45, 48)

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
dr.text((50, 146), 'Buzz out every wire first: cable colours are not standard.', fill=INK2, font=font(29))
ex0, ex1, bx = 820, 1140, 50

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
rows = ['GPIO 18', 'GPIO 23', 'GPIO 19', 'GND']
p = {n: top + 146 + k * 118 for k, n in enumerate(rows)}
dr.rounded_rectangle([ex0, top + 60, ex1, p['GND'] + 54], 16, fill=(225, 233, 245), outline=C_PCB, width=4)
dr.text((ex0 + 24, top + 72), 'ESP32', fill=INK, font=fb)
for n, y in p.items():
    dr.rounded_rectangle([ex0 - 14, y - 16, ex0 + 14, y + 16], 6, fill=C_PIN, outline=INK, width=2)
    dr.text((ex0 + 30, y - 18), n, fill=INK, font=fb)
y5 = p['GND'] + 96
dr.rounded_rectangle([bx, top + 60, bx + 200, y5 + 40], 16, fill=(228, 225, 236), outline=(110, 100, 140), width=4)
dr.text((bx + 16, top + 72), 'printer\nlink plug', fill=INK, font=fb)

wire(bx + 200, p['GPIO 18'], ex0 - 14, p['GPIO 18'], (90, 160, 90), 'clock  (3.3 V)')
resistor(560, p['GPIO 18'], '1 k')
wire(bx + 200, p['GPIO 23'], ex0 - 14, p['GPIO 23'], (80, 140, 220), 'printer serial in  (3.3 V)')
resistor(560, p['GPIO 23'], '1 k')
y = p['GPIO 19']
wire(bx + 200, y, ex0 - 14, y, (230, 150, 40), 'printer serial out  (5 V)')
resistor(560, y, '10 k')
dr.ellipse([701, y - 9, 719, y + 9], fill=INK)
dr.line([(710, y), (710, y + 82)], fill=INK, width=4)
resistor(710, y + 44, '20 k', vertical=True)
for k, w_ in enumerate((24, 15, 6)):
    dr.line([(710 - w_, y + 82 + k * 9), (710 + w_, y + 82 + k * 9)], fill=INK, width=4)
wire(bx + 200, p['GND'], ex0 - 14, p['GND'], BLK, 'ground  (and the 20 k leg)')
wire(bx + 200, y5, 540, y5, C_RED, '5 V wire and any spare')
dr.line([(540, y5 - 18), (540, y5 + 18)], fill=INK, width=7)
dr.text((560, y5 - 19), 'NOT connected: tape off', fill=INK, font=fb)
dr.text((50, y5 + 66), 'Only the printer\'s serial out is a 5 V line into the ESP32: 10 k in series, then 20 k from\n'
        'GPIO 19 to ground (5 V becomes 3.3 V). The two 1 k protect the pins if wires are swapped.\n'
        'Never join the cable\'s 5 V wire to the ESP32. Four resistors in all.\n'
        'Check: serial monitor, press s. No answer from the printer? Swap the two data wires.', fill=INK2, font=fs)
img.save(os.path.join(HERE, 'wiring-printer.png'))
