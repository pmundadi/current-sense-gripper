# Tutorial-style breadboard wiring diagram (hand-built SVG)
W, H = 1420, 1100
P = 18
X0, BY = 120, 250
def X(c): return X0 + (c-1)*P
ROW = {}
for i, r in enumerate('abcde'): ROW[r] = BY + 80 + i*P
for i, r in enumerate('fghij'): ROW[r] = BY + 206 + i*P
TOP_GND, TOP_3V3 = BY + 20, BY + 38
BOT_SV, BOT_GND = BY + 318, BY + 336
BOARD_BOT = BY + 356
def h(c, r):
    y = {'tg': TOP_GND, 't3': TOP_3V3, 'bs': BOT_SV, 'bg': BOT_GND}.get(r, None)
    return (X(c), y if y is not None else ROW[r])
o = []
a = o.append
F = "font-family='Helvetica, Arial, sans-serif'"
def text(x, y, s, size=13, anchor='start', weight='normal', color='#111', rot=None):
    t = f" transform='rotate({rot} {x} {y})'" if rot is not None else ''
    a(f"<text x='{x:.1f}' y='{y:.1f}' font-size='{size}' text-anchor='{anchor}' font-weight='{weight}' fill='{color}' {F}{t}>{s}</text>")
def wire(pts, color, w=5, dash=None, ends=True, outline='#00000055'):
    d = 'M' + ' L'.join(f'{x:.1f},{y:.1f}' for x, y in pts)
    a(f"<path d='{d}' fill='none' stroke='{outline}' stroke-width='{w+2}' stroke-linecap='round' stroke-linejoin='round'/>")
    ds = f" stroke-dasharray='{dash}'" if dash else ''
    a(f"<path d='{d}' fill='none' stroke='{color}' stroke-width='{w}' stroke-linecap='round' stroke-linejoin='round'{ds}/>")
    if ends:
        for p in (pts[0], pts[-1]):
            a(f"<circle cx='{p[0]:.1f}' cy='{p[1]:.1f}' r='4.2' fill='{color}' stroke='#222' stroke-width='1.3'/>")
def curve(p0, p3, color, lift=0, w=5, c1=None, c2=None):
    # cubic jumper wire with end plugs
    x0, y0 = p0; x3, y3 = p3
    c1 = c1 or (x0 + (x3-x0)*0.25, y0 + (y3-y0)*0.25 - lift)
    c2 = c2 or (x0 + (x3-x0)*0.75, y0 + (y3-y0)*0.75 - lift)
    d = f"M{x0:.1f},{y0:.1f} C{c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f} {x3:.1f},{y3:.1f}"
    a(f"<path d='{d}' fill='none' stroke='#00000055' stroke-width='{w+2}' stroke-linecap='round'/>")
    a(f"<path d='{d}' fill='none' stroke='{color}' stroke-width='{w}' stroke-linecap='round'/>")
    for p in (p0, p3):
        a(f"<circle cx='{p[0]:.1f}' cy='{p[1]:.1f}' r='4.2' fill='{color}' stroke='#222' stroke-width='1.3'/>")

C_3V3, C_SV, C_GND = '#e53935', '#b71c1c', '#222222'
C_SDA, C_SCL, C_PWM, C_FB, C_ADC = '#1e63d6', '#f2c200', '#ff8c1a', '#f4f4f4', '#2e9e44'

a(f"<svg xmlns='http://www.w3.org/2000/svg' width='{W}' height='{H}' viewBox='0 0 {W} {H}'>")
a(f"<rect width='{W}' height='{H}' fill='#ffffff'/>")
text(40, 46, 'Current-sensing gripper: breadboard wiring (P1.1)', 24, weight='bold')
text(40, 72, 'Full-size 830-point breadboard. Pico straddles the center gap, USB to the left. Wire colors match the legend; match the INA219 by its printed pin names.', 13, color='#444')

