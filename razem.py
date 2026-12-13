"""Gra razem przez Wi-Fi: do 4 osob jako zaloga.

Komputer dowodcy prowadzi misje i rozsyla jej stan; pozostali wysylaja swoje
klawisze i pozycje swojej postaci.
"""
import ipaddress
import math
import random
import time

import numpy as np

import gra
import modele as M
import siec
import silnik as S
from gra import ARM_H, G, PAD_H, STAGES

WALKING = ("walk", "walkpad", "arm")
ROLE = ["Dowódca", "Pilot", "Specjalista 1", "Specjalista 2"]
ARROWS = {"ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"}
MOVE_KEYS = {"w", "a", "s", "d", " ", "Shift"}
COMMANDS = {"e", "1", "2", "3", "4", "5", "b", "f", "l", "c", "k", "x", "+", "=", "-"}
AMBER, GREEN, WHITE_T = (255, 190, 80, 255), (90, 230, 130, 255), (240, 244, 255, 255)


def num(value, lo=-1e6, hi=1e6):
    """Liczba z sieci: skonczona i w granicach."""
    v = float(value)
    if not math.isfinite(v):
        raise ValueError(value)
    return min(hi, max(lo, v))


def clean_name(value):
    name = "".join(c for c in str(value) if c.isalpha() or c in " -").strip()[:16]
    return name or "Astronauta"


def angle_lerp(a, b, k):
    return a + math.atan2(math.sin(b - a), math.cos(b - a)) * k


