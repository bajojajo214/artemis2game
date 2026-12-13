#!/usr/bin/env python3
"""ARTEMIS II - gra. Od drogi na wyrzutnie, przez Ksiezyc, po wodowanie."""
import json
import math
import os
import random
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import interfejs as UI
import planety
import ruch
import modele as M
import silnik as S
from silnik import rotate, scale, translate
from dzwiek import Dzwiek

HERE = os.path.dirname(os.path.abspath(__file__))
G = -10.5                       # poziom ziemi w swiecie
PAD_H, ARM_H = 4.5, 96.5        # wysokosci nad ziemia: platforma, pomost zalogi
SUIT = (.95, .40, .03)
DARK, WHITE, GREY, SILVER, RED = S.DARK, S.WHITE, S.GREY, S.SILVER, S.RED
CONFIG = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "artemis2gra", "gracz.json")
PORY = ["dzień", "złoty wieczór", "noc"]
JAKOSC = ["niska", "średnia", "wysoka"]
SKALA = [.6, .85, 1.0]


def wykryj_imie():
    """Imie z konta systemowego (pelna nazwa), a gdy jej brak - z loginu."""
    kandydaci = []
    try:
        import pwd
        konto = pwd.getpwuid(os.getuid())
        kandydaci = [konto.pw_gecos.split(",")[0], konto.pw_name]
    except (ImportError, KeyError, AttributeError):
        pass
    kandydaci += [os.environ.get("USER", ""), os.environ.get("USERNAME", "")]
    for tekst in kandydaci:
        slowa = tekst.replace(".", " ").replace("_", " ").replace("-", " ").split()
        if slowa:
            imie = "".join(c for c in slowa[0] if c.isalpha())[:16]
            if len(imie) > 1 and imie.lower() not in ("user", "root", "admin", "uzytkownik", "linux", "cachyos", "live"):
                return imie[0].upper() + imie[1:]
    return "Astronauta"


def wczytaj():
    try:
        with open(CONFIG, encoding="utf-8") as f:
            dane = json.load(f)
        return dane if isinstance(dane, dict) else {}
    except (OSError, ValueError):
        return {}

CHECKLIST = ["Zamknij i zablokuj właz", "Przełącz na zasilanie wewnętrzne", "Sprawdź ciśnienie w kabinie",
             "Uzbrój system ratunkowy LAS", "Zgłoś: GO FOR LAUNCH"]
# (nazwa zdarzenia, czas misji, klawisz, opis)
STAGES = [("srb", 129, "b", "odrzuć boostery"), ("fair", 193, "f", "odrzuć panele modułu serwisowego"),
          ("las", 198, "l", "odrzuć wieżę ratunkową"), ("core", 490, "c", "oddziel człon główny")]


def font(size, bold=False):
    try:
        return ImageFont.truetype(os.path.join(HERE, "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"), size)
    except OSError:
        return ImageFont.load_default(size=size)


def road_free(x, z, margin):
    """Czy w tym miejscu moze cos rosnac (poza drogami, budynkami, woda)."""
    if math.hypot(x, z) < 98 or x > 285 - margin:
        return False
    if abs(x + 6) < 13 + margin and 0 < z < 480:
        return False
    if abs(z - 70 - 18 * math.sin(x * .012)) < 4 + margin and x < 300:
        return False
    for x0, x1, z0, z1 in ((-12, 80, 298, 385), (-190, -110, 228, 272), (-212, -168, 88, 152), (126, 174, 184, 216),
                           (-600, -440, -720, -580), (45, 75, 25, 55), (-76, -52, -25, 5), (4, 22, 90, 106)):
        if x0 - margin < x < x1 + margin and z0 - margin < z < z1 + margin:
            return False
    return True


_veg = {}


def vegetation():
    if not _veg:
        _veg.update(M.vegetation(road_free))
    return _veg


# ------------------------------------------------------------------ rakieta w grze
class GameSim(S.Sim):
    def __init__(self, game):
        self.game = game
        super().__init__()

    def build(self):
        super().build()
        self.meshes.update(M.meshes())
        self.meshes["rings"] = planety.rings()
        self.meshes.update({name: v[0] for name, v in vegetation().items()})
        self.trees = []  # stare stozki zastepuje nowa roslinnosc

    def reset(self):
        super().reset()
        self.t = -600.0
        self.auto = False
        self.warp = 4.0
        self.msg = ""

    def scene(self):
        g = self.game
        if g.stage == "planets":
            return planety.scene(g)
        if g.stage in ("orbit", "tli", "moon", "reentry"):
            return g.space_scene()
        if g.view() == "splash":
            return [("box", translate(0,-11,0) @ scale(40000,1,40000),(.05,.2,.4),2)] + g.splash_scene()
        objs = super().scene()
        if g.stage in ("walk", "drive", "walkpad", "elevator", "arm", "menu"):
            objs += g.people_scene()
        return objs

    def ground_objects(self, g, h):
        o = super().ground_objects(g, h)
        base = g @ translate(0, -2.5, 0)

        def box(x, y, z, sx, sy, sz, color, mat=0, rot=None):
            m = base @ translate(x, y, z)
            if rot is not None:
                m = m @ rot
            o.append(("box", m @ scale(sx, sy, sz), color, mat))

        # budynek zalogi (kwatery astronautow)
        box(40, 6, 355, 46, 12, 22, (.80, .78, .72), 8)
        box(40, 12.4, 355, 48, .8, 24, (.30, .30, .33), 8)
        box(16.9, 2, 345, .3, 4, 4, WHITE, 14)
        for i in range(8):
            box(22 + i * 5.2, 7.5, 343.9, 3, 3.2, .2, WHITE, 14)
        box(40, 11, 343.9, 20, 1.2, .2, (.04, .08, .35))
        # droga dla pieszych, latarnie, barierki
        box(6, .05, 345, 22, .1, 7, (.45, .44, .42), 8)
        for z in range(80, 340, 36):
            for x in (-18, 6):
                o.append(("pipe", base @ translate(x, 0, z) @ scale(.14, 7, .14), SILVER, 6))
                box(x, 7.1, z, .9, .25, .5, (1.0, .92, .65), 13)
        # pochylnia na platforme
        ang = math.atan2(PAD_H, 17)
        box(-12, PAD_H / 2 - .2, 35.5, 9, .4, 17.6, (.52, .51, .48), 8, rotate("x", ang))
        # szyb windy + pomost zalogi
        for dx in (-1.6, 1.6):
            for dz in (-1.6, 1.6):
                box(-20 + dx, ARM_H / 2 + 2, 6 + dz, .25, ARM_H, .25, SILVER, 9)
        y = self.game.lift_y
        box(-20, y - .15, 6, 3.4, .3, 3.4, (.9, .75, .05), 9)
        box(-20, y + 3.0, 6, 3.4, .2, 3.4, (.9, .75, .05), 9)
        for dx in (-1.6, 1.6):
            box(-20 + dx, y + 1.5, 6, .1, 3, .1, (.9, .75, .05), 9)
        if self.t < -8:
            box(-20, ARM_H - .2, 2.2, 3.4, .4, 6.6, GREY, 9)        # od windy
            box(-11, ARM_H - .2, 0, 16.6, .4, 2.6, GREY, 9)         # nad rakiete
            for dz in (-1.25, 1.25):
                box(-11, ARM_H + 1.1, dz, 16.6, .12, .12, (.9, .75, .05), 9)
                for k in range(9):
                    box(-19 + k * 2, ARM_H + .55, dz, .12, 1.1, .12, (.9, .75, .05), 9)
            box(-2.75, ARM_H + 1.2, 0, .2, 2.3, 1.7, (.04, .05, .07), 7)   # wlaz
            box(-3.6, ARM_H + 2.6, 0, 2.0, .3, 2.8, WHITE, 5)              # "bialy pokoj"
        for sx in (-52, 52):  # maszty z reflektorami
            for sz in (-52, 52):
                o.append(("pipe", base @ translate(sx, 0, sz) @ scale(.35, 4, .35), GREY, 6))
                box(sx, 4.3, sz, 2.4, 1.2, 2.4, (1.0, .96, .85), 13)
        o += M.site(base, road_free)
        if h < 2500:
            near = h < 400
            for name, (_, color, mat) in vegetation().items():
                if near or name not in ("veg_grass", "veg_rock"):
                    o.append((name, base, color, mat))
        return o