# ---------------- breadboard ----------------
bx0, bx1 = X(1) - 30, X(63) + 30
a(f"<rect x='{bx0}' y='{BY}' width='{bx1-bx0}' height='{BOARD_BOT-BY}' rx='10' fill='#f3f1ea' stroke='#c9c4b5' stroke-width='2'/>")
a(f"<rect x='{bx0}' y='{ROW['e']+14}' width='{bx1-bx0}' height='{ROW['f']-ROW['e']-28}' fill='#e4e0d3'/>")
# rail lines
for y, col in [(TOP_GND-11, '#1e63d6'), (TOP_3V3+11, '#e53935'), (BOT_SV-11, '#e53935'), (BOT_GND+11, '#1e63d6')]:
    a(f"<line x1='{X(1)-6}' y1='{y}' x2='{X(63)+6}' y2='{y}' stroke='{col}' stroke-width='2'/>")
def holecol(c, y):
    a(f"<rect x='{X(c)-3.5}' y='{y-3.5}' width='7' height='7' rx='1.5' fill='#3d3a33'/>")
for c in range(1, 64):
    for r in 'abcdefghij': holecol(c, ROW[r])
    if c % 6 != 0:
        for y in (TOP_GND, TOP_3V3, BOT_SV, BOT_GND): holecol(c, y)
for c in (1, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60):
    text(X(c), ROW['a']-10, str(c), 9, 'middle', color='#8a8473')
    text(X(c), ROW['j']+19, str(c), 9, 'middle', color='#8a8473')
for r in 'abcdefghij':
    text(X(1)-18, ROW[r]+4, r, 10, 'middle', color='#8a8473'); text(X(63)+18, ROW[r]+4, r, 10, 'middle', color='#8a8473')
# rail labels
text(bx1+8, TOP_GND+4, 'GND', 12, weight='bold', color='#1e63d6')
text(bx1+8, TOP_3V3+4, '+3V3 (from Pico)', 12, weight='bold', color='#e53935')
text(bx1+8, BOT_SV+4, 'SERVO V+', 12, weight='bold', color='#b71c1c')
text(bx1+8, BOT_SV+18, '(after shunt)', 10, color='#b71c1c')
text(bx1+8, BOT_GND+14, 'GND', 12, weight='bold', color='#1e63d6')
text(bx0-6, TOP_GND+4, '−', 16, 'end', 'bold', '#1e63d6'); text(bx0-6, TOP_3V3+4, '+', 16, 'end', 'bold', '#e53935')
text(bx0-6, BOT_SV+4, '+', 16, 'end', 'bold', '#e53935'); text(bx0-6, BOT_GND+4, '−', 16, 'end', 'bold', '#1e63d6')

# ---------------- Pico (cols 8-27, rows c and h) ----------------
PC0, PC1 = 8, 27
names = {1:'GP0',2:'GP1',3:'GND',4:'GP2',5:'GP3',6:'GP4',7:'GP5',8:'GND',9:'GP6',10:'GP7',11:'GP8',12:'GP9',13:'GND',14:'GP10',15:'GP11',16:'GP12',17:'GP13',18:'GND',19:'GP14',20:'GP15',
         21:'GP16',22:'GP17',23:'GND',24:'GP18',25:'GP19',26:'GP20',27:'GP21',28:'GND',29:'GP22',30:'RUN',31:'GP26',32:'GP27',33:'AGND',34:'GP28',35:'VREF',36:'3V3',37:'3V3_EN',38:'GND',39:'VSYS',40:'VBUS'}
