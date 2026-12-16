"""Draws the two soldering build sheets for the cut link cable:
  firmware/wiring-printer.png      printer side  (pins as in firmware/src/config.h)
  firmware-gb/wiring-gameboy.png   Game Boy side
Run: .venv/bin/python firmware/wiring.py"""
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
W = 1500
INK, INK2, PAPER = (28, 30, 36), (96, 100, 110), (246, 245, 242)
C_PCB, C_PIN = (30, 90, 160), (212, 175, 55)
BODY, SLEEVE, LEG = (238, 222, 180), (168, 172, 184), (90, 94, 104)
ORANGE, WARN, OK = (230, 150, 40), (190, 40, 40), (40, 130, 70)
# Wire colors of the one cable this was built with.
WIRE = {'RED': (220, 50, 50), 'BLUE': (60, 120, 220), 'GREEN': (70, 160, 80), 'BROWN': (140, 90, 50),
        'WHITE': (252, 252, 252), 'YELLOW': (245, 208, 45), 'BARE SHIELD': (188, 190, 196)}
BAND = {'black': (24, 24, 24), 'brown': (125, 72, 30), 'red': (212, 40, 40), 'orange': (240, 130, 20),
        'yellow': (245, 210, 30), 'green': (40, 150, 60), 'violet': (140, 70, 190), 'gold': (200, 165, 60)}
BANDS = {'4.7k': 'yellow violet red', '10k': 'brown black orange', '15k': 'brown green orange',
         '22k': 'red red orange', '47k': 'yellow violet orange'}
BX0, BX1 = 30, 220            # cable plug block
RX, NJ = 880, 715             # inline resistors; the three-way joint
EX0, EX1 = 1050, 1470         # ESP32 block

def pin_note(n):
    return ('Find each pin by the label printed on the board, not by its position. GPIO %s may be printed '
            '"%s" or "D%s". 3V3 may be printed "3V3" or "3.3V". Any pin marked GND will do for ground.' % (n, n, n))

PRINTER = dict(
    out=os.path.join(HERE, 'wiring-printer.png'), title='Printer side', plug='PRINTER',
    parts=[('10k', 4)],
    # color, job, inline resistor, pin
    rows=['3V3', 'GPIO 19', 'GPIO 16', 'GPIO 25', 'GND'], note_pin='16',
    wires=[('BROWN', "printer's serial out", '10k', 'GPIO 19'), ('BLUE', 'clock', '10k', 'GPIO 16'),
           ('GREEN', "printer's serial in", '10k', 'GPIO 25'), ('RED', 'ground (direct, no resistor)', None, 'GND')],
    board=[], pullup='10k', power='Powered by USB', warning=None,
    steps=['Strip and tin blue, green, brown and red. Trim white, yellow and the bare shield short and tape each one off.',
           'Slide heat shrink onto blue, green and brown BEFORE you solder them.',
           'Blue wire, 10k, GPIO 16. Green wire, 10k, GPIO 25 (on the other side of the board, with 3V3).',
           '3-way joint: twist the brown wire and one leg each of two 10k together, solder. One 10k goes on to GPIO 19, the other to 3V3.',
           'Red wire straight to GND. Shrink the heat shrink over every resistor and joint.',
           'Zip-tie or hot-glue the cable jacket to the board so the joints take no pull.'],
    checks=['Plug the board into USB and flash the printer build.',
            'Send one test print from the web page.'])

GAMEBOY = dict(
    out=os.path.join(HERE, '..', 'firmware-gb', 'wiring-gameboy.png'), title='Game Boy side', plug='GAME BOY',
    parts=[('4.7k', 1), ('15k', 1), ('22k', 2), ('47k', 1)],
    rows=['GPIO 19', 'GPIO 16', 'GPIO 25', 'GND'], note_pin='16',
    wires=[('BROWN', "Game Boy's serial in", '4.7k', 'GPIO 19'), ('BLUE', 'clock', '22k', 'GPIO 16'),
           ('GREEN', "Game Boy's serial out", '15k', 'GPIO 25'), ('RED', 'ground (direct, no resistor)', None, 'GND')],
    board=[('GPIO 16', 'GND', '47k'), ('GPIO 25', 'GND', '22k')], pullup=None,
    power='Power: not shown', warning=(
        "5 V! The cable side of each inline resistor carries the Game Boy's 5 V. If it touches an ESP32 pin "
        'directly it can damage the pin. Cover every inline resistor and both its joints with heat shrink.'),
    steps=['On the board: solder 47k between GPIO 16 and GND, 22k between GPIO 25 and GND.',
           'Strip and tin blue, green, brown and red. Trim white, yellow and the bare shield short and tape each one off.',
           'Slide heat shrink onto blue, green and brown BEFORE you solder them.',
           'Blue wire, 22k, GPIO 16. Green wire, 15k, GPIO 25. Brown wire, 4.7k, GPIO 19.',
           'Red wire straight to GND.',
           'Shrink the heat shrink over each inline resistor and both its joints. No bare metal on the cable side.',
           'Zip-tie or hot-glue the cable jacket to the board so the joints take no pull.'],
    checks=['Game Boy switched on, ESP32 powered, meter black probe on GND:',
            '     GPIO 16 reads about 2.7 V',
            '     GPIO 25 reads 0 V',
            'Then make one print from the Game Boy Camera.'])


