"""Positions shared by the printed parts (make_parts.py) and the website scene (tools/build_scene.py).

Frame (mm): x along the box from the inside face of the feedthrough wall, y across (0 to 138.5),
z up from the inside floor. Board coordinates are KiCad's (x right, y down, from the board's top-left).
"""

# ---------------- box (Hammond drawing) ----------------
IN_L, IN_W, IN_D = 214.5, 138.5, 49.5      # inside length, width, depth (to the lid's underside)
WALL = 4.0                                  # (222.5 - 214.5) / 2, outside to inside
LID_TOP = 52.0                              # lid top (vendor model: lid seat at 47, 5 mm lid)
# LED, I2C, BIAS, STD, FAST; 22 mm pitch. Row centred 4 mm off the box centre line, away from the
# box-mounting column in the feedthrough-end corner (Hammond STEP: the column reaches y = 119.5 at z = 22)
FEED_Y = [21.25, 43.25, 65.25, 87.25, 109.25]
FEED_Z = 22.0                               # 25 mm above the outside base, ~3 mm floor

# ---------------- boards ----------------
T_PCB = 1.51            # board thickness in the KiCad STEP exports
MATED = 5.97            # breakout front face to module back face (TFM + SFMC mated height)
SIPM_TOP = 0.72         # SiPM package above the module's front face (module.step)
SIPM_M = (13.05, 13.05) # SiPM centre, module coordinates (KiCad, y down)
MOD_OFF = (5.0, 5.0)    # module top-left on the breakout
MOD_H = [(23.55, 2.55), (2.65, 23.45)]          # module M2 holes = breakout H5/H6
BRK_W, BRK_H = 41.1, 36.1
BRK_HOLES = [(2.65, 2.65), (38.45, 2.65), (2.65, 33.45), (38.45, 33.45)]   # M3
BRK_SMA = [(14.55, 28.05), (10.55, 8.55), (36.25, 18.05)]   # J1 STD, J2 FAST, J3 BIAS jack axes (breakout.kicad_pcb)
SMA_BODY = 9.6          # jack face to the breakout's back face (132134, from breakout.step)
PLUG_NUT = 9.2          # SMA plug coupling nut across corners (5/16 in hex), plus margin
LED_AXIS_L = (13.375, 6.05)                     # LED centre, LED-board coordinates
LED_HOLES = [(3.05, 14.35), (13.55, 14.35)]     # M2
LED_TIP = 9.89                                  # LED dome above the board's back face (led_board.step)

# ---------------- layout ----------------
PLATE_T = 4.0
FOOT_T = 3.0
XB = 100.0                                      # breakout back face
Y_AX = 69.25                                    # optical axis on the box centre line
BOARD_Z0 = PLATE_T + FOOT_T                     # breakout edge (by = 0) rests on the cradle foot
Z_AX = BOARD_Z0 + SIPM_M[1] + MOD_OFF[1]        # 25.05
BRK_Y0 = Y_AX + SIPM_M[0] + MOD_OFF[0]          # y of breakout bx = 0 (y = BRK_Y0 - bx)
X_MODF = XB + T_PCB + MATED + T_PCB             # module front face
X_SIPM = X_MODF + SIPM_TOP                      # bare SiPM face
CUBE = 10.0
RAIL_X = (128.0, 198.0)
RAIL_W, RAIL_H = 10.0, 6.0
LED_TIP_X = 160.0                               # default carriage position
PIN_X = 140.0                                   # default pinhole slider position


def brk(bx, by):                                # breakout coordinates -> (y, z)
    return BRK_Y0 - bx, BOARD_Z0 + by


def mod(mx, my):                                # module coordinates -> (y, z)
    return brk(mx + MOD_OFF[0], my + MOD_OFF[1])


# check source: a disc standing on the rail, facing the crystal. SRC_GAP is crystal face to source face.
SRC_D, SRC_T = 25.4, 3.2                        # 1 in disc, 1/8 in thick (assumed: measure yours, set SRC_T)
SRC_GAP = 20.0                                  # default; the carriage gives about 10 to 60 mm
SRC_X = X_SIPM + CUBE + SRC_GAP                 # source face

LED_SLIDE = (124.0, 176.0)                      # LED tip travel on the rail
XLB = LED_TIP_X + LED_TIP                       # LED board back face


def led(lx, ly):                                # LED-board coordinates -> (y, z)
    return Y_AX + (lx - LED_AXIS_L[0]), Z_AX + (ly - LED_AXIS_L[1])


# Board placement for KiCad STEP exports: p = R @ (X - 100, Y, Z) + t, where STEP X = 100 + bx,
# STEP Y = -(100 + by), STEP Z = height above the board's back face.
BOARD_TF = {
    "breakout": (((0, 0, 1), (-1, 0, 0), (0, -1, 0)), (XB, BRK_Y0, BOARD_Z0 - 100)),
    "module": (((0, 0, 1), (-1, 0, 0), (0, -1, 0)), (XB + T_PCB + MATED, BRK_Y0 - MOD_OFF[0], BOARD_Z0 + MOD_OFF[1] - 100)),
    "led_board": (((0, 0, -1), (1, 0, 0), (0, -1, 0)), (XLB, Y_AX - LED_AXIS_L[0], Z_AX - 100 - LED_AXIS_L[1])),
}
