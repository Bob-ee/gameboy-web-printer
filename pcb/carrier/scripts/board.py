"""Builds carrier.kicad_pcb from carrier.kicad_sch, from nothing each run. Run from pcb/carrier: cad run scripts/board.py
All positions in mm, y down. The dev board's antenna end is at the top (small y), its USB end at the bottom."""
import os
from cad import kicad_pcb, kicad_sch
from kicode.board_types import (BoardArc, BoardRectangle, BoardSegment, BoardText, Track, Zone)
from kicode.geometry import Angle, PolygonWithHoles, PolyLine, PolyLineNode, Vector2
from kicode.proto.board.board_types_pb2 import BoardLayer, ZoneType
from kicode.util.units import from_mm

BOARD, SCH = "carrier.kicad_pcb", "carrier.kicad_sch"
P = Vector2.from_xy_mm
F, B = BoardLayer.BL_F_Cu, BoardLayer.BL_B_Cu
FS, BS, EDGE = BoardLayer.BL_F_SilkS, BoardLayer.BL_B_SilkS, BoardLayer.BL_Edge_Cuts

# ---- geometry ------------------------------------------------------------------------------------
X0, X1, Y0, Y1, RAD = 86.8, 122.5, 48.0, 97.5, 1.5      # outline 35.7 x 49.5, corners rounded 1.5 mm
XL, XR, YP = 88.57, 111.43, 50.0                        # pin rows (22.86 apart) and the first pin's y
def row(k): return round(YP + 2.54 * k, 2)              # y of the k-th pin from the antenna end (0..18)
RL, RR = 94.92, 105.08                                  # resistor pads: pin 1 (left), pin 2 (right)
RY = {"R7": 58.89, "R3": 63.97, "R4": 67.02, "R5": 71.59, "R6": 74.64, "R1": 79.21, "R2": 82.26}
XS = 116.3                                              # wire pad column, in the strip right of the dev board
JY = {"J3": 63.0, "J1": 67.0, "J4": 71.0, "J2": 75.0, "J5": 90.5, "J6": 94.5}
HOLES = {"H1": (114.9, 84.5), "H2": (120.3, 84.5)}
ANT = (91.0, 109.0, 55.5)                               # no copper under the antenna: x from, x to, down to y
W, WP = 0.4, 0.5                                        # signal track, 5 V track

# ---- copper: net -> layer -> polylines -----------------------------------------------------------
ROUTES = [
    ("/+3V3", F, W, [(XL, row(0)), (90.3, 51.73), (90.3, RY["R6"]), (RL, RY["R6"])]),
    ("/+3V3", F, W, [(90.3, RY["R7"]), (RL, RY["R7"])]),
    ("/EN", B, W, [(XL, row(1)), (90.0, 53.97), (90.0, 55.47), (91.43, 56.9), (RR, 56.9), (RR, RY["R7"])]),
    ("/GPIO23", F, W, [(RL, RY["R3"]), (RL, RY["R4"])]),
    ("/GPIO23", B, W, [(RL, RY["R3"]), (RL, 61.5), (109.9, 61.5), (109.9, 54.07), (XR, row(1))]),
    ("/LINK_GREEN", F, W, [(RR, RY["R3"]), (115.33, RY["R3"]), (XS, JY["J3"])]),
    ("/GND", F, W, [(RR, RY["R4"]), (109.65, RY["R4"]), (XR, row(6))]),
    ("/GND", F, W, [(XS, JY["J1"]), (113.19, 67.0), (XR, row(6))]),
    ("/GPIO19", B, W, [(RL, RY["R5"]), (RL, 69.3), (109.91, 69.3), (XR, row(7))]),
    ("/LINK_BROWN", F, W, [(RR, RY["R6"]), (RR, RY["R5"]), (115.71, RY["R5"]), (XS, JY["J4"])]),
    ("/GPIO18", F, W, [(RL, RY["R1"]), (RL, RY["R2"])]),
    ("/GPIO18", B, W, [(RL, RY["R1"]), (RL, 76.9), (109.9, 76.9), (109.9, 71.85), (XR, row(8))]),
    ("/LINK_BLUE", F, W, [(RR, RY["R1"]), (113.0, RY["R1"]), (XS, 75.91), (XS, JY["J2"])]),
    ("/GND", B, W, [(RR, RY["R2"]), (RR, 84.8), (90.35, 84.8), (XL, row(13))]),
    ("/+5V", F, WP, [(XL, row(18)), (92.38, 91.91), (114.89, 91.91), (XS, JY["J5"])]),
]

