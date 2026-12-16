"""Writes the project's own symbol and footprint libraries (no KiCad install needed). Run: python3 scripts/make_libs.py"""
import os
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEFT = ['3V3', 'EN', 'IO36', 'IO39', 'IO34', 'IO35', 'IO32', 'IO33', 'IO25', 'IO26', 'IO27', 'IO14', 'IO12', 'GND', 'IO13', 'IO9', 'IO10', 'IO11', '5V']
RIGHT = ['GND', 'IO23', 'IO22', 'TX0', 'RX0', 'IO21', 'GND', 'IO19', 'IO18', 'IO5', 'IO17', 'IO16', 'IO4', 'IO0', 'IO2', 'IO15', 'IO8', 'IO7', 'IO6']
FONT = '(effects (font (size 1.27 1.27)))'
HIDE = '(effects (font (size 1.27 1.27)) (hide yes))'

def props(ref, value, fp, descr, ry, vy):
    return (f'    (property "Reference" "{ref}" (at 0 {ry} 0) {FONT})\n'
            f'    (property "Value" "{value}" (at 0 {vy} 0) {FONT})\n'
            f'    (property "Footprint" "{fp}" (at 0 0 0) {HIDE})\n'
            f'    (property "Datasheet" "" (at 0 0 0) {HIDE})\n'
            f'    (property "Description" "{descr}" (at 0 0 0) {HIDE})\n')

def pin(num, name, x, y, ang):
    return (f'      (pin passive line (at {x} {y} {ang}) (length 2.54)\n'
            f'        (name "{name}" {FONT}) (number "{num}" {FONT}))\n')

def rect(x0, y0, x1, y1):
    return f'      (rectangle (start {x0} {y0}) (end {x1} {y1}) (stroke (width 0.254) (type default)) (fill (type background)))\n'

def symbol(name, ref, fp, descr, body, pins, ry, vy, names=True):
    hide = '' if names else ' (pin_numbers (hide yes)) (pin_names (offset 0) (hide yes))'
    s = f'  (symbol "{name}"{hide} (exclude_from_sim no) (in_bom yes) (on_board yes)\n' + props(ref, name, fp, descr, ry, vy)
    s += f'    (symbol "{name}_0_1"\n{body}    )\n    (symbol "{name}_1_1"\n{pins}    )\n    (embedded_fonts no)\n  )\n'
    return s

u_pins = ''.join(pin(i + 1, n, -12.7, round(22.86 - 2.54 * i, 2), 0) for i, n in enumerate(LEFT))
u_pins += ''.join(pin(i + 20, n, 12.7, round(22.86 - 2.54 * i, 2), 180) for i, n in enumerate(RIGHT))
lib = '(kicad_symbol_lib (version 20241209) (generator "make_libs") (generator_version "9.0")\n'
lib += symbol('NodeMCU-32S', 'U', 'parts:NodeMCU-32S_Rows22.86mm', 'NodeMCU-32S ESP32 dev board, 38 pins, rows 22.86 mm apart. Pins 1-19 left row, 20-38 right row, both counted from the antenna end.',
              rect(-10.16, 25.4, 10.16, -25.4), u_pins, 27.94, -27.94)
lib += symbol('R', 'R', 'parts:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal', 'Resistor, axial 1/4 W through-hole',
              rect(-2.54, 1.016, 2.54, -1.016), pin(1, '1', -5.08, 0, 0) + pin(2, '2', 5.08, 0, 180), 2.54, -2.54, names=False)
lib += symbol('WirePad', 'J', 'parts:WirePad_D2.4mm_Drill1.2mm', 'Solder pad for one wire',
              rect(-2.54, 1.27, 2.54, -1.27), pin(1, '1', -5.08, 0, 0), 2.54, -2.54, names=False)
lib += symbol('Hole', 'H', 'parts:Hole_NPTH_2.6mm', 'Plain hole for a zip tie (cable strain relief)',
              '      (circle (center 0 0) (radius 1.27) (stroke (width 0.254) (type default)) (fill (type none)))\n', '', 2.54, -2.54, names=False)
lib += ')\n'
open(os.path.join(HERE, 'parts.kicad_sym'), 'w').write(lib)

def fp_head(name, descr, ref_at, attr='through_hole'):
    return (f'(footprint "{name}" (version 20241229) (generator "make_libs") (generator_version "9.0") (layer "F.Cu")\n'
            f'  (descr "{descr}")\n'
            f'  (property "Reference" "REF**" (at {ref_at[0]} {ref_at[1]} 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))\n'
            f'  (property "Value" "{name}" (at {ref_at[0]} {ref_at[1]} 0) (layer "F.Fab") (hide yes) (effects (font (size 1 1) (thickness 0.15))))\n'
            f'  (attr {attr})\n')

def line(x0, y0, x1, y1, layer, w):
    return f'  (fp_line (start {x0} {y0}) (end {x1} {y1}) (stroke (width {w}) (type solid)) (layer "{layer}"))\n'

