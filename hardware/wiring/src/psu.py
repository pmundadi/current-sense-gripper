W,H=1400,1060
o=[];a=o.append
F="font-family='Helvetica, Arial, sans-serif'"
def t(x,y,s,sz=16,anc='start',w='normal',c='#111'):
    a(f"<text x='{x}' y='{y}' font-size='{sz}' text-anchor='{anc}' font-weight='{w}' fill='{c}' {F}>{s}</text>")
def r(x,y,w,h,fill,stroke='#333',rx=8,sw=2): a(f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='{rx}' fill='{fill}' stroke='{stroke}' stroke-width='{sw}'/>")
def ln(pts,c,w=6,dash=None):
    d=f" stroke-dasharray='{dash}'" if dash else ''
    p=' '.join(f'{x},{y}' for x,y in pts)
    a(f"<polyline points='{p}' fill='none' stroke='#0005' stroke-width='{w+2}' stroke-linejoin='round' stroke-linecap='round'/>")
    a(f"<polyline points='{p}' fill='none' stroke='{c}' stroke-width='{w}' stroke-linejoin='round' stroke-linecap='round'{d}/>")
def num(x,y,n):
    a(f"<circle cx='{x}' cy='{y}' r='15' fill='#1e63d6'/>"); t(x,y+6,str(n),16,'middle','bold','#fff')
RED,BLK='#d32f2f','#222'
a(f"<svg xmlns='http://www.w3.org/2000/svg' width='{W}' height='{H}' viewBox='0 0 {W} {H}'><rect width='{W}' height='{H}' fill='white'/>")
t(40,48,'Using a 5 V 4 A power brick for the servo',26,w='bold')
# ---------- Panel 1: hookup ----------
t(40,100,'1.  How it connects',20,w='bold',c='#1e63d6')
# wall + brick
r(40,150,110,150,'#2f2f2f','#111'); t(95,215,'5 V 4 A',16,'middle','bold','#fff'); t(95,238,'power brick',13,'middle',c='#ddd')
r(70,130,50,22,'#999','#555',3); t(95,124,'wall',12,'middle',c='#555')
ln([(150,225),(250,225)],'#333',10)
# barrel plug
r(250,210,40,30,'#555','#222',4)
# adapter
r(300,180,150,95,'#1b1b1b','#000',6)
a("<circle cx='320' cy='227' r='14' fill='#888' stroke='#444' stroke-width='2'/><circle cx='320' cy='227' r='5' fill='#222'/>")
r(360,192,80,60,'#2a7fd4','#14467a',3)
a("<circle cx='380' cy='222' r='11' fill='#9fc4ef' stroke='#14467a'/><circle cx='420' cy='222' r='11' fill='#9fc4ef' stroke='#14467a'/>")
t(380,210,'+',15,'middle','bold','#ff8a80'); t(420,210,'−',15,'middle','bold','#fff')
t(410,300,'barrel-jack → screw',13,'end',w='bold'); t(410,318,'terminal adapter',13,'end',w='bold')
t(410,338,'(plug must be center-positive)',12,'end',c='#555')
# INA219
r(640,150,190,150,'#1b1b1b','#000',6); t(735,190,'INA219',17,'middle','bold','#fff'); t(735,210,'(current sensor)',12,'middle',c='#ccc')
r(680,240,110,46,'#3aa35a','#1d6a35',3)
a("<circle cx='708' cy='263' r='12' fill='#9fd8ae' stroke='#1d6a35'/><circle cx='762' cy='263' r='12' fill='#9fd8ae' stroke='#1d6a35'/>")
t(708,236,'VIN+',11,'middle','bold','#fff'); t(762,236,'VIN−',11,'middle','bold','#fff')
# rails / breadboard
r(560,400,520,90,'#f3f1ea','#c9c4b5',8)
a("<line x1='580' y1='425' x2='1060' y2='425' stroke='#e53935' stroke-width='3'/><line x1='580' y1='465' x2='1060' y2='465' stroke='#1e63d6' stroke-width='3'/>")
t(1070,430,'',12)
t(590,418,'SERVO V+ rail (bottom +)',13,w='bold',c='#b71c1c'); t(590,486,'GND rail (bottom −)',13,w='bold',c='#1e63d6')
# servo
r(1150,360,200,120,'#16365c','#0b1d33',10); t(1250,410,'Servo',18,'middle','bold','#fff'); t(1250,432,'#1450',13,'middle',c='#cfe0f5')
# wires
ln([(380,222),(380,140),(600,140),(600,330),(708,330),(708,263)],RED)       # + -> VIN+
t(390,132,'red wire: + → VIN+ (left screw)',14,'start','bold',RED)
ln([(420,222),(420,465),(600,465)],BLK)                  # - -> GND rail
t(430,395,'black wire:',14,w='bold'); t(430,413,'− → GND rail',14,w='bold')
ln([(762,263),(762,340),(900,340),(900,425)],RED)        # VIN- -> V+ rail
t(910,350,'VIN− (right screw) → SERVO V+ rail',14,w='bold',c=RED)
ln([(1000,425),(1150,400)],RED,5); ln([(1040,465),(1150,450)],'#6d3b12',5)
t(1105,505,'servo red / brown',13,'middle',c='#444')
# ---------- Panel 2: volts vs amps ----------
y0=560
t(40,y0,'2.  What “5 V 4 A” means',20,w='bold',c='#1e63d6')
t(40,y0+34,'5 V = how hard the supply pushes. Fixed. The servo is happy anywhere from about 4.8 to 6 V.',15)
t(40,y0+56,'4 A = the MOST it can give. The servo only takes what it needs; the rest just goes unused.',15)
bx,by,bw=60,y0+100,1000
sc=bw/4.0
r(bx,by,bw,46,'#eef3ff','#1e63d6',6,2)
t(bx+bw+12,by+29,'4 A  supply can give',14,w='bold',c='#1e63d6')
bars=[('holding still',0.05,'#7cb342'),('moving',0.4,'#fbc02d'),('stalled (squeezing hard)',1.2,'#ef6c00')]
for i,(lab,v,c) in enumerate(bars):
    yy=by+70+i*42
    r(bx,yy,v*sc,30,c,'#0003',4,1)
    t(bx+v*sc+10,yy+21,f'{lab}: ~{v:g} A',14)
lim=bx+1.0*sc
a(f"<line x1='{lim}' y1='{by-10}' x2='{lim}' y2='{by+200}' stroke='{RED}' stroke-width='2.5' stroke-dasharray='8 5'/>")
t(lim+8,by+212,'~1 A: breadboard contacts start to get warm',13,w='bold',c=RED)
t(bx,by+240,'Servo numbers are rough guesses. Your stall test (checklist step C) measures the real one.',13,c='#555')
# ---------- Panel 3: risk ----------
t(40,y0+390,'3.  The one risk',20,w='bold',c='#b00')
t(40,y0+422,'If + touches − by mistake (a short), nothing stops the current: up to 4 A flows and wires, breadboard or INA219 get hot.',15)
t(40,y0+446,'So: before plugging the brick in, multimeter on beep mode between the SERVO V+ rail and GND. It must NOT beep.',15,w='bold')
a('</svg>')
open('power_supply.svg','w').write('\n'.join(o))