# ---- silkscreen: (text, x, y, width, height) centred -----------------------------------------------
FRONT = [("ANTENNA END", 100, 51.6, 1.0, 1.0), ("USB END", 100, 95.9, 1.0, 1.0),
         ("3V3", 92.6, row(0), 0.9, 1.0), ("EN", 92.3, row(1), 0.9, 1.0), ("GND", 92.6, row(13) + 2.1, 0.9, 1.0), ("5V", 91.6, row(18) - 1.6, 0.9, 1.0),
         ("23", 108.2, row(1), 0.9, 1.0), ("19", 108.2, row(7), 0.9, 1.0), ("18", 108.2, row(8), 0.9, 1.0),
         ("R6: GB SIDE LEAVE EMPTY", 100, 76.92, 0.8, 1.0),
         ("PRINTER", 119.2, 51.0, 0.8, 1.0), ("GAME BOY", 119.2, 54.5, 0.75, 1.0),
         ("LINK CABLE", 117.8, 59.6, 0.8, 1.0),
         ("GRN", 120.0, JY["J3"], 1.0, 1.0), ("RED", 120.0, JY["J1"], 1.0, 1.0), ("BRN", 120.0, JY["J4"], 1.0, 1.0), ("BLU", 120.0, JY["J2"], 1.0, 1.0),
         ("ZIP TIE", 117.6, 87.3, 0.8, 1.0), ("+5V", 120.0, JY["J5"], 1.0, 1.0), ("GND", 120.0, JY["J6"], 1.0, 1.0)]
TABLE = [("", "PRINTER", "GAME BOY"), ("R1", "10k", "22k"), ("R2", "EMPTY", "47k"), ("R3", "10k", "15k"), ("R4", "EMPTY", "22k"),
         ("R5", "10k", "4k7"), ("R6", "10k", "EMPTY!"), ("R7", "10k opt", "10k opt")]
BACK = [("ANTENNA END", 100, 51.6, 1.0, 1.0), ("R6: GB SIDE LEAVE EMPTY", 100, 76.92, 0.8, 1.0),
        ("GRN", 120.0, JY["J3"], 1.0, 1.0), ("RED", 120.0, JY["J1"], 1.0, 1.0), ("BRN", 120.0, JY["J4"], 1.0, 1.0), ("BLU", 120.0, JY["J2"], 1.0, 1.0),
        ("+5V", 120.0, JY["J5"], 1.0, 1.0), ("GND", 120.0, JY["J6"], 1.0, 1.0)]
BACK += [(ref, 100, y, 1.0, 1.0) for ref, y in RY.items()]
for i, (a, b_, c) in enumerate(TABLE):                 # seen from the back, x runs the other way: labels at large x
    y = 86.3 + 1.45 * i
    BACK += [(t, x, y, 0.8, 1.0) for t, x in ((a, 107.3), (b_, 101.6), (c, 94.6)) if t]
BOXES = [(113.6, 50.0, 115.6, 52.0), (113.6, 53.5, 115.6, 55.5)]   # tick boxes: PRINTER, GAME BOY

def seg(a, b_, layer, width):
    s = BoardSegment(); s.start, s.end = P(*a), P(*b_); s.layer = layer; s.attributes.stroke.width = from_mm(width); return s

def arc(a, mid, b_, layer, width):
    s = BoardArc(); s.start, s.mid, s.end = P(*a), P(*mid), P(*b_); s.layer = layer; s.attributes.stroke.width = from_mm(width); return s

