#!/usr/bin/env python3
"""Artemis II - animowany start SLS + Orion (Python + Vulkan przez wgpu).

Instalacja:  pip install wgpu rendercanvas glfw numpy pillow
Uruchomienie: python artemis2.py

W A S D  sterowanie rakieta       strzalki / mysz  kamera     kolko  zoom
SPACJA   start / pauza            T    sekwencja automatyczna wl./wyl.
B  odrzuc boostery (SRB)          F    odrzuc panele serwisowe Oriona
L  odrzuc wieze LAS               C    oddziel czlon glowny
E  KATAPULTA SILNIKOW RS-25       K    ABORT (katapultowanie kapsuly)
+ / -  tempo czasu                R    reset            ESC  wyjscie
"""
import math
import os
import random

if os.name != "nt":
    os.environ.setdefault("WGPU_BACKEND_TYPE", "Vulkan")

import numpy as np
import wgpu
from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------- matematyka
def translate(x, y, z):
    m = np.eye(4)
    m[:3, 3] = (x, y, z)
    return m


def scale(x, y, z):
    return np.diag([x, y, z, 1.0])


def rotate(axis, a):
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4)
    i, j = {"x": (1, 2), "y": (2, 0), "z": (0, 1)}[axis]
    m[i, i] = m[j, j] = c
    m[i, j], m[j, i] = -s, s
    return m


def perspective(fovy, aspect, near, far):
    f = 1 / math.tan(fovy / 2)
    m = np.zeros((4, 4))
    m[0, 0], m[1, 1] = f / aspect, f
    m[2, 2], m[2, 3] = far / (near - far), near * far / (near - far)
    m[3, 2] = -1
    return m


def look_at(eye, target):
    f = target - eye
    f /= np.linalg.norm(f)
    r = np.cross(f, (0, 1, 0))
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    m = np.eye(4)
    m[0, :3], m[1, :3], m[2, :3] = r, u, -f
    m[:3, 3] = -m[:3, :3] @ eye
    return m


# ---------------------------------------------------------------- siatki
def revolve(profile, seg=40):
    """Bryla obrotowa z listy (promien, y). Kazdy odcinek ma wlasne normalne."""
    out = []
    for (r0, y0), (r1, y1) in zip(profile, profile[1:]):
        dr, dy = r1 - r0, y1 - y0
        ln = math.hypot(dr, dy) or 1
        nr, ny = dy / ln, -dr / ln
        for i in range(seg):
            a, b = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg

            def v(r, y, t):
                return (r * math.cos(t), y, r * math.sin(t),
                        nr * math.cos(t), ny, nr * math.sin(t))

            p00, p01, p10, p11 = v(r0, y0, a), v(r0, y0, b), v(r1, y1, a), v(r1, y1, b)
            out += [p00, p10, p11, p00, p11, p01]
    return np.array(out, np.float32)


def box():
    out = []
    for axis in range(3):
        for s in (-1, 1):
            n = [0, 0, 0]
            n[axis] = s
            u, w = (axis + 1) % 3, (axis + 2) % 3
            q = []
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, -1), (1, 1), (-1, 1)):
                p = [0, 0, 0]
                p[axis], p[u], p[w] = s * .5, a * .5, b * .5
                q.append(p + n)
            out += q
    return np.array(out, np.float32)


ORANGE = (0.80, 0.36, 0.08)
WHITE = (0.90, 0.90, 0.92)
GREY = (0.45, 0.46, 0.50)
DARK = (0.12, 0.12, 0.14)
SILVER = (0.70, 0.72, 0.76)
RED = (0.75, 0.08, 0.06)


class Part:
    """Czesc rakiety: lista (nazwa_siatki, macierz_lokalna, kolor, material)."""

    def __init__(self, name, origin):
        self.name = name
        self.origin = np.array(origin, float)  # pozycja w ukladzie rakiety
        self.items = []
        self.free = None  # po odlaczeniu: dict(m, v, w, age)

    def add(self, mesh, color, local=None, mat=0):
        self.items.append((mesh, np.eye(4) if local is None else local, color, mat))
        return self


# ---------------------------------------------------------------- symulacja
TIMELINE = [(129, "srb"), (193, "fair"), (198, "las"), (482, "meco"), (494, "core")]
ALT = [(0, 0), (20, 1.2), (56, 8), (72, 13), (129, 48), (198, 90), (300, 130), (482, 160), (900, 185)]
VEL = [(0, 0), (20, 110), (56, 340), (72, 480), (129, 1400), (198, 1900), (300, 2900), (482, 7600), (900, 7800)]


def interp(table, t):
    xs, ys = zip(*table)
    return float(np.interp(t, xs, ys))