class NetGame(gra.Game):
    def __init__(self, sound=True):
        self.net = None             # None | "host" | "client"
        self.server = self.client = self.finder = None
        self.found = []
        self.ip_typing = None
        self.note_id = 0
        self.vp = np.eye(4)
        self.hud_every = .066
        super().__init__(sound)
        self.reset_session()

    def reset_session(self):
        self.my_id = 0
        self.players, self.remote_keys, self.aboard = {}, {}, set()
        self.last_send = 0.0
        self.snapshot = None
        # pola uzywane przez widoki - gracz moze dolaczyc w srodku misji
        self.pos = np.array([7.0, 0.0, 341.0])
        self.heading, self.phase, self.swing, self.vy = 0.0, 0.0, 0.0, 0.0
        self.mates, self.pending, self.why = [], [], ""
        self.van, self.van_h, self.van_v = np.array([-6.0, 0.0, 335.0]), math.pi, 0.0
        self.van_goal = self.van.copy()
        self.lift_y, self.done, self.st = PAD_H, 0, 0.0
        self.ship, self.vel, self.range, self.hold = np.array([12.0, -7.0, 55.0]), np.zeros(3), 60.0, 0.0
        self.burn, self.burned, self.burning, self.angle, self.heat_err = 0.0, False, False, -6.5, 0.0
        self.last_sec, self.seen_note = None, -1

    # ------------------------------------------------------------- sesja
    def say(self, text, sec=5.0, snd=None):
        self.note_id += 1
        super().say(text, sec, snd)

    def say_local(self, text, sec=5.0, snd=None):
        gra.Game.say(self, text, sec, snd)

    def zapisz(self):
        if not self.net:
            return super().zapisz()
        shown, self.tod = self.tod, self.own_tod
        super().zapisz()
        self.tod = shown

    def open_wifi(self):
        self.stage = "wifi"
        self.note = ""
        try:
            self.finder = siec.Szukacz()
        except OSError:
            self.finder = None
            self.say_local("Nie mogę szukać gier - wpisz adres klawiszem I", 6)

    def close_net(self):
        for thing in (self.server, self.client, self.finder):
            if thing:
                thing.zamknij()
        self.server = self.client = self.finder = None
        self.found, self.ip_typing = [], None

    def leave(self, why=""):
        in_session = self.net is not None
        self.close_net()
        if in_session:
            self.tod = self.own_tod
        self.net = None
        self.reset_session()
        self.to_menu()
        if why:
            self.say_local(why, 8, "blad")

    def start_host(self):
        try:
            server = siec.Serwer()
        except OSError:
            self.say_local("Nie udało się założyć gry - porty zajęte", 6, "blad")
            return
        self.close_net()
        self.reset_session()
        self.server, self.net, self.own_tod = server, "host", self.tod
        self.players = {0: self.new_player(self.name)}
        self.to_lobby()

    def join(self, ip, port):
        if self.client:
            return
        try:
            client = siec.Klient(ip, port, self.name)
        except OSError:
            self.say_local("Nie da się połączyć z tym adresem", 6, "blad")
            return
        self.client, self.net, self.own_tod = client, "client", self.tod
        self.say_local("Łączenie...", 8)

    def to_lobby(self):
        self.to_menu()
        self.stage = "lobby"
        self.aboard = set()

    def new_player(self, name):
        return {"name": name, "pos": np.array([7.0, 0.0, 341.0]), "show": np.array([7.0, 0.0, 341.0]),
                "h": 0.0, "h_show": 0.0, "ph": 0.0, "sw": 0.0, "aboard": False}

    # ------------------------------------------------------------- role
    def ids(self):
        return sorted(self.players) or [0]

    def slot(self, pid=None):
        pid = self.my_id if pid is None else pid
        return self.ids().index(pid) if pid in self.ids() else 0

    def owner(self, task, i=0):
        ids = self.ids()
        n = len(ids)
        if task == "check":
            return ids[i % n]
        if task == "stage":
            others = ids[1:] or ids
            return others[i % len(others)]
        if task == "orbit":
            return ids[1 % n]
        if task == "tli":
            return ids[2] if n > 2 else ids[0]
        if task == "reentry":
            return ids[3] if n > 3 else ids[1 % n]
        return ids[0]

    def allowed(self, pid, k):
        """Czy ten gracz moze teraz uzyc klawisza; zwraca (tak/nie, numer wlasciciela)."""
        st, boss = self.stage, self.ids()[0]
        if k == "e":
            return st in WALKING, pid
        if st == "cockpit" and k in "12345":
            who = self.owner("check", int(k) - 1)
            return pid == who, who
        if st == "ascent":
            if k in ("k", "x", "+", "=", "-"):
                return pid == boss, boss
            for i, stage in enumerate(STAGES):
                if k == stage[2]:
                    who = self.owner("stage", i)
                    return pid == who, who
        return False, pid

    def owner_tag(self, task, i=0):
        if not self.net:
            return ""
        who = self.owner(task, i)
        return "  — TY" if who == self.my_id else f"  — {self.players[who]['name']}"

    def is_aboard(self):
        return bool(self.net) and self.my_id in self.aboard

    def result_hint(self):
        if not self.net:
            return super().result_hint()
        return "[ENTER] poczekalnia" if self.net == "host" else "Czekaj na dowódcę"

    def pause_text(self):
        if not self.net:
            return super().pause_text()
        leave = "zakończ grę dla wszystkich" if self.net == "host" else "wyjdź z załogi"
        return "MENU", f"[ESC] wróć     [Q] {leave}"

    # ------------------------------------------------------------- klawisze
    def key(self, k):
        if self.typing is not None:
            return super().key(k)
        if self.ip_typing is not None:
            return self.type_ip(k)
        st = self.stage
        if st == "menu" and k == "5" and not self.help_open:
            return self.open_wifi()
        if st == "wifi":
            if k == "Escape":
                self.leave()
            elif self.client:
                return None
            elif k == "h":
                self.start_host()
            elif k == "i":
                self.ip_typing = ""
            elif len(k) == 1 and k in "123456789" and int(k) <= len(self.found):
                game = self.found[int(k) - 1]
                if game["v"] != siec.PROTO:
                    self.say_local("Tamten komputer ma inną wersję gry", 6, "blad")
                else:
                    self.join(game["ip"], game["port"])
            elif k in ("g", "m"):
                super().key(k)
            return None
        if not self.net:
            return super().key(k)

        if k in ("g", "m"):  # ustawienia tylko na tym komputerze
            paused, self.paused = self.paused, False
            super().key(k)
            self.paused = paused
        elif k == "Escape":
            if st == "result":
                self.command(0, "Enter") if self.net == "host" else self.leave()
            elif st == "lobby":
                self.leave()
            else:
                self.paused = not self.paused
        elif self.paused:
            if k == "q":
                self.leave()
        elif k == "v" and st in (*WALKING, "ascent"):
            self.first = not self.first
        elif k == " " and st in WALKING:
            if self.vy == 0 and not self.is_aboard():
                self.vy = 3.6
        elif st == "lobby":
            if self.net == "host":
                chapter = {"Enter": "walk", "1": "walk", "2": "cockpit", "3": "orbit", "4": "reentry"}.get(k)
                if chapter:
                    self.score, self.report = 0, []
                    self.set_stage(chapter)
                elif k == "t":
                    self.tod = self.own_tod = (self.tod + 1) % 3
                    self.zapisz()
        elif self.net == "host":
            self.command(0, k)
        elif st in (*WALKING, "cockpit", "ascent") and k in COMMANDS:
            ok, who = self.allowed(self.my_id, k)
            if ok:
                self.client.wyslij({"t": "k", "k": k})
            elif who != self.my_id:
                self.say_local(f"To zadanie ma: {self.players[who]['name']}", 2, "blad")
        return None

    def type_ip(self, k):
        if k == "Escape":
            self.ip_typing = None
        elif k == "Backspace":
            self.ip_typing = self.ip_typing[:-1]
        elif k == "Enter":
            host, _, port = self.ip_typing.partition(":")
            self.ip_typing = None
            try:
                ip = str(ipaddress.IPv4Address(host))
                port = int(port or siec.PORTY_TCP[0])
                if port not in siec.PORTY_TCP:
                    raise ValueError(port)
            except ValueError:
                self.say_local("To nie wygląda na adres, np. 192.168.1.15", 6, "blad")
                return
            self.join(ip, port)
        elif len(k) == 1 and k in "0123456789.:" and len(self.ip_typing) < 21:
            self.ip_typing += k

    def command(self, pid, k):
        """Komputer dowodcy: wykonaj klawisz gracza nr pid."""
        st = self.stage
        if st == "result":
            if k == "Enter" and pid == 0:
                self.to_lobby()
            return
        ok, who = self.allowed(pid, k)
        if not ok:
            if pid == 0 and who != 0 and st in ("cockpit", "ascent"):
                self.say_local(f"To zadanie ma: {self.players[who]['name']}", 2, "blad")
            return
        if k == "e":
            self.board(pid)
        else:
            paused, self.paused = self.paused, False
            gra.Game.key(self, k)
            self.paused = paused

    # ------------------------------------------------------------- wsiadanie
    def player_pos(self, pid):
        return self.pos if pid == 0 else self.players[pid]["pos"]

    def board(self, pid):
        if pid in self.aboard:
            return
        p, st = self.player_pos(pid), self.stage
        near = (st == "walk" and math.hypot(p[0] - self.van[0], p[2] - self.van[2]) < 7
                or st == "walkpad" and math.hypot(p[0] + 20, p[2] - 6) < 4.5
                or st == "arm" and p[0] > -6 and abs(p[2]) < 2)
        if near:
            self.aboard.add(pid)
            self.audio.graj("ok")
            self.check_boarding()

    def check_boarding(self):
        if self.stage not in WALKING or not set(self.players) <= self.aboard:
            return
        if self.stage == "walk":
            self.set_stage("drive")
        elif self.stage == "walkpad":
            self.set_stage("elevator")
        else:
            self.points("Dotarcie do kapsuły", 500)
            self.set_stage("cockpit")

    def set_stage(self, stage):
        super().set_stage(stage)
        if not self.net:
            return
        self.aboard = set()
        self.mates = []  # zamiast komputerowej zalogi sa zywi gracze
        n = self.slot()
        if stage == "walk":
            self.pos = np.array([7.0, 0.0, 341.0 + (0, -2.6, 2.6, 4.6)[n]])
        elif stage == "walkpad":
            self.pos = self.van + (4.0, 0, 1.6 * n - 1.6)
        elif stage == "arm":
            self.pos = np.array([-15.5 - n, ARM_H, 0.0])

    # ------------------------------------------------------------- aktualizacja
    def update(self, dt):
        if self.stage == "wifi":
            self.idle(dt)
            if self.client:
                self.client_receive()
            elif self.finder:
                self.found = self.finder.odbierz()
            self.audio.petle(())
        elif self.net == "host":
            self.host_update(dt)
        elif self.net == "client":
            self.client_update(dt)
        else:
            super().update(dt)
        self.hud_every = .033 if self.net and self.stage in WALKING else .066

    def idle(self, dt):
        self.clock += dt
        self.note_t -= dt
        self.yaw = 2.2 + math.sin(self.clock * .06) * .6

    def smooth(self, dt):
        k = min(1.0, 14 * dt)
        for p in self.players.values():
            if np.linalg.norm(p["pos"] - p["show"]) > 8:
                p["show"] = p["pos"].copy()
            p["show"] = p["show"] + (p["pos"] - p["show"]) * k
            p["h_show"] = angle_lerp(p["h_show"], p["h"], k)

    def operator(self):
        return self.owner(self.stage) if self.stage in ("orbit", "tli", "reentry") else 0

    def host_update(self, dt):
        server = self.server
        for kind, who, msg in server.odbierz():
            if kind == "hello":
                if msg.get("v") != siec.PROTO:
                    server.odrzuc(who, "Inna wersja gry - zainstalujcie tę samą")
                    continue
                nr = server.przyjmij(who)
                if nr is None:
                    server.odrzuc(who, "Załoga jest już pełna (4 osoby)")
                    continue
                name = clean_name(msg.get("imie"))
                taken = {p["name"] for p in self.players.values()}
                if name in taken:
                    name = f"{name[:13]} {nr + 1}"
                self.players[nr] = self.new_player(name)
                self.say(f"{name} dołącza do załogi", 4, "ok")
            elif kind == "wyszedl" and who in self.players:
                name = self.players.pop(who)["name"]
                self.remote_keys.pop(who, None)
                self.aboard.discard(who)
                self.say(f"{name} opuszcza załogę - zadania przechodzą na innych", 5, "blad")
                self.check_boarding()
            elif kind == "msg" and who in self.players:
                self.host_message(who, msg)

        paused, held = self.paused, self.held
        mine = set() if paused else set(held)
        if self.stage in WALKING and 0 in self.aboard:
            mine -= MOVE_KEYS
        op = self.operator()
        if op != 0:
            mine = (mine & ARROWS) | (self.remote_keys.get(op, set()) - ARROWS)
        if self.stage == "lobby":
            self.idle(dt)
            self.audio.petle(())
        else:
            self.held, self.paused = mine, False  # w grze razem pauza nie zatrzymuje swiata
            try:
                super().update(dt)
            finally:
                self.held = held
                self.paused = paused and self.stage not in ("menu", "result")
        me = self.players[0]
        me.update(pos=self.pos.copy(), h=self.heading, ph=self.phase, sw=self.swing, aboard=0 in self.aboard)
        for nr, p in self.players.items():
            p["aboard"] = nr in self.aboard
        self.smooth(dt)
        server.oglos(self.name, len(self.players))
        if time.monotonic() - self.last_send >= 1 / 31:
            self.last_send = time.monotonic()
            server.do_wszystkich(self.make_snapshot(), mozna_pominac=True)

    def host_message(self, nr, msg):
        p = self.players[nr]
        try:
            if msg.get("t") == "s":
                x, y, z = msg["pos"]
                p["pos"] = np.array([num(x, -700, 700), num(y, 0, 120), num(z, -700, 700)])
                p["h"], p["ph"], p["sw"] = num(msg["h"]), num(msg["ph"]), num(msg["sw"], 0, 1)
                self.remote_keys[nr] = {k for k in msg["keys"] if isinstance(k, str) and k in MOVE_KEYS}
            elif msg.get("t") == "k" and msg.get("k") in COMMANDS:
                self.command(nr, msg["k"])
        except (KeyError, TypeError, ValueError, OverflowError):
            pass  # uszkodzona wiadomosc

    def make_snapshot(self):
        s = self.sim

        def floats(a):
            return [round(float(v), 4) for v in a]

        return {
            "t": "w", "stage": self.stage, "st": float(self.st), "tod": self.tod, "aboard": sorted(self.aboard),
            "players": [[nr, p["name"], *floats(p["pos"]), float(p["h"]), float(p["ph"]), float(p["sw"])]
                        for nr, p in sorted(self.players.items())],
            "steer": self.steer, "brake": self.brake,
            "van": [*floats(self.van), float(self.van_h), float(self.van_v), float(self.drive_roll)],
            "lift": float(self.lift_y), "done": self.done, "score": self.score, "report": self.report,
            "ok": self.success, "why": self.why, "note": self.note, "note_t": float(self.note_t), "note_id": self.note_id,
            "sim": {"t": float(s.t), "warp": s.warp, "run": s.running, "tilt": floats(s.tilt), "drift": floats(s.drift),
                    "done": sorted(s.done), "abort": s.aborted, "age": float(s.abort_age)},
            "pending": [p[0] for p in self.pending],
            "space": [*floats(self.ship), float(self.range), float(self.hold), float(self.burn), self.burned,
                      self.burning, float(self.angle), float(self.alt)],
        }

    # ------------------------------------------------------------- gracz, ktory dolaczyl
    def client_receive(self):
        latest = None
        for msg in self.client.odbierz():
            kind = msg.get("t")
            if kind == "welcome":
                self.my_id = int(msg["nr"])
                self.players = {self.my_id: self.new_player(self.name)}
                self.stage, self.note, self.seen_note = "lobby", "", -1
                if self.finder:
                    self.finder.zamknij()
                    self.finder = None
            elif kind == "reject":
                return self.leave(str(msg.get("powod", "Odmowa"))[:80])
            elif kind == "bye":
                return self.leave("Dowódca zakończył grę")
            elif kind == "w":
                latest = msg
        if latest and self.stage != "wifi":
            try:
                self.apply(latest)
            except (KeyError, TypeError, ValueError, IndexError, OverflowError):
                return self.leave("Błędne dane z sieci - zainstalujcie tę samą wersję gry")
        if not self.client.zyje:
            self.leave("Utracono połączenie z dowódcą" if self.client.lacze else
                       "Nie udało się połączyć. Sprawdź adres i zaporę u dowódcy")

    def apply(self, w):
        players = {}
        for nr, name, x, y, z, h, ph, sw in w["players"][:siec.MAX_GRACZY]:
            p = self.players.get(int(nr)) or self.new_player("")
            p.update(name=clean_name(name), pos=np.array([num(x), num(y), num(z)]), h=num(h), ph=num(ph), sw=num(sw),
                     aboard=nr in w["aboard"])
            players[int(nr)] = p
        if self.my_id not in players:
            return
        self.players = players
        self.tod = int(w["tod"]) % 3
        van = [num(v) for v in w["van"]]
        self.van_goal = np.array(van[:3])
        stage = str(w["stage"])
        changed = stage != self.stage
        if changed:
            if stage in ("lobby", "result"):
                self.paused = False
            if stage == "lobby":
                self.to_lobby()
            elif stage == "result":
                self.stage = "result"
            elif stage in ("walk", "drive", "walkpad", "elevator", "arm", "cockpit", "ascent", "orbit", "tli",
                           "moon", "reentry", "splash"):
                self.van = self.van_goal.copy()
                self.set_stage(stage)
        self.aboard = {int(a) for a in w["aboard"]}
        self.st, self.lift_y, self.done = num(w["st"]), num(w["lift"]), int(w["done"])
        self.van_h, self.van_v, self.drive_roll = van[3:]
        self.steer, self.brake = num(w.get("steer",0),-.65,.65),bool(w.get("brake",False))
        self.score = int(w["score"])
        self.report = [(str(a)[:60], int(b)) for a, b in w["report"][:20]]
        self.success, self.why = bool(w["ok"]), str(w["why"])[:90]
        self.apply_sim(w["sim"])
        self.pending = [p for p in STAGES if p[0] in w["pending"]]
        x, y, z, rng_, hold, burn, burned, burning, angle, alt = w["space"]
        ship = np.array([num(x), num(y), num(z)])
        self.ship = ship if changed else self.ship + (ship - self.ship) * .6
        self.range, self.hold, self.burn = num(rng_), num(hold), num(burn)
        self.burned, self.burning, self.angle = bool(burned), bool(burning), num(angle)
        alt = num(alt)
        if stage == "splash" and self.alt > 0 and alt == 0:
            self.splash_effect()
        self.alt = alt
        if w["note_id"] != self.seen_note:
            self.seen_note = w["note_id"]
            note, boss = str(w["note"])[:120], self.players[self.ids()[0]]["name"]
            for pattern in ("{}, podejdź", "START! {}", "domu, {}"):  # wlasne imie zamiast imienia dowodcy
                note = note.replace(pattern.format(boss), pattern.format(self.name))
            self.note, self.note_t = note, num(w["note_t"])
        if changed and stage == "result" and self.success:
            self.best = max(self.best, self.score)
            self.zapisz()

    def apply_sim(self, data):
        s = self.sim
        t = num(data["t"])
        s.t = t if abs(t - s.t) > 1.5 else s.t + (t - s.t) * .5
        s.warp, s.running = num(data["warp"], 1, 16), bool(data["run"])
        if data["abort"] and not s.aborted:
            s.abort()
            if s.aborted:
                self.audio.graj("bum")
        for name in ("srb", "fair", "las", "core", "engines"):
            if name in data["done"] and name not in s.done:
                s.event(name)
                self.audio.graj("bum")
        s.done |= {str(n) for n in data["done"]}
        s.tilt = np.array([num(v) for v in data["tilt"]])
        s.drift = np.array([num(v) for v in data["drift"]])
        if s.aborted:
            s.abort_age = num(data["age"])
        s.msg = ""

    def splash_effect(self):
        self.audio.graj("bum")
        for _ in range(160):
            a, r = random.uniform(0, 6.28), random.uniform(2, 14)
            self.sim.spawn((math.cos(a) * 3, G + .5, math.sin(a) * 3),
                           (math.cos(a) * r, random.uniform(2, 12), math.sin(a) * r),
                           random.uniform(.6, 1.8), 1.3, (.8, .9, 1.0, .5), True)

    def client_update(self, dt):
        self.client_receive()
        if self.net != "client":
            return
        self.clock += dt
        self.note_t -= dt
        held, st = set() if self.paused else self.held, self.stage
        self.yaw += (("ArrowLeft" in held) - ("ArrowRight" in held)) * 1.7 * dt
        self.pitch = min(1.3, max(-.45, self.pitch + (("ArrowUp" in held) - ("ArrowDown" in held)) * dt))
        loops = []
        if st == "lobby":
            self.yaw = 2.2 + math.sin(self.clock * .06) * .6
        elif st in WALKING:
            loops = ["wiatr"]
            if not self.is_aboard():
                real, self.held = self.held, held
                self.walk(dt)
                self.held = real
        elif st == "drive":
            loops = ["bus"]
            self.van = self.van + (self.van_goal - self.van) * min(1, 18 * dt)
            self.yaw = angle_lerp(self.yaw, math.pi + self.van_h, min(1, 2.5 * dt))
        elif st == "cockpit":
            loops = ["wiatr"]
        elif st == "ascent":
            s = self.sim
            if s.t < 0:
                sec = math.ceil(-s.t)
                if sec != self.last_sec:
                    self.last_sec = sec
                    self.audio.graj("start" if sec <= 0 else "pip")
            s.stick = np.zeros(2)
            s.step(dt)
            if s.running and s.t > -5 and "meco" not in s.done and not s.aborted:
                loops = ["silnik"]
        elif st in ("tli", "reentry"):
            loops = ["silnik"] if st == "reentry" or self.burning else []
        elif st in ("splash", "result"):
            loops = ["wiatr"] if st == "splash" else []
            for p in self.sim.particles:
                p[2] += dt
                p[0] += p[1] * dt
                p[1][1] -= 9 * dt
            self.sim.particles = [p for p in self.sim.particles if p[2] < p[3]]
        if st not in WALKING:
            self.van = self.van_goal.copy() if st != "drive" else self.van
        self.smooth(dt)
        self.audio.petle(loops)
        if time.monotonic() - self.last_send >= 1 / 31:
            self.last_send = time.monotonic()
            self.client.wyslij({"t": "s", "pos": [float(v) for v in self.pos], "h": float(self.heading),
                                "ph": float(self.phase), "sw": float(self.swing),
                                "keys": sorted(held & MOVE_KEYS)}, mozna_pominac=True)

    # ------------------------------------------------------------- obraz
    def people_scene(self):
        if not self.net:
            return super().people_scene()
        first, self.first = self.first, True  # wlasna postac dodamy sami
        o = super().people_scene()
        self.first = first
        if self.stage in WALKING:
            if not (first or self.is_aboard()):
                o += M.person((self.pos[0], G + self.pos[1], self.pos[2]), self.heading, self.phase, self.swing,
                              look=self.my_id)
            for nr, p in self.players.items():
                if nr != self.my_id and not p["aboard"]:
                    x, y, z = p["show"]
                    o += M.person((x, G + y, z), p["h_show"], p["ph"], p["sw"], look=nr)
        return o

    def camera(self):
        if not (self.is_aboard() and self.stage in WALKING):
            return super().camera()
        self.fov = 50
        if self.stage == "walk":
            target, dist, alt = np.array([self.van[0], G + 2.2, self.van[2]]), 16.0, 0
        elif self.stage == "walkpad":
            target, dist, alt = np.array([-20.0, G + PAD_H + 2, 6.0]), 22.0, 0
        else:
            target, dist, alt = np.array([-3.0, G + ARM_H + 1.2, 0.0]), 11.0, ARM_H
        cp = math.cos(.25)
        yaw = self.yaw if self.stage != "arm" else .7
        eye = target + dist * np.array([math.sin(yaw) * cp, math.sin(.25), math.cos(yaw) * cp])
        return eye, target, alt, 0, 60

    def draw_hud(self, d, w, h):
        f = self.fonts

        def text(x, y, s, size="m", color=WHITE_T, anchor="la"):
            d.text((x + 2, y + 2), s, font=f[size], fill=(0, 0, 0, 170), anchor=anchor)
            d.text((x, y), s, font=f[size], fill=color, anchor=anchor)

        def panel(x0, y0, x1, y1, a=185):
            gra.UI.plate(d,(x0,y0,x1,y1),min(252,a+36))

        cx = w // 2
        if self.stage == "wifi":
            panel(40, 40, 660, h - 40, 215)
            text(70, 60, "Gra razem przez Wi-Fi", "l")
            text(70, 122, "Wszyscy w tej samej sieci i z tą samą wersją gry. Do 4 osób.", "s", AMBER)
            text(70, 165, "[H]  Załóż grę (będziesz dowódcą)", "b")
            text(70, 220, "Znalezione gry - naciśnij numer:", "m")
            for i, g in enumerate(self.found):
                text(90, 254 + i * 32, f"[{i + 1}]  Załoga: {g['nazwa']}   ({g['ilu']}/4)   {g['ip']}", "m", GREEN)
            if not self.found:
                text(90, 254, "szukam" + "." * (1 + int(self.clock * 2) % 3), "m", (160, 172, 190, 255))
            y = 264 + max(1, len(self.found)) * 32
            text(70, y + 20, "[I]  Wpisz adres dowódcy ręcznie", "b")
            text(70, y + 62, "[ESC]  Wróć", "b")
            if self.ip_typing is not None:
                panel(cx - 260, h // 2 - 80, cx + 260, h // 2 + 70, 245)
                text(cx, h // 2 - 62, "Adres dowódcy", "b", anchor="ma")
                text(cx, h // 2 - 16, self.ip_typing + "_", "l", AMBER, "ma")
                text(cx, h // 2 + 40, "np. 192.168.1.15     ENTER połącz", "s", anchor="ma")
        elif self.stage == "lobby":
            panel(40, 40, 660, h - 40, 215)
            text(70, 60, "Poczekalnia załogi", "l")
            for n, nr in enumerate(self.ids()):
                name = self.players.get(nr, {}).get("name", "")
                me = "  (Ty)" if nr == self.my_id else ""
                text(70, 140 + n * 40, f"{ROLE[n]}:  {name}{me}", "b", GREEN if me else WHITE_T)
            for n in range(len(self.players), 4):
                text(70, 140 + n * 40, f"{ROLE[n]}:  wolne miejsce", "b", (130, 142, 165, 255))
            if self.net == "host":
                port = "" if self.server.port == siec.PORTY_TCP[0] else f":{self.server.port}"
                text(70, 320, f"Adres dla znajomych: {self.server.ip}{port}", "b", AMBER)
                text(70, 372, "[ENTER]  Start misji", "b")
                text(70, 410, "[2] od startu   [3] od orbity   [4] od powrotu", "m")
                text(70, 442, f"[T]  Pora dnia: {gra.PORY[self.tod]}", "m")
                text(70, 474, "[ESC]  Zamknij grę", "m")
            else:
                text(70, 340, "Czekamy, aż dowódca wystartuje...", "b", AMBER)
                text(70, 390, "[ESC]  Wyjdź", "m")
        else:
            super().draw_hud(d, w, h)
            if self.net:
                if not self.paused and self.stage != "result":
                    self.draw_crew(d, w, h, text, panel)
        if self.stage in ("menu", "wifi", "lobby") and self.note and self.note_t > 0:
            tw = d.textlength(self.note, font=f["m"])
            panel(cx - tw / 2 - 18, h - 92, cx + tw / 2 + 18, h - 54, 235)
            text(cx, h - 84, self.note, "m", AMBER, "ma")

    def draw_crew(self, d, w, h, text, panel):
        """Lista zalogi, podpisy nad glowami i informacja, czyja teraz kolej."""
        st, cx = self.stage, w // 2
        walking = st in WALKING
        if walking:
            for nr, p in self.players.items():
                if nr == self.my_id or p["aboard"]:
                    continue
                x, y, z = p["show"]
                c = self.vp @ (x, G + y + 2.15, z, 1)
                if 0 < c[3] < 150:
                    sx, sy = (c[0] / c[3] * .5 + .5) * w, (.5 - c[1] / c[3] * .5) * h
                    if 0 < sx < w and 0 < sy < h:
                        text(sx, sy, p["name"], "m", GREEN, "md")
        if st in ("cockpit",) or (st == "ascent" and self.first):
            y0 = 104 + 46
        else:
            y0 = 104
        panel(12, y0 - 6, 30 + max(d.textlength(f"{ROLE[n]}: {self.players[nr]['name']}  ✔", font=self.fonts["s"])
                                  for n, nr in enumerate(self.ids())), y0 + len(self.players) * 24 + 4, 150)
        for n, nr in enumerate(self.ids()):
            p = self.players[nr]
            ready = "  ✔" if walking and p["aboard"] else ""
            text(20, y0 + n * 24, f"{ROLE[n]}: {p['name']}{ready}", "s", GREEN if nr == self.my_id else WHITE_T)
        line = ""
        if walking and self.is_aboard():
            line = "Czekamy na: " + ", ".join(p["name"] for p in self.players.values() if not p["aboard"])
        elif st == "drive":
            line = "Ty prowadzisz busa" if self.net == "host" else \
                f"Prowadzi {self.players[self.ids()[0]]['name']} - jesteś pasażerem"
        elif st == "ascent":
            line = "Ty sterujesz rakietą (WASD)" if self.net == "host" else \
                f"Rakietą steruje {self.players[self.ids()[0]]['name']}"
        elif st in ("orbit", "tli", "reentry"):
            who = self.owner(st)
            line = "TWOJA KOLEJ - sterujesz!" if who == self.my_id else f"Teraz steruje {self.players[who]['name']}"
        if line:
            tw = d.textlength(line, font=self.fonts["m"])
            y = 150
            panel(cx - tw / 2 - 18, y, cx + tw / 2 + 18, y + 38)
            text(cx, y + 8, line, "m", AMBER, "ma")
