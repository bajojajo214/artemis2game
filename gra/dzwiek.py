"""Dzwieki generowane w locie, odtwarzane przez PipeWire / PulseAudio / ALSA."""
import os
import shutil
import subprocess
import wave

import numpy as np

RATE = 22050


def _zapisz(path, x):
    x = np.clip(x, -1, 1)
    with wave.open(path, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes((x * 32000).astype(np.int16).tobytes())


def _szum(sec, okno, glosnosc):
    n = int(RATE * sec)
    x = np.random.default_rng(1).standard_normal(n + okno)
    c = np.cumsum(x)
    y = (c[okno:] - c[:-okno])[:n]
    return y / np.abs(y).max() * glosnosc


def _ton(freq, sec, glosnosc=.35):
    t = np.arange(int(RATE * sec)) / RATE
    env = np.minimum(1, np.minimum(t * 80, (sec - t) * 40))
    return np.sin(2 * np.pi * freq * t) * env * glosnosc


class Kanal:
    """Niezależne kanały WAV w systemie Windows."""
    index = 0

    def __init__(self, path):
        import ctypes
        Kanal.index += 1
        self.id = "orion"+str(Kanal.index)
        self.mci = ctypes.windll.winmm.mciSendStringW
        if self.mci(f'open "{path}" type waveaudio alias {self.id}', None,0,None):
            raise OSError("WAV")
        if self.mci(f"play {self.id}",None,0,None):
            self.terminate()
            raise OSError("Audio")

    def poll(self):
        import ctypes
        mode = ctypes.create_unicode_buffer(40)
        if not self.mci(f"status {self.id} mode",mode,40,None) and mode.value=="playing":
            return None
        self.terminate()
        return 0

    def terminate(self):
        self.mci(f"close {self.id}",None,0,None)


class Dzwiek:
    def __init__(self):
        self.player = "winmm" if os.name=="nt" else next((p for p in ("pw-play", "paplay", "aplay") if shutil.which(p)), None)
        self.on = True
        self.loops = {}
        self.shots = []
        self.dir = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "artemis2gra")
        if not self.player:
            return
        try:
            os.makedirs(self.dir, exist_ok=True)
            t = np.arange(RATE * 6) / RATE
            silnik = _szum(6, 40, .8) * (1 + .15 * np.sin(2 * np.pi * 7 * t)) + _szum(6, 4, .12)
            _zapisz(self._p("silnik"), silnik)
            _zapisz(self._p("bus"), _ton(62, 4, .12) + _szum(4, 25, .12))
            _zapisz(self._p("wiatr"), _szum(6, 12, .3) * (1 + .4 * np.sin(2 * np.pi * .33 * t)))
            _zapisz(self._p("pip"), _ton(880, .12))
            _zapisz(self._p("start"), _ton(1320, .5))
            _zapisz(self._p("ok"), np.concatenate([_ton(660, .09), _ton(990, .14)]))
            _zapisz(self._p("blad"), _ton(180, .35, .5))
            _zapisz(self._p("krok"), _szum(.07, 18, .25) * np.linspace(1, 0, int(RATE * .07)))
            _zapisz(self._p("bum"), _szum(.7, 30, .9) * np.linspace(1, 0, int(RATE * .7)) ** 2)
        except OSError:
            self.player = None

    def _p(self, name):
        return os.path.join(self.dir, name + ".wav")

    def _run(self, name):
        try:
            if self.player=="winmm":
                return Kanal(self._p(name))
            return subprocess.Popen([self.player, self._p(name)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            self.player = None

    def graj(self, name):
        self.shots = [p for p in self.shots if p.poll() is None]
        if self.player and self.on and len(self.shots) < 6:
            p = self._run(name)
            if p:
                self.shots.append(p)

    def petle(self, chciane):
        """Utrzymuje dokladnie te dzwieki w petli."""
        if not (self.player and self.on):
            chciane = ()
        for name in list(self.loops):
            if name not in chciane:
                self.loops.pop(name).terminate()
        for name in chciane:
            p = self.loops.get(name)
            if p is None or p.poll() is not None:
                p = self._run(name)
                if p:
                    self.loops[name] = p

    def zamknij(self):
        self.petle(())
        for p in self.shots:
            p.terminate()