def box(x0, y0, x1, y1, layer, w):
    return f'  (fp_rect (start {x0} {y0}) (end {x1} {y1}) (stroke (width {w}) (type solid)) (fill no) (layer "{layer}"))\n'

def circ(x, y, r, layer, w):
    return f'  (fp_circle (center {x} {y}) (end {round(x + r, 3)} {y}) (stroke (width {w}) (type solid)) (fill no) (layer "{layer}"))\n'

def pad(num, shape, x, y, size, drill, kind='thru_hole'):
    layers = '"*.Cu" "*.Mask"'
    n = f'"{num}"'
    return f'  (pad {n} {kind} {shape} (at {x} {y}) (size {size} {size}) (drill {drill}) (layers {layers}))\n'

# dev board: origin at pin 1 (left row, antenna end). Board body 25.9 x 48.4 centred on the pins.
f = fp_head('NodeMCU-32S_Rows22.86mm', 'NodeMCU-32S ESP32 dev board: 2 x 19 pins at 2.54 mm, rows 22.86 mm apart. Pin 1 = left row at the antenna end (3V3); pin 20 = right row at the antenna end (GND).', (11.43, -2.6))
for i in range(19):
    f += pad(i + 1, 'rect' if i == 0 else 'circle', 0, round(2.54 * i, 2), 1.6, 1.0)
    f += pad(i + 20, 'circle', 22.86, round(2.54 * i, 2), 1.6, 1.0)
f += box(-1.52, -1.34, 24.38, 47.06, 'F.Fab', 0.1)
f += box(-1.1, -1.1, 1.1, 46.82, 'F.CrtYd', 0.05) + box(21.76, -1.1, 23.96, 46.82, 'F.CrtYd', 0.05)
f += ')\n'
open(os.path.join(HERE, 'parts.pretty', 'NodeMCU-32S_Rows22.86mm.kicad_mod'), 'w').write(f)

# axial resistor, same land pattern as KiCad's R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal; reference inside the body
f = fp_head('R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal', 'Resistor, axial, DIN0207, 6.3 x 2.5 mm body, 10.16 mm pitch, horizontal', (5.08, 0))
f += pad(1, 'circle', 0, 0, 1.6, 0.8) + pad(2, 'oval', 10.16, 0, 1.6, 0.8)
f += box(1.81, -1.37, 8.35, 1.37, 'F.SilkS', 0.12) + line(1.04, 0, 1.81, 0, 'F.SilkS', 0.12) + line(9.12, 0, 8.35, 0, 'F.SilkS', 0.12)
f += box(1.93, -1.25, 8.23, 1.25, 'F.Fab', 0.1) + line(0, 0, 1.93, 0, 'F.Fab', 0.1) + line(10.16, 0, 8.23, 0, 'F.Fab', 0.1)
f += box(-1.05, -1.5, 11.21, 1.5, 'F.CrtYd', 0.05)
f += ')\n'
open(os.path.join(HERE, 'parts.pretty', 'R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal.kicad_mod'), 'w').write(f)

f = fp_head('WirePad_D2.4mm_Drill1.2mm', 'Solder pad for one wire: 1.2 mm hole, 2.4 mm pad', (0, -2.2))
f += pad(1, 'circle', 0, 0, 2.4, 1.2) + circ(0, 0, 1.45, 'F.CrtYd', 0.05) + circ(0, 0, 1.2, 'F.Fab', 0.1) + ')\n'
open(os.path.join(HERE, 'parts.pretty', 'WirePad_D2.4mm_Drill1.2mm.kicad_mod'), 'w').write(f)

f = fp_head('Hole_NPTH_2.6mm', 'Plain unplated 2.6 mm hole for a zip tie', (0, -2.4), attr='exclude_from_pos_files exclude_from_bom')
f += '  (pad "" np_thru_hole circle (at 0 0) (size 2.6 2.6) (drill 2.6) (layers "*.Cu" "*.Mask"))\n'
f += circ(0, 0, 1.55, 'F.CrtYd', 0.05) + circ(0, 0, 1.3, 'F.Fab', 0.1) + ')\n'
open(os.path.join(HERE, 'parts.pretty', 'Hole_NPTH_2.6mm.kicad_mod'), 'w').write(f)

open(os.path.join(HERE, 'sym-lib-table'), 'w').write('(sym_lib_table\n  (version 7)\n  (lib (name "parts")(type "KiCad")(uri "${KIPRJMOD}/parts.kicad_sym")(options "")(descr ""))\n)\n')
open(os.path.join(HERE, 'fp-lib-table'), 'w').write('(fp_lib_table\n  (version 7)\n  (lib (name "parts")(type "KiCad")(uri "${KIPRJMOD}/parts.pretty")(options "")(descr ""))\n)\n')
print('libraries written')
