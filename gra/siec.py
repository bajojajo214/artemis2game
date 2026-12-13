"""Siec lokalna: ogloszenia UDP, polaczenia TCP, wiadomosci JSON (po jednej w linii)."""
import json
import secrets
import select
import socket
import time

PROTO = 1
PORT_UDP = 47800
PORTY_TCP = range(47801, 47811)
MAX_GRACZY = 4
MAX_LINIA = 65536
TIMEOUT = 12.0


def moje_ip():
    for cel in ("192.0.2.1", "192.168.255.254", "10.254.254.254"):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect((cel, 9))  # nic nie wysyla, tylko wybiera interfejs
            return s.getsockname()[0]
        except OSError:
            continue
        finally:
            s.close()
    return "127.0.0.1"


class Lacze:
    """Jedno polaczenie TCP, bez blokowania."""

    def __init__(self, sock):
        sock.setblocking(False)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.sock = sock
        self.wej, self.wyj = bytearray(), bytearray()
        self.zyje = True
        self.ostatnio = time.monotonic()

    def wyslij(self, msg, mozna_pominac=False):
        if not self.zyje or (mozna_pominac and len(self.wyj) > 32768):
            return
        if len(self.wyj) > 1 << 20:
            self.zamknij()
            return
        self.wyj += json.dumps(msg, separators=(",", ":")).encode() + b"\n"
        self.wypchnij()

    def wypchnij(self):
        if not (self.zyje and self.wyj):
            return
        try:
            del self.wyj[:self.sock.send(self.wyj)]
        except BlockingIOError:
            pass
        except OSError:
            self.zamknij()

    def odbierz(self):
        if not self.zyje:
            return []
        self.wypchnij()
        koniec = False
        for _ in range(64):
            try:
                dane = self.sock.recv(16384)
            except BlockingIOError:
                break
            except OSError:
                koniec = True
                break
            if not dane:
                koniec = True
                break
            self.wej += dane
            self.ostatnio = time.monotonic()
        *linie, reszta = self.wej.split(b"\n")
        self.wej = bytearray(reszta)
        out = []
        for linia in linie:
            try:
                msg = json.loads(linia)
                if isinstance(msg, dict):
                    out.append(msg)
            except (ValueError, RecursionError):
                koniec = True
        if koniec or len(self.wej) > MAX_LINIA or time.monotonic() - self.ostatnio > TIMEOUT:
            self.zamknij()
        return out

    def zamknij(self):
        if self.zyje:
            self.zyje = False
            try:
                self.sock.close()
            except OSError:
                pass