def font(sz, bold=False):
    for path, idx in (('/System/Library/Fonts/Avenir Next.ttc', 0 if bold else 5), ('/System/Library/Fonts/HelveticaNeue.ttc', 1 if bold else 0)):
        try:
            return ImageFont.truetype(path, sz, index=idx)
        except Exception:
            pass
    return ImageFont.load_default(size=sz)


def wrap(dr, text, f, maxw):
    lines, cur = [], ''
    for word in text.split(' '):
        t = (cur + ' ' + word) if cur else word
        if cur and dr.textlength(t, font=f) > maxw:
            lines.append(cur); cur = word
        else:
            cur = t
    return lines + [cur]


def para(dr, x, y, text, f, maxw, fill=INK, lead=1.3):
    """Wrapped text; returns the y below it."""
    for ln in wrap(dr, text, f, maxw):
        dr.text((x, y), ln, fill=fill, font=f); y += int(f.size * lead)
    return y


def box(dr, x0, y0, x1, text, f, fill, outline, pad=22, head=None):
    """Outlined box sized to its wrapped text; returns the y below it."""
    lines = wrap(dr, text, f, x1 - x0 - 2 * pad)
    hh = 52 if head else 0
    y1 = y0 + 2 * pad + hh + int(f.size * 1.3) * len(lines) - 6
    dr.rounded_rectangle([x0, y0, x1, y1], 16, fill=fill, outline=outline, width=4)
    if head:
        dr.text((x0 + pad, y0 + pad - 6), head, fill=outline, font=font(34, True))
    para(dr, x0 + pad, y0 + pad + hh, text, f, x1 - x0 - 2 * pad)
    return y1


def line(dr, pts, col, w=10, outline=True):
    if outline:
        dr.line(pts, fill=INK, width=w + 6, joint='curve')
    dr.line(pts, fill=col, width=w, joint='curve')


def bands_resistor(dr, x, y, val):
    """Parts-strip resistor, 190 wide, with its 4 color bands."""
    dr.line([(x, y), (x + 190, y)], fill=LEG, width=5)
    dr.rounded_rectangle([x + 20, y - 24, x + 170, y + 24], 12, fill=BODY, outline=INK, width=3)
    for k, name in enumerate(BANDS[val].split() + ['gold']):
        bx = x + (44, 68, 92, 136)[k]
        dr.rectangle([bx, y - 22, bx + 14, y + 22], fill=BAND[name], outline=INK, width=1)


def inline_resistor(dr, xc, y, val):
    """In the wire, under heat shrink that also covers both joints."""
    dr.rounded_rectangle([xc - 110, y - 36, xc + 110, y + 36], 14, fill=SLEEVE, outline=INK, width=3)
    for jx in (xc - 90, xc + 90):
        dr.ellipse([jx - 8, y - 8, jx + 8, y + 8], fill=INK)
    dr.rounded_rectangle([xc - 68, y - 27, xc + 68, y + 27], 9, fill=BODY, outline=INK, width=3)
    dr.text((xc, y), val, fill=INK, font=font(38, True), anchor='mm')
    dr.text((xc, y + 54), 'heat shrink', fill=INK2, font=font(22), anchor='mm')


def board_resistor(dr, xc, yc, val, vertical=False):
    """Soldered on the ESP32 board between two pins: white body, blue outline."""
    w2, h2 = (27, 44) if vertical else (62, 27)
    dr.rounded_rectangle([xc - w2, yc - h2, xc + w2, yc + h2], 9, fill=(255, 255, 255), outline=C_PCB, width=5)
    if vertical:
        dr.text((xc + 42, yc - 14), val, fill=C_PCB, font=font(38, True), anchor='lm')
        dr.text((xc + 42, yc + 24), 'on the board', fill=C_PCB, font=font(22, True), anchor='lm')
    else:
        dr.text((xc, yc), val, fill=C_PCB, font=font(36, True), anchor='mm')
        dr.text((xc, yc - 46), 'on the board', fill=C_PCB, font=font(22, True), anchor='mm')


