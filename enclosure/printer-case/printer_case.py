"""Case for the printer-side ESP32 (NodeMCU-32S on wall USB power), stuck to the Game Boy Printer.

The BOTTOM of the base (z = 0) is the mounting face: one flat, featureless pad for foam tape or Velcro.
The lid is the opposite face and snaps on, so the case opens without peeling it off the printer.

Frame: x along the case, 0 = inside face of the USB end wall; y across, 0 = centre; z up from the pad.
Run:   DO_NOT_TRACK=1 cad run enclosure/printer-case/printer_case.py
Check: cad model dfm "$ID" --process printing --technology fdm --material petg   (base and lid_print)
"""
import build123d as bd
from cad import model

# ---- board: REUSED from enclosure/backpack_v4_params.py ------------------------------------------------
BOARD_L, BOARD_W, BOARD_H = 48.4, 25.9, 12.8   # BOARD_H: pin tips to the top of the tallest part
USB_OVERHANG = 1.6                             # connector past the board's end
PIN_ROW_OUT, PIN_ROW_IN, PIN_LEN = 12.7, 10.16, 8.5
USB_ABOVE_PIN_TIPS = BOARD_H - 1.6 - 0.25      # 10.95: connector centre (assumed in the backpack too)
BTN_FROM_USB_END, BTN_OFF, BTN_HOLE = 4.5, 8.0, (3.0, 5.0)
LED_FROM_USB_END, LED_SLOTS, LED_PITCH = 14.5, 5, 3.2
PLUG_W, PLUG_T = 13.0, 8.0                     # USB plug overmould (assumed in the backpack too)
PCB_T = 1.6

# ---- case: chosen here -----------------------------------------------------------------------------------
FLOOR, WALL, LID_T = 1.6, 2.0, 1.6
PIN_GAP = 1.5                                  # under the pin tips, for solder blobs
SIDE_LANE = 3.5                                # each side of the board, for wires soldered to the pins
HEADROOM = 2.6                                 # over the tallest part, for wires
BAY_L = 38.0                                   # slack bay beyond the board
PLAY = 0.3
CABLE_D = 4.0                                  # link cable jacket (ASSUMED: measure it)
CABLE_SLOT_W, CABLE_PINCH = 4.8, 3.7           # slot width; height left under the lid's tongue
TIE_POCKET = 6.0                               # between the wall and the fence: a zip tie on the cable sits here
FIT = 0.2                                      # lid skirt to wall

L_IN = PLAY + BOARD_L + PLAY + BAY_L           # 87.0
W_IN = BOARD_W + 2 * PLAY + 2 * SIDE_LANE      # 33.5
Z_PIN = FLOOR + PIN_GAP                        # pin tips
Z_PCB0 = Z_PIN + PIN_LEN                       # underside of the board
Z_PCB1 = Z_PCB0 + PCB_T
Z_STACK = Z_PIN + BOARD_H                      # top of the tallest part
Z_TOP = Z_STACK + HEADROOM                     # top of the walls = underside of the lid plate
L_OUT, W_OUT, H_OUT = L_IN + 2 * WALL, W_IN + 2 * WALL, Z_TOP + LID_T
X_BOARD0, X_BOARD1 = PLAY, PLAY + BOARD_L
X_BAY0 = X_BOARD1 + PLAY
Z_USB = Z_PIN + USB_ABOVE_PIN_TIPS
USB_W, USB_H = PLUG_W + 1.0, PLUG_T + 1.0      # opening for the plug's overmould
X_CABLE = L_IN - 9.0                           # link cable leaves through the +y side wall, at the bay
Z_CABLE0 = 7.0                                 # bottom of the cable slot
SKIRT_T, SKIRT_D = 1.5, 4.5
SNAP_X, SNAP_L, SNAP_Z = 30.0, 12.0, 2.5       # snap ridge: centre, length, depth below the wall top
RAIL_Y, RAIL_T = 6.5, 2.0
MIN, CEN = "MIN", "CENTER"


def _box(x0, x1, y0, y1, z0, z1):
    return bd.Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * bd.Box(x1 - x0, y1 - y0, z1 - z0)


def _shell_block(z0, z1, r=4.0):
    """Outer footprint with rounded vertical corners, from z0 to z1."""
    b = _box(-WALL, L_IN + WALL, -W_OUT / 2, W_OUT / 2, z0, z1)
    return bd.fillet(b.edges().filter_by(bd.Axis.Z), r)


