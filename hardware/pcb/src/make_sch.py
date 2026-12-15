"""Generates gripper_pcb.kicad_sch: every connected pin gets a short wire stub and a net label."""
import os, uuid
from sexp import parse, find_symbol_text, pins

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.join(HERE, '..', 'kicad')
SYMDIR = '/usr/share/kicad/symbols'
ROOT = 'a1b2c3d4-0000-4000-8000-000000000001'
U = lambda: str(uuid.uuid4())

LIBS = {
    'Device:R': (SYMDIR + '/Device.kicad_sym', 'R'),
    'Device:C': (SYMDIR + '/Device.kicad_sym', 'C'),
    'Device:C_Polarized': (SYMDIR + '/Device.kicad_sym', 'C_Polarized'),
    'Device:LED': (SYMDIR + '/Device.kicad_sym', 'LED'),
    'Switch:SW_Push': (SYMDIR + '/Switch.kicad_sym', 'SW_Push'),
    'Connector_Generic:Conn_01x04': (SYMDIR + '/Connector_Generic.kicad_sym', 'Conn_01x04'),
    'Connector:Screw_Terminal_01x02': (SYMDIR + '/Connector.kicad_sym', 'Screw_Terminal_01x02'),
    'Mechanical:MountingHole': (SYMDIR + '/Mechanical.kicad_sym', 'MountingHole'),
    'power:GND': (SYMDIR + '/power.kicad_sym', 'GND'),
    'power:PWR_FLAG': (SYMDIR + '/power.kicad_sym', 'PWR_FLAG'),
    'gripper:Pico_Socketed': (PRJ + '/gripper.kicad_sym', 'Pico_Socketed'),
    'gripper:INA219_Breakout': (PRJ + '/gripper.kicad_sym', 'INA219_Breakout'),
}

R_FP = 'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal'
R_VFP = 'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P2.54mm_Vertical'
import hashlib
def UID(ref):  # deterministic symbol UUID so the PCB can link footprints to symbols
    h = hashlib.md5(('gripper-' + ref).encode()).hexdigest()
    return '%s-%s-%s-%s-%s' % (h[:8], h[8:12], h[12:16], h[16:20], h[20:])
# ref, lib_id, value, footprint, (x, y), {pin: net}, dnp
PARTS = [
    ('U1', 'gripper:Pico_Socketed', 'Pico (on 2x 1x20 sockets)', 'gripper:RPi_Pico_Socket', (101.6, 104.14),
     {'3': 'GND', '8': 'GND', '13': 'GND', '18': 'GND', '23': 'GND', '28': 'GND', '33': 'GND', '38': 'GND',
      '36': '+3V3', '21': 'I2C_SDA', '22': 'I2C_SCL', '31': 'FB_ADC', '20': 'SERVO_PWM',
      '19': 'ABORT_N', '17': 'LED_STATUS'}, False),
    ('U2', 'gripper:INA219_Breakout', 'INA219 breakout, 0x40', 'Connector_PinSocket_2.54mm:PinSocket_1x06_P2.54mm_Vertical',
     (182.88, 63.5), {'1': '+3V3', '2': 'GND', '3': 'I2C_SCL', '4': 'I2C_SDA', '5': 'VSERVO', '6': 'VIN'}, False),
    ('J1', 'Connector:Screw_Terminal_01x02', 'Servo supply in 5-6 V', 'TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal',
     (251.46, 63.5), {'1': 'VIN', '2': 'GND'}, False),
    ('J2', 'Connector_Generic:Conn_01x04', 'Servo #1450: brn/red/org/wht', 'Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical',
     (254.0, 119.38), {'1': 'GND', '2': 'VSERVO', '3': 'SERVO_PWM', '4': 'FB_RAW'}, False),
    ('C1', 'Device:C_Polarized', '1000uF 16V', 'Capacitor_THT:CP_Radial_D10.0mm_P5.00mm', (220.98, 119.38), {'1': 'VSERVO', '2': 'GND'}, False),
    ('R1', 'Device:R', '1k (10k if divider)', R_FP, (182.88, 147.32), {'1': 'FB_RAW', '2': 'FB_ADC'}, False),
    ('R2', 'Device:R', '10k (DNP)', R_VFP, (203.2, 147.32), {'1': 'FB_ADC', '2': 'GND'}, True),
    ('C2', 'Device:C', '100nF (DNP)', 'Capacitor_THT:C_Disc_D3.0mm_W1.6mm_P2.50mm', (223.52, 147.32), {'1': 'FB_ADC', '2': 'GND'}, True),
    ('SW1', 'Switch:SW_Push', 'ABORT', 'Button_Switch_THT:SW_PUSH_6mm', (40.64, 160.02), {'1': 'ABORT_N', '2': 'GND'}, False),
    ('R5', 'Device:R', '330', R_VFP, (101.6, 154.94), {'1': 'LED_STATUS', '2': 'LED_STATUS_A'}, False),
    ('D2', 'Device:LED', 'STATUS green', 'LED_THT:LED_D3.0mm', (127.0, 154.94), {'2': 'LED_STATUS_A', '1': 'GND'}, False),
    ('R4', 'Device:R', '1k', R_FP, (220.98, 30.48), {'1': 'VIN', '2': 'PWR_LED_A'}, False),
    ('D1', 'Device:LED', 'SERVO PWR red', 'LED_THT:LED_D3.0mm', (246.38, 30.48), {'2': 'PWR_LED_A', '1': 'GND'}, False),
    ('H1', 'Mechanical:MountingHole', 'M3', 'MountingHole:MountingHole_3.2mm_M3', (30.48, 76.2), {}, False),
    ('H2', 'Mechanical:MountingHole', 'M3', 'MountingHole:MountingHole_3.2mm_M3', (40.64, 76.2), {}, False),
    ('H3', 'Mechanical:MountingHole', 'M3', 'MountingHole:MountingHole_3.2mm_M3', (50.8, 76.2), {}, False),
    ('H4', 'Mechanical:MountingHole', 'M3', 'MountingHole:MountingHole_3.2mm_M3', (60.96, 76.2), {}, False),
    ('#FLG01', 'power:PWR_FLAG', 'PWR_FLAG', '', (30.48, 30.48), {'1': 'GND'}, False),
    ('#FLG02', 'power:PWR_FLAG', 'PWR_FLAG', '', (45.72, 30.48), {'1': 'VIN'}, False),
    ('#FLG03', 'power:PWR_FLAG', 'PWR_FLAG', '', (60.96, 30.48), {'1': 'VSERVO'}, False),
]