def top_pin(c): return 40 - (c - PC0)
def bot_pin(c): return 1 + (c - PC0)
used = {36, 38, 33, 31, 22, 21, 20, 19}
px0, px1 = X(PC0) - 13, X(PC1) + 13
py0, py1 = ROW['c'] - 12, ROW['h'] + 12
a(f"<rect x='{px0}' y='{py0}' width='{px1-px0}' height='{py1-py0}' rx='5' fill='#1d7a3a' stroke='#0f4d22' stroke-width='2'/>")
# USB connector + cable stub
uy = (py0 + py1) / 2
a(f"<rect x='{px0-22}' y='{uy-15}' width='30' height='30' rx='3' fill='#b8bcc2' stroke='#666' stroke-width='1.5'/>")
a(f"<path d='M{px0-22},{uy} L{X(4)},{uy}' stroke='#555' stroke-width='12' stroke-linecap='round'/>")
text(X(4)-26, uy-16, 'USB → Mac', 11, 'start', 'bold', '#333')
a(f"<polygon points='{X(4)-10},{uy-9} {X(4)-24},{uy} {X(4)-10},{uy+9}' fill='#555'/>")
# RP2040 chip + label
a(f"<rect x='{X(16)}' y='{uy-22}' width='44' height='44' fill='#2b2b2b'/>")
text(X(21)+8, uy-4, 'Raspberry Pi', 13, 'start', 'bold', '#fff'); text(X(21)+8, uy+13, 'Pico', 13, 'start', 'bold', '#fff')
for c in range(PC0, PC1+1):
    for r, pin in (('c', top_pin(c)), ('h', bot_pin(c))):
        x, y = h(c, r)
        col = '#ffd54f' if pin in used else '#d9d9d9'
        a(f"<circle cx='{x}' cy='{y}' r='5' fill='{col}' stroke='#8a6d00' stroke-width='1'/>")
    tp, bp = top_pin(c), bot_pin(c)
    text(X(c)+4, ROW['c']+12, names[tp], 7.5, 'end', 'bold' if tp in used else 'normal', '#ffffff' if tp in used else '#bfe3c9', rot=-90)
    text(X(c)+4, ROW['h']-12, names[bp], 7.5, 'start', 'bold' if bp in used else 'normal', '#ffffff' if bp in used else '#bfe3c9', rot=-90)

# ---------------- INA219 (header row e, cols 29-34) ----------------
INA = {'VCC': 29, 'GND': 30, 'SCL': 31, 'SDA': 32, 'VIN−': 33, 'VIN+': 34}
ix0, ix1 = X(29) - 13, X(34) + 13
iy0, iy1 = ROW['e'] - 12, ROW['h'] + 8
a(f"<rect x='{ix0}' y='{iy0}' width='{ix1-ix0}' height='{iy1-iy0}' rx='4' fill='#5b3fa0' stroke='#36246a' stroke-width='2'/>")
a(f"<rect x='{X(30)}' y='{ROW['g']-2}' width='34' height='20' fill='#2a7fd4' stroke='#14467a'/>")  # screw terminal
a(f"<rect x='{X(32)+4}' y='{ROW['f']-14}' width='22' height='10' fill='#ddd'/>")  # shunt
text(X(32)+15, ROW['f']+8, 'R100', 7, 'middle', color='#fff')
text(X(29)-4, ROW['h']+2, 'INA219', 11, 'start', 'bold', '#fff')
for n, c in INA.items():
    x, y = h(c, 'e')
    a(f"<circle cx='{x}' cy='{y}' r='5' fill='#ffd54f' stroke='#8a6d00' stroke-width='1'/>")
    text(x+4, y+12, n, 8, 'end', 'bold', '#fff', rot=-90)

# ---------------- R1 (row b, cols 2 -> 6) ----------------
r1a, r1b = h(2, 'b'), h(6, 'b')
a(f"<line x1='{r1a[0]}' y1='{r1a[1]}' x2='{r1b[0]}' y2='{r1b[1]}' stroke='#888' stroke-width='2.5'/>")
rx = (r1a[0]+r1b[0])/2
a(f"<rect x='{rx-20}' y='{r1a[1]-7}' width='40' height='14' rx='6' fill='#e8c99b' stroke='#9b7b4a'/>")
for i, colr in enumerate(['#8b4513', '#111', '#e53935', '#c9a227']):  # brown black red gold = 1k
    a(f"<rect x='{rx-14+i*8}' y='{r1a[1]-7}' width='3.5' height='14' fill='{colr}'/>")
for p in (r1a, r1b): a(f"<circle cx='{p[0]}' cy='{p[1]}' r='3' fill='#888'/>")