def base_shape():
    wy = W_IN / 2
    body = _shell_block(0, Z_TOP)
    body = bd.chamfer(body.edges().group_by(bd.Axis.Z)[0], 0.6)          # eased edge round the pad
    cav = _box(0, L_IN, -wy, wy, FLOOR, Z_TOP + 1)
    cav = bd.fillet(cav.edges().filter_by(bd.Axis.Z), 2.0)
    body -= cav

    # board: two rails under it between the pin rows, end stops, side guides
    for s in (-1, 1):
        body += _box(3.0, X_BAY0 + 1.5, s * RAIL_Y - RAIL_T / 2, s * RAIL_Y + RAIL_T / 2, FLOOR, Z_PCB0)
        body += _box(X_BAY0, X_BAY0 + 1.5, s * RAIL_Y - RAIL_T / 2, s * RAIL_Y + RAIL_T / 2, FLOOR, Z_PCB1 + 1.3)
        edge = BOARD_W / 2 + PLAY
        for gx in (12.0, 38.0):                                           # guides: wires pass underneath
            prof = bd.Polygon((wy, Z_PCB0 - 3.6), (wy, Z_PCB1 + 0.6), (edge, Z_PCB1 + 0.6),
                              (edge, Z_PCB0 - 3.6 + (wy - edge)), align=None)
            g = bd.Plane(origin=(gx - 0.75, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)) * bd.extrude(prof, 1.5)
            body += g if s > 0 else bd.mirror(g, bd.Plane.XZ)
    body += _box(24.0, 26.0, -RAIL_Y, RAIL_Y, FLOOR, FLOOR + 6.0)         # web tying the rails together

    # USB: slot open to the top, so the board drops straight in
    body -= _box(-WALL - 1, 0.01, -USB_W / 2, USB_W / 2, Z_USB - USB_H / 2, Z_TOP + 1)

    # link cable: slot through the +y wall, and a fence inside; a zip tie on the cable sits between them
    fy1 = wy - TIE_POCKET
    body += _box(X_CABLE - 7, X_CABLE + 7, fy1 - 1.6, fy1, FLOOR, Z_PCB1 + 1.3)
    body -= _box(X_CABLE - CABLE_SLOT_W / 2, X_CABLE + CABLE_SLOT_W / 2, fy1 - 2.6, fy1 + 1, Z_CABLE0, Z_TOP + 1)
    body -= _box(X_CABLE - CABLE_SLOT_W / 2, X_CABLE + CABLE_SLOT_W / 2, wy - 0.01, wy + WALL + 1, Z_CABLE0, Z_TOP + 1)

    # snap grooves in the long walls, and a nail notch under the lid at the bay end
    for s in (-1, 1):
        groove = bd.Pos(SNAP_X, s * (wy - 0.25), Z_TOP - SNAP_Z) * bd.Rot(0, 90, 0) * bd.Cylinder(1.0, SNAP_L + 2)
        body -= groove
    body -= _box(L_IN + WALL - 1.2, L_IN + WALL + 1, -6, 6, Z_TOP - 1.5, Z_TOP + 1)
    body.label = "base"
    body.color = "#d8d4c8"
    return body


