"""The sea: a water surface made of many waves that roll through each other, lit by the moon and the night sky.

For each spot in the picture this finds where we'd be looking at the water, how the water tilts there,
and what part of the sky that tilt mirrors. The moonlight is simply where it mirrors the moon, so it
sits on the waves and moves with them.

Sizes are compared to how high we are above the water. The ship sails to the right, so everything
drifts left.
"""
import numpy as np

from scene import HORIZON, MOON, SHIP, H, W

SEA_FRAMES, SEA_LOOP = 60, 10               # drawings in one loop of the sea, and how many seconds it lasts
SEA_SHARP = 1.6                             # image pixels per SVG unit
SPARE = 30                                  # extra water drawn past both sides, because each drawing glides along
FAR = 500                                   # how strong the perspective is
DRIFT = .95                                 # how fast the ship sails
SWELLS, RIPPLES = 9, 46                     # big waves, which have a shape, and small ones, which only tilt the light


def make_waves():
    """How often each wave repeats across and away from us, its height, turns per loop, and offset."""
    rng = np.random.default_rng(11)
    long = np.r_[np.geomspace(5.5, 1.5, SWELLS), np.geomspace(1.2, .10, RIPPLES)]
    n = len(long)
    size = 2 * np.pi / long
    way = np.r_[rng.uniform(.25, 1.15, SWELLS), rng.normal(.1, .5, RIPPLES)]          # 0 rolls towards us, more goes left
    kx, kz = size * np.sin(way), size * np.cos(way)
    steep = np.r_[np.full(SWELLS, .085 * np.sqrt(2 / SWELLS)), np.full(RIPPLES, .105 * np.sqrt(2 / RIPPLES))]
    rate = .55 * np.sqrt(size) + kx * DRIFT                  # its own speed, and ours
    turns = np.round(rate * SEA_LOOP / 2 / np.pi)            # whole turns, so the loop has no seam
    return np.stack([kx, kz, steep / size, turns, rng.uniform(0, 6.28, n)], 1).astype(np.float32)


WAVES = make_waves()


def make_foam():
    """A patch of lacy foam that repeats in both directions. One repeat across is how far we sail in a loop."""
    rng = np.random.default_rng(5)
    high, wide = 256, 1024
    fz, fx = np.fft.fftfreq(high)[:, None] * high, np.fft.rfftfreq(wide)[None] * wide

    def noise(x, z, fall):
        soft = (1 + (fx / x) ** 2 + (fz / z) ** 2) ** -fall
        out = np.fft.irfft2(np.fft.rfft2(rng.normal(size=(high, wide))) * soft, (high, wide))
        return out / out.std()
    lace = np.exp(-(noise(22, 4, 2) * 1.5) ** 2) * .75 + np.exp(-(noise(48, 6, 2) * 1.6) ** 2) * .5
    return (lace + .16 * noise(8, 2, 2) + .06 * noise(90, 9, 2)).astype(np.float32)


FOAM = make_foam()
BOW, STERN, LINE = SHIP[0] + 178, SHIP[0] - 192, SHIP[1] + 5       # where the hull meets the water


def trail(x, y, across, away, t):
    """White water along the hull and behind the ship, from 0 to 1. It lies on the waves and thins out with age."""
    side, behind = np.clip((BOW + 3 - x) / 8, 0, 1), np.clip((STERN + 10 - x) / 16, 0, 1)
    age = np.clip((BOW - x) / (BOW - STERN), 0, 1.4)
    thick = 3.6 + 5.5 * age + 4 * np.exp(-((BOW - x) / 26) ** 2)
    along = side * np.exp(-(np.maximum(y - LINE, 0) / thick) ** 2) * (1.04 - .30 * age + .12 * np.exp(-((BOW - x) / 40) ** 2))
    far = np.maximum(STERN - x, 0)
    middle = LINE - .5 + far * .035
    spread = np.where(y < middle, 4 + far * .03, 8 + far * .11)
    wash = behind * np.exp(-((y - middle) / spread) ** 2) * (1.12 - .0022 * far)
    much = np.maximum(along * (1 - behind), wash)
    across, away = np.broadcast_arrays(across * away / (DRIFT * SEA_LOOP) + t, away / 12)       # carried back by the water
    u, v = across * FOAM.shape[1], away * FOAM.shape[0]
    u0, v0 = np.floor(u).astype(int), np.floor(v).astype(int)
    u, v = u - u0, v - v0
    spot = [[FOAM[(v0 + j) % FOAM.shape[0], (u0 + i) % FOAM.shape[1]] for i in (0, 1)] for j in (0, 1)]
    lace = (spot[0][0] * (1 - u) + spot[0][1] * u) * (1 - v) + (spot[1][0] * (1 - u) + spot[1][1] * u) * v
    return np.clip((lace - 1.12 + 1.12 * much) / .62, 0, 1) * np.clip(much * 5, 0, 1) * np.where((y < LINE - 6) & (x > STERN + 4), 0, 1)


