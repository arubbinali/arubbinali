"""An aircraft carrier on a calm sea at night, drawn flat in simple shapes.

Everything that moves goes through whole cycles, so the loop has no seam.
"""
import numpy as np
from PIL import Image, ImageDraw

W, H = 860, 420
HORIZON = 262
MOON = (596, 112, 56)                       # x, y, radius
SHIP = (285, 293)                           # where the middle of the ship meets the water
# waves, back to front: height on the page, size, length, speed (whole lengths per loop), brightness
WAVES = [(268, 1.4, 74, 1, .085), (281, 2.4, 108, 1, .074), (299, 3.8, 150, 1, .064),
         (323, 5.6, 205, 1, .054), (353, 7.4, 270, 1, .044), (388, 9.0, 340, 1, .034)]
BEHIND_SHIP = 2                             # how many waves are drawn before the ship


def crest(i, x, t):
    y, size, length, speed, _ = WAVES[i]
    turn = 2 * np.pi
    return (y + size * np.sin(turn * (x / length + speed * t) + i * 1.9)
            + size * .45 * np.sin(turn * (x / (length * .47) + (speed + 1) * t) + i * 4.1)
            + size * .25 * np.sin(turn * (x / (length * 1.9) - speed * t) + i))


def curve(*p, n=16):
    """Smooth line through a start, control points and an end (Bezier)."""
    s = np.linspace(0, 1, n)[:, None]
    p = [np.array(q, float) for q in p]
    while len(p) > 1:
        p = [a * (1 - s) + b * s for a, b in zip(p, p[1:])]
    return [tuple(q) for q in np.broadcast_to(p[0], (n, 2))]


DECK = -44                                  # height of the flight deck above the water
SHIP_LOOP = 15                              # seconds in one loop of these drawings
JET = [(0, -7.6), (-3, -8.6), (-6.5, -9.5), (-8, -10.5), (-10, -11.5), (-12.5, -11.9), (-15, -11.5), (-18, -10.6), (-24, -10), (-27, -10),
       (-33.2, -18.2), (-36.4, -18.2), (-35.4, -10.2), (-36.8, -9.9), (-39, -9.4), (-39, -6.2), (-36.5, -5.6), (-30, -4.9), (-20, -4.4),
       (-13.6, -4.3), (-12.2, -4.6), (-12.8, -6.2), (-7, -6.5), (-2.5, -7)]      # an F-16 from the side, nose at 0, wheels at y 0


def rocking(t):
    """How the ship leans (degrees) and sinks. It's heavy, so it barely moves."""
    return .35 * np.sin(2 * np.pi * t * 2 + .6), .9 * np.sin(2 * np.pi * t * 2)