def lid_shape():
    """The lid as it sits on the base (plate from Z_TOP to H_OUT)."""
    wy = W_IN / 2
    lid = _shell_block(Z_TOP, H_OUT)
    lid = bd.chamfer(lid.edges().group_by(bd.Axis.Z)[-1], 0.8)
    ys = wy - FIT - SKIRT_T
    for s in (-1, 1):                                                     # skirts inside the long walls
        y0, y1 = sorted((s * ys, s * (ys + SKIRT_T)))
        lid += _box(5.0, L_IN - 20.0, y0, y1, Z_TOP - SKIRT_D, Z_TOP)
        ridge = bd.Pos(SNAP_X, s * (wy - FIT - 0.2), Z_TOP - SNAP_Z) * bd.Rot(0, 90, 0) * bd.Cylinder(0.9, SNAP_L)
        lid += ridge & _box(0, L_IN, min(s * (ys + 0.1), s * (wy + 1)), max(s * (ys + 0.1), s * (wy + 1)),
                            Z_TOP - SKIRT_D, Z_TOP)
    lid += _box(L_IN - FIT - SKIRT_T, L_IN - FIT, -9, 9, Z_TOP - SKIRT_D, Z_TOP)      # bay-end skirt
    lid += _box(FIT, FIT + SKIRT_T, USB_W / 2 + 1.5, wy - 3, Z_TOP - SKIRT_D, Z_TOP)  # USB-end stubs
    lid += _box(FIT, FIT + SKIRT_T, -wy + 3, -USB_W / 2 - 1.5, Z_TOP - SKIRT_D, Z_TOP)
    # tongue that closes the cable slot and pinches the jacket
    lid += _box(X_CABLE - CABLE_SLOT_W / 2 + 0.2, X_CABLE + CABLE_SLOT_W / 2 - 0.2, wy + 0.1, wy + WALL,
                Z_CABLE0 + CABLE_PINCH, Z_TOP)
    # post over the module's shield can: the board cannot lift more than 0.5 mm
    lid += bd.Pos(30.0, 0, (Z_STACK + 0.5 + Z_TOP) / 2) * bd.Cylinder(2.5, Z_TOP - Z_STACK - 0.5)
    # openings: LED / vent slots, BOOT and EN holes, vents over the bay
    led_x = X_BOARD0 + LED_FROM_USB_END
    for i in range(LED_SLOTS):
        x = led_x + (i - (LED_SLOTS - 1) / 2) * LED_PITCH
        lid -= _box(x - 0.7, x + 0.7, -9.0, 9.0, Z_TOP - 1, H_OUT + 1)
    for s in (-1, 1):
        bx = X_BOARD0 + BTN_FROM_USB_END
        lid -= _box(bx - BTN_HOLE[0] / 2, bx + BTN_HOLE[0] / 2, s * BTN_OFF - BTN_HOLE[1] / 2,
                    s * BTN_OFF + BTN_HOLE[1] / 2, Z_TOP - 1, H_OUT + 1)
    for i in range(4):
        x = X_BAY0 + 8.0 + i * LED_PITCH
        lid -= _box(x - 0.7, x + 0.7, -9.0, 5.0, Z_TOP - 1, H_OUT + 1)
    lid.label = "lid"
    lid.color = "#7a2e2e"
    return lid


def board_shape():
    """Stand-in for the dev board, for pictures and clearance only."""
    parts = [_box(X_BOARD0, X_BOARD1, -BOARD_W / 2, BOARD_W / 2, Z_PCB0, Z_PCB1)]
    for s in (-1, 1):
        parts.append(_box(X_BOARD0 + 0.2, X_BOARD1 - 0.2, s * PIN_ROW_IN, s * PIN_ROW_OUT, Z_PIN, Z_PCB0)
                     if s > 0 else _box(X_BOARD0 + 0.2, X_BOARD1 - 0.2, -PIN_ROW_OUT, -PIN_ROW_IN, Z_PIN, Z_PCB0))
    parts.append(_box(X_BOARD1 - 26, X_BOARD1 - 1, -8, 8, Z_PCB1, Z_STACK))                    # module
    parts.append(_box(X_BOARD0 - USB_OVERHANG, X_BOARD0 + 5, -4.5, 4.5, Z_PCB1, Z_USB + 1.6))  # USB socket
    b = parts[0]
    for p in parts[1:]:
        b += p
    b.label = "esp32_board"
    b.color = "#1f3d2b"
    return b


@model
def base():
    return base_shape()


@model
def lid():
    return lid_shape()


@model
def lid_print():
    """The lid as it prints: outside face down on the bed."""
    s = bd.Pos(0, 0, H_OUT) * bd.Rot(180, 0, 0) * lid_shape()
    s.label = "lid"
    s.color = "#7a2e2e"
    return s


@model
def case_closed():
    return bd.Compound(children=[base_shape(), lid_shape(), board_shape()], label="printer_case")


@model
def case_open():
    up = bd.Pos(0, 0, 30) * lid_shape()
    up.label = "lid"
    return bd.Compound(children=[base_shape(), up, board_shape()], label="printer_case_open")


@model
def base_loaded():
    return bd.Compound(children=[base_shape(), board_shape()], label="base_with_board")


if __name__ == "__main__":
    for m in (base, lid, lid_print, case_closed, case_open, base_loaded):
        m()
