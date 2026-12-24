"""What shows that the ship is moving: clouds and water sliding past, spray at the bow, and foam trailing behind.

The ship stays in the middle of the picture and sails to the right, so all of this moves left.
"""
import numpy as np

from deck import TOWER
from scene import DECK, HORIZON, SHIP, W

PUFFS = [(-62, 0, 13), (-42, -8, 18), (-16, -15, 24), (14, -11, 21), (38, -5, 16), (60, 0, 11)]     # circles that make a cloud
CLOUDS = [  # height, size, seconds to cross, how far along it starts, near (1) or far (0)
    (64, 1.0, 88, .74, 1), (150, .72, 150, .92, 0), (92, .66, 128, .52, 0), (134, 1.0, 96, .27, 1), (52, .8, 116, .13, 0), (176, .85, 140, .10, 0), (40, .6, 135, .36, 0)]
BOW, STERN = SHIP[0] + 178, SHIP[0] - 192               # where the hull meets the water
LINE = SHIP[1] + 4                                      # height of the waterline
MAST = "M0 -56H6V-108H0zM-11 -65H17V-71H-11zM-8 -75H14V-85H-8zM-35 -28H-17V-60H-35z"                # thin parts above the tower


def clouds():
    css, out = "", {0: "", 1: ""}
    far, near = -110, W + 110
    for i, (y, size, seconds, start, close) in enumerate(CLOUDS):
        css += f".c{i}{{transform:translateX({near + (far - near) * start:.0f}px);animation:cloud {seconds}s linear -{seconds * start:.1f}s infinite}}"
        out[close] += f'<g class="c{i} mv"><use href="#cloud{close}" transform="translate(0 {y}) scale({size})"/></g>'
    css += f"@keyframes cloud{{from{{transform:translateX({near}px)}}to{{transform:translateX({far}px)}}}}"
    circles = "".join(f'<circle cx="{x}" cy="{y}" r="{r}"/>' for x, y, r in PUFFS)
    defs = '<clipPath id="flat"><path d="M-90 -50H90V5H-90z"/></clipPath><pattern id="dots" width="4" height="7" patternUnits="userSpaceOnUse"><path d="M1 4h1.1v1h-1.1z" fill="#fff" opacity=".13"/></pattern>'
    for close, top, low in ((0, "#202022", "#121214"), (1, "#2f2f32", "#19191b")):
        defs += (f'<linearGradient id="cg{close}" gradientUnits="userSpaceOnUse" x1="0" x2="0" y1="-40" y2="5"><stop stop-color="{top}"/><stop offset="1" stop-color="{low}"/></linearGradient>'
                 f'<g id="cloud{close}" clip-path="url(#flat)"><g fill="url(#cg{close})">{circles}</g><g fill="url(#dots)">{circles}</g></g>')
    defs += f'<clipPath id="sky"><path clip-rule="evenodd" transform="translate({SHIP[0]} {SHIP[1] + DECK})" d="M-400 -400H900V300H-400z{TOWER}{MAST}"/></clipPath>'     # clouds go behind the tower
    return css, f'<defs>{defs}</defs><g clip-path="url(#sky)">{out[0]}{out[1]}</g>'


def surface():
    """Faint flecks lying on the water, sliding past to show the speed. The nearer they are, the faster."""
    rng = np.random.default_rng(4)
    css, far, near = f"@keyframes fleck{{to{{transform:translateX(-{W}px)}}}}", "", ""
    for i, y in enumerate((271, 279, 288, 306, 322, 342, 366, 394)):
        down = (y - HORIZON) / 35                       # 1 at the ship
        long, d = 9 * down ** .6, ""
        for x in (np.arange(9) + rng.uniform(.1, .9, 9)) * W / 9:
            n, rise = long * rng.uniform(.6, 1.5), rng.uniform(-3, 3) * min(down, 2)
            for shift in (0, W):                        # drawn twice, so it can loop
                d += f"M{x + shift:.0f} {y + rise:.1f}h{n:.1f}m{n * .4:.1f} {1 + down * .5:.1f}h{n * .5:.1f}"
        css += f".k{i}{{animation:fleck {W / (50 * down ** .6):.1f}s linear infinite}}"
        line = f'<path class="k{i} mv" d="{d}" stroke-width="{.7 + .22 * down:.2f}" opacity="{.5 if y < 350 else .32}"/>'
        far, near = (far + line, near) if y < SHIP[1] else (far, near + line)
    hull = f"M{SHIP[0] - 214} {SHIP[1] + DECK}h430l-40 52h-366z"
    return css, (f'<clipPath id="sea"><path clip-rule="evenodd" d="M0 0H{W}V420H0z{hull}"/></clipPath>'
                 f'<g fill="none" stroke="#a8a8a8" stroke-linecap="round"><g clip-path="url(#sea)">{far}</g>{near}</g>')