class Sim:
    def __init__(self):
        self.meshes = {}
        rng = random.Random(3)
        self.trees = []
        while len(self.trees) < 420:
            x, z = rng.uniform(-600, 250), rng.uniform(-600, 450)
            if math.hypot(x, z) > 130 and abs(x + 6) > 22 and not (-600 < x < -440 and z < -580) and not (-45 < x < 110 and 0 < z < 440):
                self.trees.append((x, z, rng.uniform(5, 12)))
        self.reset()

    # ---- budowa modelu
    def build(self):
        m = self.meshes
        m["core"] = revolve([(0, 0), (4.2, 0), (4.2, 64), (0, 64)])
        m["lvsa"] = revolve([(4.2, 0), (2.6, 9)])
        m["icps"] = revolve([(0, 0), (2.55, 0), (2.55, 9), (0, 9)])
        m["srb"] = revolve([(0, 0), (1.85, 0), (1.85, 46), (.15, 53), (0, 53)], 28)
        m["nozzle"] = revolve([(1.3, 0), (1.18, .45), (.98, 1.1), (.72, 1.9), (.5, 2.6), (.7, 3.2)], 32)
        m["plume"] = revolve([(.75, 0), (1.25, -.12), (1.05, -.35), (.55, -.7), (0, -1)], 32)
        m["pipe"] = revolve([(1, 0), (1, 1)], 12)
        m["tree"] = revolve([(0, 0), (1, .15), (0, 1)], 7)
        m["band"] = revolve([(1.9, 0), (1.9, .8)], 28)
        m["sm"] = revolve([(0, 0), (2.55, 0), (2.55, 4.5), (0, 4.5)])
        m["capsule"] = revolve([(0, 0), (2.5, 0), (2.4, .4), (1.0, 3.2), (0, 3.4)])
        m["las"] = revolve([(0, 0), (.55, 0), (.55, 9), (.8, 9.3), (.45, 11.5), (0, 13)], 20)
        m["cover"] = revolve([(2.65, 0), (2.65, 1), (1.0, 4.6), (.55, 5.2)])
        m["chute"] = revolve([(5, 0), (4.2, 2.2), (2.4, 3.6), (0, 4.1)], 24)
        m["box"] = box()
        m["rod"] = revolve([(.5, 0), (.5, 1)], 8)

        core = Part("core", (0, 0, 0)).add("core", ORANGE, mat=4).add("lvsa", ORANGE, translate(0, 64, 0), 4)
        for y in (.5, 22, 43, 49, 63.6):  # pierscienie
            core.add("pipe", (.55, .24, .07), translate(0, y, 0) @ scale(4.3, .5, 4.3), 4)
        for a in (.9, 2.25, 4.0, 5.4):  # rurociagi wzdluz zbiornika
            core.add("pipe", (.62, .30, .10), translate(4.35 * math.cos(a), 2, 4.35 * math.sin(a)) @ scale(.22, 47, .22), 4)
        core.add("pipe", DARK, translate(0, -.6, 0) @ scale(3.9, 1.6, 3.9), 6)

        # Pierścienie konstrukcyjne, żebra sekcji międzyzbiornikowej i obejmy
        for y in (1.3, 21.7, 42.6, 48.6, 63.1, 64.):
            core.add("pipe", (.84,.45,.16), translate(0,y,0) @ scale(4.29,.21,4.29), 4)
        for k in range(56):
            m = rotate("y", math.tau*k/56)
            core.add("box", (.71,.29,.069), m @ translate(4.22,46.,0) @ scale(.11,5.6,.12), 4)
        for y in (3., 12., 22., 31., 40., 48.):
            for a in (.9, 2.25, 4.0, 5.4):
                core.add("pipe", GREY, translate(4.35*math.cos(a),y,4.35*math.sin(a)) @ scale(.257,.28,.257), 6)

        engines = []
        for i, (x, z) in enumerate(((2, 2), (-2, 2), (-2, -2), (2, -2))):
            e = Part(f"eng{i}", (x, -3.2, z))
            e.add("nozzle", (.30, .27, .25), mat=6).add("pipe", SILVER, translate(0, 2.9, 0) @ scale(.75, .9, .75), 6)
            engines.append(e)

        boosters = []
        for s in (-1, 1):
            b = Part(f"srb{s}", (s * 6.2, -1, 0)).add("srb", WHITE, mat=5)
            for y in (2, 17, 32, 45):
                b.add("band", DARK, translate(0, y, 0), 6)
            b.add("nozzle", DARK, translate(0, -2.4, 0) @ scale(1.2, .8, 1.2), 6)
            for k in range(4):  # stateczniki / wsporniki
                b.add("box", GREY, rotate("y", k * math.pi / 2 + .785) @ translate(2.0, 1.2, 0) @ scale(.7, 2.2, .18), 6)
            b.add("band", RED, translate(0, 44, 0) @ scale(1.0, 1.4, 1.0))
            for y in (1., 9., 16., 24., 31., 38., 45.7):
                b.add("band", (.67,.68,.71), translate(0,y,0) @ scale(1.015,.25,1.015), 6)
            for side in (-1,1):
                b.add("box", (.83,.82,.8), translate(.2,23,side*1.86) @ scale(.32,43,.13), 5)
            b.add("band", DARK, translate(0,0,0) @ scale(1.04,1.55,1.04), 6)
            boosters.append(b)

        icps = Part("icps", (0, 73, 0)).add("icps", WHITE, mat=5).add("band", ORANGE, translate(0, 7.5, 0) @ scale(1.36, 1, 1.36))

        orion = Part("orion", (0, 82, 0)).add("sm", SILVER, mat=6)
        for a in range(4):  # panele sloneczne - zlozone pod oslonami
            r = rotate("y", a * math.pi / 2 + math.pi / 4)
            orion.add("box", (0.08, 0.12, 0.35), r @ translate(2.7, 2.2, 0) @ scale(.12, 4, 1.3), 3)

        capsule = Part("capsule", (0, 86.5, 0)).add("capsule", (.62, .63, .66), mat=7)
        for y,r,h in ((0,2.52,.23),(.3,2.46,.11),(3.16,1.06,.22),(3.38,.88,.13)):
            capsule.add("pipe", DARK, translate(0,y,0) @ scale(r,h,r), 6)
        for a in (-.43,.43,2.68,3.60):
            frame = rotate("y",a) @ translate(0,1.86,1.675) @ rotate("x",-.47)
            capsule.add("box",(.2,.22,.27),frame @ scale(.8,.71,.12),6)
            capsule.add("box",(.04,.1,.18),frame @ translate(0,0,.07) @ scale(.65,.55,.06),7)

        las = Part("las", (0, 86.5, 0)).add("cover", WHITE).add("las", WHITE, translate(0, 5, 0))
        las.add("band", RED, translate(0, 13.5, 0) @ scale(.34, 1, .34))
        for a in range(4):
            las.add("nozzle", DARK, rotate("y", a * math.pi / 2) @ translate(.75, 12.6, 0) @ rotate("z", .5) @ scale(.3, .4, .3))

        fairs = []
        for i in range(3):
            f = Part(f"fair{i}", (0, 82, 0))
            a0 = i * 2 * math.pi / 3
            for k in range(8):
                a = a0 + (k + .5) * (2 * math.pi / 3) / 8
                f.add("box", WHITE, mat=0, local=rotate("y", -a) @ translate(2.85, 2.25, 0) @ scale(.15, 4.6, 2.25))
            f.out = np.array([math.cos(a0 + math.pi / 3), 0, math.sin(a0 + math.pi / 3)])
            fairs.append(f)

        self.core, self.engines, self.boosters, self.fairs = core, engines, boosters, fairs
        self.icps, self.orion, self.capsule, self.las = icps, orion, capsule, las
        self.parts = [core, *engines, *boosters, icps, orion, capsule, las, *fairs]

    def reset(self):
        self.build()
        self.t = -6.0
        self.running = False
        self.auto = True
        self.warp = 4.0
        self.done = set()
        self.aborted = False
        self.abort_age = 0.0
        self.clock = 0.0
        self.tilt = np.zeros(2)  # wychylenie od sterowania (x, z) [rad]
        self.drift = np.zeros(2)  # zejscie z kursu [m]
        self.stick = np.zeros(2)
        self.particles = []  # [pos, vel, wiek, czas_zycia, rozmiar, kolor, dym]
        self.msg = "SPACJA = start"

    # ---- zdarzenia
    def rocket_matrix(self):
        pitch = -1.25 * min(max((self.t - 10) / 470, 0), 1) ** .6
        shake = 0
        if self.running and 0 <= self.t < 80:
            shake = math.sin(self.t * 91) * .08
        tx, tz = self.tilt
        return (translate(shake, 45, 0) @ rotate("z", -tx) @ rotate("x", tz) @ rotate("z", pitch)
                @ translate(0, -45, 0))

    def detach(self, part, vel, spin):
        """vel w ukladzie rakiety [m/s], spin [rad/s]."""
        if part.free:
            return
        root = self.rocket_matrix()
        part.free = dict(m=root @ translate(*part.origin), v=root[:3, :3] @ np.array(vel, float),
                         w=spin, age=0.0)

    def event(self, name):
        if name in self.done or self.t < 0 or (self.aborted and name != "engines"):
            return
        self.done.add(name)
        if name == "srb":
            for b in self.boosters:
                s = math.copysign(1, b.origin[0])
                self.detach(b, (s * 7, -9, 0), (0, 0, -s * .12))
            self.msg = "Separacja boosterow SRB"
        elif name == "fair":
            for f in self.fairs:
                self.detach(f, f.out * 7 + (0, -5, 0), (f.out[2] * .5, 0, -f.out[0] * .5))
            self.msg = "Panele modulu serwisowego odrzucone"
        elif name == "las":
            self.detach(self.las, (5, 22, 3), (.15, 0, -.2))
            self.msg = "Wieza LAS odrzucona"
        elif name == "meco":
            self.msg = "MECO - silniki glowne wylaczone"
        elif name == "core":
            self.done.update(("meco", "srb"))
            self.detach(self.core, (0, -6, 0), (.03, 0, .05))
            for e in self.engines:
                if not e.free:
                    self.detach(e, (0, -6, 0), (.03, 0, .05))
            for b in self.boosters:  # boostery nie moga zostac w powietrzu
                self.detach(b, (math.copysign(7, b.origin[0]), -9, 0), (0, 0, 0))
            self.msg = "Separacja czlonu glownego - leci ICPS + Orion"
        elif name == "engines":
            if self.core.free:
                self.msg = "Silniki odlecialy juz z czlonem glownym"
                return
            for e in self.engines:
                x, z = e.origin[0], e.origin[2]
                self.detach(e, (x * 4.5, -15, z * 4.5), (random.uniform(-3, 3), random.uniform(-2, 2), random.uniform(-3, 3)))
                for _ in range(60):
                    self.spawn((e.free["m"] @ (0, 3, 0, 1))[:3], np.random.normal(0, 14, 3), .8, 1.0, (1, .65, .2, 1), False)
            self.done.add("meco")
            self.msg = "KATAPULTA SILNIKOW RS-25!"

    def abort(self):
        if self.aborted or self.t < 0 or "las" in self.done:
            self.msg = "ABORT z LAS mozliwy tylko od startu do odrzucenia wiezy"
            return
        self.aborted = True
        self.abort_age = 0.0
        for p in (self.capsule, self.las):
            self.detach(p, (16, 75, 8), (0, 0, -.12))
        self.msg = "ABORT! Kapsula katapultowana"

    # ---- krok czasu
    def spawn(self, pos, vel, life, size, color, smoke):
        self.particles.append([np.array(pos, float), np.array(vel, float), 0.0, life, size, color, smoke])

    def flame(self, m, origin, size, color, n, smoke=False):
        for _ in range(n):
            p = (m @ (*(np.array(origin) + np.random.normal(0, .25 * size, 3) * (1, .2, 1)), 1))[:3]
            d = m[:3, :3] @ np.array([random.gauss(0, 3), -random.uniform(35, 60), random.gauss(0, 3)])
            self.spawn(p, d, random.uniform(.2, .45), size * random.uniform(.8, 1.4), color, False)
            if smoke:
                self.spawn(p + d * .56, d * .84 + np.random.normal(0, 4, 3), random.uniform(2, 3.5), size * 2.2,
                           (.78, .77, .77, .16), True)

    def step(self, dt_real):
        self.clock += dt_real
        if not self.running:
            return
        dt_sim = dt_real * (1.0 if self.t < 0 else self.warp)
        prev, self.t = self.t, self.t + dt_sim
        if prev < 0 <= self.t:
            self.msg = "LIFTOFF!"
        if self.auto:
            for when, name in TIMELINE:
                if prev < when <= self.t:
                    self.event(name)
        if np.any(self.stick) and self.t > 3:  # na platformie stery sa zablokowane
            self.tilt += self.stick * .5 * dt_real
            n = np.linalg.norm(self.tilt)
            if n > .6:
                self.tilt *= .6 / n
        elif self.auto:  # komputer pokladowy prostuje tor
            self.tilt *= math.exp(-.5 * dt_real)
        if self.t >= 0 and not self.aborted:
            self.drift += self.tilt * 90 * dt_real

        dt = dt_real  # ruch odlaczonych czesci w czasie rzeczywistym (lepiej widac)

        for part in self.parts:
            f = part.free
            if not f:
                continue
            f["age"] += dt
            ab = self.aborted and part in (self.capsule, self.las)
            if ab:
                self.fly_abort(part, f, dt)
            else:
                f["v"][1] -= 3.5 * dt
            rot = rotate("x", f["w"][0] * dt) @ rotate("y", f["w"][1] * dt) @ rotate("z", f["w"][2] * dt)
            pos = f["m"][:3, 3] + f["v"] * dt
            f["m"] = f["m"] @ rot
            f["m"][:3, 3] = pos
        if self.aborted:
            self.abort_age += dt

        # plomienie
        root = self.rocket_matrix()
        burning = self.t > -5 and "meco" not in self.done and not self.aborted
        if burning:
            for e in self.engines:
                self.flame(root, e.origin + (0, .3, 0), .9, (.45, .65, 1.0, .8), 3)
        if self.t >= 0 and "srb" not in self.done:
            for b in self.boosters:
                self.flame(root, b.origin + (0, -2.5, 0), 1.9, (1.0, .55, .15, .9), 5,
                           smoke=self.t < 90 and random.random() < .5)
        if "core" in self.done and self.t > 505:
            self.flame(root, (0, 72.5, 0), .8, (.5, .6, 1.0, .5), 2)  # RL10 na ICPS
        if self.aborted and self.abort_age < 2.5:
            self.flame(self.las.free["m"], (0, 17, 0), 1.3, (1, .75, .3, 1), 8, True)

        for e in self.engines:  # wyrzucone silniki jeszcze chwile plona
            if e.free and "core" not in self.done and e.free["age"] < 2.5:
                self.flame(e.free["m"], (0, 0, 0), 1.0, (.45, .65, 1.0, .9), 3)

        for p in self.particles:
            p[2] += dt
            p[0] += p[1] * dt
            if p[6]:
                p[1] *= math.exp(-.6*dt)
                p[1][1] -= 18*dt
        self.particles = [p for p in self.particles if p[2] < p[3]][-5000:]

    def fly_abort(self, part, f, dt):
        age = self.abort_age
        if age < 2.5:
            f["v"][1] += 12 * dt
        elif age < 5:
            f["v"][1] -= 14 * dt
            if part is self.las:
                f["v"][0] += 30 * dt
        elif part is self.capsule:  # spadochrony
            f["v"] += (np.array([0, -9, 0]) - f["v"]) * min(1, 2 * dt)
            f["w"] = (0, 0, 0)
            r = f["m"][:3, :3]
            r += (np.eye(3) - r) * min(1, 1.5 * dt)
            self.msg = "Spadochrony otwarte - zaloga bezpieczna"
        else:
            f["v"][1] -= 9 * dt

    # ---- lista obiektow do narysowania
    def altitude_km(self):
        return interp(ALT, max(self.t, 0))

    def focus(self):
        if self.aborted:
            return self.capsule.free["m"][:3, 3] + (0, 6, 0)
        y = 82 if "core" in self.done else 46
        return (self.rocket_matrix() @ (0, y, 0, 1))[:3]

    def scene(self):
        objs = []
        root = self.rocket_matrix()
        for p in self.parts:
            if p.free and p.free["age"] > 14 and not (self.aborted and p is self.capsule):
                continue
            base = p.free["m"] if p.free else root @ translate(*p.origin)
            for mesh, local, color, mat in p.items:
                objs.append((mesh, base @ local, color, mat))

        if self.aborted and self.abort_age > 5:
            cm = self.capsule.free["m"]
            grow = min(1, (self.abort_age - 5) / 1.5)
            for i, a in enumerate((0, 2.1, 4.2)):
                off = np.array([math.cos(a) * 6, 20, math.sin(a) * 6])
                col = ORANGE if i % 2 else WHITE
                objs.append(("chute", cm @ translate(*off) @ scale(grow, grow, grow), col, 11))
                for k in range(6):
                    end = off + (5 * grow * math.cos(k), 0, 5 * grow * math.sin(k))
                    d = end - (0, 3, 0)
                    ln = np.linalg.norm(d)
                    y = d / ln
                    x = np.cross(y, (0, 0, 1))
                    x /= np.linalg.norm(x)
                    m = np.eye(4)
                    m[:3, 0], m[:3, 1], m[:3, 2] = x * .15, d, np.cross(x, y) * .15
                    m[:3, 3] = (0, 3, 0)
                    objs.append(("rod", cm @ m, SILVER, 0))

        # pioropusze ognia (shader addytywny, material 20 = paliwo stale, 21 = wodor)
        vac = min(1, self.altitude_km() / 90)
        ignite = min(1, max(0, (self.t + 4) / 3))
        if ignite > 0 and not self.aborted:
            if "meco" not in self.done:
                for e in self.engines:
                    base = e.free["m"] if e.free else root @ translate(*e.origin)
                    if not e.free or (e.free["age"] < 2.5 and "core" not in self.done):
                        w = .95 * (1 + 1.8 * vac)
                        objs.append(("plume", base @ translate(0, .1, 0) @ scale(w, 17 * ignite, w), (.3, .55, 1.0), 21))
            if self.t >= 0 and "srb" not in self.done:
                for bst in self.boosters:
                    w = 2.0 * (1 + 1.6 * vac)
                    objs.append(("plume", root @ translate(*bst.origin) @ translate(0, -2.2, 0) @ scale(w, 46, w),
                                 (1.0, .5, .12), 20))

        h = self.altitude_km() * 1000
        if h < GROUND_LIMIT:
            objs += self.ground_objects(translate(-self.drift[0], -8 - h, -self.drift[1]), h)
        else:
            R = 3000
            objs.append(("earth", translate(0, -R - 60 - min(self.altitude_km(), 200) * .8, 0)
                         @ rotate("z", self.t * .0006 + self.drift[0] * 2e-5) @ rotate("x", -self.drift[1] * 2e-5)
                         @ scale(R, R, R), (.03, .16, .45), 1))
        return objs

    def ground_objects(self, g, h):
        o = [("box", g @ translate(0, -3, 0) @ scale(40000, 1, 40000), (.16, .30, .12), 2),
             ("box", g @ translate(0, -.5, 0) @ scale(54, 5, 54), (.55, .54, .50), 8),
             ("box", g @ translate(0, 2.2, 14) @ scale(16, .6, 26), (.10, .09, .09), 8)]
        tx = -20
        red = (.62, .10, .05)
        for dx in (-3.5, 3.5):
            for dz in (-3.5, 3.5):
                o.append(("box", g @ translate(tx + dx, 57, dz) @ scale(.9, 110, .9), red, 9))
        for k in range(14):
            y = 6 + k * 8
            o.append(("box", g @ translate(tx, y, 0) @ scale(8, .5, 8), GREY, 9))
            for side, sgn in (("z", 1), ("z", -1)):
                for tilt in (-.72, .72):
                    o.append(("box", g @ translate(tx, y + 4, 3.5 * sgn) @ rotate("z", tilt) @ scale(.3, 10.4, .3), red, 9))
            o.append(("box", g @ translate(tx - 3.6, y + 4, 0) @ scale(.3, 8, .3), red, 9))
            for side in (-1, 1):
                o.append(("box", g @ translate(tx + side*3.5, y+4, 0) @ rotate("x", .72*side) @ scale(.33,10.4,.33), red,9))
                o.append(("box", g @ translate(tx, y+.9, side*4.25) @ scale(9.2,.13,.12), (.9,.5,.08),9))
                for dx in (-4.,0.,4.):
                    o.append(("box",g @ translate(tx+dx,y+.5,side*4.25) @ scale(.13,1.,.13), GREY,9))
                o.append(("box", g @ translate(tx+side*3.92,y-.34,4.) @ scale(.82,.37,.45), (1.,.79,.49),13))
            o.append(("box", g @ translate(tx,y-.1,0) @ scale(9.35,.54,8.7), (.38,.4,.45),9))
        for x in (-1.6,-.65,.4,1.9):
            o.append(("pipe",g @ translate(tx+x,2,-1) @ scale(.35,111,.35),SILVER,6))
        for x in (-6.2, 6.2):
            for z in (-1.7,1.7):
                o.append(("box",g @ translate(x,4.5,z) @ scale(2.,5.,1.4),DARK,9))
                o.append(("box",g @ translate(x,6.65,z) @ scale(2.1,.55,1.55),(.92,.56,.11),9))
        for z in (-22.,22.):
            for x in range(-24,25,4):
                o.append(("box",g @ translate(x,2.15,z) @ scale(1.8,.12,.43),(.91,.67,.15),9))
        for x in (-25.,25.):
            for z in range(-22,23,4):
                o.append(("box",g @ translate(x,2.25,z) @ scale(.67,.45,.67),(.96,.54,.12),13))
        for x in range(-25,26,5):
            o.append(("box",g @ translate(x,-.29,27.1) @ scale(3.92,2.35,.23),(.19,.21,.23),9))
            for y in (-1.,.1):
                o.append(("box",g @ translate(x,y,27.26) @ scale(3.72,.16,.15),SILVER,6))
        o.append(("pipe", g @ translate(tx, 112, 0) @ scale(.3, 16, .3), SILVER, 6))
        for y in (40, 70, 92):
            swing = min(1, max(0, (self.t + 1) / 2))
            o.append(("box", g @ translate(tx + 3, y, 0) @ rotate("y", swing * 1.5) @ translate(6, 0, 0)
                      @ scale(12, .9, 1.5), SILVER, 9))
        for x, z in ((48, -48), (-58, -40), (40, 55)):  # maszty odgromowe
            o.append(("pipe", g @ translate(x, -3, z) @ scale(.7, 135, .7), (.75, .75, .78), 6))
            o.append(("box", g @ translate(x, 132, z) @ scale(1.35, 1.35, 1.35), RED, 13))
        # zbiornik wody i kuliste zbiorniki paliwa
        o.append(("pipe", g @ translate(-70, -3, 45) @ scale(1.6, 70, 1.6), WHITE, 5))
        for x, z, rr in ((-70, 45, 9), (95, -75, 12), (-105, -90, 12)):
            yy = 70 if x == -70 else 10
            if yy == 10:
                for a in range(6):
                    o.append(("pipe",g @ translate(x+8*math.cos(a*math.tau/6),-3,z+8*math.sin(a*math.tau/6)) @ scale(.55,9,.55),GREY,6))
            o.append(("earth_lo", g @ translate(x, yy, z) @ scale(rr, rr, rr), WHITE, 5))
        # hangar montazowy w oddali
        v = g @ translate(-520, 0, -650)
        o.append(("box", v @ translate(0, 62, 0) @ scale(130, 130, 100), (.72, .72, .70), 8))
        o.append(("box", v @ translate(-30, 62, 50.6) @ scale(26, 112, 1), (.14, .16, .20), 0))
        for i in range(7):
            o.append(("box", v @ translate(34, 96 - i * 5, 50.6) @ scale(44, 2.6, 1), RED, 0))
        o.append(("box", v @ translate(34, 112, 50.6) @ scale(44, 14, 1), (.04, .08, .35), 0))
        if h < 2500:
            for x, z, sz in self.trees:
                o.append(("tree", g @ translate(x, -3, z) @ scale(sz * .45, sz, sz * .45), (.07, .20, .07), 0))
        return o


