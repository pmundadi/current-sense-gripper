# Hand-built schematic SVG for the current-sensing gripper (P1.1)
W, H = 1500, 960
o = []
def a(s): o.append(s)
FONT = "font-family='Helvetica, Arial, sans-serif'"
def text(x, y, s, size=15, anchor='start', weight='normal', color='#111', italic=False):
    st = " font-style='italic'" if italic else ''
    a(f"<text x='{x}' y='{y}' font-size='{size}' text-anchor='{anchor}' font-weight='{weight}' fill='{color}' {FONT}{st}>{s}</text>")
def line(pts, color='#111', w=2, dash=None):
    d = f" stroke-dasharray='{dash}'" if dash else ''
    p = ' '.join(f'{x},{y}' for x, y in pts)
    a(f"<polyline points='{p}' fill='none' stroke='{color}' stroke-width='{w}' stroke-linejoin='round'{d}/>")
def dot(x, y): a(f"<circle cx='{x}' cy='{y}' r='4.5' fill='#111'/>")
def gnd(x, y, color='#111'):  # top of symbol at (x,y)
    line([(x, y), (x, y+12)], color)
    for i, hw in enumerate([14, 9, 4]):
        line([(x-hw, y+12+i*5), (x+hw, y+12+i*5)], color)
def resistor_v(x, y1, y2, dash=None, color='#111'):
    L = y2 - y1; z0 = y1 + L*0.25; z1 = y1 + L*0.75; n = 6; seg = (z1-z0)/n
    pts = [(x, y1), (x, z0)]
    for i in range(n):
        pts.append((x + (9 if i % 2 == 0 else -9), z0 + seg*(i+0.5)))
    pts += [(x, z1), (x, y2)]
    line(pts, color, dash=dash)
def resistor_h(y, x1, x2, dash=None):
    L = x2 - x1; z0 = x1 + L*0.25; z1 = x1 + L*0.75; n = 6; seg = (z1-z0)/n
    pts = [(x1, y), (z0, y)]
    for i in range(n):
        pts.append((z0 + seg*(i+0.5), y + (9 if i % 2 == 0 else -9)))
    pts += [(z1, y), (x2, y)]
    line(pts, dash=dash)
def cap_v(x, y1, y2, polar=False, dash=None):
    m = (y1 + y2)/2
    line([(x, y1), (x, m-5)], dash=dash); line([(x, m+5), (x, y2)], dash=dash)
    line([(x-16, m-5), (x+16, m-5)], w=2.5, dash=dash)
    if polar:
        a(f"<path d='M{x-16},{m+9} Q{x},{m+1} {x+16},{m+9}' fill='none' stroke='#111' stroke-width='2.5'/>")
        text(x+20, m-9, '+', 16, weight='bold')
    else:
        line([(x-16, m+5), (x+16, m+5)], w=2.5, dash=dash)