def text(words, x, y, w, h, layer, mirrored=False):
    t = BoardText(); t.layer = layer; t.position = P(x, y); t.value = words
    t.attributes.size = P(w, h); t.attributes.stroke_width = from_mm(0.15); t.attributes.mirrored = mirrored
    return t

if os.path.exists(BOARD):
    os.remove(BOARD)
(netlist,) = kicad_sch.export(SCH, "netlist", "tmp").written
with kicad_pcb.edit(BOARD) as b:
    print(b.import_netlist(str(netlist)).report)
    # outline
    k = RAD * (1 - 0.70710678)
    edge = [seg((X0 + RAD, Y0), (X1 - RAD, Y0), EDGE, 0.1), seg((X1, Y0 + RAD), (X1, Y1 - RAD), EDGE, 0.1),
            seg((X1 - RAD, Y1), (X0 + RAD, Y1), EDGE, 0.1), seg((X0, Y1 - RAD), (X0, Y0 + RAD), EDGE, 0.1),
            arc((X0, Y0 + RAD), (X0 + k, Y0 + k), (X0 + RAD, Y0), EDGE, 0.1), arc((X1 - RAD, Y0), (X1 - k, Y0 + k), (X1, Y0 + RAD), EDGE, 0.1),
            arc((X1, Y1 - RAD), (X1 - k, Y1 - k), (X1 - RAD, Y1), EDGE, 0.1), arc((X0 + RAD, Y1), (X0 + k, Y1 - k), (X0, Y1 - RAD), EDGE, 0.1)]
    b.create_items(edge)
    # placement
    where = {"U1": (XL, YP)} | {r: (RL, y) for r, y in RY.items()} | {j: (XS, y) for j, y in JY.items()} | HOLES
    moved = []
    for fp in b.get_footprints():
        ref = fp.reference_field.text.value
        fp.position = P(*where[ref]); fp.orientation = Angle.from_degrees(0)
        if not ref.startswith("R"):
            fp.reference_field.visible = False
        fp.value_field.visible = False
        moved.append(fp)
    b.update_items(moved)
    # tracks
    nets = {n.name: n for n in b.get_nets()}
    tracks = []
    for net, layer, width, pts in ROUTES:
        for a, c in zip(pts, pts[1:]):
            t = Track(); t.net = nets[net]; t.layer = layer; t.width = from_mm(width); t.start, t.end = P(*a), P(*c); tracks.append(t)
    b.create_items(tracks)
    # ground pour on both sides, notched clear of the antenna
    line = PolyLine()
    for x, y in ((X0, Y0), (ANT[0], Y0), (ANT[0], ANT[2]), (ANT[1], ANT[2]), (ANT[1], Y0), (X1, Y0), (X1, Y1), (X0, Y1)):
        line.append(PolyLineNode.from_point(P(x, y)))
    line.closed = True
    outline = PolygonWithHoles(); outline.outline = line
    zone = Zone(); zone.type = ZoneType.ZT_COPPER; zone.layers = [F, B]; zone.outline = outline; zone.net = nets["/GND"]; zone.name = "GND"
    zone.clearance = from_mm(0.3); zone.min_thickness = from_mm(0.25)
    b.create_items(zone)
    # silkscreen
    silk = [text(*t, FS) for t in FRONT] + [text(*t, BS, mirrored=True) for t in BACK]
    for x0, y0, x1, y1 in BOXES:
        silk += [seg((x0, y0), (x1, y0), FS, 0.15), seg((x1, y0), (x1, y1), FS, 0.15), seg((x1, y1), (x0, y1), FS, 0.15), seg((x0, y1), (x0, y0), FS, 0.15)]
    b.create_items(silk)
    b.refill_zones()
    print(len(b.get_tracks()), "tracks,", len(b.get_zones()), "zone,", len(b.get_text()), "texts")
with kicad_pcb.edit(BOARD) as b:     # the pour is filled again on the saved board: the first fill does not see the new outline and holes
    b.refill_zones()
    b.update_items(list(b.get_zones()))
print("\n".join(kicad_pcb.drc(BOARD).human_lines()))