NOTES = [
    ((20.32, 50.8), 'Servo supply (5-6 V) enters J1, goes through the INA219 shunt (VIN+ -> VIN-),\n'
                    'then to C1 and the servo. The Pico runs from USB only: VSYS/VBUS are not connected,\n'
                    'so the servo supply can never back-feed the Mac. All grounds are one net.'),
    ((88.9, 190.5), 'Feedback (white wire): FB_RAW -> R1 -> GP26/ADC0.\n'
                       'If the white wire exceeds 3.0 V: fit R1 = 10k and R2 = 10k,\n'
                       'set FEEDBACK_DIVIDER = 2 in firmware. C2 is an optional ADC filter.'),
    ((20.32, 142.24), 'Abort: GP14 to GND, internal pull-up (active low).\n'
                      'Status LED on GP13 is extra (onboard GP25 LED still works).'),
    ((160.02, 40.64), 'U2 is the Adafruit STEMMA QT INA219 in a 1x6 socket. Its header reads VIN+ VIN- SDA SCL GND VCC,\n'
                      'so it plugs in rotated 180 deg (body toward C1). Check before plugging in.\n'
                      'A0/A1 open -> 0x40. 0.1 ohm shunt -> +/-3.2 A.'),
]

def fmt(v): return ('%.4f' % v).rstrip('0').rstrip('.')

