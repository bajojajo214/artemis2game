"""Modele: ludzie, auta, roslinnosc i zabudowa."""
import math
from pathlib import Path
import random

import numpy as np

from silnik import revolve, rotate, scale, translate

DARK, WHITE, GREY, SILVER = (.12, .12, .14), (.90, .90, .92), (.45, .46, .50), (.70, .72, .76)

# materialy z shadera
METAL, GLASS, FOIL, CONCRETE, STEEL, LAMP, WINDOW = 6, 7, 7, 8, 9, 13, 14
LEAF, PAINT, RUBBER, FABRIC, SKIN = 15, 16, 17, 18, 19


# ------------------------------------------------------------------ siatki
def _tris(grid):
    """Siatka punktow [wiersze][kolumny] = (pozycja, normalna) -> trojkaty."""
    out = []
    for a, b in zip(grid, grid[1:]):
        for i in range(len(a) - 1):
            q = (a[i], b[i], b[i + 1], a[i], b[i + 1], a[i + 1])
            out += [(*p, *n) for p, n in q]
    return np.array(out, np.float32)


def superellipsoid(power, rings=16, seg=24):
    """Zaokraglony szescian o boku 1 (im mniejsza potega, tym ostrzejsze rogi)."""
    def sp(v, e):
        return math.copysign(abs(v) ** e, v)

    grid = []
    for j in range(rings + 1):
        la = -math.pi / 2 + math.pi * j / rings
        row = []
        for i in range(seg + 1):
            lo = 2 * math.pi * i / seg
            p = (.5 * sp(math.cos(la), power) * sp(math.cos(lo), power), .5 * sp(math.sin(la), power),
                 .5 * sp(math.cos(la), power) * sp(math.sin(lo), power))
            n = np.array([sp(math.cos(la), 2 - power) * sp(math.cos(lo), 2 - power), sp(math.sin(la), 2 - power),
                          sp(math.cos(la), 2 - power) * sp(math.sin(lo), 2 - power)])
            row.append((p, tuple(n / (np.linalg.norm(n) or 1))))
        grid.append(row)
    return _tris(grid)


def torus(tube, seg=32, side=12):
    grid = []
    for j in range(side + 1):
        a = 2 * math.pi * j / side
        row = []
        for i in range(seg + 1):
            t = 2 * math.pi * i / seg
            r = 1 + tube * math.cos(a)
            row.append(((r * math.cos(t), tube * math.sin(a), r * math.sin(t)),
                        (math.cos(a) * math.cos(t), math.sin(a), math.cos(a) * math.sin(t))))
        grid.append(row)
    return _tris(grid)


def limb():
    """Konczyna: zwezana, z zaokraglonymi koncami, y od 0 (dol) do 1 (gora)."""
    return revolve([(0, -.05), (.55, -.02), (.74, .06), (.80, .3), (.92, .55), (1.0, .82), (.90, .96), (.55, 1.03), (0, 1.05)], 20)


def ball():
    return revolve([(math.sin(math.pi * i / 18), -math.cos(math.pi * i / 18)) for i in range(19)], 28)


# ---- roslinnosc: wszystko wypieczone do kilku siatek (tanie w rysowaniu)
def _flat(points):
    out = []
    for i in range(0, len(points), 3):
        a, b, c = (np.array(points[i + k]) for k in range(3))
        n = np.cross(b - a, c - a)
        n /= np.linalg.norm(n) or 1
        if n[1] < 0:
            n = -n
        out += [(*p, *n) for p in (a, b, c)]
    return out


def _blob(rng, center, rx, ry, rings=5, seg=8):
    """Postrzepiona kepa lisci."""
    jitter = [[rng.uniform(.72, 1.22) for _ in range(seg)] for _ in range(rings + 1)]
    grid = []
    for j in range(rings + 1):
        la = -math.pi / 2 + math.pi * j / rings
        row = []
        for i in range(seg + 1):
            lo = 2 * math.pi * i / seg
            k = jitter[j][i % seg] if 0 < j < rings else 1
            d = np.array([math.cos(la) * math.cos(lo), math.sin(la), math.cos(la) * math.sin(lo)])
            row.append((tuple(np.array(center) + d * (rx, ry, rx) * k), tuple(d)))
        grid.append(row)
    return _tris(grid)


