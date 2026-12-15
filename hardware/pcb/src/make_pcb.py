"""Builds gripper_pcb.kicad_pcb: placement, hand routing, GND pours, stitching vias, silkscreen.
Board-local coordinates in mm, origin = top-left board corner, +y down."""
import os, sys, math, pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_sch import PARTS, UID
from sexp import parse

def netlist_map(path):
    """(ref, pad) -> net name, from the netlist kicad-cli exported from the schematic."""
    t = parse(open(path).read())
    out = {}
    for n in [c for c in t if isinstance(c, list) and c[0] == 'nets'][0][1:]:
        name = [c for c in n if c[0] == 'name'][0][1].strip('"')
        for c in n:
            if c[0] == 'node':
                out[(c[1][1].strip('"'), c[2][1].strip('"'))] = name
    return out
NETMAP = netlist_map(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'build', 'gripper_pcb.net'))

PRJ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'kicad')
FPDIR = '/usr/share/kicad/footprints'
OX, OY = 50.0, 50.0
W, H = 94.0, 60.0
mm = pcbnew.FromMM
def P(x, y): return pcbnew.VECTOR2I(mm(x + OX), mm(y + OY))
F, B = pcbnew.F_Cu, pcbnew.B_Cu

# ref: (x, y, rotation) of footprint origin (pad 1)
PLACE = {
    'U1': (3.5, 42.0, 90),      # Pico: USB at left edge, pins 1-20 on the lower row, 21-40 upper row
    'U2': (60.0, 9.5, 90),      # INA219 socket, pins 1..6 left->right; STEMMA QT breakout plugs in body-down (toward C1)
    'J1': (88.0, 22.0, 90),     # screw terminal, wire entry faces the right edge; pad 1 = +
    'J2': (72.70, 55.0, 270),   # servo header: pin1 GND (right) .. pin4 FB (left)
    'C1': (70.16, 42.0, 0),     # + pad sits on the VSERVO trace
    'R1': (61.0, 57.5, 180),
    'R2': (47.5, 57.5, 90),
    'C2': (36.5, 57.5, 90),
    'SW1': (39.0, 47.5, 0),
    'R5': (33.0, 46.5, 270),
    'D2': (33.0, 54.12, 90),
    'R4': (79.0, 4.0, 180),
    'D1': (55.0, 4.0, 0),
    'H1': (4.0, 4.0, 0), 'H2': (4.0, 56.0, 0), 'H3': (90.0, 4.0, 0), 'H4': (90.0, 56.0, 0),
}

REFPOS = {'R4': (74.0, 1.7), 'R1': (55.9, 55.4), 'D2': (30.2, 55.6), 'R5': (30.4, 46.5), 'R2': (49.9, 54.9), 'C2': (38.9, 55.0)}
SIG_W, PWR_W = 0.3, 2.0
# net, layer, width, polyline
ROUTES = [
    ('VIN',        F, PWR_W, [(88.0, 22.0), (79.0, 22.0), (79.0, 9.5), (72.70, 9.5)]),
    ('VSERVO',     F, PWR_W, [(70.16, 9.5), (70.16, 42.0), (70.16, 55.0)]),
    ('GND',        B, PWR_W, [(72.70, 55.0), (75.16, 52.54), (75.16, 42.0), (84.0, 33.16), (84.0, 16.92), (88.0, 16.92)]),
    ('VIN',        F, 0.5,   [(79.0, 9.5), (79.0, 4.0)]),
    ('PWR_LED_A',  F, SIG_W, [(68.84, 4.0), (57.54, 4.0)]),
    ('+3V3',       B, 0.5,   [(13.66, 24.22), (13.66, 17.0), (56.0, 17.0), (60.0, 13.0), (60.0, 9.5)]),
    ('I2C_SCL',    F, SIG_W, [(49.22, 24.22), (49.22, 15.0), (63.0, 15.0), (65.08, 12.92), (65.08, 9.5)]),
    ('I2C_SDA',    F, SIG_W, [(51.76, 24.22), (51.76, 19.0), (65.5, 19.0), (67.62, 16.88), (67.62, 9.5)]),
    ('SERVO_PWM',  F, SIG_W, [(51.76, 42.0), (51.76, 43.74), (53.52, 45.5), (64.0, 45.5), (67.62, 49.12), (67.62, 55.0)]),
    ('ABORT_N',    F, SIG_W, [(49.22, 42.0), (49.22, 43.78), (45.5, 47.5), (39.0, 47.5)]),
    ('LED_STATUS', F, SIG_W, [(44.14, 42.0), (42.6, 43.54), (33.0, 43.54), (33.0, 46.5)]),
    ('LED_STATUS_A', F, SIG_W, [(33.0, 49.04), (33.0, 51.58)]),
    ('FB_RAW',     F, SIG_W, [(65.08, 55.0), (62.58, 57.5), (61.0, 57.5)]),
    ('FB_ADC',     F, 0.25,  [(50.84, 57.5), (47.5, 57.5), (36.5, 57.5), (27.63, 57.5), (27.63, 25.49), (26.36, 24.22)]),
]