def main():
    out = []
    sym_cache = {}
    lib_texts = []
    for lid, (path, name) in LIBS.items():
        txt = find_symbol_text(open(path).read(), name)
        sym_cache[lid] = pins(parse(txt))
        lib_texts.append(txt.replace('(symbol "%s"' % name, '(symbol "%s"' % lid, 1))
    out.append('(kicad_sch (version 20230121) (generator eeschema)\n  (uuid %s)\n  (paper "A4")\n' % ROOT)
    out.append('  (title_block (title "Gripper carrier board") (date "2026-12-08") (rev "B")\n'
               '    (comment 1 "Pico + INA219 breakout + analog-feedback servo")\n'
               '    (comment 2 "DO NOT ORDER until the breadboard build (P1.1-P1.4) is proven")\n  )\n')
    out.append('  (lib_symbols\n' + '\n'.join('    ' + t.replace('\n', '\n  ') for t in lib_texts) + '\n  )\n')
    items = []
    pwr_n = [0]

    def wire(a, b):
        items.append('  (wire (pts (xy %s %s) (xy %s %s)) (stroke (width 0) (type default)) (uuid %s))\n'
                     % (fmt(a[0]), fmt(a[1]), fmt(b[0]), fmt(b[1]), U()))

    def label(net, p, d):
        ang = {(-1, 0): 180, (1, 0): 0, (0, -1): 90, (0, 1): 270}[d]
        just = 'left' if ang in (0, 90) else 'right'
        items.append('  (label "%s" (at %s %s %d) (fields_autoplaced) (effects (font (size 1.27 1.27)) (justify %s bottom)) (uuid %s))\n'
                     % (net, fmt(p[0]), fmt(p[1]), ang, just, U()))

    def gnd(p, d):
        pwr_n[0] += 1
        rot = {(0, 1): 0, (0, -1): 180, (1, 0): 90, (-1, 0): 270}[d]
        items.append(symbol_inst('#PWR%02d' % pwr_n[0], 'power:GND', 'GND', '', p, rot, {'1': None}, False, hide_ref=True))

    def symbol_inst(ref, lid, val, fp, pos, rot, pinmap, dnp, hide_ref=False):
        x, y = pos
        h = ' hide' if hide_ref else ''
        dy = 30.48 if lid == 'gripper:Pico_Socketed' else (12.7 if lid == 'gripper:INA219_Breakout' else 6.35)
        s = '  (symbol (lib_id "%s") (at %s %s %d) (unit 1) (in_bom %s) (on_board %s) (dnp %s)\n    (uuid %s)\n' % (
            lid, fmt(x), fmt(y), rot, 'no' if ref[0] in '#H' else 'yes', 'no' if ref.startswith('#') else 'yes', 'yes' if dnp else 'no', UID(ref))
        s += '    (property "Reference" "%s" (at %s %s 0) (effects (font (size 1.27 1.27))%s))\n' % (ref, fmt(x + 2.54), fmt(y - dy), h)
        s += '    (property "Value" "%s" (at %s %s 0) (effects (font (size 1.27 1.27))%s))\n' % (val, fmt(x + 2.54), fmt(y + dy if not lid.startswith('power:GND') else y + 3.81), ' hide' if lid == 'power:PWR_FLAG' else '')
        s += '    (property "Footprint" "%s" (at %s %s 0) (effects (font (size 1.27 1.27)) hide))\n' % (fp, fmt(x), fmt(y))
        s += '    (property "Datasheet" "" (at %s %s 0) (effects (font (size 1.27 1.27)) hide))\n' % (fmt(x), fmt(y))
        for p in sym_cache[lid]:
            s += '    (pin "%s" (uuid %s))\n' % (p[0], U())
        s += '    (instances (project "gripper_pcb" (path "/%s" (reference "%s") (unit 1))))\n  )\n' % (ROOT, ref)
        return s

    for ref, lid, val, fp, pos, nets, dnp in PARTS:
        items.append(symbol_inst(ref, lid, val, fp, pos, 0, nets, dnp))
        for num, px, py, ang, ptype in sym_cache[lid]:
            p = (pos[0] + px, pos[1] - py)        # lib is Y-up, schematic is Y-down
            net = nets.get(num)
            if net is None:
                items.append('  (no_connect (at %s %s) (uuid %s))\n' % (fmt(p[0]), fmt(p[1]), U()))
                continue
            d = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}[int(ang)]
            L = 5.08 if lid != 'power:PWR_FLAG' else 2.54
            e = (p[0] + d[0] * L, p[1] + d[1] * L)
            wire(p, e)
            if net == 'GND':
                gnd(e, d)
            else:
                label(net, e, d)
    for (x, y), t in NOTES:
        items.append('  (text "%s" (at %s %s 0) (effects (font (size 1.27 1.27)) (justify left bottom)) (uuid %s))\n'
                     % (t.replace('\n', '\\n'), fmt(x), fmt(y), U()))
    out += items
    out.append('  (sheet_instances (path "/" (page "1")))\n)\n')
    open(os.path.join(PRJ, 'gripper_pcb.kicad_sch'), 'w').write(''.join(out))
    print('schematic written,', len(PARTS), 'parts')

if __name__ == '__main__':
    main()
