"""Writes the project symbol library (Pico on sockets, INA219 breakout) and the Pico socket footprint."""
import os, uuid
OUT = os.path.join(os.path.dirname(__file__), '..', 'kicad')

PICO = {1:'GP0',2:'GP1',3:'GND',4:'GP2',5:'GP3',6:'GP4',7:'GP5',8:'GND',9:'GP6',10:'GP7',
        11:'GP8',12:'GP9',13:'GND',14:'GP10',15:'GP11',16:'GP12',17:'GP13',18:'GND',19:'GP14',20:'GP15',
        21:'GP16',22:'GP17',23:'GND',24:'GP18',25:'GP19',26:'GP20',27:'GP21',28:'GND',29:'GP22',30:'RUN',
        31:'GP26_ADC0',32:'GP27_ADC1',33:'AGND',34:'GP28_ADC2',35:'ADC_VREF',36:'3V3_OUT',37:'3V3_EN',
        38:'GND',39:'VSYS',40:'VBUS'}

def ptype(n, name):
    if name in ('GND', 'AGND'): return 'power_in'
    if name == '3V3_OUT': return 'power_out'
    if name in ('VSYS', 'VBUS', 'ADC_VREF'): return 'passive'
    if name in ('RUN', '3V3_EN'): return 'input'
    return 'bidirectional'

def pin(t, x, y, ang, name, num, length=5.08):
    return ('      (pin %s line (at %.2f %.2f %d) (length %.2f)\n'
            '        (name "%s" (effects (font (size 1.27 1.27))))\n'
            '        (number "%s" (effects (font (size 1.27 1.27))))\n      )\n') % (t, x, y, ang, length, name, num)

def props(ref, val, fp, desc, ry, vy):
    return ('    (property "Reference" "%s" (at 0 %.2f 0) (effects (font (size 1.27 1.27))))\n'
            '    (property "Value" "%s" (at 0 %.2f 0) (effects (font (size 1.27 1.27))))\n'
            '    (property "Footprint" "%s" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))\n'
            '    (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))\n'
            '    (property "ki_description" "%s" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))\n') % (ref, ry, val, vy, fp, desc)

def pico_symbol(name='Pico_Socketed'):
    s = '  (symbol "%s" (in_bom yes) (on_board yes)\n' % name
    s += props('U', 'Pico', 'gripper:RPi_Pico_Socket', 'Raspberry Pi Pico plugged into two 1x20 female sockets', 27.94, -27.94)
    s += '    (symbol "%s_0_1"\n      (rectangle (start -12.7 26.67) (end 12.7 -26.67) (stroke (width 0.254) (type default)) (fill (type background)))\n    )\n' % name
    s += '    (symbol "%s_1_1"\n' % name
    for n, nm in PICO.items():
        if n <= 20:
            s += pin(ptype(n, nm), -17.78, 24.13 - (n-1)*2.54, 0, nm, n)
        else:
            s += pin(ptype(n, nm), 17.78, 24.13 - (40-n)*2.54, 180, nm, n)
    s += '    )\n  )\n'
    return s

def ina_symbol(name='INA219_Breakout'):
    s = '  (symbol "%s" (in_bom yes) (on_board yes)\n' % name
    s += props('U', 'INA219_Breakout', 'Connector_PinSocket_2.54mm:PinSocket_1x06_P2.54mm_Vertical',
               'INA219 current sensor breakout (Adafruit #904 pin order) in a 1x6 female socket', 10.16, -10.16)
    s += '    (symbol "%s_0_1"\n      (rectangle (start -7.62 8.89) (end 7.62 -8.89) (stroke (width 0.254) (type default)) (fill (type background)))\n    )\n' % name
    s += '    (symbol "%s_1_1"\n' % name
    s += pin('power_in', -12.7, 5.08, 0, 'VCC', 1)
    s += pin('power_in', -12.7, 2.54, 0, 'GND', 2)
    s += pin('input', -12.7, -2.54, 0, 'SCL', 3)
    s += pin('bidirectional', -12.7, -5.08, 0, 'SDA', 4)
    s += pin('passive', 12.7, -2.54, 180, 'VIN-', 5)
    s += pin('passive', 12.7, 2.54, 180, 'VIN+', 6)
    s += '    )\n  )\n'
    return s