SILK = [  # text, x, y, size, angle
    ('GRIPPER CARRIER  rev B', 30.0, 7.0, 1.5, 0),
    ('Pico on 2x 1x20 female sockets, USB this side', 28.0, 11.0, 1.0, 0),
    ('INA219 BREAKOUT', 67.0, 22.5, 1.0, 0),
    ('breakout body over this area', 67.0, 25.0, 0.8, 0),
    ('+', 81.0, 22.0, 1.5, 0),
    ('GND', 80.7, 16.9, 0.8, 0),
    ('SERVO 5-6V IN', 87.0, 28.0, 0.9, 0),
    ('FB SIG V+ GND', 68.9, 58.6, 0.8, 0),
    ('SERVO #1450', 68.9, 51.9, 0.8, 0),
    ('ABORT', 42.25, 54.9, 0.8, 0),
    ('STATUS', 29.9, 50.6, 0.8, 90),
    ('SERVO PWR', 48.5, 4.0, 0.8, 0),
]

def load_fp(fpid):
    lib, name = fpid.split(':')
    path = os.path.join(PRJ, 'gripper.pretty') if lib == 'gripper' else os.path.join(FPDIR, lib + '.pretty')
    fp = pcbnew.FootprintLoad(path, name)
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    return fp

def netname(n): return n if n == 'GND' else '/' + n

def text(board, s, x, y, size, angle=0, layer=pcbnew.F_SilkS):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s); t.SetPosition(P(x, y)); t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size))); t.SetTextThickness(mm(max(0.1, size * 0.15)))
    t.SetTextAngleDegrees(angle)
    board.Add(t)

def seg_dist(p, a, b):
    ax, ay = a; bx, by = b; px, py = p
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))