# ---------------------------------------------------------------- shadery
def shader(name):
    with open(os.path.join(os.path.dirname(__file__), name), encoding="utf-8") as src:
        return src.read()


SCENE = shader("scena.wgsl")
POST = shader("obraz.wgsl")

# ---------------------------------------------------------------- renderer
HUD_SIZE = (620, 215)
MAX_OBJS = 4096
MAX_PART = 8000
GROUND_LIMIT = 9000
CAM_SIZE = 3 * 64 + 8 * 16
SHADOW = 4096
HDR = "rgba16float"


class Renderer:
    def __init__(self, device, fmt, sim):
        self.dev, self.sim = device, sim
        meshes = dict(sim.meshes)
        for name, rings, seg in (("earth", 96, 160), ("earth_lo", 14, 20)):
            prof = [(math.sin(math.pi * i / rings), -math.cos(math.pi * i / rings)) for i in range(rings + 1)]
            meshes[name] = revolve(prof, seg)
            meshes[name][:, 3:] = meshes[name][:, :3]  # gładkie normalne kuli
        self.ranges, chunks, start = {}, [], 0
        for name, v in meshes.items():
            self.ranges[name] = (start, len(v))
            start += len(v)
            chunks.append(v)
        U, T, S = wgpu.BufferUsage, wgpu.TextureUsage, wgpu.ShaderStage
        self.vbuf = device.create_buffer_with_data(data=np.concatenate(chunks), usage=U.VERTEX)
        self.cam_buf = device.create_buffer(size=CAM_SIZE, usage=U.UNIFORM | U.COPY_DST)
        self.obj_buf = device.create_buffer(size=MAX_OBJS * 80, usage=U.STORAGE | U.COPY_DST)
        self.part_buf = device.create_buffer(size=MAX_PART * 32, usage=U.VERTEX | U.COPY_DST)
        self.shadow_view = device.create_texture(
            size=(SHADOW, SHADOW, 1), format="depth32float",
            usage=T.RENDER_ATTACHMENT | T.TEXTURE_BINDING).create_view()

        bgl0 = device.create_bind_group_layout(entries=[
            {"binding": 0, "visibility": S.VERTEX | S.FRAGMENT, "buffer": {"type": "uniform"}},
            {"binding": 1, "visibility": S.VERTEX, "buffer": {"type": "read-only-storage"}}])
        bgl1 = device.create_bind_group_layout(entries=[
            {"binding": 0, "visibility": S.FRAGMENT, "texture": {"sample_type": "depth"}},
            {"binding": 1, "visibility": S.FRAGMENT, "sampler": {"type": "comparison"}},
            {"binding": 2, "visibility": S.FRAGMENT, "texture": {"view_dimension": "3d", "sample_type": "float"}},
            {"binding": 3, "visibility": S.FRAGMENT, "sampler": {"type": "filtering"}}])
        # Sześcienna tekstura szumu. Sprzętowa interpolacja zamiast ośmiu haszy na próbkę.
        noise_tex = device.create_texture(size=(64, 64, 64), dimension="3d", format="r8unorm",
                                          usage=T.TEXTURE_BINDING | T.COPY_DST)
        voxels = np.random.default_rng(42).integers(0, 256, (64, 64, 64), dtype=np.uint8)
        device.queue.write_texture({"texture": noise_tex}, voxels, {"bytes_per_row": 64, "rows_per_image": 64},
                                   (64, 64, 64))
        noise_sam = device.create_sampler(min_filter="linear", mag_filter="linear",
                                          address_mode_u="repeat", address_mode_v="repeat", address_mode_w="repeat")
        self.bg0 = device.create_bind_group(layout=bgl0, entries=[
            {"binding": 0, "resource": {"buffer": self.cam_buf}},
            {"binding": 1, "resource": {"buffer": self.obj_buf}}])
        self.bg1 = device.create_bind_group(layout=bgl1, entries=[
            {"binding": 0, "resource": self.shadow_view},
            {"binding": 1, "resource": device.create_sampler(compare="less", mag_filter="linear", min_filter="linear")},
            {"binding": 2, "resource": noise_tex.create_view()},
            {"binding": 3, "resource": noise_sam}])
        lay_scene = device.create_pipeline_layout(bind_group_layouts=[bgl0, bgl1])
        lay_shadow = device.create_pipeline_layout(bind_group_layouts=[bgl0])
        mod = device.create_shader_module(code=SCENE)

        def attrs(stride, fmtname, size, step):
            return [{"array_stride": stride, "step_mode": step, "attributes": [
                {"format": fmtname, "offset": 0, "shader_location": 0},
                {"format": fmtname, "offset": size, "shader_location": 1}]}]

        def pipe(vs, fs, buffers, blend=None, write=True):
            target = {"format": HDR}
            if blend:
                comp = {"src_factor": "src-alpha", "dst_factor": blend, "operation": "add"}
                target["blend"] = {"color": comp, "alpha": comp}
            return device.create_render_pipeline(
                layout=lay_scene, vertex={"module": mod, "entry_point": vs, "buffers": buffers},
                primitive={"topology": "triangle-list", "cull_mode": "none"},
                depth_stencil={"format": "depth32float", "depth_write_enabled": write, "depth_compare": "less-equal"},
                multisample={"count": 4},
                fragment={"module": mod, "entry_point": fs, "targets": [target]})

        mesh_attr = attrs(24, "float32x3", 12, "vertex")
        inst = attrs(32, "float32x4", 16, "instance")
        self.sky_pipe = pipe("vs_sky", "fs_sky", [], write=False)
        self.mesh_pipe = pipe("vs", "fs", mesh_attr)
        self.plume_pipe = pipe("vs", "fs_plume", mesh_attr, "one", False)
        self.glow_pipe = pipe("vs_p", "fs_glow", inst, "one", False)
        self.smoke_pipe = pipe("vs_p", "fs_smoke", inst, "one-minus-src-alpha", False)
        self.shadow_pipe = device.create_render_pipeline(
            layout=lay_shadow,
            vertex={"module": mod, "entry_point": "vs_shadow", "buffers": [{
                "array_stride": 24, "step_mode": "vertex",
                "attributes": [{"format": "float32x3", "offset": 0, "shader_location": 0}]}]},
            primitive={"topology": "triangle-list", "cull_mode": "none"},
            depth_stencil={"format": "depth32float", "depth_write_enabled": True, "depth_compare": "less"})

        # postprocessing: bloom + tonemapping
        post = device.create_shader_module(code=POST)
        self.sampler = device.create_sampler(mag_filter="linear", min_filter="linear")

        def post_pipe(fs, target, bindings):
            entries = [{"binding": b, "visibility": S.FRAGMENT,
                        **({"sampler": {"type": "filtering"}} if b == 1 else {"buffer": {"type": "uniform"}} if b == 7
                           else {"texture": {"sample_type": "float"}})}
                       for b in bindings]
            bgl = device.create_bind_group_layout(entries=entries)
            return device.create_render_pipeline(
                layout=device.create_pipeline_layout(bind_group_layouts=[bgl]),
                vertex={"module": post, "entry_point": "vs", "buffers": []},
                primitive={"topology": "triangle-list"},
                fragment={"module": post, "entry_point": fs, "targets": [{"format": target}]}), bgl

        self.bright = post_pipe("fs_bright", HDR, (0, 1))
        self.down = post_pipe("fs_down", HDR, (0, 1))
        self.final = post_pipe("fs_final", fmt, (0, 1, 2, 3, 4, 5, 6, 7))
        self.fx_buf = device.create_buffer(size=48, usage=U.UNIFORM | U.COPY_DST)
        self.shadows = True
        self.level = 2
        self.hud_tex = device.create_texture(size=(*HUD_SIZE, 1), format="rgba8unorm",
                                             usage=T.TEXTURE_BINDING | T.COPY_DST)
        self.size = None
        self.font = ImageFont.load_default(size=17)
        self.yaw, self.pitch, self.dist = 0.55, 0.06, 185.0
        self.last_hud = None

    def resize(self, w, h):
        T = wgpu.TextureUsage

        def tex(tw, th, fmt, samples=1):
            usage = T.RENDER_ATTACHMENT | (T.TEXTURE_BINDING if samples == 1 else 0)
            return self.dev.create_texture(size=(max(1, tw), max(1, th), 1), format=fmt,
                                           usage=usage, sample_count=samples).create_view()

        self.size = (w, h)
        self.msaa = tex(w, h, HDR, 4)
        self.depth = tex(w, h, "depth32float", 4)
        self.hdr = tex(w, h, HDR)
        self.mips = [tex(w >> i, h >> i, HDR) for i in range(1, 5)]

        def group(pipe_bgl, views):
            return self.dev.create_bind_group(layout=pipe_bgl[1], entries=[
                {"binding": b, "resource": v} for b, v in views])

        sources = [self.hdr] + self.mips[:-1]
        self.down_groups = [group(self.bright if i == 0 else self.down, [(0, src), (1, self.sampler)])
                            for i, src in enumerate(sources)]
        self.final_group = group(self.final, [(0, self.hdr), (1, self.sampler)]
                                 + [(2 + i, m) for i, m in enumerate(self.mips)]
                                 + [(6, self.hud_tex.create_view()), (7, {"buffer": self.fx_buf})])

    def update_hud(self):
        s = self.sim
        t = s.t
        clock = f"T{'-' if t < 0 else '+'}{int(abs(t)) // 60:02d}:{int(abs(t)) % 60:02d}"
        lines = [
            f"ARTEMIS II   {clock}   tempo x{s.warp:g}   auto: {'TAK' if s.auto else 'NIE'}",
            f"wysokosc ~{s.altitude_km():.1f} km    predkosc ~{interp(VEL, max(t, 0)) * 3.6:,.0f} km/h".replace(",", " "),
            s.msg,
            f"odchylenie od kursu: {np.linalg.norm(s.drift):.0f} m",
            "WASD stery   strzalki/mysz kamera   kolko zoom",
            "SPACJA start/pauza  T auto  +/- tempo  R reset",
            "B boostery  F panele  L wieza LAS  C czlon glowny",
            "E katapulta silnikow   K abort kapsuly",
        ]
        if s.aborted:
            lines[1] = "tryb awaryjny"
        key = tuple(lines)
        if key == self.last_hud:
            return
        self.last_hud = key
        img = Image.new("RGBA", HUD_SIZE, (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((8, 8, 500, 208), 10, fill=(5, 10, 20, 150), outline=(120, 170, 255, 120))
        for i, line in enumerate(lines):
            color = (255, 190, 80, 255) if i == 2 else (235, 240, 250, 255)
            d.text((20, 16 + i * 23), line, font=self.font, fill=color)
        self.dev.queue.write_texture({"texture": self.hud_tex}, img.tobytes(),
                                     {"bytes_per_row": HUD_SIZE[0] * 4}, (*HUD_SIZE, 1))

    def camera(self, w, h):
        s = self.sim
        target = s.focus()
        cp = math.cos(self.pitch)
        eye = target + self.dist * np.array([math.sin(self.yaw) * cp, math.sin(self.pitch), math.cos(self.yaw) * cp])
        alt = s.altitude_km() * 1000
        if alt < 6000:  # kamera nie schodzi pod ziemie
            eye[1] = max(eye[1], -6 - alt)
        view = look_at(eye, target.copy())
        vp = perspective(math.radians(45), w / h, 1.0, 60000) @ view

        sun = np.array([0.55, 0.62, 0.56])
        sun /= np.linalg.norm(sun)
        ext = max(110.0, min(self.dist * .9, 260.0))
        lview = look_at(target + sun * 500, target.copy())
        ortho = np.diag([1 / ext, 1 / ext, -1 / 1000, 1.0])
        light = ortho @ lview

        env = (max(s.t, 0) + s.clock, min(1.0, s.altitude_km() / 55), alt, 0)
        data = np.concatenate([vp.T.ravel(), np.linalg.inv(vp).T.ravel(), light.T.ravel(),
                               [*eye, 1], [*view[0, :3], 0], [*view[1, :3], 0], [*sun, 0],
                               env, [s.drift[0], 0, s.drift[1], 0], [0, 0, 0, 0], self.planet]).astype(np.float32)
        self.dev.queue.write_buffer(self.cam_buf, 0, data)
        return eye

    def draw(self, texture):
        w, h = texture.size[0], texture.size[1]
        if self.size != (w, h):
            self.resize(w, h)
        s = self.sim
        objs = sorted(s.scene()[:MAX_OBJS], key=lambda o: o[0])
        self.planet = next(([*m[:3, 3], np.linalg.norm(m[:3, 0])] for _, m, _, mat in objs if mat == 1),
                           [0., 0., 0., 0.])
        eye = self.camera(w, h)
        data = np.zeros((len(objs), 20), np.float32)
        for i, (_, m, color, mat) in enumerate(objs):
            data[i, :16] = m.T.ravel()
            data[i, 16:] = (*color, mat)
        self.dev.queue.write_buffer(self.obj_buf, 0, data)

        smoke, glow = [], []
        for pos, _, age, life, size, color, is_smoke in s.particles:
            k = age / life
            if is_smoke:
                smoke.append((*pos, size * (1 + 3 * k), *color[:3], color[3] * min(1, k * 6) * (1 - k) * 2.0))
            else:
                glow.append((*pos, size * (1 + 1.5 * k), color[0] * 2.2, color[1] * (1 - .6 * k) * 2.2,
                             color[2] * (1 - .8 * k) * 2.2, color[3] * (1 - k) * .55))
        smoke.sort(key=lambda r: -float(np.sum((np.array(r[:3]) - eye) ** 2)))
        parts = np.array((smoke + glow)[:MAX_PART], np.float32)
        if len(parts):
            self.dev.queue.write_buffer(self.part_buf, 0, parts)
        self.update_hud()
        enc = self.dev.create_command_encoder()

        def runs(keep):
            """(nazwa, pierwszy indeks, liczba) dla sasiednich obiektow z ta sama siatka."""
            out = []
            for i, o in enumerate(objs):
                if not keep(o):
                    continue
                if out and out[-1][0] == o[0] and out[-1][1] + out[-1][2] == i:
                    out[-1][2] += 1
                else:
                    out.append([o[0], i, 1])
            return out

        def meshes_draw(rp, keep):
            for name, start, n in runs(keep):
                first, count = self.ranges[name]
                rp.draw(count, n, first, start)

        # 1. cienie
        rp = enc.begin_render_pass(color_attachments=[], depth_stencil_attachment={
            "view": self.shadow_view, "depth_clear_value": 1.0, "depth_load_op": "clear", "depth_store_op": "store"})
        rp.set_pipeline(self.shadow_pipe)
        rp.set_bind_group(0, self.bg0)
        rp.set_vertex_buffer(0, self.vbuf)
        if self.shadows and getattr(getattr(s, "game", None), "stage", "") != "planets":
            meshes_draw(rp, lambda o: o[3] not in (1, 2, 12, 20, 21) and o[0] != "veg_grass")
        rp.end()

        # 2. scena HDR z MSAA
        rp = enc.begin_render_pass(
            color_attachments=[{"view": self.msaa, "resolve_target": self.hdr, "clear_value": (0, 0, 0, 1),
                                "load_op": "clear", "store_op": "store"}],
            depth_stencil_attachment={"view": self.depth, "depth_clear_value": 1.0,
                                      "depth_load_op": "clear", "depth_store_op": "store"})
        rp.set_bind_group(0, self.bg0)
        rp.set_bind_group(1, self.bg1)
        rp.set_pipeline(self.mesh_pipe)
        rp.set_vertex_buffer(0, self.vbuf)
        meshes_draw(rp, lambda o: o[3] not in (20, 21))
        rp.set_pipeline(self.sky_pipe)
        rp.draw(3)
        ns = min(len(smoke), MAX_PART)
        if ns:
            rp.set_pipeline(self.smoke_pipe)
            rp.set_vertex_buffer(0, self.part_buf)
            rp.draw(6, ns, 0, 0)
        rp.set_pipeline(self.plume_pipe)
        rp.set_vertex_buffer(0, self.vbuf)
        meshes_draw(rp, lambda o: o[3] in (20, 21))
        if len(parts) > ns:
            rp.set_pipeline(self.glow_pipe)
            rp.set_vertex_buffer(0, self.part_buf)
            rp.draw(6, len(parts) - ns, 0, ns)
        rp.end()

        # 3. bloom i obraz koncowy
        def fullscreen(view, pipe, group):
            rp = enc.begin_render_pass(color_attachments=[
                {"view": view, "clear_value": (0, 0, 0, 1), "load_op": "clear", "store_op": "store"}])
            rp.set_pipeline(pipe[0])
            rp.set_bind_group(0, group)
            rp.draw(3)
            rp.end()

        for i, view in enumerate(self.mips):
            fullscreen(view, self.bright if i == 0 else self.down, self.down_groups[i])
        fullscreen(texture.create_view(), self.final, self.final_group)
        self.dev.queue.submit([enc.finish()])


# ---------------------------------------------------------------- okno
def stick_from_keys(held, yaw):
    """WASD wzgledem kamery -> kierunek wychylenia w swiecie (x, z)."""
    ax = ("d" in held) - ("a" in held)
    ay = ("w" in held) - ("s" in held)
    return np.array([ax * math.cos(yaw) - ay * math.sin(yaw), -ax * math.sin(yaw) - ay * math.cos(yaw)])


def main():
    import time
    from rendercanvas.glfw import RenderCanvas, loop

    canvas = RenderCanvas(title="Artemis II - Vulkan", size=(1280, 800),
                          update_mode="continuous", max_fps=60)
    adapter = wgpu.gpu.request_adapter_sync(canvas=canvas, power_preference="high-performance")
    print(f"GPU: {adapter.info['device']}  backend: {adapter.info['backend_type']}")
    device = adapter.request_device_sync()
    context = canvas.get_context("wgpu")
    fmt = context.get_preferred_format(adapter).removesuffix("-srgb")
    context.configure(device=device, format=fmt)

    sim = Sim()
    r = Renderer(device, fmt, sim)
    state = {"last": time.perf_counter(), "drag": None}
    held = set()

    def on_key(ev):
        k = ev["key"].lower() if len(ev["key"]) == 1 else ev["key"]
        events = {"b": "srb", "f": "fair", "l": "las", "c": "core", "e": "engines"}
        if k == " ":
            sim.running = not sim.running
            sim.msg = "Odliczanie..." if sim.running and sim.t < 0 else ("" if sim.running else "PAUZA")
        elif k in events:
            sim.event(events[k])
        elif k == "k":
            sim.abort()
        elif k == "t":
            sim.auto = not sim.auto
        elif k == "r":
            sim.reset()
            held.clear()
        elif k in ("+", "="):
            sim.warp = min(32, sim.warp * 2)
        elif k == "-":
            sim.warp = max(1, sim.warp / 2)
        elif k == "Escape":
            canvas.close()

    def on_hold(ev):
        k = ev["key"].lower() if len(ev["key"]) == 1 else ev["key"]
        (held.add if ev["event_type"] == "key_down" else held.discard)(k)

    def on_pointer(ev):
        if ev["event_type"] == "pointer_down" and ev["button"] == 1:
            state["drag"] = (ev["x"], ev["y"])
        elif ev["event_type"] == "pointer_up":
            state["drag"] = None
        elif state["drag"]:
            x, y = state["drag"]
            r.yaw -= (ev["x"] - x) * .008
            r.pitch = min(1.4, max(-.5, r.pitch + (ev["y"] - y) * .006))
            state["drag"] = (ev["x"], ev["y"])

    def on_wheel(ev):
        r.dist = min(900, max(20, r.dist * math.exp(ev["dy"] * .0012)))

    canvas.add_event_handler(on_key, "key_down")
    canvas.add_event_handler(on_hold, "key_down", "key_up")
    canvas.add_event_handler(on_pointer, "pointer_down", "pointer_up", "pointer_move")
    canvas.add_event_handler(on_wheel, "wheel")

    def frame():
        now = time.perf_counter()
        dt, state["last"] = min(now - state["last"], .05), now
        sim.stick = stick_from_keys(held, r.yaw)
        r.yaw += (("ArrowRight" in held) - ("ArrowLeft" in held)) * 1.6 * dt
        r.pitch = min(1.4, max(-.5, r.pitch + (("ArrowUp" in held) - ("ArrowDown" in held)) * 1.0 * dt))
        sim.step(dt)
        r.draw(context.get_current_texture())

    canvas.request_draw(frame)
    loop.run()


if __name__ == "__main__":
    main()