def pico_footprint():
    """Two 1x20 female sockets, 17.78 mm apart. Pin 1 top-left, USB end at top (y<0)."""
    u = lambda: str(uuid.uuid4())
    f = '(footprint "RPi_Pico_Socket" (version 20221018) (generator pcbnew) (layer "F.Cu")\n'
    f += '  (descr "Raspberry Pi Pico on two 1x20 2.54 mm female sockets (rows 17.78 mm apart)")\n  (attr through_hole)\n'
    f += '  (fp_text reference "REF**" (at 8.89 -4.5) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))\n'
    f += '  (fp_text value "Pico" (at 8.89 50) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))\n'
    # Pico outline 21 x 51 mm; pin 1 at (0,0); pins start 1.61 mm in from USB edge
    x0, y0, x1, y1 = 8.89 - 10.5, -1.61, 8.89 + 10.5, -1.61 + 51
    for lay, w in (('F.SilkS', 0.12), ('F.Fab', 0.1)):
        f += '  (fp_rect (start %.2f %.2f) (end %.2f %.2f) (stroke (width %.2f) (type solid)) (fill none) (layer "%s"))\n' % (x0, y0, x1, y1, w, lay)
    f += '  (fp_rect (start %.2f %.2f) (end %.2f %.2f) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))\n' % (x0-0.25, y0-0.25, x1+0.25, y1+0.25)
    # USB connector outline at the top edge
    f += '  (fp_rect (start 5.14 -2.9) (end 12.64 2.3) (stroke (width 0.12) (type solid)) (fill none) (layer "F.SilkS"))\n'
    f += '  (fp_text user "USB" (at 8.89 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))\n'
    for n in range(1, 41):
        if n <= 20: x, y = 0, (n-1)*2.54
        else: x, y = 17.78, (40-n)*2.54
        shape = 'rect' if n == 1 else 'oval'
        f += '  (pad "%d" thru_hole %s (at %.2f %.2f) (size 1.7 1.7) (drill 1.0) (layers "*.Cu" "*.Mask") (tstamp %s))\n' % (n, shape, x, y, u())
        lbl = PICO[n].replace('_ADC0','').replace('_OUT','')
        if n in (17, 19, 20, 21, 22, 31, 36):
            tx = x + 1.6 if n <= 20 else x - 1.6   # inside the Pico outline
            just = 'left' if n <= 20 else 'right'
            f += '  (fp_text user "%s" (at %.2f %.2f) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12)) (justify %s)))\n' % (lbl, tx, y, just)
    f += ')\n'
    return f

if __name__ == '__main__':
    with open(os.path.join(OUT, 'gripper.kicad_sym'), 'w') as fh:
        fh.write('(kicad_symbol_lib (version 20220914) (generator kicad_symbol_editor)\n')
        fh.write(pico_symbol()); fh.write(ina_symbol()); fh.write(')\n')
    with open(os.path.join(OUT, 'gripper.pretty', 'RPi_Pico_Socket.kicad_mod'), 'w') as fh:
        fh.write(pico_footprint())
    with open(os.path.join(OUT, 'sym-lib-table'), 'w') as fh:
        fh.write('(sym_lib_table\n  (lib (name "gripper")(type "KiCad")(uri "${KIPRJMOD}/gripper.kicad_sym")(options "")(descr "Project symbols"))\n)\n')
    with open(os.path.join(OUT, 'fp-lib-table'), 'w') as fh:
        fh.write('(fp_lib_table\n  (lib (name "gripper")(type "KiCad")(uri "${KIPRJMOD}/gripper.pretty")(options "")(descr "Project footprints"))\n)\n')
    print('lib written')