class GameRenderer(S.Renderer):
    def __init__(self, device, fmt, game):
        self.game = game
        super().__init__(device, fmt, game.sim)
        self.hud_next = 0

    def resize(self, w, h):
        T = S.wgpu.TextureUsage
        ratio = max(1., 1100 / w, 770 / h)
        if h > 1060 and w > 1550:
            ratio = max(970/h, 1440/w)
        self.hud_wh = (max(1, round(w * ratio)), max(1, round(h * ratio)))
        self.hud_tex = self.dev.create_texture(size=(*self.hud_wh, 1), format="rgba8unorm",
                                               usage=T.TEXTURE_BINDING | T.COPY_DST)
        self.hud_next = 0
        self.level = self.game.quality
        sc = SKALA[self.level]
        super().resize(max(16, int(w * sc)), max(16, int(h * sc)))
        self.size = (w, h)

    def draw(self, texture):
        if self.size is not None and self.level != self.game.quality:
            self.size = None  # przebuduj bufory po zmianie jakosci
        self.shadows = self.game.quality > 0
        super().draw(texture)

    def update_hud(self):
        now = time.perf_counter()
        if now < self.hud_next:
            return
        self.hud_next = now + getattr(self.game, "hud_every", .066)
        w, h = self.hud_wh
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        if not self.game.no_hud or self.game.paused or self.game.stage in ("menu","wifi","lobby","result","cockpit"):
            self.game.draw_hud(ImageDraw.Draw(img), w, h)
        self.dev.queue.write_texture({"texture": self.hud_tex}, img.tobytes(), {"bytes_per_row": w * 4}, (w, h, 1))

    def camera(self, w, h):
        g = self.game
        eye, target, env_alt, space, ext = g.camera()
        view = S.look_at(np.array(eye, float), np.array(target, float))
        near = .25 if g.stage in ("walk", "walkpad", "drive", "arm", "elevator") else 1.0
        vp = S.perspective(math.radians(g.fov), w / h, near, 60000) @ view
        if g.stage in ("menu", "wifi", "lobby"):
            vp[0] += .41 * vp[3]  # zostaw miejsce na menu po lewej
        g.vp = vp
        tod = 0 if space > .9 else g.tod
        sun = np.array([(0.55, 0.62, 0.56), (-0.095, 0.145, -0.985), (-0.35, 0.34, -0.87)][tod])
        if g.stage == "planets":
            sun = np.array([-.83,.46,.74])
        if g.stage == "moon":
            sun = np.array([-.83, .31, .46])
        sun /= np.linalg.norm(sun)
        lview = S.look_at(np.array(target, float) + sun * 500, np.array(target, float))
        light = np.diag([1 / ext, 1 / ext, -1 / 1000, 1.0]) @ lview
        drift = (24500, 0) if g.view() == "splash" else self.sim.drift
        env = (g.clock, space, env_alt, tod)
        fire, nozzle = g.engine_glow()
        data = np.concatenate([vp.T.ravel(), np.linalg.inv(vp).T.ravel(), light.T.ravel(),
                               [*eye, 1], [*view[0, :3], 0], [*view[1, :3], 0], [*sun, 2 * ext / S.SHADOW],
                               env, [drift[0], 0, drift[1], g.quality], fire, self.planet]).astype(np.float32)
        self.dev.queue.write_buffer(self.cam_buf, 0, data)

        def screen(p):
            c = vp @ (*p, 1)
            if c[3] <= 0:
                return None
            return c[0] / c[3] * .5 + .5, .5 - c[1] / c[3] * .5

        sunpos = screen(np.array(eye, float) + sun * 1000)
        strength = 0.0
        if sunpos and -.2 < sunpos[0] < 1.2 and -.2 < sunpos[1] < 1.2 and g.stage != "cockpit" and not g.first:
            strength = (.36, .34, .12)[tod]
        haze = (0, 0, .1, 0)
        if nozzle is not None:
            pos = screen(nozzle)
            if pos:
                dist = np.linalg.norm(np.array(eye) - nozzle)
                haze = (pos[0], pos[1] + .04, min(.45, 28 / max(dist, 1)), 1.0)
        fx = np.array([*(sunpos or (.5, .5)), strength, g.clock, g.quality, tod, space, w / h, *haze], np.float32)
        self.dev.queue.write_buffer(self.fx_buf, 0, fx)
        return np.array(eye, float)