def vegetation(road_free):
    """Zwraca {nazwa: (siatka, kolor, material)} w ukladzie ziemi (y=0 to grunt)."""
    rng = random.Random(11)
    groups = {"trunk": [], "palm": [], "leaf_a": [], "leaf_b": [], "bush": [], "grass": [], "rock": []}

    def trunk(x0, y0, z0, x1, y1, z1, r0, r1):
        for i in range(7):
            a, b = i * math.tau / 7, (i + 1) * math.tau / 7
            p = [(x0 + r0 * math.cos(a), y0, z0 + r0 * math.sin(a)), (x0 + r0 * math.cos(b), y0, z0 + r0 * math.sin(b)),
                 (x1 + r1 * math.cos(b), y1, z1 + r1 * math.sin(b)), (x1 + r1 * math.cos(a), y1, z1 + r1 * math.sin(a))]
            groups["trunk"] += _flat([p[0], p[1], p[2], p[0], p[2], p[3]])

    def spot(xr, zr, margin):
        while True:
            x, z = rng.uniform(*xr), rng.uniform(*zr)
            if road_free(x, z, margin):
                return x, z

    for _ in range(170):  # palmy
        x, z = spot((-420, 280), (-420, 470), 6)
        h, lean, la = rng.uniform(6, 11), rng.uniform(.3, 2.0), rng.uniform(0, math.tau)
        top = None
        prev = (x, 0, z)
        for s in range(1, 7):
            t = s / 6
            cur = (x + math.cos(la) * lean * t * t, h * t, z + math.sin(la) * lean * t * t)
            trunk(*prev, *cur, .34 - .03 * s, .31 - .03 * s)
            prev = top = cur
        for k in range(9):
            a = k * math.tau / 9 + rng.uniform(-.2, .2)
            length = rng.uniform(3, 4.4)
            d = np.array([math.cos(a), 0, math.sin(a)])
            side = np.array([-d[2], 0, d[0]])
            pts = []
            for s in range(8):
                t = s / 7
                mid = np.array(top) + d * length * t + (0, 1.9 * t - 2.9 * t * t, 0)
                pts.append((mid, side * (.62 * math.sin(math.pi * min(.93, t + .07)))))
            for (m0, w0), (m1, w1) in zip(pts, pts[1:]):
                for sg in (-1, 1):  # listki z obu stron, z przerwami
                    tip = m0 + w0 * sg - (0, .35, 0) + d * .25
                    groups["palm"] += _flat([tuple(m0), tuple(m1), tuple(tip)])
    for _ in range(330):  # drzewa lisciaste i sosny
        x, z = spot((-650, 270), (-650, 480), 8)
        h = rng.uniform(5, 10)
        key = "leaf_a" if rng.random() < .55 else "leaf_b"
        trunk(x, 0, z, x, h * .55, z, .3, .16)
        groups[key].extend(_blob(rng, (x, h * .72, z), h * .27, h * .24))
        for _k in range(3):
            a = rng.uniform(0, math.tau)
            groups[key].extend(_blob(rng, (x + math.cos(a) * h * .2, h * rng.uniform(.5, .68), z + math.sin(a) * h * .2), h * .17, h * .14))
    for _ in range(900):  # krzaki
        x, z = spot((-300, 260), (-300, 480), 2.5)
        r = rng.uniform(.5, 1.3)
        groups["bush"].extend(_blob(rng, (x, r * .5, z), r, r * .65, 4, 6))
    clumps = [spot((-45, 80), (30, 420), .5) for _ in range(2600)] + [spot((-200, 160), (-150, 430), .5) for _ in range(3400)]
    for x, z in clumps:  # kepki trawy
        for _ in range(7):
            bx, bz = x + rng.uniform(-.5, .5), z + rng.uniform(-.5, .5)
            a, h = rng.uniform(0, math.tau), rng.uniform(.25, .7)
            dx, dz = math.cos(a) * .05, math.sin(a) * .05
            groups["grass"] += _flat([(bx - dx, 0, bz - dz), (bx + dx, 0, bz + dz),
                                      (bx + rng.uniform(-.2, .2), h, bz + rng.uniform(-.2, .2))])
    for _ in range(240):
        x, z = spot((-250, 300), (-250, 450), 3)
        r = rng.uniform(.3, 1.1)
        groups["rock"].extend(_blob(rng, (x, r * .2, z), r, r * .55, 4, 6))

    look = {"trunk": ((.36, .24, .15), 0), "palm": ((.17, .42, .10), LEAF), "leaf_a": ((.13, .33, .09), LEAF),
            "leaf_b": ((.22, .36, .10), LEAF), "bush": ((.18, .34, .11), LEAF), "grass": ((.34, .48, .14), LEAF),
            "rock": ((.45, .42, .38), CONCRETE)}
    return {"veg_" + k: (np.array(v, np.float32), *look[k]) for k, v in groups.items()}