def wake():
    rng = np.random.default_rng(9)
    css, out = "", ""

    def foam(name, count, seconds, box, long, strength):
        """Broken streaks that start inside box (x0, x1, y0, y1) and follow the movement called name."""
        nonlocal out
        x0, x1, y0, y1 = box
        bits = ""
        for k in range(count):
            x, y, n = rng.uniform(x0, x1), rng.uniform(y0, y1), rng.uniform(.6, 1.25) * long
            d = "".join(f"M{a:.1f} {b:.1f}h{c:.1f}" for a, b, c in ((-n / 2, 0, n * .55), (n * .15, 0, n * .3), (-n * .25, 1.9, n * .5)))
            bits += (f'<g transform="translate({x:.1f} {y:.1f})"><g class="{name} mv" style="animation-delay:-{seconds * (k + rng.uniform(-.3, .3)) / count + 1:.2f}s">'
                     f'<ellipse rx="{n * .8:.1f}" ry="{n * .16 + 1:.1f}" fill="url(#puff)" opacity=".55"/><path d="{d}" stroke="#d6d6d6" stroke-width="1.1" stroke-linecap="round"/></g></g>')
        out += f'<g opacity="{strength}">{bits}</g>'

    def move(name, seconds, stops):
        nonlocal css
        css += f".{name}{{opacity:0;animation:{name} {seconds}s linear infinite}}@keyframes {name}{{" + "".join(
            f"{p}%{{opacity:{o};transform:translate({x}px,{y}px) scale({s})}}" for p, o, x, y, s in stops) + "}"

    # One trail: foam from the bow slides along the hull and runs into the churned water behind the stern.
    # It all moves back at the speed of the water, about 50 a second.
    move("fh", 7.4, [(0, 0, 0, 0, .5), (6, .9, -22, .5, .9), (60, .5, -222, 2, 1.1), (100, 0, -370, 4, 1.3)])
    foam("fh", 30, 7.4, (BOW - 12, BOW + 2, LINE - .5, LINE + 4), 11, .62)
    move("fb", 3.4, [(0, 0, 0, 0, .5), (10, .9, -17, 1.5, .9), (55, .5, -94, 6, 1.3), (100, 0, -170, 9, 1.6)])      # thicker near the bow
    foam("fb", 16, 3.4, (BOW - 8, BOW + 3, LINE + 1, LINE + 5), 11, .6)
    move("fs", 3.4, [(0, 0, 24, 0, .6), (14, 1, 0, .5, 1), (70, .7, -95, 4, 1.5), (100, .3, -146, 6, 1.8)])
    foam("fs", 38, 3.4, (STERN - 8, STERN + 8, LINE - 3, LINE + 9), 12, .6)
    # spray thrown up where the bow cuts the water: small, and falling back quickly
    for i, (dx, up) in enumerate([(7, 9), (11, 6), (3, 12), (-5, 7)]):
        steps = "".join(f"{p * 100:.0f}%{{opacity:{o};transform:translate({dx * p - 16 * p * p:.1f}px,{-up * 4 * p * (1 - p) + 2 * p:.1f}px)}}"
                        for p, o in ((0, 0), (.12, .95), (.3, .9), (.5, .75), (.7, .5), (.86, .25), (1, 0)))
        css += f".sp{i}{{opacity:0;animation:sp{i} 1.15s linear infinite}}@keyframes sp{i}{{{steps}}}"
    drops = "".join(f'<circle class="sp{k % 4} mv" cx="{BOW + rng.uniform(-6, 3):.1f}" cy="{LINE + rng.uniform(-2, 2):.1f}" r="{rng.uniform(.45, 1.05):.2f}" style="animation-delay:-{rng.uniform(0, 1.15) + 1:.2f}s"/>' for k in range(26))
    css += ".curl{transform-origin:" + f"{BOW}px {LINE + 3}px" + ";animation:curl 1.9s ease-in-out infinite alternate}@keyframes curl{from{transform:scale(.85,.7)}to{transform:scale(1.1,1.1)}}"
    x, y = BOW, LINE + 3
    curl = (f'<path class="curl mv" d="M{x + 7} {y}C{x + 6} {y - 5} {x + 1} {y - 8} {x - 4} {y - 9}C{x - 5} {y - 5} {x - 14} {y - 3} {x - 30} {y - 1}L{x - 30} {y + 1}z" fill="#cfcfcf" opacity=".6" filter="url(#soft)"/>')
    return css, f'{curl}{out}<g fill="#f2f2f2">{drops}</g>'