# ---------------- wires: Pico power ----------------
curve(h(11+1, 'a'), h(11, 't3'), C_3V3)                  # 3V3(OUT) pin36 col12 -> 3V3 rail
curve(h(10, 'a'), h(9, 'tg'), C_GND)                     # GND pin38 col10 -> GND rail
curve(h(15, 'a'), h(14, 'tg'), C_GND)                    # AGND pin33 col15 -> GND rail
# INA power + I2C
curve(h(29, 'a'), h(28, 't3'), C_3V3)
curve(h(30, 'a'), h(31, 'tg'), C_GND)
curve(h(26, 'a'), h(31, 'c'), C_SCL, lift=-4)
curve(h(27, 'b'), h(32, 'd'), C_SDA, lift=-4)
# GP26 -> R1 (arc over the top of the board)
g0 = h(17, 'a'); g1 = h(6, 'a')
wire([g0, (g0[0], BY-26), (g1[0], BY-26), g1], C_ADC)
# VIN- -> SERVO V+ rail (around right side of INA)
v0 = h(33, 'b'); v1 = h(37, 'bs')
curve(v0, v1, C_SV, c1=(X(36.5), ROW['b']), c2=(X(37), ROW['h']))
# GND bridge top <-> bottom rails at col 62
wire([h(62, 'tg'), (X(62)+0, BY+60), (X(62), BOARD_BOT-30), h(62, 'bg')], C_GND)

# ---------------- supply (top right) ----------------
sx, sy = X(44), 120
a(f"<rect x='{sx-10}' y='{sy-40}' width='150' height='62' rx='6' fill='#2f2f2f' stroke='#111'/>")
a(f"<rect x='{sx-4}' y='{sy-6}' width='26' height='22' fill='#2a7fd4'/><rect x='{sx+30}' y='{sy-6}' width='26' height='22' fill='#2a7fd4'/>")
text(sx+9, sy-12, '+', 15, 'middle', 'bold', '#ff6b6b'); text(sx+43, sy-12, '−', 15, 'middle', 'bold', '#9ec5ff')
text(sx+66, sy-20, '5–6 V servo', 11, 'start', 'bold', '#fff'); text(sx+66, sy-6, 'supply / DC jack', 10, 'start', color='#ddd')
text(sx+66, sy+8, 'adapter (≥2 A)', 10, 'start', color='#ddd')
curve((sx+9, sy+10), h(34, 'a'), C_SV, c1=(sx+9, sy+90), c2=(X(34), ROW['a']-70))
curve((sx+43, sy+10), h(49, 'tg'), C_GND, c1=(sx+43, sy+60), c2=(X(49), TOP_GND-40))

# ---------------- servo (below board) ----------------
cx = X(27)
cy = BOARD_BOT + 70
a(f"<rect x='{cx-12}' y='{cy-10}' width='54' height='22' rx='2' fill='#1a1a1a'/>")  # 3-pin connector
text(cx-20, cy+5, 'servo connector', 11, 'end', color='#444')
curve((cx, cy-8), h(27, 'j'), C_PWM)            # orange SIG -> GP15 (col27 row j)
curve((cx+18, cy-8), h(28, 'bs'), C_SV)         # red V+ -> SERVO V+ rail
curve((cx+36, cy-8), h(29, 'bg'), '#6d3b12')    # brown GND -> GND rail
# servo body
sbx, sby = X(23), BOARD_BOT + 160
a(f"<rect x='{sbx}' y='{sby}' width='170' height='86' rx='8' fill='#16365c' stroke='#0b1d33' stroke-width='2'/>")
a(f"<circle cx='{sbx+130}' cy='{sby+43}' r='26' fill='#e9e9e9' stroke='#999'/><circle cx='{sbx+130}' cy='{sby+43}' r='7' fill='#bbb'/>")
text(sbx+12, sby+30, 'Servo', 14, weight='bold', color='#fff'); text(sbx+12, sby+48, 'Adafruit #1450', 11, color='#cfe0f5')
text(sbx+12, sby+64, 'analog feedback', 11, color='#cfe0f5')
for i, colr in enumerate(['#ff8c1a', '#d32f2f', '#6d3b12']):
    a(f"<path d='M{sbx+40+i*6},{sby} C{sbx+40+i*6},{sby-40} {cx+i*18},{cy+50} {cx+i*18},{cy+12}' fill='none' stroke='{colr}' stroke-width='3.5'/>")
# white feedback lead -> R1 (col 2 row e)
wp = [(sbx+20, sby), (sbx+20, sby-22), (X(2), sby-22), h(2, 'e')]
wire(wp, C_FB, outline='#555')
text(X(2)+10, sby-30, 'white feedback wire (pot)', 11, color='#444')