_cache = {}
_groups = {k: [] for k in ("van","wheel","helmet","pack")}
_materials = {
    "white": (WHITE, PAINT), "navy": ((.042,.118,.275), PAINT), "black": ((.064,.078,.10), RUBBER),
    "glass": ((.037,.117,.18), GLASS), "orange": ((1.,.39,.056), PAINT), "rubber": ((.05,.055,.06), RUBBER),
    "rim": (SILVER,METAL), "head": ((.87,.96,1.),LAMP), "red": ((.98,.044,.035),LAMP),
    "tail": ((.29,.018,.02),PAINT), "grey": ((.26,.32,.38),METAL), "teal": ((.14,.86,.96),LAMP)
}


def assembly(group, matrix, brake=False):
    if not _groups[group]:
        meshes()
    result = []
    for key,tag in _groups[group]:
        col,mat = _materials[tag]
        if tag=="red":
            col = (1.63,.085,.043) if brake else (.68,.023,.017)
        result.append((key,matrix,col,mat))
    return result


def meshes():
    if not _cache:
        with np.load(Path(__file__).with_name("orion.npz"), allow_pickle=False) as models:
            for name in models.files:
                group,tag = name.split("_")
                _cache[name] = models[name]
                _groups[group].append((name,tag))
        _cache.update(rbox=superellipsoid(.3), pill=superellipsoid(.65), limb=limb(), ball=ball(),
                      tyre=torus(.34), ring=torus(.11))
    return _cache


# ------------------------------------------------------------------ ludzie
SKINS = ((.86, .64, .50), (.62, .43, .30), (.42, .28, .19), (.93, .73, .60))
HAIRS = ((.14, .08, .04), (.05, .04, .04), (.45, .30, .12), (.30, .14, .07))


