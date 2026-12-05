"""Draws firmware-combo/wiring.png: one ESP32 between the Game Boy and the printer.
Pins as in firmware-combo/src/config.h. Same style as firmware/wiring.py.
Run: .venv/bin/python firmware-combo/wiring.py"""
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 2120, 1580
INK, INK2, PAPER = (28, 30, 36), (96, 100, 110), (246, 245, 242)
C_PCB, C_PIN, C_RED, BLK = (30, 90, 160), (212, 175, 55), (220, 50, 50), (45, 45, 48)
GREEN, BLUE, ORANGE = (90, 160, 90), (80, 140, 220), (230, 150, 40)
# Printer lead: the wire colours of the one cable the printer side was proven with.
P_RED, P_BLUE, P_GREEN, P_BROWN, P_WHITE = (220, 50, 50), (60, 120, 220), (70, 160, 80), (140, 90, 50), (252, 252, 252)
WARN = (190, 40, 40)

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
ys = [top + 146 + k * ROW for k in range(5)]
YG = ys[4]                    # both grounds share the bottom row
y5 = YG + 96                  # the taped-off wires

def wire(x0, y, x1, col):
    dr.line([(x0, y), (x1, y)], fill=INK, width=9)
    dr.line([(x0, y), (x1, y)], fill=col, width=5)

def label(x, y, text, right=False):
    if right:
        x -= dr.textlength(text, font=fs)
    dr.text((x, y - 38), text, fill=INK, font=fs)

def resistor(xc, yc, val, vertical=False, left=False):
    w2, h2 = (20, 30) if vertical else (62, 22)
    dr.rounded_rectangle([xc - w2, yc - h2, xc + w2, yc + h2], 7, fill=(238, 222, 180), outline=INK, width=3)
    if vertical:
        dr.text((xc - 32 - dr.textlength(val, font=fb) if left else xc + 32, yc - 18), val, fill=INK, font=fb)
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
dr.rounded_rectangle([EX0, top + 60, EX1, YG + 54], 16, fill=(225, 233, 245), outline=C_PCB, width=4)
t = 'ESP32'
dr.text(((EX0 + EX1) / 2 - dr.textlength(t, font=fb) / 2, top + 72), t, fill=INK, font=fb)
dr.rounded_rectangle([GBX0, top + 60, GBX1, y5 + 40], 16, fill=(226, 236, 226), outline=(90, 130, 100), width=4)
dr.text((GBX0 + 16, top + 72), 'Game Boy\nlink plug', fill=INK, font=fb)
dr.text((GBX0 + 16, top + 160), 'UNTESTED\ndesign: see\nthe caution\nbelow', fill=WARN, font=font(23, True))
dr.rounded_rectangle([PRX0, top + 60, PRX1, y5 + 40], 16, fill=(228, 225, 236), outline=(110, 100, 140), width=4)
dr.text((PRX0 + 16, top + 72), 'printer\nlink plug', fill=INK, font=fb)
dr.text((PRX0 + 16, top + 160), 'circuit proven\non the bench', fill=(40, 120, 60), font=font(23, True))

left_pins = ['GPIO 34', 'GPIO 35', 'GPIO 32', 'GND']
right_pins = ['GPIO 18', 'GPIO 23', '3V3', 'GPIO 19', 'GND']
for n, y in zip(left_pins, ys[:3] + [YG]):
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
wire(GBX1, YG, EX0 - 14, BLK)
label(GBX1 + 10, YG, 'ground  (and both 20 k legs)')
wire(GBX1, y5, GBX1 + 290, C_RED)
label(GBX1 + 10, y5, '5 V wire and any spare')
dr.line([(GBX1 + 290, y5 - 18), (GBX1 + 290, y5 + 18)], fill=INK, width=7)
dr.text((GBX1 + 310, y5 - 19), 'NOT connected: tape off', fill=INK, font=fb)