def ship(t):
    """Brightness and coverage of the carrier on its own sheet, bow to the right."""
    k, w, h, ox, oy = 4, 470, 200, 235, 160  # drawn large, then shrunk for smooth edges
    tone, mask = Image.new("L", (w * k, h * k)), Image.new("L", (w * k, h * k))
    a, b = ImageDraw.Draw(tone), ImageDraw.Draw(mask)

    def at(points):
        return [((x + ox) * k, (y + oy) * k) for x, y in points]

    def fill(points, v):
        a.polygon(at(points), fill=int(v * 255)); b.polygon(at(points), fill=255)

    def box(x0, y0, x1, y1, v):
        fill([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], v)

    def line(points, v, thick):
        for pen, c in ((a, int(v * 255)), (b, 255)):
            pen.line(at(points), fill=c, width=round(thick * k), joint="curve")

    def dot(x, y, r, v):
        for pen, c in ((a, int(v * 255)), (b, 255)):
            pen.ellipse(at([(x - r, y - r), (x + r, y + r)]), fill=c)

    def pulse(speed, shift=0.0):
        return .5 + .5 * np.sin(2 * np.pi * (speed * t + shift))

    # hull: a dark side with a lighter upper band and a raked bow
    bow = curve((213, DECK + 4), (196, -26), (180, -12), (174, 20))
    fill([(-212, DECK + 4), *bow, (-190, 20), (-198, -6)], .20)
    fill([(-212, DECK + 4), (213, DECK + 4), (203, -31), (-207, -31)], .29)
    line([(-199, -8), (181, -8)], .13, 1.6)
    # openings to the hangar, lit from inside, with a jet in each
    for x in (-128, 74):
        box(x - 27, -33, x + 27, -14, .74)
        box(x - 27, -33, x + 27, -30.5, .95)
        fill([(x + 18 + px * .95, -14 + py * .95) for px, py in JET], .14)
    for x in (*range(-184, -160, 8), *range(-88, 40, 8), *range(112, 176, 8)):
        dot(x, -22, 1.1, .85 if (x * 7) % 5 else .3)
    # flight deck, with its row of lights
    fill([(-219, DECK), (221, DECK), (214, DECK + 6), (-213, DECK + 6)], .52)
    line([(-219, DECK), (221, DECK)], .86, 1.7)
    for i, x in enumerate(range(-208, 214, 14)):
        dot(x, DECK + 3.2, 1.2, .55 + .45 * pulse(5, -i / 15))    # they light up in turn, towards the bow

    # island: the tower with the bridge, radar and mast
    box(-34, -72, 34, DECK, .40)
    fill([(-28, -72), (-24, -88), (30, -88), (36, -72)], .47)
    fill([(-16, -88), (-14, -101), (20, -101), (25, -88)], .40)
    line([(-28, -72), (37, -72)], .66, 1.5); line([(-24, -88), (31, -88)], .66, 1.5); line([(-14, -101), (21, -101)], .66, 1.5)
    box(2, -84.5, 32, -78.5, .97)                                  # bridge windows
    for x in (8, 14, 20, 26):
        line([(x, -85), (x, -78)], .36, 1.1)
    box(4, -97, 21, -92.5, .92)
    fill([(-22, -86), (-10, -86), (-8, -75), (-23, -75)], .27)     # flat radar panel
    for x in range(-27, 32, 9):
        box(x, -66, x + 4.5, -62.5, .88 if x % 4 else .32)
    box(-6, -58, 6, DECK, .22)
    line([(-26, -72), (-26, -98)], .42, 2); line([(3, -101), (3, -138)], .5, 2.4); line([(-6, -120), (12, -120)], .5, 1.6)
    line([(-4, -128), (10, -128)], .5, 1.3); line([(3, -138), (3, -147)], .5, 1.1)
    turn = np.cos(2 * np.pi * 3 * t)                               # the radar bar turning
    line([(3 - 13 * turn, -112), (3 + 13 * turn, -112)], .78, 3.4)
    dish = 7.5 * abs(np.cos(2 * np.pi * 2 * t)) + 1.2
    fill([(-26 - dish, -103), (-26 + dish, -103), (-26 + dish * .7, -96), (-26 - dish * .7, -96)], .66)
    dot(3, -148, 1.9, .25 + .75 * pulse(8) ** 3)                   # warning light
    lean, lift = rocking(t)
    spin = dict(resample=Image.BICUBIC, center=(ox * k, oy * k), translate=(0, lift * k))
    return tone.rotate(lean, **spin), mask.rotate(lean, **spin), w, h, ox, oy


CLOUDS = [  # x, y, size, brightness, drift
    (138, 66, 1.0, .085, 13), (764, 70, .8, .095, -10), (650, 160, 1.0, .150, 14), (74, 186, .85, .070, 9), (806, 206, .9, .085, -9)]
PUFFS = [(-62, 0, 13), (-42, -8, 18), (-16, -15, 24), (14, -11, 21), (38, -5, 16), (60, 0, 11)]


def make_stars():
    """x, y, size, brightness, twinkles per loop, twinkle offset."""
    rng = np.random.default_rng(12)
    n = 210
    big = rng.random(n) ** 5
    return np.stack([rng.uniform(4, W - 4, n), rng.uniform(4, HORIZON - 22, n), .55 + 1.0 * big,
                     .35 + .65 * rng.random(n) ** 1.5, rng.integers(2, 5, n), rng.uniform(0, 6.28, n)], 1)


STARS = make_stars()