def diagram(dr, top, s):
    fl, fj, fp = font(30, True), font(28), font(32, True)
    y = box(dr, BX0, top, 1010, pin_note(s['note_pin']), font(27), (236, 240, 247), C_PCB)
    # pin rows
    rows = s['rows']
    p = {'EN': top + 120, '3V3': top + 270} if 'EN' in rows else {'3V3': y + 90}
    p['GPIO 19'] = max(p['3V3'] + 150, y + 210)
    if '3V3' not in rows:
        p = {'GPIO 19': y + 90}
    after = rows[rows.index('GPIO 19'):]
    for a, b in zip(after, after[1:]):
        p[b] = p[a] + (240 if (a == 'GPIO 19' and s['pullup']) else 150)
    # ESP32 block
    dr.rounded_rectangle([EX0, top, EX1, p['GND'] + 110], 18, fill=(225, 233, 245), outline=C_PCB, width=5)
    dr.text((EX0 + 28, top + 16), 'ESP32', fill=C_PCB, font=font(40, True))
    dr.text((EX0 + 28, p['GND'] + 62), s['power'], fill=INK2, font=font(26), anchor='lm')
    end = {}
    for n, py in p.items():
        dr.rounded_rectangle([EX0 - 18, py - 20, EX0 + 18, py + 20], 7, fill=C_PIN, outline=INK, width=3)
        dr.text((EX0 + 30, py), n, fill=INK, font=fp, anchor='lm')
        end[n] = EX0 + 30 + dr.textlength(n, font=fp) + 14
    # resistors on the board
    bus = EX1 - 28
    for a, b, val in s['board']:
        if b == 'GND':
            dr.line([(end[a], p[a]), (bus, p[a]), (bus, p[b]), (end[b], p[b])], fill=LEG, width=6, joint='curve')
            dr.ellipse([bus - 8, p[b] - 8, bus + 8, p[b] + 8], fill=LEG)
            board_resistor(dr, EX0 + 280, p[a], val)
        else:
            xv = EX0 + 200
            dr.line([(end[a], p[a]), (xv, p[a]), (xv, p[b]), (end[b], p[b])], fill=LEG, width=6, joint='curve')
            board_resistor(dr, xv, (p[a] + p[b]) // 2, val, vertical=True)
    # cable plug
    yu = [p['GND'] + 170 + 66 * k for k in range(3)]
    dr.rounded_rectangle([BX0, p['GPIO 19'] - 70, BX1, yu[2] + 50], 18, fill=(228, 225, 236), outline=(110, 100, 140), width=5)
    dr.multiline_text(((BX0 + BX1) // 2, p['GPIO 19'] + 76), 'plugs into\n' + s['plug'], fill=INK, font=font(28, True), anchor='mm', align='center', spacing=6)
    # the pull-up and the three-way joint (printer side only)
    if s['pullup']:
        yb, y3 = p['GPIO 19'], p['3V3']
        line(dr, [(NJ, yb), (NJ, y3), (EX0 - 18, y3)], ORANGE)
        dr.text((NJ + 24, y3 - 34), 'to 3V3 (leg or short wire)', fill=INK, font=font(24), anchor='lm')
        ym = (yb + y3) // 2 - 4
        dr.rounded_rectangle([NJ - 27, ym - 46, NJ + 27, ym + 46], 9, fill=BODY, outline=INK, width=3)
        dr.text((NJ + 42, ym - 14), s['pullup'], fill=INK, font=font(38, True), anchor='lm')
        dr.text((NJ + 42, ym + 24), 'pull-up', fill=INK2, font=font(24), anchor='lm')
    # wires
    for col, job, val, pin in s['wires']:
        wy = p[pin]
        line(dr, [(BX1, wy), (EX0 - 18, wy)], WIRE[col])
        dr.text((BX1 + 16, wy - 36), col, fill=INK, font=fl, anchor='lm')
        dr.text((BX1 + 30 + dr.textlength(col, font=fl), wy - 36), job, fill=INK, font=fj, anchor='lm')
        if val:
            inline_resistor(dr, RX, wy, val)
    if s['pullup']:
        yb = p['GPIO 19']
        dr.ellipse([NJ - 13, yb - 13, NJ + 13, yb + 13], fill=INK)
        dr.ellipse([NJ - 34, yb - 34, NJ + 34, yb + 34], outline=WARN, width=6)
        dr.rounded_rectangle([BX1 + 16, yb + 44, 770, yb + 152], 14, fill=(252, 238, 230), outline=WARN, width=4)
        dr.text((BX1 + 34, yb + 74), '3-WAY JOINT', fill=WARN, font=font(28, True), anchor='lm')
        dr.text((BX1 + 50 + dr.textlength('3-WAY JOINT', font=font(28, True)), yb + 74), 'brown + 10k + 10k', fill=INK, font=font(28, True), anchor='lm')
        dr.text((BX1 + 34, yb + 120), 'No resistor to GND on this line.', fill=INK, font=font(27), anchor='lm')
    # the three unused conductors
    for wy, col in zip(yu, ('WHITE', 'YELLOW', 'BARE SHIELD')):
        line(dr, [(BX1, wy), (450, wy)], WIRE[col])
        dr.rectangle([450, wy - 20, 478, wy + 20], fill=INK)
        dr.text((498, wy), col, fill=INK, font=fl, anchor='lm')
    dr.line([(740, yu[0] - 24), (764, yu[0] - 24), (764, yu[2] + 24), (740, yu[2] + 24)], fill=WARN, width=5)
    dr.line([(764, yu[1]), (800, yu[1])], fill=WARN, width=5)
    dr.rounded_rectangle([800, yu[0] - 30, EX1, yu[2] + 30], 16, fill=(252, 238, 230), outline=WARN, width=4)
    dr.text((832, yu[1] - 28), 'NOT connected', fill=WARN, font=font(44, True), anchor='lm')
    dr.text((832, yu[1] + 30), 'trim short and tape off each one', fill=INK, font=font(30), anchor='lm')
    return yu[2] + 50


def build(s):
    img = Image.new('RGB', (W, 3600), PAPER)
    dr = ImageDraw.Draw(img)
    L, R = BX0, EX1
    # 1. title
    dr.text((L, 28), s['title'], fill=INK, font=font(84, True))
    f1, f1b = font(36), font(36, True)
    t = 'For the cable half that plugs into the '
    dr.text((L, 146), t, fill=INK, font=f1)
    dr.text((L + dr.textlength(t, font=f1), 146), s['plug'], fill=WARN, font=f1b)
    y = box(dr, L, 208, R, 'Green and brown swap jobs between the two cable halves. The halves are NOT interchangeable.',
            font(29, True), (253, 240, 190), (190, 140, 20), pad=20)
    # 2. parts
    y += 40
    dr.text((L, y), 'Parts', fill=INK, font=font(40, True))
    n = sum(c for _, c in s['parts'])
    dr.text((L + 140, y + 12), '%d resistors' % n, fill=INK2, font=font(28))
    y += 100
    for k, (val, cnt) in enumerate(s['parts']):
        x = L + 20 + k * 286
        bands_resistor(dr, x, y, val)
        dr.text((x + 95, y + 56), '%s  × %d' % (val, cnt), fill=INK, font=font(36, True), anchor='mm')
        dr.text((x + 95, y + 94), BANDS[val].replace(' ', '-'), fill=INK2, font=font(22), anchor='mm')
    note = '5-band or unsure? Check with a meter.'
    if len(s['parts']) == 1:
        dr.text((L + 330, y), 'Bands: ' + BANDS[s['parts'][0][0]].replace(' ', ', ') + ', then gold.', fill=INK, font=font(28), anchor='lm')
        dr.text((L + 330, y + 44), note, fill=INK2, font=font(28), anchor='lm')
        y += 120
    else:
        dr.text((L, y + 122), 'Last band is gold. ' + note, fill=INK2, font=font(28))
        y += 170
    # 3. diagram
    y += 20
    dr.text((L, y), 'Wiring', fill=INK, font=font(40, True))
    y = diagram(dr, y + 70, s)
    if s['warning']:
        y = box(dr, L, y + 36, R, s['warning'], font(30, True), (252, 232, 228), WARN)
    # 4. steps
    y += 44
    dr.text((L, y), 'Solder in this order', fill=INK, font=font(40, True))
    y += 78
    fs = font(30)
    for k, step in enumerate(s['steps']):
        dr.ellipse([L, y - 4, L + 48, y + 44], fill=INK)
        dr.text((L + 24, y + 20), str(k + 1), fill=PAPER, font=font(28, True), anchor='mm')
        y = para(dr, L + 68, y, step, fs, R - L - 68) + 20
    # 5. check
    y += 20
    y1 = y + 88 + 42 * len(s['checks']) + 14
    dr.rounded_rectangle([L, y, R, y1], 16, fill=(230, 244, 234), outline=OK, width=4)
    dr.text((L + 24, y + 16), 'Check before you trust it', fill=OK, font=font(36, True))
    for k, c in enumerate(s['checks']):
        dr.text((L + 24, y + 80 + 42 * k), c, fill=INK, font=font(30, c.startswith(' ')))
    img.crop((0, 0, W, y1 + 40)).save(s['out'])
    return img.size[0], y1 + 40


if __name__ == '__main__':
    for sheet in (PRINTER, GAMEBOY):
        print(os.path.normpath(sheet['out']), build(sheet))