# ------------------------------------------------------------------ gra
class Game:
    def __init__(self, sound=True):
        cfg = wczytaj()
        self.name = str(cfg.get("imie") or wykryj_imie())[:16]
        self.tod = cfg.get("pora", 1) if cfg.get("pora", 1) in (0, 1, 2) else 1
        self.quality = cfg.get("jakosc", 2) if cfg.get("jakosc", 2) in (0, 1, 2) else 2
        self.auto_quality = "jakosc" not in cfg
        best = cfg.get("rekord", 0)
        self.best = best if isinstance(best, int) else 0
        self.typing = None
        self.audio = Dzwiek()
        self.audio.on = sound
        self.fonts = {k: font(*v) for k, v in {"s": (16,), "m": (20,), "b": (24, True), "l": (40, True), "xl": (76, True)}.items()}
        self.clock = 0.0
        self.held = set()
        self.quit = False
        self.paused = False
        self.lift_y = PAD_H
        self.fov = 50
        self.sim = GameSim(self)
        self.to_menu()

    # ---------------- stan
    def to_menu(self):
        self.sim.reset()
        self.stage = "menu"
        self.no_hud = self.help_open = False
        self.selected = 0
        self.success, self.alt, self.no_engines = False, 1.0, 0
        self.drive_roll = self.steer = self.view_delay = 0.
        self.walk_vel = np.zeros(3)
        self.brake = False
        self.burning = False
        self.score = 0
        self.report = []
        self.lift_y = PAD_H
        self.yaw, self.pitch, self.dist = 2.2, .08, 190.0
        self.first = False
        self.paused = False
        self.note, self.note_t = "", 0.0

    def say(self, text, sec=5.0, snd=None):
        self.note, self.note_t = text, sec
        if snd:
            self.audio.graj(snd)

    say_local = say

    # ---- miejsca rozszerzane przez gre przez siec (razem.py)
    def owner_tag(self, task, i=0):
        return ""

    def is_aboard(self):
        return False

    def result_hint(self):
        return "[ENTER] menu"

    def pause_text(self):
        return "PAUZA", "[ESC] wróć     [Q] menu"

    def points(self, label, value):
        value = int(max(0, value))
        self.score += value
        self.report.append((label, value))

    def set_stage(self, stage):
        self.stage, self.st = stage, 0.0
        self.walk_vel[:] = 0
        self.view_delay = 0.
        self.sim.particles = []
        if stage == "walk":
            self.pos = np.array([7.0, 0.0, 341.0])
            self.first = False
            self.heading, self.phase, self.swing, self.vy = -math.pi / 2, 0.0, 0.0, 0.0
            self.yaw, self.pitch, self.dist = math.atan2(13.,6.), .17, 6.4
            self.mates = [self.pos + (1, 0, d) for d in (-2.8, 2.8, 4.6)]
            self.van = np.array([-6.0, 0.0, 335.0])
            self.van_h, self.van_v = math.pi, 0.0
            self.drive_roll = 0.0
            self.say(f"{self.name}, podejdź do białego busa i naciśnij E", 8)
        elif stage == "drive":
            self.yaw, self.pitch, self.dist = 0.0, .19, 12.5
            self.steer, self.brake = 0.,False
            self.drive_time = 0.0
            self.say("W  gaz    S  hamuj / cofaj    A D  skręcaj    Spacja  hamulec", 8)
        elif stage == "walkpad":
            self.pos = self.van + (4.0, 0, 0)
            self.heading = math.pi
            self.yaw, self.pitch, self.dist = 0.0, .2, 8.0
            self.mates = [self.pos + (d, 0, 3) for d in (-2, 0, 2)]
            self.say("Wejdź pochylnią na platformę i idź do windy (żółta, przy wieży)", 8)
        elif stage == "elevator":
            self.say("Winda jedzie na poziom załogi...", 8, "ok")
            self.yaw, self.pitch, self.dist = .25, .05, 24.0
        elif stage == "arm":
            self.pos = np.array([-15.5, ARM_H, 0.0])
            self.heading = math.pi / 2
            self.yaw, self.pitch, self.dist = -math.pi / 2, .03, 6.0
            self.first = True
            self.say("Przejdź pomostem do włazu Oriona i naciśnij E", 8)
        elif stage == "cockpit":
            self.sim.t = -600.0
            self.done = 0
            self.say("Wykonaj listę kontrolną: klawisze 1-5 po kolei", 8)
        elif stage == "ascent":
            self.sim.t = -10.0
            self.sim.running = True
            self.sim.warp = 1.0
            self.lift_y = PAD_H
            self.yaw, self.pitch, self.dist = .45, .05, 190.0
            self.first = False
            self.pending = list(STAGES)
            self.err_sum = self.err_n = 0.0
            self.unstable = 0.0
            self.last_sec = None
            self.say("Odliczanie! W locie pilnuj toru klawiszami WASD", 8)
        elif stage == "orbit":
            self.ship = np.array([12.0, -7.0, 55.0])
            self.vel = np.zeros(3)
            self.hold = 0.0
            self.say("Test ręcznego pilotażu: podleć do członu ICPS i utrzymaj pozycję", 9, "ok")
        elif stage == "tli":
            self.burn = 0.0
            self.burned = self.burning = False
            self.say("Manewr TLI: trzymaj SPACJĘ i puść, gdy pasek dojdzie do 100%", 9)
        elif stage == "moon":
            self.say("Przelot za Księżycem. Rekord: ponad 406 000 km od Ziemi", 10, "ok")
        elif stage == "reentry":
            self.angle = random.choice((-9.2, -3.8))
            self.heat_err = 0.0
            self.say("Wejście w atmosferę! W/S: trzymaj kąt w zielonym korytarzu (-6,5°)", 9, "blad")
        elif stage == "splash":
            self.alt = 260.0
            self.say("Spadochrony otwarte. Czeka okręt ratunkowy", 8, "ok")

    def view(self):
        """Etap widoczny na ekranie (po udanej misji tlo to nadal wodowanie)."""
        return "splash" if self.stage == "result" and self.success and self.alt == 0 else self.stage

    def zapisz(self):
        dane = {"imie": self.name, "pora": self.tod, "rekord": self.best}
        if not self.auto_quality:
            dane["jakosc"] = self.quality
        try:
            os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
            with open(CONFIG, "w", encoding="utf-8") as f:
                json.dump(dane, f, ensure_ascii=False)
        except OSError:
            pass  # brak zapisu nie przerywa gry

    def type_name(self, k):
        if k == "Enter":
            self.name = self.typing.strip().title() or wykryj_imie()
            self.typing = None
            self.zapisz()
        elif k == "Escape":
            self.typing = None
        elif k == "Backspace":
            self.typing = self.typing[:-1]
        elif len(k) == 1 and (k.isalpha() or k in " -") and len(self.typing) < 16:
            self.typing += k

    # ---------------- klawisze
    def key(self, k):
        if self.typing is not None:
            self.type_name(k)
            return
        if self.stage == "menu":
            if self.help_open:
                if k in ("F1", "Escape", "Enter"):
                    self.help_open = False
                return
            if k == "F1":
                self.help_open = True
                return
            if k in ("ArrowUp","ArrowDown","w","s"):
                self.selected = (self.selected + (-1 if k in ("ArrowUp","w") else 1)) % len(UI.ACTIONS)
                return
            if k == "Enter":
                return self.key(UI.ACTIONS[self.selected])
        if k == "F2" and self.stage not in ("menu","wifi","lobby","result","cockpit"):
            self.no_hud = not self.no_hud
            return
        if k == "g":
            self.quality = (self.quality + 1) % 3
            self.auto_quality = False
            self.zapisz()
            self.say_local("Grafika: " + JAKOSC[self.quality], 3)
            return
        if self.stage == "planets":
            return planety.key(self,k)
        if k == "Escape":
            if self.stage in ("menu", "result"):
                self.quit = True
            else:
                self.paused = not self.paused
            return
        if k == "m":
            self.audio.on = not self.audio.on
            return
        if self.paused:
            if k == "q":
                self.to_menu()
            return
        s, st = self.sim, self.stage
        if st == "menu":
            if k in ("6","p"):
                return planety.begin(self,5)
            if k == "n":
                self.typing = ""
                return
            if k == "t":
                self.tod = (self.tod + 1) % 3
                self.zapisz()
                return
            start = {"1": "walk", "Enter": "walk", "2": "cockpit", "3": "orbit", "4": "reentry"}.get(k)
            if start:
                self.score, self.report = 0, []
                self.set_stage(start)
        elif st == "result":
            if k == "Enter":
                self.to_menu()
        elif k == "v" and st in ("walk", "walkpad", "arm", "ascent"):
            self.first = not self.first
        elif st == "walk" and k == "e":
            if np.linalg.norm((self.pos - self.van)[[0, 2]]) < 7:
                self.audio.graj("ok")
                self.set_stage("drive")
        elif st in ("walk", "walkpad", "arm") and k == " ":
            if self.vy == 0:
                self.vy = 3.6
        elif st == "walkpad" and k == "e":
            if math.hypot(self.pos[0] + 20, self.pos[2] - 6) < 4.5:
                self.set_stage("elevator")
        elif st == "arm" and k == "e":
            if self.pos[0] > -6 and abs(self.pos[2]) < 2:
                self.points("Dotarcie do kapsuły", 500)
                self.audio.graj("ok")
                self.set_stage("cockpit")
        elif st == "cockpit" and k in "12345":
            if int(k) == self.done + 1:
                self.done += 1
                self.audio.graj("ok")
                if self.done == 5:
                    self.points("Lista kontrolna", 500)
                    self.set_stage("ascent")
            elif int(k) > self.done + 1:
                self.say("Zła kolejność!", 2, "blad")
        elif st == "ascent":
            if k == "k" and not s.aborted:
                s.abort()
                if s.aborted:
                    self.audio.graj("bum")
                    self.say("ABORT! Kapsuła odpalona od rakiety", 6)
            elif k == "x" and s.t > 3:
                s.event("engines")
                self.audio.graj("bum")
                self.say("Katapulta silników! Bez nich nie dolecisz - misja przerwana", 6)
                self.no_engines = 6.0
                self.pending = []
            elif k in ("+", "="):
                s.warp = min(16, s.warp * 2)
            elif k == "-":
                s.warp = max(1, s.warp / 2)
            elif self.pending and k == self.pending[0][2] and not s.aborted:
                name, when, _, label = self.pending[0]
                if s.t < when - 6:
                    self.say("Za wcześnie! Poczekaj na komunikat", 2, "blad")
                else:
                    self.pending.pop(0)
                    s.event(name)
                    self.audio.graj("bum")
                    self.points(label.capitalize(), 400 - max(0, s.t - when) * 15)
                    self.say("Wykonano: " + label, 4)

    # ---------------- aktualizacja
    def update(self, dt):
        if self.paused:
            self.audio.petle(())
            return
        self.clock += dt
        self.note_t -= dt
        held, st = self.held, self.stage
        if st not in ("menu", "result"):
            self.st += dt
        if st == "planets":
            self.pitch = min(1.40,max(-1.40,self.pitch+dt*(("ArrowUp" in held)-("ArrowDown" in held))))
            self.audio.petle(())
            return
        self.yaw += (("ArrowLeft" in held) - ("ArrowRight" in held)) * 1.7 * dt
        self.pitch = min(1.3, max(-.45, self.pitch + (("ArrowUp" in held) - ("ArrowDown" in held)) * dt))
        loops = []

        if st == "menu":
            self.yaw = 2.2 + math.sin(self.clock * .06) * .6
        elif st in ("walk", "walkpad", "arm"):
            loops = ["wiatr"]
            self.walk(dt)
        elif st == "drive":
            loops = ["bus"]
            self.drive(dt)
        elif st == "elevator":
            self.lift_y = min(ARM_H, PAD_H + max(0, self.st - .8) * 11)
            if self.lift_y >= ARM_H and self.st > 10:
                self.set_stage("arm")
        elif st == "cockpit":
            loops = ["wiatr"]
        elif st == "ascent":
            loops = self.ascent(dt)
        elif st == "orbit":
            self.orbit(dt)
            loops = ["bus"] if held & set("wasd ") or "Shift" in held else []
        elif st == "tli":
            self.burning = " " in held and not self.burned
            if " " in held and not self.burned:
                self.burn += dt / 7
                loops = ["silnik"]
                if self.burn > 1.25:
                    self.finish_burn()
            elif self.burn > 0 and not self.burned:
                self.finish_burn()
            if self.burned and self.st > self.burn_end + 4:
                self.set_stage("moon")
        elif st == "moon":
            if self.st > 26:
                self.set_stage("reentry")
        elif st == "reentry":
            loops = ["silnik"]
            wobble = math.sin(self.st * 1.3) * 1.1 + math.sin(self.st * .47) * .8
            self.angle += (wobble * .9 + (("w" in held) - ("s" in held)) * 2.6) * dt
            self.angle = min(-1.0, max(-12.0, self.angle))
            self.heat_err += max(0, abs(self.angle + 6.5) - 1.0) * dt
            if self.st > 25:
                self.points("Wejście w atmosferę", 1000 - self.heat_err * 40)
                self.set_stage("splash")
        elif st == "splash":
            loops = ["wiatr"]
            was = self.alt
            self.alt = max(0, self.alt - (18 if self.alt > 40 else 8) * dt)
            if was > 0 and self.alt == 0:
                self.audio.graj("bum")
                for _ in range(160):
                    a, r = random.uniform(0, 6.28), random.uniform(2, 14)
                    self.sim.spawn((math.cos(a) * 3, G + .5, math.sin(a) * 3), (math.cos(a) * r, random.uniform(2, 12), math.sin(a) * r),
                                   random.uniform(.6, 1.8), 1.3, (.8, .9, 1.0, .5), True)
                self.st_splash = self.st
                self.say("WODOWANIE! Witaj w domu, " + self.name, 8)
                self.points("Ukończona misja", 2000)
            for p in self.sim.particles:
                p[2] += dt
                p[0] += p[1] * dt
                p[1][1] -= 9 * dt
            self.sim.particles = [p for p in self.sim.particles if p[2] < p[3]]
            if self.alt == 0 and self.st > self.st_splash + 7:
                self.success = True
                self.stage = "result"
                self.best = max(self.best, self.score)
                self.zapisz()
        self.audio.petle(loops)

    def walk(self, dt):
        speed = ruch.krok(self,dt)
        floor = self.floor(self.pos)
        self.vy -= 11 * dt
        y = self.pos[1] + self.vy * dt
        if y <= floor or (self.vy <= 0 and y - floor < .5):
            y, self.vy = floor, 0.0
        self.pos[1] = y
        # reszta zalogi idzie za graczem
        back = np.array([-math.sin(self.heading), 0, -math.cos(self.heading)])
        side = np.array([back[2], 0, -back[0]])
        for i, m in enumerate(self.mates):
            goal = self.pos + back * 1.6 + side * (-2.6, 2.6, 4.4)[i]
            d = goal - m
            d[1] = 0
            ln = np.linalg.norm(d)
            if ln > .4 and self.stage != "arm":
                m += d / ln * min(ln, speed * .92 * dt)
                m[1] = self.floor(m)

    def floor(self, p):
        x, z = p[0], p[2]
        if self.stage == "arm":
            return ARM_H
        if abs(x) < 27 and abs(z) < 27:
            return PAD_H
        if -16.5 < x < -7.5 and 27 <= z < 44:
            return PAD_H * (44 - z) / 17
        return 0.0

    def can_walk(self, p):
        x, z = p[0], p[2]
        if self.stage == "arm":
            return (-21.5 < x < -18.5 and -1.2 < z < 7) or (-20 < x < -3.2 and -1.1 < z < 1.1)
        if 16.5 < x < 64 and 343.5 < z < 366.5:  # budynek
            return False
        if abs(x) < 9 and abs(z) < 9:  # stanowisko rakiety
            return False
        if abs(x + 20) < 4.2 and abs(z) < 4.2:  # wieza
            return False
        if self.stage in ("walk","walkpad"):
            dx,dz = x-self.van[0], z-self.van[2]
            c,sn = math.cos(self.van_h), math.sin(self.van_h)
            if abs(dx*c-dz*sn)<1.57 and abs(dx*sn+dz*c)<3.62:
                return False
        if self.stage == "walk" and 30<x<74 and 309<z<315 and min(abs(x-k) for k in (35.4,45,54.6,59.4,69))<1.38:
            return False
        if abs(self.floor(p) - self.pos[1]) > 1.2 and self.floor(p) > self.pos[1]:  # sciana platformy
            return False
        return abs(x) < 220 and -220 < z < 420

    def drive(self, dt):
        ruch.jazda(self,dt)
        if self.van[2] < 75 and abs(self.van[0] + 6) < 40:
            self.points("Dojazd na wyrzutnię", 500 - max(0, self.drive_time - 20) * 10)
            self.audio.graj("ok")
            self.set_stage("walkpad")

    def ascent(self, dt):
        s, h = self.sim, self.held
        if s.t < 0:
            sec = math.ceil(-s.t)
            if sec != self.last_sec:
                self.last_sec = sec
                self.audio.graj("start" if sec <= 0 else "pip")
        s.stick = S.stick_from_keys(h, self.yaw)
        if 35 < s.t < 100 and not s.aborted:  # wiatr przy max Q
            wind = np.array([math.sin(self.clock * 1.7) + .6, math.sin(self.clock * 2.6 + 1)]) * .11
            s.tilt = s.tilt + wind * dt
        # zwolnij tempo przed etapami
        if self.pending and -3 < s.t - self.pending[0][1] < 20 and s.warp > 2:
            s.warp = 2.0
        elif s.t > 8 and s.warp == 1 and not s.aborted:
            s.warp = 4.0
        before = s.t
        s.step(dt)
        if before < 0 <= s.t:
            self.audio.graj("start")
            self.say(f"START! {self.name}, trzymaj rakietę prosto", 5)
        err = float(np.linalg.norm(s.tilt))
        if s.t > 3 and not s.aborted:
            self.err_sum += err * dt
            self.err_n += dt
            self.unstable = self.unstable + dt if err > .45 else 0.0
            if self.unstable > 2:
                self.say("RAKIETA NIESTABILNA! Kontruj albo naciśnij K", 1)
            if self.unstable > 6:
                if "las" not in s.done:
                    self.key("k")
                else:
                    self.fail("Rakieta straciła kontrolę")
        if self.pending:
            name, when, key, label = self.pending[0]
            if before < when <= s.t:
                self.audio.graj("pip")
            if s.t > when + 20 and not s.aborted:  # komputer robi to za gracza
                self.pending.pop(0)
                s.event(name)
                self.audio.graj("bum")
                self.say("Komputer pokładowy wykonał: " + label, 4)
        if s.aborted and s.abort_age > 15:
            self.points("Uratowana załoga", 600)
            self.fail("Misja przerwana - załoga bezpieczna na spadochronach")
        if self.no_engines > 0:
            self.no_engines -= dt
            if self.no_engines <= 0:
                self.fail("Silniki wyrzucone - misja nieudana")
        if not self.pending and "core" in s.done and s.t > 505 and self.stage == "ascent" and not self.no_engines > 0:
            avg = self.err_sum / max(self.err_n, 1)
            self.points("Precyzja pilotażu", 1000 - avg * 4000)
            s.running = False
            self.set_stage("orbit")
        burning = s.running and s.t > -5 and "meco" not in s.done and not s.aborted
        return ["silnik"] if burning else ["wiatr"] if s.aborted else []

    def fail(self, why):
        self.success = False
        self.why = why
        self.stage = "result"
        self.sim.running = False
        self.no_engines = 0

    def orbit(self, dt):
        h = self.held
        acc = np.array([("d" in h) - ("a" in h), (" " in h) - ("Shift" in h), ("s" in h) - ("w" in h)], float)
        self.vel += acc * 7 * dt
        self.vel *= math.exp(-.5 * dt)
        self.ship += self.vel * dt
        self.ship = np.clip(self.ship, (-60, -40, 17), (60, 40, 120))
        d = float(np.linalg.norm(self.ship - (0, 0, 24)))
        self.range = d
        self.hold = self.hold + dt if d < 4 and np.linalg.norm(self.vel) < 3 else max(0, self.hold - dt)
        if self.hold >= 3:
            self.points("Ręczny pilotaż Oriona", 1000 - max(0, self.st - 20) * 10)
            self.set_stage("tli")

    def finish_burn(self):
        self.burned = True
        self.burn_end = self.st
        err = abs(self.burn - 1)
        self.points("Manewr TLI", 1000 - err * 4000)
        self.say("Idealne odpalenie!" if err < .04 else "Korekta kursu wykonana. Lecimy na Księżyc", 5, "ok")

    # ---------------- sceny
    def engine_glow(self):
        """Swiatlo od silnikow: (x, y, z, moc) oraz punkt, przy ktorym drga powietrze."""
        s = self.sim
        burning = (self.stage == "ascent" and -4 < s.t and "meco" not in s.done and not s.aborted)
        if not burning:
            return (0, 0, 0, 0), None
        nozzle = (s.rocket_matrix() @ (0, -8, 0, 1))[:3]
        power = (5.0 if "srb" not in s.done else 1.2) * min(1, (s.t + 4) / 3)
        power *= 1 + .12 * math.sin(self.clock * 37)
        return (*nozzle, power), nozzle

    def people_scene(self):
        o = []
        if self.stage in ("walk", "walkpad", "arm"):
            if not self.first:
                o += M.person((self.pos[0], G + self.pos[1], self.pos[2]), self.heading, self.phase, self.swing, look=0)
            if self.stage != "arm":
                for i, m in enumerate(self.mates):
                    d = self.pos - m
                    moving = self.swing if np.hypot(d[0], d[2]) > 3.2 else 0
                    breathe = math.sin(self.clock * 1.8 + i * 2) * .006
                    o += M.person((m[0], G + m[1] + breathe, m[2]), math.atan2(d[0], d[2]), self.phase + i * 1.3, moving,
                                  helmet=i != 1, look=i + 1)
        if self.stage in ("walk", "drive", "walkpad"):
            roll = self.drive_roll
            o += M.car((self.van[0], G, self.van[2]), self.van_h, WHITE, "van", roll,
                       beacon=self.clock if self.stage == "drive" else 0, steer=self.steer, brake=self.brake)
        if self.stage == "drive":  # eskorta ochrony przed busem
            ahead = max(self.van[2] - 22, 62)
            o += M.car((-6, G, ahead), math.pi, (.04, .05, .07), "suv", roll, beacon=self.clock + .3)
        # obsluga naziemna
        for i, (x, z) in enumerate(((10, 338), (13, 352), (15, 16), (-14, 20), (9, 66), (11, 92), (50, 46), (-4, 355))):
            y = PAD_H if abs(x) < 27 and abs(z) < 27 else 0
            col = (.05, .18, .55) if i % 2 else (.80, .80, .76)
            walking = i in (2, 4, 7)
            dz = math.sin(self.clock * .35 + i) * 5 if walking else 0
            head = (0 if math.cos(self.clock * .35 + i) > 0 else math.pi) if walking else self.clock * .15 + i * 2
            o += M.person((x, G + y, z + dz), head, self.clock * 3.6 + i, .55 if walking else 0, suit=col,
                          helmet=False, look=i, hardhat=True)
        return o

    def orion(self, m, arrays=True):
        """Kapsula + modul serwisowy, nos wzdluz +y lokalnie."""
        s = self.sim
        o = [(mesh, m @ local, c, mat) for mesh, local, c, mat in s.orion.items[:1]]
        o += [(mesh, m @ translate(0, 4.5, 0) @ local, c, mat) for mesh, local, c, mat in s.capsule.items]
        o.append(("nozzle", m @ translate(0, -2.4, 0) @ scale(.9, .75, .9), DARK, 6))
        # Osłony termiczne, złącza, pierścienie i zespoły silniczków Oriona
        gold = (.91,.63,.24)
        for y, rad, height, color in ((-.09,2.58,.22,GREY),(.19,2.59,.18,gold),
                                      (3.77,2.58,.45,DARK),(4.27,2.61,.24,SILVER)):
            o.append(("pipe",m @ translate(0,y,0) @ scale(rad,height,rad),color,6))
        for i in range(12):
            side = m @ rotate("y",i*math.tau/12)
            o.append(("box",side @ translate(0,1.99,2.52) @ scale(.115,3.65,.19),GREY,6))
            y = .76 if i%2 else 1.02
            o.append(("box",side @ translate(0,-.12,1.82) @ scale(.72,.36,.95),gold if i%3 else DARK,6))
            o.append(("box",side @ translate(0,y,2.52) @ scale(.93,.68,.17),gold if i%3 else WHITE,6))
            if i%3 == 0:
                o.append(("rbox",side @ translate(0,3.21,2.56) @ scale(.99,.74,.57),DARK,6))
                for dx in (-.22,.22):
                    o.append(("nozzle",side @ translate(dx,3.21,3.09) @ rotate("x",-math.pi/2) @ scale(.15,.16,.15),SILVER,6))
        for rad in (.67,1.08,1.32,2.43):
            o.append(("ring",m @ translate(0,-.075,0) @ scale(rad,.53,rad),SILVER,6))
        if arrays:
            for k in range(4):
                r = m @ rotate("y", k * math.pi / 2 + math.pi / 4) @ translate(0, 1.6, 0)
                o.append(("box", r @ translate(3.6, 0, 0) @ scale(2.2, .15, .15), SILVER, 6))
                o.append(("box",r @ translate(6.7,0,0) @ scale(9.08,.089,.092),gold,6))
                for j in range(3):
                    o.append(("rbox",r @ translate(4.50+j*2.25,0,0) @ scale(.15,.20,.37),gold,6))
                    o.append(("box", r @ translate(5.6 + j * 2.25, 0, 0) @ scale(2.1, .06, 1.9), (.08, .12, .35), 3))
        return o

    def space_scene(self):
        st, o = self.stage, []

        def earth(x, y, z, r, spin):
            o.append(("earth", translate(x, y, z) @ rotate("y", spin) @ rotate("z", 1.12) @ scale(r, r, r), (.03, .16, .45), 1))

        def moon(x, y, z, r, spin):
            o.append(("earth", translate(x, y, z) @ rotate("y", spin) @ scale(r, r, r), WHITE, 12))

        nose_fwd = rotate("x", -math.pi / 2)
        if st == "orbit":
            earth(0, -3800, -900, 3300, self.clock * .01)
            icps = translate(0, 0, 0) @ rotate("y", .5) @ rotate("x", -math.pi / 2) @ translate(0, -4.5, 0)
            o += [(mesh, icps @ local, c, mat) for mesh, local, c, mat in self.sim.icps.items]
            o.append(("nozzle", icps @ translate(0, -4, 0) @ scale(1.6, 1.3, 1.6), DARK, 6))
            col = (.1, 1.4, .3) if self.range < 4 else (1.4, .9, .05)
            for dx, dy in ((-4, 0), (4, 0), (0, 4), (0, -4)):  # znacznik celu
                o.append(("box", translate(dx * 1.4, dy * 1.4, 24) @ scale(2.6 if dy == 0 else .5, .5 if dy == 0 else 2.6, .5), col, 0))
            o += self.orion(translate(*self.ship) @ nose_fwd @ translate(0, -3, 0))
        elif st == "tli":
            earth(0, -3500 - self.burn * 500, 0, 3100, self.clock * .03)
            m = rotate("x", -math.pi / 2) @ translate(0, -3, 0)
            o += self.orion(m)
            if self.burning:
                o.append(("plume", m @ translate(0, -2.4, 0) @ scale(1.4, 11, 1.4), (.3, .55, 1.0), 21))
        elif st == "moon":
            k = self.st / 26
            moon(-520 + k * 1040, -120, -900 + math.sin(k * math.pi) * 520, 240, self.clock * .02)
            earth(700 - k * 500, 190, -2600, 90, self.clock * .05)
            o += self.orion(rotate("z", 1.35) @ rotate("y", self.st * .12) @ translate(0, -3, 0))
        elif st == "reentry":
            earth(0, -3060 + self.st * .8, 0, 3000, self.clock * .012)
            shake = np.random.normal(0, .06, 3)
            tilt = rotate("z", math.radians(self.angle) * 3)
            m = translate(*shake) @ tilt
            o += [(mesh, m @ local, c, mat) for mesh, local, c, mat in self.sim.capsule.items]
            o.append(("pipe", m @ translate(0, -.45, 0) @ scale(2.55, .45, 2.55), (.20, .11, .06), 6))
            heat = 1 + max(0, -self.angle - 7.5) * .25
            flip = m @ rotate("x", math.pi)
            o.append(("plume", flip @ scale(3.4 * heat, 24 * heat, 3.4 * heat), (1.0, .42, .10), 20))
            o.append(("plume", flip @ translate(0, .4, 0) @ scale(2.6, 9, 2.6), (1.0, .75, .4), 20))
        return o

    def splash_scene(self):
        y = G + .6 + self.alt
        sway = math.sin(self.clock * 1.4) * (.05 if self.alt > 0 else .09)
        base = translate(0, y - (1.2 if self.alt == 0 else 0), 0) @ rotate("z", sway) @ rotate("x", sway * .6)
        o = [(mesh, base @ local, c, mat) for mesh, local, c, mat in self.sim.capsule.items]
        if self.alt > 0:
            for i, a in enumerate((0, 2.1, 4.2)):
                off = np.array([math.cos(a) * 6.5, 22, math.sin(a) * 6.5])
                o.append(("chute", base @ translate(*off), WHITE, 11))
                for k in range(6):
                    end = off + (5 * math.cos(k), 0, 5 * math.sin(k))
                    d = end - (0, 3, 0)
                    yv = d / np.linalg.norm(d)
                    xv = np.cross(yv, (0, 0, 1))
                    xv /= np.linalg.norm(xv)
                    m = np.eye(4)
                    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = xv * .1, d, np.cross(xv, yv) * .1, (0, 3, 0)
                    o.append(("rod", base @ m, SILVER, 0))
        ship = translate(70, G + math.sin(self.clock) * .3, -55) @ rotate("y", .7)
        for x, yy, z, sx, sy, sz, c in ((0, 2, 0, 46, 6, 13, GREY), (-4, 7.5, 0, 16, 5, 8, (.6, .62, .65)),
                                        (-4, 13, 0, 3, 7, 3, DARK), (25, 3.5, 0, 8, 3, 8, GREY)):
            o.append(("box", ship @ translate(x, yy, z) @ scale(sx, sy, sz), c, 8))
        return o

    # ---------------- kamera: (oko, cel, wysokosc dla chmur, kosmos, zasieg cieni)
    def camera(self):
        st, sim = self.view(), self.sim
        self.fov = 50
        if st=="planets":
            return planety.camera(self)

        def orbit_cam(target, dist, yaw=None, pitch=None):
            yaw = self.yaw if yaw is None else yaw
            pitch = self.pitch if pitch is None else pitch
            cp = math.cos(pitch)
            return np.array(target) + dist * np.array([math.sin(yaw) * cp, math.sin(pitch), math.cos(yaw) * cp])

        if st in ("walk", "walkpad", "arm"):
            head = np.array([self.pos[0], G + self.pos[1] + 1.65, self.pos[2]])
            if self.first:
                self.fov = 68
                d = orbit_cam((0, 0, 0), 1.0)
                return head, head - d, self.pos[1], 0, 40
            eye = orbit_cam(head, self.dist)
            eye[1] = max(eye[1], G + self.floor(self.pos) + .5)
            return eye, head, self.pos[1], 0, 40
        if st == "drive":
            t = np.array([self.van[0], G + 2.2, self.van[2]])
            self.fov = 54 + min(7.,abs(self.van_v)*.30)
            eye = orbit_cam(t, max(6.6,self.dist))
            eye[1] = max(eye[1], G + 1)
            return eye, t, 0, 0, 60
        if st == "elevator":
            t = np.array([-20.0, G + self.lift_y + 1.5, 6.0])
            return orbit_cam(t, self.dist, .35 + self.st * .05), t, self.lift_y, 0, 70
        if st in ("menu", "wifi", "lobby"):
            t = np.array([0., 45., 0.])
            eye = orbit_cam(t, 151.0, -.26 + .105 * math.sin(self.clock * .075), -.15 + .035 * math.sin(self.clock * .05))
            return eye, t, 0, 0, 120
        if st == "cockpit" or (st == "ascent" and self.first and not sim.aborted):
            m = sim.rocket_matrix()
            eye = (m @ (-4, 90, 7, 1))[:3]
            t = (m @ (8, 92, 48, 1))[:3]
            alt = sim.altitude_km()
            self.fov = 70
            return eye, t, alt * 1000, min(1, alt / 55), 120
        if st in ("ascent", "result") and self.sim.t > -20:
            t = np.array(sim.focus(), float)
            dist = min(self.dist, 90) if sim.aborted else self.dist
            eye = orbit_cam(t, dist)
            alt = sim.altitude_km()
            if alt < 6:
                eye[1] = max(eye[1], -6 - alt * 1000)
            return eye, t, alt * 1000, min(1, alt / 55), max(90, min(dist * .9, 260))
        if st == "orbit":
            return self.ship + (2, 13, 41), self.ship + (0, -1.5, -16), 2e5, 1, 60
        if st == "tli":
            return orbit_cam((0, 0, -2), 30.0, self.yaw, max(self.pitch, .15)), (0, 0, -2), 2e5, 1, 40
        if st == "moon":
            return orbit_cam((0, 0, 0), 34.0, .35 + math.sin(self.st * .1) * .2, .1), (0, 0, 0), 2e5, 1, 40
        if st == "reentry":
            shake = np.random.normal(0, .05, 3)
            return orbit_cam((0, 4, 0), 34.0, self.st * .04, .22) + shake, (0, 4, 0), 1e5, .75, 40
        if st == "splash":
            t = np.array([0.0, G + self.alt + 7, 0.0])
            eye = orbit_cam(t, 55.0, .6 + self.clock * .03, .2)
            return eye, t, self.alt, 0, 90
        t = np.array([0.0, 42.0, 0.0])
        return orbit_cam(t, 175.0), t, 0, 0, 120

    # ---------------- interfejs na ekranie
    def draw_hud(self, d, w, h):
        f = self.fonts

        def text(x, y, s, size="m", color=(240, 244, 255, 255), anchor="la"):
            d.text((x + 2, y + 2), s, font=f[size], fill=(0, 0, 0, 170), anchor=anchor)
            d.text((x, y), s, font=f[size], fill=color, anchor=anchor)

        def panel(x0, y0, x1, y1, a=165):
            UI.plate(d,(x0,y0,x1,y1),min(248,a+35))

        def bar(x, y, width, value, color, mark=None):
            d.rounded_rectangle((x, y, x + width, y + 20), 6, fill=(0, 0, 0, 150), outline=(200, 210, 230, 200))
            if value > 0:
                d.rounded_rectangle((x + 2, y + 2, x + 2 + (width - 4) * min(1, value), y + 18), 4, fill=color)
            if mark is not None:
                d.line((x + width * mark, y - 6, x + width * mark, y + 26), fill=(255, 255, 255, 255), width=3)

        amber, green, red = (255, 190, 80, 255), (90, 230, 130, 255), (255, 90, 70, 255)
        st, sim, cx = self.stage, self.sim, w // 2

        if st=="planets":
            return planety.hud(self,d,w,h)
        if st == "menu":
            UI.menu(self, d, w, h, PORY[self.tod], JAKOSC[self.quality])
            return

        if st == "result":
            panel(cx - 320, 40, cx + 320, min(h - 20, 200 + len(self.report) * 32), 215)
            ok = self.success
            text(cx, 60, "MISJA UKOŃCZONA" if ok else "KONIEC MISJI", "l", green if ok else red, "ma")
            text(cx, 112, f"Brawo, {self.name}!" if ok else self.why, "m", anchor="ma")
            for i, (label, v) in enumerate(self.report):
                text(cx - 280, 150 + i * 32, label, "m")
                text(cx + 280, 150 + i * 32, str(v), "m", amber, "ra")
            y = 156 + len(self.report) * 32
            text(cx, y, f"WYNIK: {self.score}     {self.result_hint()}", "b", anchor="ma")
            return

        titles = {"walk": "Droga do busa", "drive": "Przejazd na wyrzutnię 39B", "walkpad": "Do windy",
                  "elevator": "Winda", "arm": "Pomost załogi", "cockpit": "Kokpit Oriona", "ascent": "Start",
                  "orbit": "Orbita: pilotaż ręczny", "tli": "Wstrzyknięcie na trajektorię księżycową",
                  "moon": "Księżyc", "reentry": "Powrót", "splash": "Wodowanie na Pacyfiku"}

        # kokpit / widok z kabiny
        if st == "cockpit" or (st == "ascent" and self.first and not sim.aborted):
            UI.cockpit(self, d, w, h, S.interp(S.VEL, max(sim.t,0))*3.6, CHECKLIST)

        UI.stage_info(d, titles.get(st, ""), self.name, self.score)

        hint = ""
        if st == "walk" and np.linalg.norm((self.pos - self.van)[[0, 2]]) < 7:
            hint = "[E] Wsiądź do busa"
        elif st == "walkpad" and math.hypot(self.pos[0] + 20, self.pos[2] - 6) < 4.5:
            hint = "[E] Wejdź do windy"
        elif st == "arm" and self.pos[0] > -6:
            hint = "[E] Wejdź do Oriona"

        if st in ("walk", "walkpad", "drive", "arm"):
            goal = {"walk": self.van if st == "walk" else None, "drive": np.array([-6.0, 0, 70]),
                    "walkpad": np.array([-20.0, 0, 6]), "arm": np.array([-3.5, 0, 0])}[st]
            me = self.van if st == "drive" else self.pos
            text(w - 24, 24, f"Cel: {np.linalg.norm((goal - me)[[0, 2]]):.0f} m", "b", anchor="ra")
            # strzalka kompasu do celu
            v = (goal - me)
            rel = math.atan2(v[0], v[2]) - (self.yaw + math.pi)
            ax, ay = cx, 62
            pts = [(ax - math.sin(rel + a) * r, ay - math.cos(rel + a) * r) for a, r in ((0, 30), (2.5, 20), (math.pi, 6), (-2.5, 20))]
            d.polygon(pts, fill=amber, outline=(0, 0, 0, 200))
        if st == "drive":
            text(w - 24, h - 60, f"{'R' if self.van_v < -.05 else 'D'}   {abs(self.van_v) * 3.6:.0f} km/h", "l", anchor="ra")

        if st == "ascent":
            t = sim.t
            clock = f"T{'-' if t < 0 else '+'}{int(abs(t)) // 60:02d}:{int(abs(t)) % 60:02d}"
            UI.telemetry(d, w, t, clock, sim.altitude_km(), S.interp(S.VEL, max(t, 0)) * 3.6, sim.warp)
            if t < 0:
                text(cx, h * .24, str(math.ceil(-t)), "xl", amber, "ma")
            elif not sim.aborted:  # wskaznik toru
                gx, gy, r = 92, h - 92, 66
                d.ellipse((gx - r, gy - r, gx + r, gy + r), fill=(0, 0, 0, 140), outline=(200, 210, 230, 220), width=2)
                d.ellipse((gx - 16, gy - 16, gx + 16, gy + 16), outline=green, width=2)
                sx = sim.tilt[0] * math.cos(self.yaw) - sim.tilt[1] * math.sin(self.yaw)
                sy = -sim.tilt[0] * math.sin(self.yaw) - sim.tilt[1] * math.cos(self.yaw)
                px, py = gx + max(-1, min(1, sx / .55)) * r, gy - max(-1, min(1, sy / .55)) * r
                err = np.linalg.norm(sim.tilt)
                d.ellipse((px - 8, py - 8, px + 8, py + 8), fill=green if err < .1 else amber if err < .35 else red)
                text(gx + r + 12, gy + 30, "TOR: trzymaj kropkę w środku", "s")
            if self.pending and not sim.aborted and t >= self.pending[0][1] - 6:
                _, when, key, label = self.pending[0]
                msg = f"[{key.upper()}]  {label}" if t >= when else f"Za chwilę: {label}"
                msg += self.owner_tag("stage", STAGES.index(self.pending[0]))
                panel(cx - 290, h - 168, cx + 290, h - 116, 200)
                text(cx, h - 156, msg, "b", amber, "ma")
            text(w - 20, h - 30, "K abort   X katapulta silników   V kabina", "s", anchor="ra")
        if st == "orbit":
            panel(cx - 220, h - 130, cx + 220, h - 30)
            text(cx, h - 122, f"Odległość od celu: {getattr(self, 'range', 0):.1f} m", "m", anchor="ma")
            bar(cx - 180, h - 88, 360, self.hold / 3, green)
            text(cx, h - 58, "WASD przód/boki   SPACJA góra   SHIFT dół", "s", anchor="ma")
        if st == "tli":
            text(cx, h - 122, f"Δv: {self.burn * 100:.0f}%", "b", anchor="ma")
            bar(cx - 250, h - 82, 500, self.burn / 1.25, (90, 170, 255, 255), 1 / 1.25)
        if st == "reentry":
            a = self.angle
            x0, x1, y = cx - 250, cx + 250, h - 90

            def xa(v):
                return x0 + (v + 12) / 11 * (x1 - x0)
            panel(x0 - 30, y - 62, x1 + 30, y + 44)
            d.rectangle((x0, y, x1, y + 18), fill=(150, 40, 30, 255))
            d.rectangle((xa(-7.5), y, xa(-5.5), y + 18), fill=(40, 170, 80, 255))
            d.polygon([(xa(a), y - 4), (xa(a) - 9, y - 20), (xa(a) + 9, y - 20)], fill=(255, 255, 255, 255))
            state = "DOBRY KĄT" if abs(a + 6.5) <= 1 else "ZA STROMO - przegrzanie! [W/S]" if a < -7.5 else "ZA PŁASKO - odbicie! [W/S]"
            text(cx, y - 56, f"{a:.1f}°   {state}", "b", green if abs(a + 6.5) <= 1 else red, "ma")
            text(cx, y + 22, "S ◀ stromiej          płycej ▶ W", "s", anchor="ma")

        if hint and not self.is_aboard():
            panel(cx - 180, h - 104, cx + 180, h - 56, 210)
            text(cx, h - 94, hint, "b", amber, "ma")
        if self.note_t > 0 and self.note:
            tw = d.textlength(self.note, font=f["m"])
            y = 185 if st=="ascent" and tw > w-644 else 112
            panel(cx - tw / 2 - 18, y-4, cx + tw / 2 + 18, y+34, 190)
            text(cx, y+3, self.note, "m", anchor="ma")
        if self.paused:
            d.rectangle((0, 0, w, h), fill=(0, 0, 0, 160))
            title, keys = self.pause_text()
            text(cx, h / 2 - 60, title, "xl", anchor="ma")
            text(cx, h / 2 + 40, keys, "b", anchor="ma")