# ---------------- C1 across bottom rails (col 31) ----------------
cp, cn = h(31, 'bs'), h(31, 'bg')
ccx, ccy = X(32.6), BOT_GND + 40
a(f"<line x1='{cp[0]}' y1='{cp[1]}' x2='{ccx-6}' y2='{ccy-14}' stroke='#888' stroke-width='2.5'/>")
a(f"<line x1='{cn[0]}' y1='{cn[1]}' x2='{ccx+6}' y2='{ccy-14}' stroke='#888' stroke-width='2.5'/>")
for p in (cp, cn): a(f"<circle cx='{p[0]}' cy='{p[1]}' r='3' fill='#888'/>")
a(f"<rect x='{ccx-14}' y='{ccy-16}' width='28' height='40' rx='5' fill='#1f2f6b' stroke='#0d1636'/>")
a(f"<rect x='{ccx+5}' y='{ccy-16}' width='9' height='40' fill='#c7cbe0'/>")
text(ccx+9.5, ccy+6, '−', 11, 'middle', 'bold', '#1f2f6b')

# ---------------- callouts ----------------
def callout(x, y, lines, tx, ty, anchor='start'):
    a(f"<line x1='{x}' y1='{y}' x2='{tx}' y2='{ty}' stroke='#777' stroke-width='1' stroke-dasharray='3 3'/>")
    for i, l in enumerate(lines):
        text(tx + (4 if anchor == 'start' else -4), ty + 4 + i*15, l, 12, anchor, 'bold' if i == 0 else 'normal', '#222' if i == 0 else '#555')
callout(rx, r1a[1]-8, ['R1  1 kΩ (brown-black-red)', 'feedback → ADC protection'], X(1), BY-62)
callout(ccx+14, ccy, ['C1  470–1000 µF, ≥10 V', 'stripe (−) to GND rail, + to SERVO V+'], X(36), ccy+30)
callout(X(62), BY+180, ['GND bridge', 'joins both GND rails'], X(55), BOARD_BOT+60)

# ---------------- legend ----------------
lx, ly = X(40), BOARD_BOT + 150
a(f"<rect x='{lx-14}' y='{ly-26}' width='520' height='230' rx='8' fill='#fafafa' stroke='#ddd'/>")
text(lx, ly-4, 'Connections', 14, weight='bold')
rows = [
 (C_3V3, 'Pico 3V3(OUT) pin 36 → + rail (top) → INA219 VCC'),
 (C_GND, 'Pico GND pin 38, AGND pin 33, INA219 GND → GND rail; supply −'),
 (C_SCL, 'Pico GP17 (pin 22) → INA219 SCL'),
 (C_SDA, 'Pico GP16 (pin 21) → INA219 SDA'),
 (C_SV,  'Supply + → INA219 VIN+;  INA219 VIN− → SERVO V+ rail → servo red'),
 (C_PWM, 'Pico GP15 (pin 20) → servo orange (signal)'),
 ('#6d3b12', 'Servo brown → GND rail (bottom)'),
 (C_ADC, 'Pico GP26 / ADC0 (pin 31) → R1 → servo white (feedback)'),
 ('#222', 'GND bridge between top and bottom GND rails'),
]
for i, (colr, s) in enumerate(rows):
    yy = ly + 20 + i*21
    a(f"<line x1='{lx}' y1='{yy-4}' x2='{lx+28}' y2='{yy-4}' stroke='#555' stroke-width='7' stroke-linecap='round'/>")
    a(f"<line x1='{lx}' y1='{yy-4}' x2='{lx+28}' y2='{yy-4}' stroke='{colr}' stroke-width='5' stroke-linecap='round'/>")
    text(lx+40, yy, s, 12, color='#222')
# warnings
wy = BOARD_BOT + 400
warn = ['Never connect the servo supply to the Pico (VBUS/VSYS). Pico runs from USB only.',
        'Full-size boards often split each rail in the middle: if the colored line has a break, bridge it.',
        'R2 (10 kΩ, only if feedback > 3.0 V): from column 6 to the GND rail, and swap R1 to 10 kΩ.',
        'Optional abort button S1: between column 26 (GP14, row i or j) and the bottom GND rail.']
for i, s in enumerate(warn):
    text(40, wy + i*20, f'• {s}', 12.5, color='#8b0000' if i == 0 else '#333', weight='bold' if i == 0 else 'normal')
a('</svg>')
open('breadboard.svg', 'w').write('\n'.join(o))
