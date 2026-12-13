"""Interfejs Oriona. Współrzędne w pikselach wirtualnego ekranu HUD."""
import math
import os
from functools import lru_cache

from PIL import ImageFont

WHITE = (244, 249, 253, 255)
MUTED = (171, 195, 211, 255)
GOLD = (255, 158, 66, 255)
ICE = (109, 220, 247, 255)
GREEN = (102, 235, 190, 255)
DARK = (5, 15, 26, 255)
LINE = (109, 153, 183, 105)
PANEL = (4, 14, 26, 217)
ACTIONS = ("1", "2", "3", "4", "5", "6")
LABELS = ("Pełna misja", "Kokpit i start", "Lot orbitalny", "Powrót na Ziemię", "Gra przez Wi-Fi", "Planety")


@lru_cache(maxsize=42)
def font(size, bold=False):
    filename = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(os.path.join(os.path.dirname(__file__), filename), size)


def label(d, x, y, msg, size=16, color=WHITE, bold=False, anchor="lm"):
    d.text((round(x), round(y)), msg, font=font(size, bold), fill=color, anchor=anchor)


def plate(d, box, a=217):
    x,y,x1,y1 = box
    d.rounded_rectangle(box, 7, fill=(*DARK[:3],a),outline=LINE)
    d.line((x+10,y,x+42,y),fill=ICE,width=2)


def insignia(d,x,y,r):
    # Sierp, orbita i ślad lotu
    d.ellipse((x-r,y-r,x+r,y+r),outline=WHITE,width=max(1,int(r*.08)))
    pts = []
    for i in range(90):
        t = i*.056-.3
        u,v = math.cos(t)*r*1.35, math.sin(t)*r*.35
        pts.append((x+.85*u+.53*v,y-.53*u+.85*v))
    d.line(pts, fill=GOLD, width=max(2,int(r*.11)))
    d.polygon([(x-r*.36,y+r*.49),(x+r*.08,y-r*.7),(x+r*.38,y+r*.39),(x,y+.05*r)],fill=WHITE)
    d.ellipse((x+.82*r,y-.89*r,x+1.09*r,y-.62*r),fill=GOLD)


def keycap(d,x,y,key,width=31,active=False):
    outline = (105,64,25,170) if active else (113,146,170,155)
    d.rounded_rectangle((x,y-13,x+width,y+13),4,outline=outline)
    label(d,x+width/2,y,key,13,DARK if active else WHITE,True,"mm")


def geometry(w,h):
    left = int(min(.058*w,.10*h))
    width = min(int(w*.364), 465)
    top = int((h-770)*.42)+37
    return left,width,top


def hits(w,h):
    x,b,y = geometry(w,h)
    rects = [(x,y+155+i*53,x+b,y+203+i*53,key) for i,key in enumerate(ACTIONS)]
    rects += [(x,y+494+i*38,x+b,y+531+i*38,key) for i,key in enumerate(("n","t","g"))]
    rects += [(x,h-86,x+152,h-40,"F1"), (x+172,h-86,x+302,h-40,"Escape")]
    return rects