# --- printer side (right): PROVEN circuit. Clock and serial in are driven low only (open drain)
# through 10 k; the printer's serial out gets a 10 k pull-up to 3V3 at node A, no divider.
RR, NA = EX1 + 130, EX1 + 250    # series resistors, node A (cable side of GPIO 19's resistor)
wire(EX1 + 14, ys[0], PRX0, P_BLUE)
label(PRX0 - 10, ys[0], 'pin 5  clock  (blue)', right=True)
resistor(RR, ys[0], '10 k')
wire(EX1 + 14, ys[1], PRX0, P_GREEN)
label(PRX0 - 10, ys[1], 'pin 3  printer serial in  (green)', right=True)
resistor(RR, ys[1], '10 k')
y3, y = ys[2], ys[3]
wire(EX1 + 14, y3, NA, ORANGE)
dr.line([(NA, y), (NA, y3)], fill=INK, width=9)
dr.line([(NA, y), (NA, y3)], fill=ORANGE, width=5)
dr.text((EX1 + 30, y3 - 38), 'pull-up to 3V3', fill=INK, font=fs)
wire(EX1 + 14, y, PRX0, P_BROWN)
label(PRX0 - 10, y, 'pin 2  printer serial out  (brown)', right=True)
resistor(RR, y, '10 k')
resistor(NA, (y + y3) // 2, '10 k', vertical=True, left=True)
dr.ellipse([NA - 10, y - 10, NA + 10, y + 10], fill=INK)
dr.text((NA + 16, y + 14), 'node A', fill=INK2, font=fs)
wire(EX1 + 14, YG, PRX0, P_RED)
label(PRX0 - 10, YG, 'pin 6  ground  (red on this cable!)', right=True)
wire(PRX0 - 520, y5, PRX0, P_WHITE)
label(PRX0 - 10, y5, 'pin 1  5 V (white),  pin 4 (yellow),  bare shield', right=True)
dr.line([(PRX0 - 520, y5 - 18), (PRX0 - 520, y5 + 18)], fill=INK, width=7)
t = 'NOT connected: tape off'
dr.text((PRX0 - 540 - dr.textlength(t, font=fb), y5 - 19), t, fill=INK, font=fb)

# --- which header
t = 'left header'
dr.text((EX0 + 30, YG + 14), t, fill=INK2, font=font(19))
t = 'right header'
dr.text((EX1 - 30 - dr.textlength(t, font=font(19)), YG + 14), t, fill=INK2, font=font(19))

fn = font(23, True)
y = y5 + 70
dr.text((50, y), 'Printer lead: proven on the bench with firmware/ (first real print). Same circuit as firmware/wiring-printer.png.', fill=INK, font=fn)
notes = (
    'Pin numbers hold for any link cable; the colours are the one cable it was proven with, so buzz yours out. The printer\'s serial out cannot drive a high into a load: it\n'
    'needs the 10 k pull-up from node A (the cable side of the series resistor) to the ESP32\'s 3V3 pin, and NO resistor to ground. With the old 10 k / 20 k divider there the\n'
    'ESP32 read 0x00 for every byte and the printer looked dead. Clock and serial in: the ESP32 only ever pulls these low (open drain); the printer\'s own pull-ups make the\n'
    'highs (the open wires sit at 4.3 V). Plain 3.3 V push-pull was never tried on its own. Series resistors: 1 k to 10 k, 10 k tested.\n'
    'Check: serial monitor, press s. No answer from the printer? Printer on, ground, then swap that lead\'s two data wires.'
)
dr.text((50, y + 36), notes, fill=INK2, font=fs, spacing=6)
y += 36 + 5 * 35 + 16
dr.text((50, y), 'CAUTION, Game Boy lead: nothing on this side has been on hardware. Do not treat it as known good.', fill=WARN, font=fn)
notes = (
    'It was designed with the same assumptions that turned out wrong on the printer side: that the Game Boy\'s clock and serial out are push-pull 5 V outputs that can drive a\n'
    '10 k / 20 k divider, and that the Game Boy will accept the ESP32 answering at 3.3 V through 1 k into its serial in. None of that has been measured.\n'
    'First bench step, before connecting this lead to the ESP32: Game Boy on, lead plugged in, and measure each open wire of the lead against ground with a meter.\n'
    'Write the voltages down; the circuit may have to change the way the printer side did.\n'
    'Later check: press i with the Game Boy on. "clock pin reads 1" means clock and ground are right. A print that fails at once: swap that lead\'s two data wires.'
)
dr.text((50, y + 36), notes, fill=INK2, font=fs, spacing=6)
y += 36 + 5 * 35 + 16
dr.text((50, y), 'As drawn: nine resistors (printer lead four 10 k; Game Boy lead two 10 k, two 20 k, one 1 k). Both cable grounds go to ESP32 GND. Never join either cable\'s 5 V wire\n'
        'to the ESP32: tape each one off on its own. The two halves of a link cable are not alike (the cable swaps its two data wires from plug to plug): buzz out each half.', fill=INK2, font=fs, spacing=6)
img.save(os.path.join(HERE, 'wiring.png'))
