"""Draws carrier.kicad_sch. Run from pcb/carrier: cad run scripts/schematic.py  (safe to run again: places only what is missing)"""
from cad import kicad_sch
from kicode.geometry import Vector2
from kicode.schematic_types import (LocalLabel, NoConnectMarker, SchematicLine, SchematicLineType, SchematicText)
from kicode.proto.schematic.schematic_types_pb2 import SLSS_LEFT, SLSS_RIGHT

SCH = "carrier.kicad_sch"
P = Vector2.from_xy_mm

# dev board pins that get copper: pin number -> net
U1 = {"1": "+3V3", "2": "EN", "14": "GND", "19": "+5V", "20": "GND", "21": "GPIO23", "26": "GND", "27": "GPIO19", "28": "GPIO18"}
# resistor: (value printer|game boy, net on pin 1, net on pin 2)
RES = {"R1": ("10k|22k", "GPIO18", "LINK_BLUE"), "R2": ("none|47k", "GPIO18", "GND"),
       "R3": ("10k|15k", "GPIO23", "LINK_GREEN"), "R4": ("none|22k", "GPIO23", "GND"),
       "R5": ("10k|4k7", "GPIO19", "LINK_BROWN"), "R6": ("10k|none", "+3V3", "LINK_BROWN"),
       "R7": ("10k opt", "+3V3", "EN")}
RES_Y = {"R7": 50.8, "R1": 71.12, "R2": 81.28, "R3": 96.52, "R4": 106.68, "R5": 121.92, "R6": 132.08}
PADS = {"J1": ("RED", "GND"), "J2": ("BLUE", "LINK_BLUE"), "J3": ("GREEN", "LINK_GREEN"), "J4": ("BROWN", "LINK_BROWN"),
        "J5": ("5V IN", "+5V"), "J6": ("GND IN", "GND")}
PAD_Y = {"J2": 71.12, "J3": 96.52, "J4": 121.92, "J1": 147.32, "J5": 160.02, "J6": 170.18}
NOTES = [(165.1, 25.4, "FIT PER SIDE:     PRINTER    GAME BOY"),
         (165.1, 29.21, "R1 blue series      10k        22k"),
         (165.1, 33.02, "R2 blue to GND      empty      47k"),
         (165.1, 36.83, "R3 green series     10k        15k"),
         (165.1, 40.64, "R4 green to GND     empty      22k"),
         (165.1, 44.45, "R5 brown series     10k        4k7"),
         (165.1, 48.26, "R6 brown to 3V3     10k        EMPTY (Game Boy line is 5 V: never fit R6 there)"),
         (165.1, 52.07, "R7 EN to 3V3        10k optional on both"),
         (25.4, 25.4, "Game Boy link cable carrier for a NodeMCU-32S. One board, two roles: see the table.")]

def pin_at(symbol, number):
    pin = next(pin for pin in symbol.definition.pins if pin.number == number)
    return symbol.position + pin.position

def wire(a, b):
    w = SchematicLine()
    w.type = SchematicLineType.SLT_WIRE
    w.start, w.end = a, b
    return w

def label(at, name, spin):
    lab = LocalLabel()
    lab.position = at
    lab.text.value = name
    lab.spin_style = spin
    return lab

def stub(at, dx, name):
    end = Vector2.from_xy(at.x + dx, at.y)
    return [wire(at, end), label(end, name, SLSS_LEFT if dx < 0 else SLSS_RIGHT)]

with kicad_sch.edit(SCH) as s:
    placed = {sym.reference: sym for sym in s.get_symbols()}
    fresh = not placed
    def put(ref, lib, x, y):
        if ref not in placed:
            placed[ref] = s.place_symbol_from_library(lib, P(x, y), reference=ref)
        return placed[ref]
    put("U1", "parts:NodeMCU-32S", 76.2, 101.6)
    for ref, y in RES_Y.items():
        put(ref, "parts:R", 190.5, y)
    for ref, y in PAD_Y.items():
        put(ref, "parts:WirePad", 236.22, y)
    put("H1", "parts:Hole", 190.5, 160.02)
    put("H2", "parts:Hole", 203.2, 160.02)
    if fresh:
        mm5 = 5080000
        items = []
        u = placed["U1"]
        for pin in u.definition.pins:
            at = pin_at(u, pin.number)
            left = int(pin.number) <= 19
            if pin.number in U1:
                items += stub(at, -mm5 if left else mm5, U1[pin.number])
            else:
                nc = NoConnectMarker()
                nc.position = at
                items.append(nc)
        for ref, (_, n1, n2) in RES.items():
            items += stub(pin_at(placed[ref], "1"), -mm5, n1) + stub(pin_at(placed[ref], "2"), mm5, n2)
        for ref, (_, net) in PADS.items():
            items += stub(pin_at(placed[ref], "1"), -mm5, net)
        for x, y, words in NOTES:
            t = SchematicText()
            t.text.position = P(x, y)
            t.text.value = words
            items.append(t)
        s.create_items(*items) if False else s.create_items(items)
        changed = []
        for ref, (value, *_ ) in list(RES.items()) + [(r, (v,)) for r, (v, _) in PADS.items()]:
            sym = placed[ref]
            sym.value = value
            changed.append(sym)
        s.update_items(changed)
print("schematic written")