def menu(g,d,w,h,day,quality):
    x,b,y = geometry(w,h)
    # Płynne przejście od typografii do sceny 3D
    for i in range(int(w*.73)):
        t = max(0.,min(1., (i/w-.205)/.42))
        fade = 1.-t*t*(3.-2.*t)
        d.line((i,0,i,h),fill=(3,11,23,int(248*fade)))
    insignia(d,x+23,y+15,19)
    label(d,x+62,y+16,"O R I O N    /    M I S J A   K S I Ę Ż Y C O W A",13,MUTED,True)
    size = int(b/6.09)
    label(d,x-4,y+95,"ARTEMIS",size,WHITE,True)
    label(d,x-4+d.textlength("ARTEMIS",font=font(size,True))+16,y+95,"II",size,GOLD,True)
    for i, (x0,y0,x1,y1,key) in enumerate(hits(w,h)[:6]):
        selected = i == g.selected
        col = DARK if selected else WHITE
        mid = (y0+y1)//2
        if selected:
            d.rounded_rectangle((x0,y0,x1,y1),6,fill=GOLD)
        else:
            d.line((x0+2,y1+2,x1-2,y1+2),fill=(59,74,89,222))
        keycap(d,x0+14,mid,"ENTER" if selected else key,65 if selected else 31,selected)
        label(d,x0+(96 if selected else 65),mid,LABELS[i],20,col,True)
        if i==4:
            label(d,x1-45,mid,"2–4",15,DARK if selected else ICE,True,"rm")
        if selected:
            d.line([(x1-26,mid-6),(x1-20,mid),(x1-26,mid+6)],fill=DARK,width=3)
    for i,(k,name,val) in enumerate((("N","Pilot",g.name),("T","Pora dnia",day.capitalize()),("G","Grafika",quality.capitalize()))):
        mid = y+513+i*38
        keycap(d,x+14,mid,k)
        label(d,x+65,mid,name,16,MUTED)
        label(d,x+b-12,mid,val,16,WHITE,True,"rm")
    if g.best:
        label(d,x+14,y+633,f"Rekord   {g.best:,} pkt".replace(","," "),14,ICE,True)
    keycap(d,x,h-63,"F1",37)
    label(d,x+49,h-63,"Sterowanie",15)
    keycap(d,x+172,h-63,"ESC",44)
    label(d,x+228,h-63,"Wyjdź",15)
    label(d,x,h-24,"Nieoficjalna gra fanowska, niezwiązana z NASA",12,MUTED)
    d.rounded_rectangle((w-266,h-62,w-33,h-26),5,fill=(4,14,25,178),outline=LINE)
    d.ellipse((w-248,h-48,w-240,h-40),fill=GOLD)
    label(d,w-226,h-44,"KENNEDY  /  LC–39B",14,WHITE,True)
    if g.typing is not None or g.help_open:
        cx,cy=w//2,h//2
        d.rectangle((0,0,w,h),fill=(0,5,14,182))
        if g.typing is not None:
            plate(d,(cx-282,cy-117,cx+282,cy+117),253)
            label(d,cx,cy-69,"Imię pilota",24,WHITE,True,"mm")
            label(d,cx,cy,g.typing+"_",32,GOLD,True,"mm")
            label(d,cx,cy+73,"ENTER   Zapisz           ESC   Anuluj",16,MUTED,False,"mm")
        else:
            plate(d,(cx-300,cy-265,cx+300,cy+265),253)
            label(d,cx-260,cy-214,"Sterowanie",30,WHITE,True)
            for i,(key,what) in enumerate((("WASD","Ruch, stery i jazda"),("Shift / Spacja","Bieg / skok lub hamulec"),("E","Wsiądź lub wejdź"),("Mysz / strzałki","Obrót kamery"),("Kółko myszy","Zbliżenie"),("V / F2","Zmień widok / ukryj HUD"),("M / F11","Dźwięk / pełny ekran"),("G / Esc","Grafika / pauza"))):
                label(d,cx-258,cy-153+i*42,key,17,ICE,True)
                label(d,cx-55,cy-153+i*42,what,17)
            label(d,cx-258,cy+215,"ESC    Wróć do menu",16,GOLD,True)


def stage_info(d,title,name,score):
    width = max(270, d.textlength(title,font=font(21,True))+48, d.textlength(f"{name}   /   {score} pkt",font=font(15))+50)
    plate(d,(22,22,22+width,99))
    label(d,42,48,title,21,WHITE,True)
    label(d,42,78,f"{name}   /   {score} pkt",15,ICE)