def build():
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(2)
    ds = board.GetDesignSettings()
    ds.m_MinClearance = mm(0.2); ds.m_TrackMinWidth = mm(0.2)
    ds.m_ViasMinSize = mm(0.6); ds.m_MinThroughDrill = mm(0.3); ds.m_CopperEdgeClearance = mm(0.4)
    ds.m_HoleToHoleMin = mm(0.25)
    nc = ds.m_NetSettings.GetDefaultNetclass()
    nc.SetClearance(mm(0.2)); nc.SetTrackWidth(mm(0.3)); nc.SetViaDiameter(mm(0.7)); nc.SetViaDrill(mm(0.35))

    nets = {}
    def net(name, raw=False):
        if not raw: name = netname(name)
        if name not in nets:
            n = pcbnew.NETINFO_ITEM(board, name); board.Add(n); nets[name] = n
        return nets[name]

    pads_xy = []   # (x, y, radius, netname) board-local
    for ref, lid, val, fpid, _pos, pinnets, dnp in PARTS:
        if ref.startswith('#'): continue
        fp = load_fp(fpid)
        fp.SetReference(ref); fp.SetValue(val)
        fp.SetPath(pcbnew.KIID_PATH('/' + UID(ref)))
        x, y, rot = PLACE[ref]
        fp.SetPosition(P(x, y)); fp.SetOrientationDegrees(rot)
        if dnp: fp.SetDNP(True)
        board.Add(fp)
        for pad in fp.Pads():
            n = pinnets.get(pad.GetNumber())
            full = NETMAP.get((ref, pad.GetNumber()))
            if full:
                assert n is None or full == netname(n), (ref, pad.GetNumber(), full, n)
                pad.SetNet(net(full, raw=True))
            if (n in ('VIN', 'VSERVO', 'GND') and ref in ('J1', 'J2', 'C1', 'U2')) or (n == 'GND' and ref == 'U1'):
                pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
            q = pad.GetPosition(); s = pad.GetSize()
            pads_xy.append((pcbnew.ToMM(q.x) - OX, pcbnew.ToMM(q.y) - OY, pcbnew.ToMM(max(s.x, s.y)) / 2, n or ''))
        # small reference text, keep it readable
        fp.Reference().SetTextSize(pcbnew.VECTOR2I(mm(0.9), mm(0.9))); fp.Reference().SetTextThickness(mm(0.14))
        fp.Value().SetVisible(False)
        if ref.startswith('H'): fp.Reference().SetVisible(False)
        if ref in REFPOS: fp.Reference().SetPosition(P(*REFPOS[ref])); fp.Reference().SetTextAngleDegrees(0)

    # outline
    r = pcbnew.PCB_SHAPE(board); r.SetShape(pcbnew.SHAPE_T_RECT)
    r.SetStart(P(0, 0)); r.SetEnd(P(W, H)); r.SetLayer(pcbnew.Edge_Cuts); r.SetWidth(mm(0.1))
    board.Add(r)

    segs = []
    for n, layer, w, pts in ROUTES:
        for a, b in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(P(*a)); t.SetEnd(P(*b)); t.SetWidth(mm(w)); t.SetLayer(layer); t.SetNet(net(n))
            board.Add(t)
            segs.append((a, b, w, n))

    # GND pours, both layers
    for layer in (F, B):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer); z.SetNet(net('GND'))
        ol = z.Outline(); ol.NewOutline()
        for (x, y) in ((0.3, 0.3), (W - 0.3, 0.3), (W - 0.3, H - 0.3), (0.3, H - 0.3)):
            ol.Append(mm(x + OX), mm(y + OY))
        z.SetLocalClearance(mm(0.3)); z.SetMinThickness(mm(0.25))
        z.SetThermalReliefGap(mm(0.4)); z.SetThermalReliefSpokeWidth(mm(0.6))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        board.Add(z)

    # stitching vias on a grid wherever there is room on both layers
    holes = [(PLACE[h][0], PLACE[h][1]) for h in ('H1', 'H2', 'H3', 'H4')]
    vias = 0
    for gx in range(3, int(W) - 2, 5):
        for gy in range(3, int(H) - 2, 5):
            p = (gx + 0.5, gy + 0.5)
            if min(p[0], p[1], W - p[0], H - p[1]) < 2.0: continue
            if any(math.hypot(p[0] - hx, p[1] - hy) < 4.5 for hx, hy in holes): continue
            if any(math.hypot(p[0] - px, p[1] - py) < pr + 0.35 + 1.2 for px, py, pr, _ in pads_xy): continue
            if any(seg_dist(p, a, b) < w / 2 + 0.35 + 1.2 for a, b, w, _ in segs): continue
            v = pcbnew.PCB_VIA(board); v.SetPosition(P(*p)); v.SetWidth(mm(0.7)); v.SetDrill(mm(0.35)); v.SetNet(net('GND'))
            board.Add(v); vias += 1

    # silkscreen
    for s, x, y, size, ang in SILK:
        if size > 0: text(board, s, x, y, size, ang)
    # INA219 breakout outline (it sits on the socket and overhangs this area)
    rect = pcbnew.PCB_SHAPE(board); rect.SetShape(pcbnew.SHAPE_T_RECT)
    rect.SetStart(P(56.0, 7.6)); rect.SetEnd(P(78.0, 29.8)); rect.SetLayer(pcbnew.F_SilkS); rect.SetWidth(mm(0.12))
    board.Add(rect)
    for i, lbl in enumerate(['VCC', 'GND', 'SCL', 'SDA', 'V-', 'V+']):
        text(board, lbl, 60.0 + i * 2.54, 6.4, 0.8, 90)

    out = os.path.join(PRJ, 'gripper_pcb.kicad_pcb')
    board.Save(out)
    board = pcbnew.LoadBoard(out)          # reload so the board is attached to the project before filling
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(out)
    print('saved', out, 'stitching vias:', vias)

if __name__ == '__main__':
    build()
