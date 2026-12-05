"""Draws firmware-combo/wiring.png: one ESP32 between the Game Boy and the printer.
Pins as in firmware-combo/src/config.h. Same style as firmware/wiring.py.
Run: .venv/bin/python firmware-combo/wiring.py"""
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 2120, 1130
INK, INK2, PAPER = (28, 30, 36), (96, 100, 110), (246, 245, 242)
C_PCB, C_PIN, C_RED, BLK = (30, 90, 160), (212, 175, 55), (220, 50, 50), (45, 45, 48)
GREEN, BLUE, ORANGE = (90, 160, 90), (80, 140, 220), (230, 150, 40)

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

dr.text((48, 40), 'Wiring (one ESP32 for both)', fill=INK, font=font(50, True))
dr.text((50, 108), 'ESP32 pins as in firmware-combo/src/config.h. Powered from a USB wall charger.', fill=INK2, font=font(29))
dr.text((50, 146), 'One link cable cut in half gives both leads. Buzz out every wire of BOTH halves: colours are not standard.', fill=INK2, font=font(29))

top = 250
GBX0, GBX1 = 50, 250          # Game Boy link plug box
EX0, EX1 = 900, 1220          # ESP32 box
PRX0, PRX1 = 1870, 2070       # printer link plug box
ROW = 118
ys = [top + 146 + k * ROW for k in range(4)]
y5 = ys[3] + 96               # the taped-off 5 V wire

def wire(x0, y, x1, col):
    dr.line([(x0, y), (x1, y)], fill=INK, width=9)
    dr.line([(x0, y), (x1, y)], fill=col, width=5)

def label(x, y, text, right=False):
    if right:
        x -= dr.textlength(text, font=fs)
    dr.text((x, y - 38), text, fill=INK, font=fs)

def resistor(xc, yc, val, vertical=False):
    w2, h2 = (20, 30) if vertical else (62, 22)
    dr.rounded_rectangle([xc - w2, yc - h2, xc + w2, yc + h2], 7, fill=(238, 222, 180), outline=INK, width=3)
    if vertical:
        dr.text((xc + 32, yc - 18), val, fill=INK, font=fb)
    else:
        dr.text((xc - dr.textlength(val, font=fb) / 2, yc - 19), val, fill=INK, font=fb)

def divider_leg(x, y):
    """20 k from the node at (x, y) down to a ground symbol."""
    dr.ellipse([x - 9, y - 9, x + 9, y + 9], fill=INK)
    dr.line([(x, y), (x, y + 82)], fill=INK, width=4)
    resistor(x, y + 44, '20 k', vertical=True)
    for k, w_ in enumerate((24, 15, 6)):
        dr.line([(x - w_, y + 82 + k * 9), (x + w_, y + 82 + k * 9)], fill=INK, width=4)

def pin(x, y):
    dr.rounded_rectangle([x - 14, y - 16, x + 14, y + 16], 6, fill=C_PIN, outline=INK, width=2)

# --- headings over the two cables
fh = font(31, True)
t = 'Game Boy lead'
dr.text((GBX0 - 2, top), t, fill=INK, font=fh)
dr.text((GBX0 - 2 + dr.textlength(t, font=fh) + 22, top + 6), 'half a link cable, plug goes in the Game Boy', fill=INK2, font=fs)
t = 'Printer lead'
x = PRX1 + 2 - dr.textlength(t, font=fh)
dr.text((x, top), t, fill=INK, font=fh)
t = 'the other half, plug goes in the printer'
dr.text((x - 22 - dr.textlength(t, font=fs), top + 6), t, fill=INK2, font=fs)

# --- the three boxes
dr.rounded_rectangle([EX0, top + 60, EX1, ys[3] + 54], 16, fill=(225, 233, 245), outline=C_PCB, width=4)
t = 'ESP32'
dr.text(((EX0 + EX1) / 2 - dr.textlength(t, font=fb) / 2, top + 72), t, fill=INK, font=fb)
dr.rounded_rectangle([GBX0, top + 60, GBX1, y5 + 40], 16, fill=(226, 236, 226), outline=(90, 130, 100), width=4)
dr.text((GBX0 + 16, top + 72), 'Game Boy\nlink plug', fill=INK, font=fb)
dr.rounded_rectangle([PRX0, top + 60, PRX1, y5 + 40], 16, fill=(228, 225, 236), outline=(110, 100, 140), width=4)
dr.text((PRX0 + 16, top + 72), 'printer\nlink plug', fill=INK, font=fb)