def telemetry(d,w,t,clock,altitude,speed,warp):
    x=w-300
    plate(d,(x,22,w-22,172))
    label(d,x+18,51,clock,30,WHITE,True)
    label(d,w-40,51,f"×{warp:g}  ±",15,GOLD,True,"rm")
    d.line((x+17,78,w-39,78),fill=LINE)
    for i,(title,value,unit) in enumerate((("Wysokość",f"{altitude:.1f}","km"),("Prędkość",f"{speed:.0f}","km/h"))):
        y=105+i*37
        label(d,x+18,y,title,15,MUTED)
        label(d,w-88,y,value,20,ICE,True,"rm")
        label(d,w-78,y,unit,13,WHITE)


def cockpit(g,d,w,h,speed,items):
    """Przyrządy, rama, kontrolki i lista czynności dla całej załogi."""
    top,bottom = int(.075*h),int(h*.50)
    for t,col in ((18,(8,14,20)),(10,(57,69,82)),(6,(18,28,40)),(0,(29,41,54))):
        d.rectangle((0,0,w,top+t),fill=col)
        d.rectangle((0,bottom-t,w,h),fill=col)
        for side in (-1,1):
            x=0 if side==1 else w
            d.polygon([(x,top),(x+side*(.10*w+t),top),(x+side*(.04*w+t),bottom),(x,bottom)], fill=col)
        m=w/2
        d.polygon([(m-.027*w-t,top),(m+.027*w+t,top),(m+.014*w+t,bottom),(m-.014*w-t,bottom)],fill=col)
    for side in (.31,.69):
        for j in range(7):
            x=w*side+(j-3)*29
            d.rounded_rectangle((x-8,top-29,x+8,top-20),2,fill=ICE if j%3==0 else (113,133,145))
    for j in range(6):
        x=w/2
        y=top+35+j*(bottom-top-70)/5
        d.ellipse((x-4,y-4,x+4,y+4),fill=(83,96,109),outline=DARK)
        d.line((x-2,y+2,x+2,y-2),fill=DARK)
    d.rectangle((0,bottom+17,w,h), fill=(14,23,33))
    d.line((0,bottom+17,w,bottom+17),fill=(84,96,108),width=2)
    s=g.sim
    step=5 if g.stage=="ascent" else g.done
    for i, (name,a,b) in enumerate((
        ("01   /   LOT",("Wysokość",f"{s.altitude_km():.1f} km"),("Prędkość",f"{speed:.0f} km/h")),
        ("02   /   KABINA",("Ciśnienie","101,3 kPa"),("Tlen","21 %")),
        ("03   /   SYSTEMY",("Właz","Zamknięty" if step>=1 else "Otwarty"),("LAS","Gotowy" if step>=4 else "Oczekuje")))):
        x=int(w*(.052+i*.304))
        y=bottom+40
        ww=int(.285*w)
        d.rounded_rectangle((x-9,y-9,x+ww+9,y+134),10,fill=(38,51,61),outline=(93,107,117))
        d.rounded_rectangle((x,y,x+ww,y+125),6,fill=(3,14,22),outline=(6,10,14),width=2)
        label(d,x+17,y+23,name,14,ICE,True)
        d.ellipse((x+ww-24,y+17,x+ww-16,y+25),fill=GREEN if i!=2 or step>=4 else GOLD)
        d.line((x+16,y+42,x+ww-16,y+42), fill=(37,65,84))
        for j,(k,v) in enumerate((a,b)):
            yy=y+65+j*34
            label(d,x+17,yy,k,17,MUTED)
            label(d,x+ww-17,yy,v,18,WHITE,True,"rm")
    if g.stage=="cockpit":
        y=bottom+203
        label(d,w*.055,y,"PRZED STARTEM",15,ICE,True)
        label(d,w*.055,y+47,f"{step} / 5",34,WHITE,True)
        for i,item in enumerate(items):
            yy=y+i*30
            c=GREEN if i<step else GOLD if i==step else MUTED
            label(d,w*.29,yy,"✓" if i<step else str(i+1),17,c,True)
            label(d,w*.32,yy,item+g.owner_tag("check",i),17,c,i==step)
        for i in range(5):
            x=w*.055+i*36
            d.rounded_rectangle((x,y+83,x+29,y+88),2,fill=GREEN if i<step else (49,71,86))