def water(k, t):
    """The sea at k pixels per unit, from the horizon down and SPARE wider on both sides. t goes from 0 to 1 over a loop."""
    fine = 2                                                 # look at 2 spots for each pixel, one above the other, for smooth edges
    wide, high = int((W + 2 * SPARE) * k), int((H - HORIZON) * k)
    x = ((np.arange(wide, dtype=np.float32) + .5) / k - SPARE)[None]
    y = (HORIZON + (np.arange(high * fine, dtype=np.float32) + .5) / k / fine)[:, None]
    across, down = (x - MOON[0]) / FAR, np.maximum(y - HORIZON, .5) / FAR
    turn = 2 * np.pi * t

    # find the water: start from a flat sea and move to where the swell really is
    lift = np.zeros((1, 1), np.float32)
    for _ in range(4):
        away = (1 - lift) / down
        lift = sum(a * np.sin(kx * across * away + kz * away + n * turn + o) for kx, kz, a, n, o in WAVES[:SWELLS])
    away = (1 - lift) / down

    side = front = lost = 0
    spot = away * away / FAR / k / fine                      # how much water one spot covers, going away from us
    for kx, kz, a, n, o in WAVES:
        seen = np.exp(-(kz * spot) ** 2 * .35)               # waves smaller than that blur together
        slope = a * np.cos(kx * across * away + kz * away + n * turn + o) * seen
        side, front = side + kx * slope, front + kz * slope
        lost = lost + (a * kz) ** 2 / 2 * (1 - seen ** 2)
    facing = np.clip(down + front, .004, 1)                  # how directly we look at the water: a glance mirrors more
    up, over = 2 * facing - down, across - 2 * facing * side       # the part of the sky it mirrors
    mirror = .04 + .96 * (1 - facing) ** 5

    height = (HORIZON - MOON[1]) / FAR
    sky = .05 + .19 * np.exp(-np.abs(up) / .15)
    sky = sky + .13 * np.exp(-np.hypot(over * 1.5, (up - height) * .55) / .085)            # the glow around the moon
    radius = MOON[2] / FAR * .9
    half = np.sqrt(np.maximum(radius ** 2 - (over * .6) ** 2, 0))
    rough = np.sqrt(.010 ** 2 + 4 * lost) * 1.5
    moon = (np.tanh((half + up - height) / rough) + np.tanh((half - up + height) / rough)) / 2
    moon = moon * np.exp(-(over / radius / .82) ** 2)          # soft at the sides
    light = .030 + mirror * sky + 1.25 * moon * np.clip(1.9 * mirror + .3, 0, 1) * np.clip((388 - y) / 34, 0, 1) * (1 - .45 * np.exp(-(y - HORIZON) / 16))
    foam = trail(x, y, across, (1 - .12 * lift) / down, t)
    light = light * (1 - foam) + (.60 + 1.3 * np.clip(front, -.15, .2)) * foam
    light = light.reshape(high, fine, wide).mean(1)

    y = y.reshape(high, fine).mean(1)[:, None]
    light = .05 + (light - .05) * np.clip((y - HORIZON + 2) / 13, 0, 1) ** .7        # haze: far off, the water fades into the sky
    return np.clip(light * (1 - .5 * np.clip((y - 352) / 36, 0, 1)), 0, 1)       # dimmer behind the text
