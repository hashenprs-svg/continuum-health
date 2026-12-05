"""Original offline vector illustration generator. No external media."""
from pathlib import Path
from random import Random
from math import sin, cos, pi
from xml.sax.saxutils import escape

ROOT=Path(__file__).resolve().parent
W,H=1600,960
NAVY="#08121f"; GOLD="#dcb77b"; BLUE="#72c4df"; IVORY="#f2e7cf"; MUTE="#4b6975"
def svg(content,defs="",title="CONTINUUM conceptual illustration",w=W,h=H):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{escape(title)}">
<title>{escape(title)}</title>
<defs>
<linearGradient id="night" x2=".75" y2="1"><stop stop-color="#060e1c"/><stop offset=".65" stop-color="#173041"/><stop offset="1" stop-color="#576876"/></linearGradient>
<linearGradient id="earth" x2="0" y2="1"><stop stop-color="#a49171"/><stop offset="1" stop-color="#1e3540"/></linearGradient>
<radialGradient id="glow"><stop stop-color="#f5d6a0" stop-opacity=".7"/><stop offset="1" stop-color="#dda65e" stop-opacity="0"/></radialGradient>
<radialGradient id="ice"><stop stop-color="#8ee8f6" stop-opacity=".32"/><stop offset="1" stop-color="#6ac6e3" stop-opacity="0"/></radialGradient>
<linearGradient id="floor" x2="0" y2="1"><stop stop-color="#334c52"/><stop offset="1" stop-color="#0a1420"/></linearGradient>
<linearGradient id="window" x2="1" y2="1"><stop stop-color="#ebc892"/><stop offset=".55" stop-color="#b4d5d4"/><stop offset="1" stop-color="#355462"/></linearGradient>
<linearGradient id="glass" x2="1" y2="1"><stop stop-color="#8cb6c3" stop-opacity=".2"/><stop offset="1" stop-color="#20313f" stop-opacity=".8"/></linearGradient>
<pattern id="grid" width="50" height="50" patternUnits="userSpaceOnUse"><path d="M50 0H0V50" fill="none" stroke="#a8bed0" opacity=".055"/></pattern>
<filter id="grain"><feTurbulence type="fractalNoise" baseFrequency=".67" numOctaves="3" stitchTiles="stitch" seed="5"/><feColorMatrix values="0 0 0 0 .78 0 0 0 0 .82 0 0 0 0 .84 0 0 0 .25 0"/><feBlend in="SourceGraphic" mode="screen"/></filter>
{defs}
</defs>{content}</svg>'''
def write(name, c, **kw): (ROOT/name).write_text(svg(c,**kw), encoding="utf-8")
def p(d,fill="none",stroke="none",sw=1,extra=""):
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" {extra}/>'
def rect(x,y,w,h,f,rx=0,extra=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{f}" rx="{rx}" {extra}/>'
def circle(x,y,r,f,extra=""):return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{f}" {extra}/>'
def ellipse(x,y,rx,ry,f,extra=""):return f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{f}" {extra}/>'
def txt(x,y,s,size=18,color=IVORY,extra=""):
    family = "" if "font-family=" in extra else 'font-family="Arial, Helvetica, sans-serif"'
    return f'<text x="{x}" y="{y}" {family} font-size="{size}" fill="{color}" {extra}>{escape(s)}</text>'
def atmosphere(seed=1, light=False):
    r=Random(seed)
    stars="".join(circle(r.uniform(0,W),r.uniform(0,450),r.uniform(.5,1.7),IVORY,f'opacity="{r.uniform(.06,.35):.2f}"') for _ in range(130))
    return rect(0,0,W,H,"url(#night)")+ellipse(1150,430,700,405,"url(#glow)") + ellipse(1260,180,550,300,"url(#ice)") +stars
def landscape(seed=3, hospital=False, hopeful=False):
    r=Random(seed); c=atmosphere(seed)+circle(1220,390,74,"#e3bc7d", 'opacity=".62"')+ellipse(1220,390,220,180,"url(#glow)")
    # far ridges: graceful Australian ranges
    c+=p("M0 451 Q170 365 290 425 T530 372 T790 448 T1035 391 T1260 437 T1600 358 V960 H0Z","#7d8885")
    c+=p("M0 519 Q195 445 380 485 T650 442 T960 510 T1270 468 T1600 481 V960 H0Z","#50696a")
    c+=p("M0 600 Q260 500 530 554 T860 574 T1180 533 T1600 564 V960 H0Z","url(#earth)")
    c+=p("M0 686 Q330 556 600 646 T1100 613 Q1350 563 1600 688 V960 H0Z","#667769")
    c+=p("M0 772 Q375 631 720 735 T1600 660 V960 H0Z","#223e43")
    # contours and a winding road; distant lights
    for i in range(13):
        y=650+i*20
        c+=p(f"M0 {y+30} Q490 {y-160} 800 {y-20} T1600 {y-25}","none","#d3c4a4",.8,'opacity=".16"')
    c+=p("M1120 565 Q1068 655 1260 721 T1470 960 H1140 Q1365 840 1142 750 T1080 565Z","#cdb99a")
    c+=p("M1100 565 Q1060 655 1200 727 T1320 960","none","#fbebc9",2,'opacity=".6" stroke-dasharray="9 14"')
    # eucalyptus silhouettes with detailed angular branches
    def tree(x,y,s):
        t=f'<g transform="translate({x} {y}) scale({s})">'
        t+=p("M-6 0 Q0 -80 5 -132 L11 -176 L14 -175 L12 -126 Q12 -70 7 0Z","#122731")
        t+=p("M8 -77 Q-18 -109 -42 -132 M10 -120 Q34 -136 42 -167 M7 -51 L-34 -83 M10 -121 L-13 -169","none","#122731",5,'stroke-linecap="round"')
        for a,b,rx,ry in [(-40,-137,50,20),(43,-166,38,17),(-16,-171,42,23),(-30,-95,35,13),(22,-123,48,18),(10,-185,31,10)]:
            t+=ellipse(a,b,rx,ry,"#18343b")
        return t+"</g>"
    for _ in range(43):
        y=r.uniform(640,965); x=r.uniform(0,W); s=.22+(y-640)/430*r.uniform(.55,1.0)
        if 970<x<1400: continue
        c+=tree(round(x,1),round(y,1),round(s,2))
    if hospital:
        # conceptual hospital pavilion in rural environs
        c+='<g transform="translate(925 530)">'
        c+=ellipse(223,151,285,36,"#142932",'opacity=".45"')
        c+=p("M0 21 L95 -30 H420 L489 23Z","#2d444a")
        c+=p("M0 21 H420 V138 H0Z","#d9d5c6")
        c+=p("M420 21 L489 23 V116 L420 138Z","#778c8d")
        c+=rect(158,11,110,127,"#46646a")+rect(176,40,74,98,"url(#window)")
        for x in [16,64,112,286,334,382]:
            c+=rect(x,55,31,39,"#395960")+rect(x+4,59,23,31,"#f3d9a7")
        c+=rect(174,15,75,19,"#e6dfcc")+txt(182,29,"HOSPITAL",10,"#223d45",'letter-spacing=".7"')
        c+=rect(203,49,5,88,"#426169")+p("M158 135 H268 L289 151 H137Z","#a0aca1")
        c+='</g>'
    # foreground grasses
    for _ in range(160):
        x=r.uniform(0,W); y=r.uniform(850,1060); h=r.uniform(5,24)
        c+=p(f"M{x:.1f} {y:.1f} q{-h/2:.1f} {-h:.1f} {-h:.1f} {-h*1.6:.1f}","none","#6b8475",.8,'opacity=".5"')
    return c
write("dawn.svg",landscape(),title="Original vector illustration of Australian rural ranges at dawn")
write("hospital.svg",landscape(hospital=True),title="Fictional rural hospital at the edge of a quiet valley")
# Architectural illustrations — silhouettes, no identifiable persons.
def interior(seed=4, care=False, hopeful=False):
    r=Random(seed)
    c=rect(0,0,W,H,"url(#night)")+p("M650 0 H1600 V640 H650Z","#283e48")+p("M0 960 L650 640 H1600V960Z","url(#floor)")
    # right side panoramic ward windows
    c+=rect(890,104,650,490,"#182e39",1)+rect(905,120,616,458,"url(#window)")
    c+=circle(1350,300,330 if hopeful else 125,"url(#glow)") +p("M905 415 Q1060 325 1230 428 T1521 389V579H905Z","#849c94")
    c+=p("M905 474 Q1100 403 1300 481 T1521 454 V579 H905Z","#576f69")
    for x in [905,1110,1315,1517]: c+=rect(x,120,8,458,"#2d4851")
    c+=rect(905,345,616,5,"#2d4851")
    c+=p("M905 578L795 960H1558L1521 578Z","#f0dfad",extra='opacity=".28"' if hopeful else 'opacity=".14"')
    for i in range(7): c+=p(f"M{650+i*158} 640 L{350+i*225} 960","none","#9ca4a0",1, 'opacity=".2"')
    c+=p("M0 0 H650V640L0 960Z","#0a1c29",extra='opacity=".64"')
    if not care:
        # desk and archive stacks
        c+=p("M780 620 L1470 620 L1550 760 H690Z","#7b8882")+p("M690 760H1550V788H690Z","#213a46")
        for x in [755,1450]: c+=rect(x,786,22,153,"#263b43")
        c+=rect(1060,428,268,175,"#0c1824",10)+rect(1069,436,250,155,"#234959",6)
        for y in range(450,570,19):c+=rect(1085,y,150+r.randrange(64),5,"#91c6c9",extra='opacity=".5"')
        c+=p("M1177 602 H1205 L1241 622 H1145Z","#344955")
        for j in range(4):
            c+=f'<g transform="translate({820+j*130} {646+(j%2)*42}) rotate({r.randint(-15,15)})">'+rect(0,0,108,67,"#e7dcc2",4)
            for k in range(5): c+=rect(13,11+k*9,65-r.randrange(10),2,"#788487",extra='opacity=".75"')
            c+='</g>'
        # seated clinician; thoughtful and calm
        c+='<g transform="translate(978 580)">'
        c+=ellipse(-10,170,120,22,"#162832")
        c+=p("M-60 8 Q-99 68 -98 152 L25 158 Q66 80 41 0Z","#5b8289")
        c+=p("M-96 130 L-60 162 Q11 181 77 147 L50 135 Q3 147 -60 105Z","#294958")
        c+=ellipse(0,-52,43,54,"#b98b6f")+p("M-42 -45 Q-67 -103 -14 -114 Q28 -130 48 -76 L35 -49 Q20 -106 -20 -81Z","#24353c")
        c+=p("M-38 14 Q-24 56 14 88 L95 112 L102 97 L37 55 L14 5Z","#75989b")
        c+=ellipse(101,104,13,11,"#b98b6f")
        c+=p("M-11 0 Q8 20 32 32 M-17 6 Q-4 40 7 48","none","#cbd4ce",3)
        c+='</g>'
        # floating communications motif
        for i,(x,y) in enumerate([(1300,180),(1415,340),(1160,90),(790,240)]):
            c+=f'<g opacity=".92">'+rect(x,y,136,70,"#203a49",9,extra='stroke="#729bac" stroke-width="1"')+circle(x+17,y+17,4,GOLD)+rect(x+31,y+14,82,5,"#beccca")+rect(x+14,y+34,106,3,"#7495a0")+rect(x+14,y+46,75,3,"#7495a0")+'</g>'
    else:
        # bed and standing clinician + person without details
        c+=p("M1010 650 L1440 650 L1535 730 L1030 730Z","#c3d3cb")
        c+=p("M1030 730 H1535 V790 H1030 Z","#526d72")
        c+=p("M1030 745V828 M1488 745V828","none","#9caaa5",10)
        c+=rect(1014,617,16,135,"#859f9d",5)+rect(1521,660,16,90,"#859f9d",5)
        # two humans, illustrative silhouettes
        c+=ellipse(1184,646,41,32,"#a8846e")+p("M1147 640 Q1210 627 1248 669 L1370 693 L1358 723 H1127Z","#91aeb0")
        c+=p("M1250 668 L1405 676 L1483 715 L1210 723Z","#d0e0d5")
        c+='<g transform="translate(1080 520)">'
        c+=ellipse(0,-62,37,46,"#bc9276")+p("M-36 -52Q-57 -102 6 -112Q52 -102 38 -49L25 -39Q34 -84 -4 -84L-23 -46Z","#243d44")
        c+=p("M-35 -13 Q-77 5 -83 91 L-59 216H46L65 89Q78 21 33 -11Z","#547d87")
        c+=p("M-43 207 L-43 326 M21 207 L30 326","none","#243f47",32,'stroke-linecap="round"')
        c+=p("M30 15 Q49 54 65 84 L105 106","none","#73969a",23,'stroke-linecap="round"')+ellipse(105,106,12,9,"#bc9276")
        c+=p("M-15 -9 Q0 51 32 65 M-15 25 Q-4 44 15 42","none","#b9d3d1",2)
        c+='</g>'
        if hopeful:
            c+='<g transform="translate(1473 525)">'
            c+=ellipse(0,-62,32,44,"#ae846a")+p("M-31 -62Q-45 -100 3 -111Q44 -108 35 -53L19 -87Q-4 -99 -31 -62Z","#283339")
            c+=p("M-25 -19 Q-68 15 -63 92L-44 209H39L64 86Q58 8 29 -19Z","#b4ae8f")
            c+=p("M-25 202 L-31 303 M17 202 L28 303","none","#465a55",29,'stroke-linecap="round"')
            c+=p("M-29 7 Q-57 55 -91 98L-113 130","none","#c2b292",25,'stroke-linecap="round"')+ellipse(-113,130,13,10,"#ae846a")
            c+='</g>'
    return c
write("clinician.svg",interior(),title="Illustrative clinician at a desk with repeated information and communications")
write("care.svg",interior(care=True),title="Illustrative hospital environment with clinician and resting patient")
write("hope.svg",interior(care=True,hopeful=True),title="Calm fictional care scene with morning light")
# Network artworks: coordinate-based curved pathways, nodes, no scientific claims.
def network(kind,seed=12):
    r=Random(seed); c=rect(0,0,W,H,"#091622")+rect(0,0,W,H,"url(#grid)")+ellipse(1170,490,720,525,"url(#ice)")
    # faint orbital rings + fine scatter
    for rr in [170,250,340,460]:
        c+=ellipse(1130,480,rr,rr*.68,"none",'stroke="#7898ac" stroke-width="1" stroke-dasharray="1 9" opacity=".19"')
    for _ in range(180):
        x=r.uniform(530,1600); y=r.uniform(60,900)
        c+=circle(x,y,r.uniform(.6,2.1),BLUE,f'opacity="{r.uniform(.06,.35):.2f}"')
    if kind=="fragments":
        groups=[(815,250),(1380,310),(1050,720)]
        for gi,(cx,cy) in enumerate(groups):
            nodes=[(cx+r.uniform(-100,100),cy+r.uniform(-110,110)) for _ in range(8)]
            for j in range(7):
                x,y=nodes[j]; xx,yy=nodes[j+1]
                c+=p(f"M{x} {y} Q{x+30} {yy} {xx} {yy}","none",GOLD if gi==0 else BLUE,1,'opacity=".42" stroke-dasharray="5 6"')
            for x,y in nodes: c+=circle(x,y,5,GOLD if gi==0 else BLUE)+circle(x,y,18,"url(#glow)" if gi==0 else "url(#ice)")
        for x,y in [(1120,250),(1180,570),(760,600)]:c+=p(f"M{x-20} {y-20}L{x+20} {y+20} M{x-20} {y+20}L{x+20} {y-20}","none","#b78974",2,'opacity=".65"')
    elif kind=="evidence":
        cx,cy=1110,480
        for k in range(42):
            ang=2*pi*k/42; ra=r.uniform(190,455); x=cx+ra*cos(ang);y=cy+ra*.72*sin(ang)
            c+=p(f"M{x:.1f} {y:.1f} Q{cx+sin(ang)*90:.1f} {cy+cos(ang)*110:.1f} {cx} {cy}","none",BLUE,1,'opacity=".26"')
            c+=circle(x,y,r.choice([3,4,5,7]),GOLD if k%5==0 else BLUE,f'opacity="{r.uniform(.45,1):.2f}"')
        for rr in [50,83,119]:c+=circle(cx,cy,rr,"none",f'stroke="{GOLD}" opacity=".45" stroke-width="1"')
        c+=circle(cx,cy,46,"#173343",f'stroke="{GOLD}" stroke-width="2"')+circle(cx,cy,14,GOLD)+ellipse(cx,cy,150,150,"url(#glow)")
    else:
        # left source, middle evidence, right compiled recipients; only visual motif
        nodes=[(740,470),(990,315),(990,480),(990,650),(1390,290),(1390,480),(1390,690)]
        edges=[(0,1),(0,2),(0,3),(1,4),(1,5),(2,5),(2,6),(3,4),(3,6)]
        if kind=="corridor":nodes=[(700,460),(1000,250),(1000,480),(1000,720),(1380,280),(1380,480),(1380,700)]
        for a,b in edges:
            x,y=nodes[a];xx,yy=nodes[b]
            color=GOLD if kind=="correction" and (a,b) in [(0,2),(2,5),(2,6)] else BLUE
            c+=p(f"M{x} {y} C{x+120} {y} {xx-120} {yy} {xx} {yy}","none",color,3 if color==GOLD else 1.2, 'opacity=".7" stroke-linecap="round"')
        for i,(x,y) in enumerate(nodes):
            active=kind=="correction" and i in [0,2,5,6]
            col=GOLD if active or i==0 else BLUE
            c+=circle(x,y,60,"url(#glow)" if col==GOLD else "url(#ice)")
            if kind=="corridor":
                c+=rect(x-46,y-32,92,64,"#18313c",3,f'stroke="{col}" stroke-width="1.5"')
                c+=rect(x-9,y-12,18,24,col,1)+rect(x-26,y-18,9,9,col,1)+rect(x+17,y-18,9,9,col,1)+rect(x-26,y+3,9,9,col,1)+rect(x+17,y+3,9,9,col,1)
            elif i in [1,2,3]:
                c+=rect(x-32,y-26,64,52,"#173444",6,f'stroke="{col}" stroke-width="1.5"')
                c+=rect(x-20,y-12,39,3,col)+rect(x-20,y,30,3,col)+rect(x-20,y+12,35,3,col)
            else:
                c+=circle(x,y,26,"#173444",f'stroke="{col}" stroke-width="2"')+circle(x,y,7,col)
    return c
for name,kind in [("fragments","fragments"),("evidence-network","evidence"),("dependency","dependency"),("correction","correction"),("corridor","corridor")]:
    write(name+".svg",network(kind),title="Original conceptual vector artwork: "+name.replace("-"," "))
# A continuous path around two linked nodes, distinct from existing brand assets.
def mark(col=GOLD):
    return f'<g fill="none" stroke="{col}" stroke-width="5.7" stroke-linecap="round" stroke-linejoin="round"><path d="M13 32C13 14 33 8 46 23L63 42C75 57 94 50 94 32C94 14 75 8 63 23L46 42C33 57 13 50 13 32Z"/><circle cx="13" cy="32" r="4" fill="{col}" stroke="none"/><circle cx="94" cy="32" r="4" fill="{col}" stroke="none"/></g>'
write("brand.svg",mark(),title="CONTINUUM continuous-path mark for dark surfaces",w=108,h=64)
write("brand-dark.svg",mark("#102b3c"),title="CONTINUUM mark for light surfaces",w=108,h=64)
write("favicon.svg",rect(0,0,64,64,NAVY,13)+f'<g transform="translate(5 14) scale(.5)">{mark()}</g>',title="CONTINUUM icon",w=64,h=64)
# Wordmark lockups: vector type uses local fallback system fonts.
for name,col in [("wordmark.svg",GOLD),("wordmark-light.svg","#102b3c")]:
    write(name,mark(col)+txt(123,41,"CONTINUUM",28,col,'letter-spacing="4" font-weight="500"'),title="CONTINUUM identity",w=375,h=64)
write("social.svg",rect(0,0,1200,630,NAVY)+f'<g transform="translate(-150 -70) scale(.85)">{network("evidence")}</g>'+f'<g transform="translate(48 48) scale(.6)">{mark()}</g>'+txt(121,77,"CONTINUUM",22,GOLD,'letter-spacing="5"')+txt(54,268,"Information should",53,IVORY,'font-family="Georgia, serif"')+txt(54,332,"follow care.",62,IVORY,'font-family="Georgia, serif"')+txt(56,420,"Capture once. Reuse responsibly.",23,"#a9c3c5")+txt(56,457,"Preserve accountability.",23,"#a9c3c5")+txt(56,574,"TEAM AJAX  /  HACKS OF KINDNESS 2026",16,GOLD,'letter-spacing="2"'),title="CONTINUUM presentation social preview artwork",w=1200,h=630)
