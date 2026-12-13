"""Sterowanie ruchem w osi Y skierowanej do góry. Kąt 0 odpowiada +Z."""
import math
import numpy as np


def krok(g,dt):
    h = g.held
    ax,ay = ("d" in h)-("a" in h), ("w" in h)-("s" in h)
    c,s = math.cos(g.yaw),math.sin(g.yaw)
    move = np.array([ax*c-ay*s, 0., -ax*s-ay*c])
    n = np.linalg.norm(move)
    speed = 7.5 if "Shift" in h else 3.75
    if g.stage == "arm":
        speed = 3.8 if "Shift" in h else 2.35
    target = move * (speed / max(1., n))
    g.walk_vel += (target-g.walk_vel) * (1.-math.exp(-dt*(15 if n else 24)))
    if np.linalg.norm(g.walk_vel)<.02:
        g.walk_vel[:] = 0.
    start = g.pos.copy()
    for i in (0,2):
        new = g.pos.copy()
        new[i] += g.walk_vel[i]*dt
        if g.can_walk(new):
            g.pos[i] = new[i]
        else:
            g.walk_vel[i] = 0.
    length = np.linalg.norm(g.pos-start)
    if n:
        want = math.atan2(move[0],move[2])
        delta = math.atan2(math.sin(want-g.heading),math.cos(want-g.heading))
        g.heading += delta*(1.-math.exp(-17*dt))
    before = math.floor(g.phase / math.pi)
    g.phase += length * (2.12 if speed>5 else 2.86)
    stride = min(1., length/max(dt*3.4,.001)) if g.vy==0 else .12
    g.swing += (stride-g.swing) * (1-math.exp(-16*dt))
    if g.vy==0 and math.floor(g.phase / math.pi) != before:
        g.audio.graj("krok")
    return speed


def jazda(g,dt):
    # Model rowerowy. Przy jeździe w stronę -Z dodatni kąt skręca w lewo.
    h = g.held
    axis = ("a" in h) - ("d" in h)
    gas = ("w" in h) - ("s" in h)
    v = g.van_v
    g.brake = " " in h or gas*v < -.1
    if g.brake:
        v = math.copysign(max(0.,abs(v)-(15. if " " in h else 10.5)*dt),v)
    elif gas:
        v += (6.6 if gas>0 else 4.)*gas*dt
    else:
        v = math.copysign(max(0.,abs(v)-1.2*dt),v)
    offroad = abs(g.van[0]+6)>10 and g.van[2]>85
    v *= math.exp(-(.10 + (.92 if offroad else 0.))*dt)
    g.van_v = max(-5.3,min(23.,v))
    max_angle = .59/(1.+.009*v*v)
    g.steer += (axis*max_angle-g.steer)*(1.-math.exp(-dt*(8. if axis else 12.)))
    dist = g.van_v*dt
    change = dist*math.tan(g.steer)/4.18
    mid = g.van_h+change*.5
    new = g.van + np.array([math.sin(mid),0,math.cos(mid)])*dist
    x,z = new[0],new[2]
    outside = not (-63<x<51 and 46<z<413)
    obstacle = (14<x and 340<z<370) or (28<x and 306<z<318) or (86<z<99 and abs(x+6)>10)
    if outside or obstacle:
        g.van_v = 0.
    else:
        g.van = new
        g.van_h += change
        g.drive_roll = (g.drive_roll + dist/.55)%math.tau
    g.drive_time += dt
    if h & {"ArrowLeft","ArrowRight"}:
        g.view_delay = 1.25
    g.view_delay = max(0.,g.view_delay-dt)
    if not g.view_delay:
        delta = g.van_h + math.pi - g.yaw
        g.yaw += math.atan2(math.sin(delta),math.cos(delta))*(1.-math.exp(-5.8*dt))