def box(x, y, w, h, title, sub=None, fill='#f7f7f7'):
    a(f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='4' fill='{fill}' stroke='#111' stroke-width='2'/>")
def pin_left(bx, y, name, num=None, length=40):
    line([(bx-length, y), (bx, y)])
    text(bx+8, y+5, name, 14)
    if num: text(bx-6, y-5, num, 11, 'end', color='#555')
    return (bx-length, y)
def pin_right(bx, y, name, num=None, length=40):
    line([(bx, y), (bx+length, y)])
    text(bx-8, y+5, name, 14, 'end')
    if num: text(bx+6, y-5, num, 11, color='#555')
    return (bx+length, y)
def netlabel(x, y, s, color='#b00', anchor='start'):
    text(x, y, s, 12, anchor, 'bold', color)

a(f"<svg xmlns='http://www.w3.org/2000/svg' width='{W}' height='{H}' viewBox='0 0 {W} {H}'>")
a(f"<rect width='{W}' height='{H}' fill='white'/>")
text(40, 48, 'Current-sensing gripper: schematic (P1.1)', 24, weight='bold')
text(40, 74, 'Pico reads servo current (INA219, I2C) and finger position (feedback pot, ADC), and drives the servo (PWM).', 14, color='#444')

# ---------------- Pico ----------------
PX, PY, PW, PH = 1060, 140, 210, 600
box(PX, PY, PW, PH, '')
text(PX+PW/2+20, 360, 'Raspberry Pi', 17, 'middle', 'bold')
text(PX+PW/2+20, 382, 'Pico  (U1)', 17, 'middle', 'bold')
p36  = pin_left(PX, 190, '3V3(OUT)', '36')
p21  = pin_left(PX, 250, 'GP16  I2C0 SDA', '21')
p22  = pin_left(PX, 310, 'GP17  I2C0 SCL', '22')
p20  = pin_left(PX, 430, 'GP15  PWM', '20')
p31  = pin_left(PX, 530, 'GP26  ADC0', '31')
p33  = pin_left(PX, 640, 'AGND', '33')
p38  = pin_left(PX, 700, 'GND', '38')
usb  = pin_right(PX+PW, 250, 'USB')
p19  = pin_right(PX+PW, 560, 'GP14', '19')
text(PX+PW/2, PY+PH-18, 'LED = onboard (GP25)', 12, 'middle', color='#555')
# USB
line([usb, (usb[0]+60, usb[1])])
text(usb[0]+66, usb[1]-4, 'to Mac', 14); text(usb[0]+66, usb[1]+14, '(power + serial)', 12, color='#555')
# Abort button (optional)
bx = p19[0] + 30
line([p19, (bx, 560), (bx, 590)], dash='6 4')
line([(bx, 590), (bx, 600)], dash='6 4'); line([(bx, 640), (bx, 650)], dash='6 4')
a(f"<circle cx='{bx}' cy='602' r='3' fill='none' stroke='#111' stroke-width='2'/><circle cx='{bx}' cy='638' r='3' fill='none' stroke='#111' stroke-width='2'/>")
line([(bx+12, 604), (bx+12, 636)], dash='6 4'); line([(bx+12, 620), (bx+22, 620)], dash='6 4')
gnd(bx, 650)
text(bx+28, 615, 'S1 abort', 13); text(bx+28, 631, '(optional)', 12, color='#555')
# AGND + GND tie
line([p33, (p33[0]-20, 640), (p33[0]-20, 700)]); 
line([p38, (p38[0]-20, 700), (p38[0]-20, 730)]); dot(p38[0]-20, 700)
gnd(p38[0]-20, 730)

# ---------------- INA219 ----------------
IX, IY, IW, IH = 560, 150, 190, 230
box(IX, IY, IW, IH, '', fill='#eef3ff')
text(IX+IW/2, IY+IH/2-8, 'INA219  (U2)', 16, 'middle', 'bold')
text(IX+IW/2, IY+IH/2+12, 'addr 0x40', 12, 'middle', color='#444')
text(IX+IW/2, IY+IH/2+28, 'R_shunt 0.1 Ω', 12, 'middle', color='#444')
vcc = pin_right(IX+IW, 190, 'VCC')
sda = pin_right(IX+IW, 250, 'SDA')
scl = pin_right(IX+IW, 310, 'SCL')
ig  = pin_right(IX+IW, 350, 'GND')
vinp = pin_left(IX, 200, 'VIN+')
vinm = pin_left(IX, 330, 'VIN−')
line([vcc, p36]); netlabel(860, 183, '3V3')
line([sda, p21]); netlabel(860, 243, 'SDA', '#1f5fbf')
line([scl, p22]); netlabel(860, 303, 'SCL', '#b8860b')
line([ig, (ig[0]+20, 350), (ig[0]+20, 370)]); gnd(ig[0]+20, 370)
text(IX+IW/2, IY+IH+22, 'I2C pull-ups are on the breakout', 11, 'middle', color='#555')

# ---------------- Supply ----------------
SX = 150
line([vinp, (SX, 200), (SX, 260)])
a(f"<circle cx='{SX}' cy='290' r='30' fill='white' stroke='#111' stroke-width='2'/>")
text(SX, 284, '+', 20, 'middle', 'bold'); text(SX, 308, '−', 20, 'middle', 'bold')
line([(SX, 320), (SX, 350)]); gnd(SX, 350)
text(SX-42, 282, 'V1', 15, 'end', 'bold'); text(SX-42, 300, '5–6 V, ≥2 A', 13, 'end')
text(SX-42, 316, 'servo supply', 12, 'end', color='#555')
netlabel(230, 192, '+V_SUPPLY')

# ---------------- Servo power node + C1 ----------------
NX = 420
line([vinm, (NX, 330)]); dot(NX, 330)
netlabel(NX+12, 350, 'SERVO_V+')
CX = 330
line([(NX, 330), (CX, 330), (CX, 400)]); 
cap_v(CX, 400, 460, polar=True); gnd(CX, 460)
text(CX-26, 420, 'C1', 15, 'end', 'bold'); text(CX-26, 438, '470–1000 µF', 13, 'end'); text(CX-26, 454, '≥10 V, at servo', 12, 'end', color='#555')
# current arrow note
a("<path d='M500,214 L500,300' stroke='#c0392b' stroke-width='1.5' fill='none' marker-end='url(#ar)'/>")
a("<defs><marker id='ar' markerWidth='8' markerHeight='8' refX='4' refY='4' orient='auto'><path d='M0,0 L8,4 L0,8 z' fill='#c0392b'/></marker></defs>")
text(492, 252, 'servo current', 11, 'end', color='#c0392b'); text(492, 266, 'through shunt', 11, 'end', color='#c0392b')

# ---------------- Servo ----------------
MX, MY, MW, MH = 460, 560, 200, 170
box(MX, MY, MW, MH, '', fill='#fff6e8')
text(MX+MW/2, MY+MH/2-6, 'Servo  (M1)', 16, 'middle', 'bold')
text(MX+MW/2, MY+MH/2+14, 'Adafruit #1450', 12, 'middle', color='#444')
text(MX+MW/2, MY+MH/2+30, 'analog feedback', 12, 'middle', color='#444')
sv = pin_left(MX, 600, 'V+', length=40); text(MX-44, 592, 'red', 11, 'end', color='#c0392b')
sg = pin_left(MX, 690, 'GND', length=40); text(MX-44, 682, 'brown', 11, 'end', color='#7b4a12')
ss = pin_right(MX+MW, 600, 'SIG'); text(MX+MW+44, 592, 'orange', 11, color='#e67e00')
sf = pin_right(MX+MW, 690, 'FB'); text(MX+MW+44, 682, 'white', 11, color='#777')
line([sv, (NX, 600), (NX, 330)])
line([sg, (MX-40-0, 690)]); line([(MX-40, 690), (MX-60, 690), (MX-60, 720)]); gnd(MX-60, 720)

# SIG -> GP15
line([ss, (960, 600), (960, 430), p20]); netlabel(800, 592, 'SERVO_PWM', '#e67e00')
# FB -> R1 -> GP26 ; optional R2, C2
line([sf, (720, 690)])
resistor_h(690, 720, 800)
text(760, 672, 'R1  1 kΩ', 13, 'middle', 'bold')
line([(800, 690), (990, 690), (990, 530), p31]); dot(840, 690); dot(900, 690)
netlabel(918, 682, 'FB_ADC', '#2a9d3a')
resistor_v(840, 690, 780, dash='6 4'); gnd(840, 780)
text(826, 742, 'R2', 13, 'end', 'bold'); text(826, 758, '10 kΩ', 12, 'end'); text(826, 774, 'DNP', 11, 'end', color='#b00')
cap_v(900, 690, 780, dash='6 4'); gnd(900, 780)
text(922, 732, 'C2 100 nF', 12); text(922, 748, 'DNP', 11, color='#b00')

# ---------------- Notes ----------------
ny = 830
notes = [
 'All grounds are one net: supply −, servo brown, INA219 GND, Pico GND/AGND. Without it the PWM and ADC have no reference.',
 'Servo power never touches the Pico (not VBUS, not VSYS). The Pico runs from USB; the servo runs from V1.',
 'INA219 is high side: shunt sits between V1+ and servo V+, so it measures the servo’s supply current only.',
 'Fit R2 only if FB measures above 3.0 V at either end of travel: then R1 = 10 kΩ, R2 = 10 kΩ (FB halved, set FEEDBACK_DIVIDER = 2).',
 'Dashed = optional / do not populate (DNP) unless needed.',
]
text(40, ny, 'Notes', 15, weight='bold')
for i, n in enumerate(notes):
    text(40, ny+22+i*20, f'{i+1}.  {n}', 13, color='#333')
a('</svg>')
open('schematic.svg', 'w').write('\n'.join(o))