def person(pos, heading, phase=0.0, swing=0.0, suit=(.95, .40, .03), helmet=True, look=0, hardhat=False):
    """Czlowiek ~1.85 m. heading: kierunek patrzenia (0 = +z)."""
    base = translate(*pos) @ rotate("y", heading) @ translate(0, abs(math.sin(phase)) * .035 * swing, 0)
    out = []
    skin, hair = SKINS[look % len(SKINS)], HAIRS[(look * 3 + 1) % len(HAIRS)]
    trim = (.05, .12, .42)

    def add(mesh, m, color, mat=FABRIC):
        out.append((mesh, base @ m, color, mat))

    def part(mesh, parent, offset, size, color, mat=FABRIC, rot=None):
        m = parent @ translate(*offset)
        if rot is not None:
            m = m @ rot
        add(mesh, m @ scale(*size), color, mat)

    identity = np.eye(4)
    a = math.sin(phase) * .62 * swing
    for side in (-1, 1):
        hip = translate(side * .12, .96, 0) @ rotate("x", side * a)
        part("limb", hip, (0, -.47, 0), (.112, .50, .122), suit)
        knee = hip @ translate(0, -.45, 0) @ rotate("x", max(0, -side * a) * 1.0 + .03)
        part("limb", knee, (0, -.43, 0), (.092, .46, .098), suit)
        part("ring", knee, (0, -.02, 0), (.082, .14, .088), GREY, METAL)
        part("pill", knee, (0, -.45, .055), (.19, .15, .33), DARK, RUBBER)
        part("rbox", knee, (0, -.515, .055), (.20, .04, .34), (.05, .05, .05), RUBBER)
        if helmet:
            part("rbox", knee, (0, -.30, .085), (.11, .10, .03), GREY)          # kieszen
        arm = translate(side * .31, 1.48, 0) @ rotate("z", side * .09) @ rotate("x", -side * a * .85)
        part("ball", arm, (0, -.04, 0), (.088, .092, .095), suit)
        part("limb", arm, (0, -.34, 0), (.080, .34, .086), suit)
        elbow = arm @ translate(0, -.32, 0) @ rotate("x", -.14 - .25 * swing * max(0, side * a))
        part("limb", elbow, (0, -.29, 0), (.066, .30, .070), suit)
        part("ring", elbow, (0, -.27, 0), (.062, .10, .064), SILVER, METAL)
        hand = elbow @ translate(0, -.34, 0)
        glove = DARK if helmet else skin
        part("pill", hand, (0, 0, 0), (.085, .12, .065), glove, RUBBER if helmet else SKIN)
        part("limb", hand, (-side * .05, -.02, .035), (.020, .07, .020), glove, RUBBER if helmet else SKIN,
             rotate("x", -.5))
        if helmet:  # flaga / naszywka na ramieniu i pasek odblaskowy
            part("rbox", arm, (side * .085, -.13, 0), (.012, .08, .11), trim, PAINT)
            part("ring", arm, (0, -.22, 0), (.082, .12, .088), (.82, .84, .86), METAL)
    # tulow
    part("pill", identity, (0, 1.29, 0), (.54, .50, .34), suit)
    part("pill", identity, (0, 1.06, 0), (.42, .34, .28), suit)
    part("ring", identity, (0, 1.01, 0), (.20, .22, .14), DARK, RUBBER)
    part("rbox", identity, (0, 1.01, .14), (.09, .06, .03), SILVER, METAL)
    if helmet:
        part("rbox", identity, (0, 1.30, .175), (.24, .17, .06), GREY, METAL)     # panel sterujacy
        for i, col in enumerate(((.9, .15, .1), (.1, .8, .3), (.2, .4, .9))):
            part("ball", identity, (-.06 + i * .06, 1.33, .21), (.015, .015, .012), col, LAMP)
        part("rbox", identity, (.14, 1.44, .16), (.12, .08, .02), trim, PAINT)
        part("rbox", identity, (-.14, 1.44, .16), (.10, .05, .02), WHITE, PAINT)
        for side in (-1, 1):                                                       # szelki
            part("rbox", identity, (side * .17, 1.30, .165), (.06, .46, .025), (.20, .20, .24))
            part("ring", identity, (side * .11, 1.20, .17), (.07, .2, .07), (.1, .25, .7), METAL, rotate("x", math.pi / 2))
        out += assembly("pack",base @ translate(0,1.29,-.23))
        part("ring", identity, (0, 1.53, 0), (.150, .26, .150), SILVER, METAL)
    else:
        part("rbox", identity, (0, 1.30, .172), (.02, .42, .012), DARK)
        part("rbox", identity, (.13, 1.40, .165), (.09, .11, .015), (.95, .95, .9), PAINT)
        if hardhat:  # kamizelka odblaskowa
            for y in (1.16, 1.36):
                part("ring", identity, (0, y, 0), (.245, .22, .16), (.95, .95, .2), LAMP)
    part("limb", identity, (0, 1.50, 0), (.062, .12, .062), skin, SKIN)
    # glowa
    hy = 1.71
    part("ball", identity, (0, hy, 0), (.118, .145, .122), skin, SKIN)
    part("ball", identity, (0, hy - .005, .118), (.022, .032, .024), skin, SKIN)
    for side in (-1, 1):
        part("ball", identity, (side * .043, hy + .022, .109), (.019, .011, .008), WHITE, PAINT)
        part("ball", identity, (side * .043, hy + .022, .117), (.008, .008, .004), (.08, .05, .03), PAINT)
        part("rbox", identity, (side * .045, hy + .048, .110), (.05, .012, .015), hair)
        part("ball", identity, (side * .118, hy, 0), (.018, .035, .025), skin, SKIN)
    part("rbox", identity, (0, hy - .060, .108), (.055, .012, .012), (.55, .22, .20), SKIN)
    part("ball", identity, (0, hy + .052, -.018), (.128, .11, .132), hair)
    if helmet:
        part("ball", identity, (0, hy + .02, -.085), (.180, .192, .150), suit, PAINT)      # skorupa z tylu
        part("ring", identity, (0, hy + .01, .075), (.150, .20, .165), (.85, .87, .9), METAL, rotate("x", math.pi / 2))
        part("ball",identity,(0,hy+.014,.064),(.148,.164,.136),(.09,.15,.225),GLASS)
        out += assembly("helmet",base @ translate(0,hy+.012,0))
        part("ring", identity, (0, hy + .17, -.03), (.11, .15, .11), suit, PAINT)
    elif hardhat:
        part("ball", identity, (0, hy + .09, 0), (.15, .095, .155), (.98, .75, .05), PAINT)
        part("ring", identity, (0, hy + .075, .01), (.148, .12, .16), (.98, .75, .05), PAINT)
    return out