left_pins = ['GPIO 34', 'GPIO 35', 'GPIO 32', 'GND']
right_pins = ['GPIO 18', 'GPIO 23', 'GPIO 19', 'GND']
for n, y in zip(left_pins, ys):
    pin(EX0, y)
    dr.text((EX0 + 30, y - 18), n, fill=INK, font=fb)
for n, y in zip(right_pins, ys):
    pin(EX1, y)
    dr.text((EX1 - 30 - dr.textlength(n, font=fb), y - 18), n, fill=INK, font=fb)

# --- Game Boy side (left): two 5 V lines through dividers, our 3.3 V output through 1 k
LR, LN = GBX1 + 390, GBX1 + 520   # series resistor, divider node
wire(GBX1, ys[0], EX0 - 14, GREEN)
label(GBX1 + 10, ys[0], 'clock  (5 V)')
resistor(LR, ys[0], '10 k')
divider_leg(LN, ys[0])
wire(GBX1, ys[1], EX0 - 14, ORANGE)
label(GBX1 + 10, ys[1], 'Game Boy serial out  (5 V)')
resistor(LR, ys[1], '10 k')
divider_leg(LN, ys[1])
wire(GBX1, ys[2], EX0 - 14, BLUE)
label(GBX1 + 10, ys[2], 'Game Boy serial in  (3.3 V)')
resistor(LR, ys[2], '1 k')
wire(GBX1, ys[3], EX0 - 14, BLK)
label(GBX1 + 10, ys[3], 'ground  (and both 20 k legs)')
wire(GBX1, y5, GBX1 + 290, C_RED)
label(GBX1 + 10, y5, '5 V wire and any spare')
dr.line([(GBX1 + 290, y5 - 18), (GBX1 + 290, y5 + 18)], fill=INK, width=7)
dr.text((GBX1 + 310, y5 - 19), 'NOT connected: tape off', fill=INK, font=fb)

# --- printer side (right): our two 3.3 V outputs through 1 k, its 5 V output through a divider
RR, RN = PRX0 - 390, PRX0 - 520
wire(EX1 + 14, ys[0], PRX0, GREEN)
label(PRX0 - 10, ys[0], 'clock  (3.3 V)', right=True)
resistor(RR, ys[0], '1 k')
wire(EX1 + 14, ys[1], PRX0, BLUE)
label(PRX0 - 10, ys[1], 'printer serial in  (3.3 V)', right=True)
resistor(RR, ys[1], '1 k')
wire(EX1 + 14, ys[2], PRX0, ORANGE)
label(PRX0 - 10, ys[2], 'printer serial out  (5 V)', right=True)
resistor(RR, ys[2], '10 k')
divider_leg(RN, ys[2])
wire(EX1 + 14, ys[3], PRX0, BLK)
label(PRX0 - 10, ys[3], 'ground  (and the 20 k leg)', right=True)
wire(PRX0 - 290, y5, PRX0, C_RED)
label(PRX0 - 10, y5, '5 V wire and any spare', right=True)
dr.line([(PRX0 - 290, y5 - 18), (PRX0 - 290, y5 + 18)], fill=INK, width=7)
t = 'NOT connected: tape off'
dr.text((PRX0 - 310 - dr.textlength(t, font=fb), y5 - 19), t, fill=INK, font=fb)

# --- which header
t = 'left header'
dr.text((EX0 + 30, ys[3] + 14), t, fill=INK2, font=font(19))
t = 'right header'
dr.text((EX1 - 30 - dr.textlength(t, font=font(19)), ys[3] + 14), t, fill=INK2, font=font(19))

notes = (
    'Every 5 V line INTO the ESP32 gets a divider: 10 k in series, then 20 k from the GPIO to ground (5 V becomes 3.3 V). That is the Game Boy\'s clock and\n'
    'serial out, and the printer\'s serial out. Every line the ESP32 drives gets 1 k in series. Nine resistors in all: three 1 k, three 10 k, three 20 k.\n'
    'Both cable grounds and all three 20 k legs go to ESP32 GND. Never join either cable\'s 5 V wire to the ESP32: tape each one off on its own.\n'
    'The two halves of a link cable are not alike: the cable swaps its two data wires from one plug to the other, so buzz out each half separately.\n'
    'Check, printer lead: serial monitor, press s. No answer from the printer? Swap that lead\'s two data wires.\n'
    'Check, Game Boy lead: press i with the Game Boy on. "clock pin reads 1" means clock and ground are right. A print that fails at once: swap that lead\'s two data wires.'
)
dr.text((50, y5 + 70), notes, fill=INK2, font=fs, spacing=6)
img.save(os.path.join(HERE, 'wiring.png'))
