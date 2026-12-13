"""Interaktywne planetarium. Rozmiary znormalizowane do widoku kamery."""
import math
import numpy as np
from silnik import rotate, translate, scale, revolve
import interfejs as ui

BODIES = (
    ("Merkury", "Planeta skalista", "Skalista powierzchnia usiana kraterami.", (.57,.51,.46), 0.02),
    ("Wenus", "Planeta skalista", "Gęste chmury zasłaniają powierzchnię.", (.98,.73,.41), -.07),
    ("Ziemia", "Planeta skalista", "Oceany i wirujące pasma chmur.", (.06,.26,.56), .42),
    ("Mars", "Planeta skalista", "Rdzawy pył i jasne czapy polarne.", (.83,.34,.17), -.39),
    ("Jowisz", "Gazowy olbrzym", "Wielka Czerwona Plama to ogromny wir.", (.89,.69,.52), .06),
    ("Saturn", "Gazowy olbrzym", "Pierścienie z okruchów skał i lodu.", (.93,.79,.53), -.31),
    ("Uran", "Lodowy olbrzym", "Oś obrotu leży prawie w płaszczyźnie orbity.", (.4,.88,.94), 1.36),
    ("Neptun", "Lodowy olbrzym", "Silne wiatry przewiewają jasne chmury.", (.18,.39,.86), -.44),
)


def rings():
    return revolve([(1.17,0.),(2.24,0.)],256)


def scene(g):
    i = g.planet
    _,_,_,color,tilt = BODIES[i]
    r = 6.7 if i == 5 else 8.15 if i == 6 else 10.
    m = rotate("z",tilt) @ rotate("x",.17) @ rotate("y",g.st*.054) @ scale(r,r,r)
    out = [("earth",m,color,1 if i==2 else 30+i)]
    if i in (5,6):
        out.append(("rings",m,(1.,1.,1.),38 if i==5 else 39))
    if i==2:
        out.append(("earth",translate(-17,5,-11) @ scale(2.1,2.1,2.1),color,12))
    return out


def begin(g,i):
    g.stage, g.planet, g.st = "planets", i % len(BODIES), 0.
    g.yaw, g.pitch, g.dist = .1, .14, 36.
    g.note_t, g.paused = 0., False
    g.sim.particles = []


def key(g,k):
    if k in ("Escape","Backspace"):
        g.to_menu()
    elif k in ("ArrowRight","d"," "):
        begin(g,g.planet+1)
    elif k in ("ArrowLeft","a"):
        begin(g,g.planet-1)
    elif k in tuple("12345678"):
        begin(g,int(k)-1)
    elif k in ("+","=","-"):
        g.dist = max(18.,min(75.,g.dist*(1.12 if k=="-" else .89)))
    elif k=="r":
        begin(g,g.planet)


def camera(g):
    cp = math.cos(g.pitch)
    eye = g.dist*np.array([math.sin(g.yaw)*cp,math.sin(g.pitch),math.cos(g.yaw)*cp])
    return eye,np.zeros(3),200000,1.,35.


def hud(g,d,w,h):
    i = g.planet
    name,group,caption,_,_ = BODIES[i]
    ui.plate(d,(32,32,368,169),183)
    ui.label(d,55,59,f"0{i+1}  /  08    •    UKŁAD SŁONECZNY",14,ui.ICE,True)
    ui.label(d,53,102,name,38,ui.WHITE,True)
    ui.label(d,55,143,group,17,ui.MUTED)
    ui.label(d,w-34,50,"ESC    Menu",16,ui.WHITE,True,"rm")
    ui.label(d,w/2,h-132,caption,18,ui.WHITE,False,"mm")
    ww = min(w-70,1060)
    left = (w-ww)*.5
    for j,(nm,_,_,_,_) in enumerate(BODIES):
        x=left+j*ww/8
        selected = j==i
        d.rounded_rectangle((x,h-103,x+ww/8-5,h-59),5,fill=ui.GOLD if selected else ui.PANEL,outline=ui.LINE)
        ui.label(d,x+ww/16-3,h-81,f"{j+1}  {nm}",15,ui.DARK if selected else ui.WHITE,True,"mm")
    ui.label(d,w/2,h-30,"←  →   Wybierz planetę        Mysz   Obróć        Kółko   Zbliż        R   Reset        F2   Ukryj HUD",15,ui.MUTED,False,"mm")