# ------------------------------------------------------------------ auta
def car(pos, heading, color=WHITE, kind="van", roll=0.0, beacon=0.0, steer=0., brake=False):
    """kind: van (bus zalogi), suv, truck. Przod w kierunku heading (0 = +z)."""
    base = translate(*pos) @ rotate("y", heading)
    out = []

    def add(mesh, offset, size, col, mat=PAINT, rot=None):
        m = base @ translate(*offset)
        if rot is not None:
            m = m @ rot
        out.append((mesh, m @ scale(*size), col, mat))

    glass = (.04, .07, .11)
    if kind == "van":
        out.extend(assembly("van",base,brake))
        for side in (-1,1):
            for z in (-2.1,2.08):
                m = base @ translate(side*1.206,.55,z) @ rotate("y",steer if z>0 else 0.)
                out.extend(assembly("wheel",m @ rotate("x",roll) @ scale(side,1.,1.)))
            if beacon:
                on = math.sin(beacon*8.)*side>0.
                add("rbox",(side*.39,2.92,1.3),(.64,.16,.28),(1.,.43,.04) if on else (.38,.19,.04),LAMP if on else PAINT)
        return out
    elif kind == "suv":
        width, axles, wheel = 2.1, (-1.45, 1.5), .46
        add("pill", (0, .98, 0), (2.12, .95, 4.7), color)
        add("pill", (0, 1.58, -.35), (1.95, .95, 2.8), color)
        add("pill", (0, 1.62, -.35), (1.99, .62, 2.55), glass, GLASS)
        add("rbox", (0, 2.03, -.45), (1.5, .08, 1.8), color)
        front, back = 2.30, -2.30
    else:  # cysterna / woz strazacki
        width, axles, wheel = 2.6, (-2.9, -1.4, 2.7), .62
        add("rbox", (0, 1.95, 2.55), (2.6, 2.2, 2.1), color)
        add("rbox", (0, 2.42, 3.61), (2.3, .85, .05), glass, GLASS)
        for side in (-1, 1):
            add("rbox", (side * 1.31, 2.42, 2.75), (.04, .8, 1.3), glass, GLASS)
        add("rbox", (0, 1.05, -.6), (2.3, .35, 6.6), DARK, METAL)
        add("pill", (0, 2.15, -1.35), (2.55, 1.9, 4.9), SILVER, METAL)
        for z in (-3.0, -1.35, .3):
            add("ring", (0, 2.15, z), (1.22, .7, .93), color, PAINT, rotate("x", math.pi / 2))
        front, back = 3.62, -3.9
    for side in (-1, 1):
        x = side * (width / 2 - .02)
        for z in axles:
            spin = rotate("x", roll) @ rotate("z", math.pi / 2)
            add("tyre", (x, wheel, z), (wheel * .72, wheel * .55, wheel * .72), (.035, .035, .04), RUBBER, spin)
            add("pipe", (x + side * .02, wheel, z), (wheel * .50, .12, wheel * .50), SILVER, METAL,
                rotate("z", math.pi / 2) @ translate(0, -.5, 0))
            for k in range(3):
                add("rbox", (x + side * .09, wheel, z), (.04, wheel * .9, .09), GREY, METAL, rotate("x", roll + k * math.pi / 3))
            add("ring", (x, wheel, z), (wheel * 1.02, .9, wheel * 1.02), DARK, RUBBER, rotate("z", math.pi / 2))
        add("pill", (side * width * .33, 1.05, front - .02), (.46, .24, .12), (1.0, .95, .75), LAMP)
        add("rbox", (side * width * .38, 1.15, back), (.30, .34, .06), (.9, .04, .02), LAMP)
        add("rbox", (side * (width / 2 + .22), 1.95 if kind != "suv" else 1.45, front - 1.0), (.10, .34, .16), DARK)
    add("pill", (0, .72, front - .08), (width * .98, .34, .32), DARK, RUBBER)
    add("pill", (0, .72, back + .08), (width * .98, .34, .32), DARK, RUBBER)
    add("rbox", (0, 1.05, front + .02), (width * .36, .22, .05), DARK, METAL)
    add("rbox", (0, .95, back - .03), (.62, .17, .03), WHITE)
    if beacon:
        on = math.sin(beacon * 9)
        top = 2.95 if kind == "van" else 2.2 if kind == "suv" else 3.15
        z = 2.0 if kind != "suv" else -.3
        add("pill", (-.35, top, z), (.5, .16, .28), (1.0, .55, .02) if on > 0 else (.3, .16, .02), LAMP if on > 0 else PAINT)
        add("pill", (.35, top, z), (.5, .16, .28), (1.0, .55, .02) if on <= 0 else (.3, .16, .02), LAMP if on <= 0 else PAINT)
    return out