def sky(w, h, k, t):
    """Stars, moon, halo and flat-bottomed clouds. Also where there is something solid to draw characters on."""
    X, Y = np.meshgrid((np.arange(w) + .5) / k, (np.arange(h) + .5) / k)
    mx, my, mr = MOON
    d = np.hypot(X - mx, Y - my)
    pic = .004 + .040 * np.clip(Y / HORIZON, 0, 1) ** 3
    pic += .10 * np.exp(-np.maximum(d - mr, 0) / 26) + .022 * np.exp(-np.maximum(d - mr, 0) / 110)
    for x, y, size, v, speed, shift in STARS:
        r, c = int(y * k), int(x * k)
        near = slice(max(r - 6, 0), r + 7), slice(max(c - 6, 0), c + 7)
        blink = .68 + .32 * np.sin(2 * np.pi * speed * t + shift)
        pic[near] += v * blink * np.exp(-((X[near] - x) ** 2 + (Y[near] - y) ** 2) / size ** 2)
    face = .93 - .10 * np.clip(((X - mx) + (Y - my)) / mr * .5 + .4, 0, 1)
    for x, y, r, v in [(-20, -16, 13, .15), (12, -26, 7, .11), (18, 8, 16, .14), (-12, 22, 9, .12), (-34, 8, 6, .10), (34, -14, 6, .09), (6, 36, 5, .09)]:
        face -= v * np.clip((r - np.hypot(X - mx - x, Y - my - y)) / 1.6, 0, 1)
    cover = np.clip((mr - d) / .9, 0, 1)
    pic = pic * (1 - cover) + face * cover
    solid = cover
    for x, y, size, v, drift in CLOUDS:
        x = x + drift * np.sin(2 * np.pi * t + y)
        inside = np.zeros_like(X)
        for px, py, r in PUFFS:
            inside = np.maximum(inside, np.clip((r * size - np.hypot(X - x - px * size, Y - y - py * size)) / 1.6, 0, 1))
        inside *= np.clip((y + 5 * size - Y) / 1.6, 0, 1)
        shade = v * (1.15 - .5 * np.clip((Y - y + 38 * size) / (44 * size), 0, 1))
        pic = pic * (1 - inside) + shade * inside
        solid = np.maximum(solid * (1 - inside), inside * .4)
    return pic, solid, X, Y


def glints(X, Y, t):
    """Moonlight lying on the water in short broken dashes."""
    down = np.clip((Y - HORIZON) / (H - HORIZON), 0, 1)
    row = np.floor(Y / 7)                                    # one dash per line of characters
    wide = 20 + 74 * down
    sway = 9 * np.sin(2 * np.pi * (t + row * .137)) * (0.3 + down)
    x = (X - MOON[0] - sway) / wide
    broken = np.sin(X / (9 + 15 * down) + row * 2.4 + 2 * np.pi * (t * 3 + row * .31)) + np.sin(X / (5 + 9 * down) - row * 1.7 - 2 * np.pi * t * 2)
    return np.exp(-x ** 2 * 1.4) * np.clip(broken * .8 + .35, 0, 1) * (1 - .45 * down)


def render(k, t):
    """The picture at k pixels per unit: brightness, and how strongly characters may show (both 0 to 1)."""
    w, h = int(W * k), int(H * k)
    full, solid, X, Y = sky(w, h, k, t)
    start = int((HORIZON - 6) * k)                           # the sea only needs the lower part
    low = slice(start, None)
    x, X, Y = X[0], X[low], Y[low]
    pic = full[low]                                          # a view, so drawing on it draws on the full picture
    shine = glints(X, Y, t)
    for i, (y0, size, length, speed, v) in enumerate(WAVES):
        if i == BEHIND_SHIP:
            tone, mask, sw, sh, ox, oy = ship(t)
            tone, mask = (np.asarray(im.resize((int(sw * k), int(sh * k)), Image.BOX)) / 255 for im in (tone, mask))
            j, i0 = int((SHIP[0] - ox) * k), int((SHIP[1] - oy) * k)
            r, c = slice(max(i0, 0), min(i0 + tone.shape[0], h)), slice(j, j + tone.shape[1])
            cut = slice(max(-i0, 0), max(-i0, 0) + r.stop - r.start)
            tone, mask = tone[cut], mask[cut]
            edge = np.maximum(mask, 1e-6)
            full[r, c] = full[r, c] * (1 - mask) + np.clip(tone / edge, 0, 1) * mask
            solid[r, c] = np.maximum(solid[r, c], mask)
        top = crest(i, x, t)[None]
        inside = np.clip((Y - top) * k + .5, 0, 1)
        depth = np.maximum(Y - top, 0)
        water = v * (.55 + .45 * np.exp(-depth / 16)) + (.25 - .024 * i) * np.exp(-(depth / (1.5 + .35 * i)) ** 2)
        near = np.exp(-((X - SHIP[0]) / 190) ** 4) * np.exp(-np.maximum(Y - SHIP[1] - 8, 0) / 34)
        water += .06 * near * np.clip(np.sin(X / 9 + np.floor(Y / 7) * 2 + 2 * np.pi * t * 2), 0, 1)   # light from the ship
        water += .72 * shine * np.exp(-((depth - 5) / 26) ** 2)
        pic[:] = pic * (1 - inside) + water * inside
        solid[low] = np.maximum(solid[low], inside)
    return np.clip(full, 0, 1), solid