class Serwer:
    """Komputer dowodcy. Gracze dostaja numery 1..3 (dowodca to 0)."""

    def __init__(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        for port in PORTY_TCP:
            try:
                self.sock.bind(("", port))
                self.port = port
                break
            except OSError:
                continue
        else:
            self.sock.close()
            raise OSError("wszystkie porty gry sa zajete")
        self.sock.listen(8)
        self.sock.setblocking(False)
        self.udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.udp.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        self.udp.setblocking(False)
        self.ip = moje_ip()
        self.sesja = secrets.token_hex(4)
        self.nowi = []      # polaczeni, przed przedstawieniem sie
        self.gracze = {}    # numer -> Lacze
        self.ostatnie_ogloszenie = 0.0

    def oglos(self, nazwa, ilu):
        if time.monotonic() - self.ostatnie_ogloszenie < .8:
            return
        self.ostatnie_ogloszenie = time.monotonic()
        msg = json.dumps({"gra": "artemis2", "v": PROTO, "id": self.sesja, "nazwa": nazwa, "port": self.port, "ilu": ilu}).encode()
        cele = {"255.255.255.255", self.ip.rsplit(".", 1)[0] + ".255", "127.255.255.255"}
        for cel in cele:
            try:
                self.udp.sendto(msg, (cel, PORT_UDP))
            except OSError:
                pass

    def odbierz(self):
        """Zwraca zdarzenia: (rodzaj, numer_lub_lacze, wiadomosc)."""
        out = []
        while len(self.nowi) < 8:
            try:
                sock, _ = self.sock.accept()
            except OSError:
                break
            self.nowi.append(Lacze(sock))
        for lacze in list(self.nowi):
            for msg in lacze.odbierz()[:1]:
                if msg.get("t") == "hello":
                    out.append(("hello", lacze, msg))
                else:
                    lacze.zamknij()
            if not lacze.zyje:
                self.nowi.remove(lacze)
        for nr, lacze in list(self.gracze.items()):
            out += [("msg", nr, m) for m in lacze.odbierz()[-200:]]
            if not lacze.zyje:
                del self.gracze[nr]
                out.append(("wyszedl", nr, None))
        return out

    def przyjmij(self, lacze):
        nr = next((i for i in range(1, MAX_GRACZY) if i not in self.gracze), None)
        if nr is not None:
            self.nowi.remove(lacze)
            self.gracze[nr] = lacze
            lacze.wyslij({"t": "welcome", "nr": nr})
        return nr

    def odrzuc(self, lacze, powod):
        lacze.wyslij({"t": "reject", "powod": powod})
        lacze.zamknij()
        if lacze in self.nowi:
            self.nowi.remove(lacze)

    def do_wszystkich(self, msg, mozna_pominac=False):
        for lacze in self.gracze.values():
            lacze.wyslij(msg, mozna_pominac)

    def zamknij(self):
        self.do_wszystkich({"t": "bye"})
        for lacze in [*self.gracze.values(), *self.nowi]:
            lacze.zamknij()
        self.gracze, self.nowi = {}, []
        self.sock.close()
        self.udp.close()


class Klient:
    def __init__(self, ip, port, imie):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setblocking(False)
        sock.connect_ex((ip, port))
        self.sock, self.imie = sock, imie
        self.lacze = None
        self.zyje = True
        self.start = time.monotonic()

    def odbierz(self):
        if not self.zyje:
            return []
        if self.lacze is None:  # trwa laczenie
            _, gotowe, bledne = select.select([], [self.sock], [self.sock], 0)
            if gotowe or bledne:
                if self.sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR):
                    self.zamknij()
                else:
                    self.lacze = Lacze(self.sock)
                    self.lacze.wyslij({"t": "hello", "v": PROTO, "imie": self.imie})
            elif time.monotonic() - self.start > 6:
                self.zamknij()
            return []
        out = self.lacze.odbierz()
        self.zyje = self.lacze.zyje
        return out

    def wyslij(self, msg, mozna_pominac=False):
        if self.lacze:
            self.lacze.wyslij(msg, mozna_pominac)

    def zamknij(self):
        self.zyje = False
        if self.lacze:
            self.lacze.zamknij()
        else:
            self.sock.close()


class Szukacz:
    """Nasluchuje ogloszen o grach w sieci."""

    def __init__(self):
        self.udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.udp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self.udp.bind(("", PORT_UDP))
        except OSError:
            self.udp.close()
            raise
        self.udp.setblocking(False)
        self.znalezione = {}  # id sesji -> dane

    def odbierz(self):
        teraz = time.monotonic()
        for _ in range(100):
            try:
                dane, adres = self.udp.recvfrom(1024)
                msg = json.loads(dane)
                if msg.get("gra") != "artemis2" or int(msg["port"]) not in PORTY_TCP:
                    continue
                nazwa = "".join(c for c in str(msg["nazwa"]) if c.isalnum() or c in " -")[:16]
                klucz = str(msg["id"])[:16]
                stary = self.znalezione.get(klucz)
                ip = adres[0]
                if stary and ip.startswith("127."):
                    ip = stary["ip"]
                self.znalezione[klucz] = {"nazwa": nazwa, "ip": ip, "port": int(msg["port"]), "ilu": int(msg["ilu"]),
                                          "v": msg.get("v"), "czas": teraz}
            except BlockingIOError:
                break
            except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError):
                continue
        self.znalezione = {k: g for k, g in self.znalezione.items() if teraz - g["czas"] < 3.5}
        return sorted(self.znalezione.values(), key=lambda g: (g["nazwa"], g["port"]))[:9]

    def zamknij(self):
        self.udp.close()