# ------------------------------------------------------------------ zabudowa
def site(base, road_free):
    """Stale elementy otoczenia wyrzutni (parking, ogrodzenie, budynki)."""
    o = []

    def box(x, y, z, sx, sy, sz, color, mat=0, rot=None, mesh="box"):
        m = base @ translate(x, y, z)
        if rot is not None:
            m = m @ rot
        o.append((mesh, m @ scale(sx, sy, sz), color, mat))

    box(52, .03, 318, 44, .06, 30, (.17, .17, .18), CONCRETE)                  # parking
    for i in range(9):
        box(33 + i * 4.8, .08, 312, .18, .02, 9, WHITE)
    for i, (col, kind) in enumerate((((.65, .06, .04), "suv"), ((.08, .16, .45), "suv"), ((.75, .76, .78), "suv"),
                                     ((.05, .05, .06), "suv"), ((.85, .86, .88), "suv"))):
        o += car((base @ (35.4 + i * 9.6 - (4.8 if i > 2 else 0), 0, 312, 1))[:3], 0, col, kind)
    for pos, head, col in (((58, 0, 40), -2.4, (.75, .08, .04)), ((-64, 0, -12), 1.2, (.9, .9, .92))):
        o += car((base @ (*pos, 1))[:3], head, col, "truck")
    # ogrodzenie wokol wyrzutni
    for k in range(120):
        a = k * math.tau / 120
        x, z = 92 * math.cos(a), 92 * math.sin(a)
        if abs(x + 6) < 15:
            continue
        box(x, 1.1, z, .16, 2.2, .16, GREY, METAL)
        nx, nz = 92 * math.cos(a + math.tau / 120), 92 * math.sin(a + math.tau / 120)
        if abs(nx + 6) >= 15:
            for y in (.8, 1.5, 2.1):
                box((x + nx) / 2, y, (z + nz) / 2, math.hypot(nx - x, nz - z), .05, .05, SILVER, METAL,
                    rotate("y", -math.atan2(nz - z, nx - x)))
    for x in (-19, 8):                                                        # brama i budka
        box(x, 2.0, 92, .6, 4, .6, (.85, .65, .05), STEEL)
    box(13, 1.6, 98, 5, 3.2, 4, (.82, .80, .74), CONCRETE, mesh="rbox")
    box(13, 2.0, 95.95, 3.2, 1.3, .1, WHITE, WINDOW)
    box(13, 3.35, 98, 6, .3, 5, (.25, .26, .3), CONCRETE)
    # centrum kontroli startu i magazyny
    for bx, bz, w, h, d in ((-150, 250, 70, 16, 30), (-190, 120, 34, 10, 55), (150, 200, 40, 9, 24)):
        box(bx, h / 2, bz, w, h, d, (.78, .77, .73), CONCRETE)
        box(bx, h + .4, bz, w + 2, .8, d + 2, (.30, .31, .35), CONCRETE)
        for row in range(int(h // 4.5)):
            for i in range(int(w // 6)):
                box(bx - w / 2 + 4 + i * 6, 3 + row * 4.5, bz + d / 2 + .05, 3.6, 2.2, .1, WHITE, WINDOW)
        for i in range(4):
            box(bx - w * .35 + i * w * .23, h + 1.5, bz, 3, 1.6, 4, SILVER, METAL, mesh="rbox")
    for i in range(3):                                                        # maszty flagowe
        x = 24 + i * 5
        box(x, 6, 372, .22, 12, .22, SILVER, METAL)
        cols = ((.75, .08, .08), (.08, .15, .5), (.95, .95, .95))
        box(x + 1.7, 11, 372, 3.2, 1.9, .08, cols[i], FABRIC)
    for x, z in ((-44, 200), (32, 200), (-44, 290), (32, 130)):               # znaki przy drodze
        box(x, 1.2, z, .2, 2.4, .2, GREY, METAL)
        box(x, 2.7, z, 3.2, 1.3, .15, (.04, .30, .12), PAINT, mesh="rbox")
    return o