# ------------------------------------------------------------------ okno
def main(test=False):
    from rendercanvas.glfw import RenderCanvas, loop
    canvas = RenderCanvas(title="Artemis II • Orion", size=(1280, 800), update_mode="continuous", max_fps=60)
    adapter = S.wgpu.gpu.request_adapter_sync(canvas=canvas, power_preference="high-performance")
    print(f"GPU: {adapter.info['device']}  backend: {adapter.info['backend_type']}", flush=True)
    device = adapter.request_device_sync()
    context = canvas.get_context("wgpu")
    fmt = context.get_preferred_format(adapter).removesuffix("-srgb")
    context.configure(device=device, format=fmt)

    import razem
    game = razem.NetGame(sound=not test)
    renderer = GameRenderer(device, fmt, game)
    state = {"last": time.perf_counter(), "drag": None, "full": None}

    def name(ev):
        k = ev["key"]
        return k.lower() if len(k) == 1 else k

    def fullscreen():
        try:
            import glfw
            win = canvas._window
            if state["full"]:
                glfw.set_window_monitor(win, None, *state["full"], 0)
                state["full"] = None
            else:
                state["full"] = (80, 80, *glfw.get_window_size(win))
                mon = glfw.get_primary_monitor()
                mode = glfw.get_video_mode(mon)
                glfw.set_window_monitor(win, mon, 0, 0, mode.size.width, mode.size.height, mode.refresh_rate)
        except Exception as exc:  # pelny ekran nie jest krytyczny
            print("pelny ekran niedostepny:", exc)

    def on_down(ev):
        k = name(ev)
        if k == "F2" and game.net and game.stage not in ("menu","wifi","lobby","result","cockpit"):
            game.no_hud = not game.no_hud
            return
        if k == "F11":
            fullscreen()
            return
        fresh = k not in game.held
        game.held.add(k)
        if fresh:
            game.key(k)
            if game.quit:
                canvas.close()

    def on_up(ev):
        game.held.discard(name(ev))

    def on_pointer(ev):
        if game.stage == "planets" and renderer.size and ev["event_type"]=="pointer_down" and ev["button"]==1 and not game.no_hud:
            w,h = renderer.hud_wh
            lw,lh = canvas.get_logical_size()
            x,y = ev["x"]*w/max(1,lw), ev["y"]*h/max(1,lh)
            width = min(w-70,1060)
            j = int((x-(w-width)/2)*8//width)
            if h-103 <= y <= h-59 and 0 <= j < 8:
                return planety.begin(game,j)
            if x>w-165 and y<85:
                return game.to_menu()
        if game.stage == "menu" and renderer.size:
            if game.typing is not None or game.help_open:
                return
            w,h = renderer.hud_wh
            lw,lh = canvas.get_logical_size()
            x,y = ev["x"]*w/max(1,lw), ev["y"]*h/max(1,lh)
            for x0,y0,x1,y1,key in UI.hits(w,h):
                if x0<=x<=x1 and y0<=y<=y1:
                    if key in UI.ACTIONS:
                        game.selected = UI.ACTIONS.index(key)
                    if ev["event_type"]=="pointer_down" and ev["button"]==1:
                        game.key(key)
                        if game.quit:
                            canvas.close()
                    break
            return
        if ev["event_type"] == "pointer_down" and ev["button"] == 1:
            state["drag"] = (ev["x"], ev["y"])
        elif ev["event_type"] == "pointer_up":
            state["drag"] = None
        elif state["drag"]:
            x, y = state["drag"]
            if game.stage == "drive":
                game.view_delay = 1.5
            game.yaw -= (ev["x"] - x) * .007
            game.pitch = min(1.35, max(-1.35 if game.stage=="planets" else -.45, game.pitch + (ev["y"] - y) * .005))
            state["drag"] = (ev["x"], ev["y"])

    def on_wheel(ev):
        lo, hi = (3, 40) if game.stage in ("walk", "walkpad", "arm", "drive", "elevator") else (30, 800)
        if game.stage=="planets":
            lo,hi = 18,75
        elif game.stage=="drive":
            lo,hi = 6.6,28
        game.dist = min(hi, max(lo, game.dist * math.exp(ev["dy"] * .0012)))

    def on_blur(ev):
        game.held.clear()
        state["drag"] = None

    import glfw
    def focus_changed(win, focused):
        if not focused:
            on_blur(None)
        if previous_focus:
            previous_focus(win, focused)
    previous_focus = glfw.set_window_focus_callback(canvas._window, focus_changed)
    canvas.add_event_handler(on_down, "key_down")
    canvas.add_event_handler(on_up, "key_up")
    canvas.add_event_handler(on_pointer, "pointer_down", "pointer_up", "pointer_move")
    canvas.add_event_handler(on_wheel, "wheel")

    fps = {"n": 0, "t": time.perf_counter()}

    def frame():
        now = time.perf_counter()
        dt, state["last"] = min(now - state["last"], .05), now
        fps["n"] += 1
        if now - fps["t"] > 4:  # sama obniza grafike na slabszym sprzecie
            if game.auto_quality and game.quality > 0 and fps["n"] / (now - fps["t"]) < 27:
                game.quality -= 1
                game.say_local("Grafika obniżona dla płynności (klawisz G zmienia)", 5)
            fps.update(n=0, t=now)
        game.update(dt)
        renderer.draw(context.get_current_texture())
        if test:
            state["frames"] = state.get("frames",0) + 1
            if state["frames"]==1:
                game.key("6")
            if state["frames"]==2:
                game.key("Escape")
                game.key("1")
            if state["frames"]>=4:
                canvas.close()


    canvas.request_draw(frame)
    try:
        loop.run()
    finally:
        game.close_net()
        game.audio.zamknij()
    if test and state.get("frames",0)<4:
        raise RuntimeError("Nie udało się narysować wszystkich klatek testowych")
    if test:
        print("OK: menu, planety i załoga")


if __name__ == "__main__":
    import gra  # ten sam modul dla razem.py
    gra.main()
