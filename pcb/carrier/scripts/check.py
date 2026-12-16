"""Holds the board to the schematic pin by pin and measures what DRC does not. Run from pcb/carrier: cad run scripts/check.py"""
import math
from collections import defaultdict
from cad import kicad_pcb, kicad_sch
from cad.kicad_pcb import inside

sch, board = kicad_sch.read("carrier.kicad_sch"), kicad_pcb.read("carrier.kicad_pcb")
want = {(p.ref, p.number): p.net for p in sch.pins if not p.ref.startswith("#")}
have = {(p.part, p.number): p.net for p in board.pads if p.number}
bad = [(k, want.get(k), have.get(k)) for k in sorted(set(want) | set(have)) if want.get(k) != have.get(k)]
print(f"pins compared: {len(want)} schematic, {len(have)} board, {len(bad)} differ", bad[:5])

u = board.part("U1")
xs = sorted({round(p.at[0], 3) for p in u.pads}); ys = sorted({round(p.at[1], 3) for p in u.pads})
print("U1 rows at x", xs, "spacing", round(xs[1] - xs[0], 3), "| pitch", round(ys[1] - ys[0], 3), "| pins per row", len(ys))
for num in ("1", "2", "14", "19", "20", "21", "26", "27", "28"):
    p = u.pad(num); print(f"  U1.{num} at {p.at} net {p.net}")

off = [(t.net, t.layer) for t in board.tracks if not t.arc for (x0, y0), (x1, y1) in zip(t.points, t.points[1:])
       if min(math.degrees(math.atan2(y1 - y0, x1 - x0)) % 45, 45 - math.degrees(math.atan2(y1 - y0, x1 - x0)) % 45) > 0.5]
print(len(off), "segment(s) off 45-degree steps", off[:5])
print("track widths by net:", {n: sorted({t.width for t in board.tracks if t.net == n}) for n in sorted({t.net for t in board.tracks})})

def amps(width_mm, rise_c=10.0, copper_um=35.0):
    return 0.048 * rise_c ** 0.44 * ((width_mm / 0.0254) * (copper_um / 25.4)) ** 0.725
print("5 V track carries", round(amps(min(t.width for t in board.tracks if t.net == "/+5V")), 2), "A at a 10 C rise (need 0.5 A)")

# nothing under the antenna: x 91..109, from the top edge down to y 55.5
box = (91.0, 109.0, 48.0, 55.5)
hits = [(t.net, t.layer) for t in board.tracks for (x, y) in t.points if box[0] < x < box[1] and box[2] < y < box[3]]
fills = 0
for z in board.zones:
    for poly in z.fills:
        for i in range(19):
            for j in range(8):
                x, y = box[0] + 0.5 + i * 0.94, box[2] + 0.4 + j * 0.95
                pts = getattr(poly, "outline", poly)
                try:
                    fills += bool(inside((x, y), pts))
                except Exception as e:
                    fills = f"not measured ({type(e).__name__})"; break
print("under the antenna: track points", hits, "| pour sample points inside a fill:", fills)
print("outline box:", board.outline and (min(x for x, y in board.outline[0]), min(y for x, y in board.outline[0]), max(x for x, y in board.outline[0]), max(y for x, y in board.outline[0])) if isinstance(board.outline, list) else board.outline)
print("holes:", sorted({(round(h.drill, 2) if hasattr(h, 'drill') else str(h)) for h in board.holes}, key=str))
