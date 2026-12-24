"""Life on the carrier: jets, crew and flybys, as SVG shapes moved by CSS.

Positions are measured from the middle of the flight deck, x towards the bow, y down.
One round takes ROUND seconds. Jet A starts on the catapult and jet B behind the tower:

     3.0  A launches            16.5  B launches             30.0  A lands, taxis to the catapult
    10.0  two jets fly over     21.0  three fly past         39.5  B lands, parks behind the tower
"""
import numpy as np

from scene import DECK, JET, SHIP, SHIP_LOOP, W, rocking

ROUND = 45
CATAPULT, HIDDEN, BOW = 128, 24, 222            # where a jet's nose is: ready to launch, behind the tower, leaving the deck
TOWER = "M-34 0V-28H-28L-24 -44H-16L-14 -57H20L25 -44H30L36 -28H34V0z"


def path(points, colour, extra=""):
    return f'<path fill="{colour}" d="M{"L".join(f"{x} {y}" for x, y in points)}z"{extra}/>'


def stroke(d, colour, wide):
    return f'<path fill="none" stroke="{colour}" stroke-width="{wide}" stroke-linecap="round" d="{d}"/>'


BODY = (
    path(JET, "#c9c9c9")
    + path([(-1, -7.4), (-12, -7.3), (-24, -7.2), (-36.8, -7.4), (-36.5, -5.6), (-30, -4.9), (-20, -4.4), (-13.6, -4.3), (-12.2, -4.6), (-12.8, -6.2), (-7, -6.5)], "#8d8d8d")   # belly in shadow
    + path([(-12.2, -4.7), (-12.8, -6.2), (-14.6, -6.2), (-14.2, -4.6)], "#1c1c1c")                       # air intake
    + path([(-6.6, -9.6), (-8, -10.5), (-10, -11.5), (-12.5, -11.9), (-15, -11.5), (-17.4, -10.7), (-12, -9.7)], "#2b2b2b")   # canopy
    + stroke("M-8.6 -10.5Q-10.8 -11.6 -13.4 -11.3", "#fff", .5)
    + path([(-36.6, -9.8), (-39, -9.4), (-39, -6.2), (-36.6, -5.7)], "#4a4a4a")                           # nozzle
    + path([(-15.5, -7.6), (-28.5, -6.6), (-31.5, -6.9), (-28, -8)], "#636363")                           # wing, seen edge on
    + stroke("M-20 -6.4H-30", "#f2f2f2", .9)                                                             # wingtip missile
    + path([(-31.5, -7.9), (-37.6, -7), (-38.6, -7.4), (-34, -8.4)], "#5a5a5a")                           # tailplane
    + path([(-29, -5), (-31.6, -3.1), (-33.6, -3.3), (-33.4, -5.2)], "#777")
    + path([(-32.4, -16.7), (-33.2, -18.2), (-36.4, -18.2), (-36.2, -16.7)], "#6e6e6e")                   # tail tip
    + stroke("M-33.7 -11.4L-34.9 -16.4M-20 -10.1V-7.8M-26 -9.7V-7.6", "#8f8f8f", .35)
    + stroke("M0 -7.6H3", "#c9c9c9", .4))
WHEELS = (stroke("M-15.2 -4.4V-1M-24 -4.6L-23.4 -1", "#a9a9a9", .8)
          + '<circle cx="-15.2" cy="-1" r="1" fill="#3a3a3a" stroke="#999" stroke-width=".4"/><circle cx="-23.4" cy="-1.1" r="1.15" fill="#3a3a3a" stroke="#999" stroke-width=".4"/>')
HOOK = stroke("M-28 -4.9L-34.5 -.6", "#ddd", .6)
FLAME = ('<g class="flick"><path d="M-39 -9.3Q-52 -10 -70 -7.8Q-52 -5.6 -39 -6.3z" fill="#b5b5b5" filter="url(#tight)"/>'
         '<path d="M-39 -8.9Q-49 -9.2 -61 -7.8Q-49 -6.4 -39 -6.7z" fill="#f4f4f4"/>'
         '<path d="M-42 -7.8l2 -.8l2 .8l-2 .8zM-47 -7.8l2 -.7l2 .7l-2 .7zM-52 -7.8l2 -.5l2 .5l-2 .5z" fill="#fff"/></g>')


def ease(s):
    return s * s * (3 - 2 * s)


def keyframes(name, steps, seconds=ROUND):
    """steps: (second, css). Returns the rule for .name, resting at the first step."""
    body = "".join(f"{t / seconds * 100:.3f}%{{{css}}}" for t, css in steps)
    return f".{name}{{{steps[0][1]};animation:{name} {seconds}s linear infinite}}@keyframes {name}{{{body}}}"


def switch(name, spans, rise=.25, on="opacity:1", off="opacity:0"):
    """Turns something on during each (start, end) span. A span may begin before 0 to wrap round the loop."""
    wraps = any(a < 0 for a, _ in spans)
    steps = [(0, on if wraps else off)]
    for a, b in spans:
        if a >= 0:
            steps += [(a, off), (a + rise, on)]
        steps += [(b, on), (b + rise, off)]
    for a, _ in spans:
        if a < 0:
            steps += [(ROUND + a, off), (ROUND + a + rise, on)]
    steps.append((ROUND, steps[0][1]))
    return keyframes(name, steps)


def smoke(legs, start, end, every, size, strength=1.0, scale=1.0, facing=1, pivot=-23):
    """Puffs left behind along a jet's path between two times. Each stays put, then spreads and fades.

    They all share one animation and only differ in when it starts, which keeps the file small.
    """
    rng = np.random.default_rng(int(start * 100))
    t = np.arange(start, end, .005)
    x, y, tilt = (np.interp(t, [q[0] for q in legs], [q[k] for q in legs]) for k in (1, 2, 3))
    a = np.radians(tilt)
    back, up = (-41 - pivot) * scale * facing, -7.8 * scale                # the nozzle, seen from the point the jet tilts around
    x, y = x + pivot * scale * facing + back * np.cos(a) - up * np.sin(a), y + back * np.sin(a) + up * np.cos(a)
    gone = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
    out = ""
    for d in np.arange(0, gone[-1], every):
        i = np.searchsorted(gone, d)
        r = size * rng.uniform(.8, 1.2)
        out += (f'<g transform="translate({x[i]:.1f} {y[i] + rng.uniform(-.12, .12) * size:.1f})"><ellipse class="puff" rx="{r * 1.7:.1f}" ry="{r:.1f}" '
                f'style="animation-delay:{t[i] - ROUND:.2f}s"/></g>')
    return f'<g fill="url(#puff)" opacity="{strength}">{out}</g>'


def launch(at):
    """Shot along the deck, a small dip off the bow, then a shallow climb out."""
    out = [(at + 1.5 * s, CATAPULT + (BOW - CATAPULT) * s * s, 0, 0) for s in np.linspace(0, 1, 9)]
    speed = 2 * (BOW - CATAPULT) / 1.5
    for s in np.linspace(0, 2.6, 27)[1:]:
        rise = -17 * s * s + 5 * s * np.exp(-s * 2.2)
        slope = np.degrees(np.arctan2(-34 * s, speed + 60 * s))
        out.append((at + 1.5 + s, BOW + speed * s + 30 * s * s, rise, slope - 6 * ease(min(s / .5, 1))))
    return out


def land(at):
    """Down the glide path with the nose up, wheels down hard, and the wire stops it."""
    down, stop, speed = -150, -100, 84
    out = [(at - s, down - speed * s, -.115 * speed * s, -7.5) for s in (3, 2, 1, .5, 0)]
    for s in np.linspace(0, 1, 9)[1:]:
        out.append((at + 1.2 * s, down + (stop - down) * (1 - (1 - s) ** 2), 0, -7.5 * max(0, 1 - s * 2.6)))
    return out


def roll(start, end, a, b):
    return [(start + (end - start) * s, a + (b - a) * ease(s), 0, 0) for s in np.linspace(0, 1, 9)]


def fly(name, legs):
    """legs: (second, x, y, tilt). The jump back to the left happens out of sight."""
    steps, seen = [], None
    for t, x, y, r in legs:
        if seen and x < seen[1] - 200:
            steps += [(seen[0] + .02, "opacity:0;transform:" + seen[2]), (t - .02, f"opacity:0;transform:translate({x:.1f}px,{y:.1f}px) rotate({r:.1f}deg)")]
        move = f"translate({x:.1f}px,{y:.1f}px) rotate({r:.1f}deg)"
        steps.append((t, "opacity:1;transform:" + move))
        seen = t, x, move
    return keyframes(name, steps) + f".{name}{{transform-origin:-23px 0}}"


def carrier_jets():
    a = [(0, CATAPULT, 0, 0), *launch(3), *land(30), *roll(32.3, 36.5, -100, HIDDEN), *roll(36.6, 41, HIDDEN, CATAPULT), (ROUND, CATAPULT, 0, 0)]
    b = [(0, HIDDEN, 0, 0), *roll(9, 13.5, HIDDEN, CATAPULT), *launch(16.5), *land(39.5), *roll(41.4, 44.8, -100, HIDDEN), (ROUND, HIDDEN, 0, 0)]
    css, out, trail = "", "", ""
    for name, legs, up, down in (("ja", a, 3, 30), ("jb", b, 16.5, 39.5)):
        css += fly(name, legs)
        parked_at = 44.8 if name == "jb" else 41
        trail += smoke(legs, up + .5, up + 4.1, 9, 6.5) + smoke(legs, down - 3, down + 1.2, 8, 4.6, .8)       # flying
        trail += smoke(legs, down + 2, parked_at, 9, 2.8, .5)                                              # rolling along the deck
        trail += '<g fill="url(#puff)">' + "".join(f'<g transform="translate({-173 - 5 * k} -1.5)"><ellipse class="puff" rx="{8 + 2 * k}" ry="3.4" style="animation-delay:{down + .06 * k - ROUND:.2f}s"/></g>' for k in range(3)) + "</g>"   # tyres hitting the deck
        css += switch(name + "f", [(up - 1.7, up + 6)], .5)
        css += switch(name + "w", [(-(ROUND - down + 4), up + 2.1)], .5)          # wheels: down from 4 s before landing until after the launch
        css += switch(name + "h", [(down - 3.5, down + 1.7)], .3)
        out += f'<g class="{name} mv"><g class="{name}f mv">{FLAME}</g><g class="{name}w mv">{WHEELS}</g><g class="{name}h mv">{HOOK}</g>{BODY}</g>'
    trail += smoke(b, 9, 13.5, 9, 2.8, .5)
    return css, trail + out


def catapult():
    """The blast shield that tips up behind the jet, and steam along the track."""
    css = switch("shield", [(1, 4.6), (14.5, 18.1)], .6, "transform:rotate(58deg)", "transform:rotate(0deg)")
    css += ".shield{transform-origin:84px -.6px}"
    out = '<g class="shield mv"><rect x="70" y="-1.2" width="14" height="1.4" fill="#a8a8a8"/></g>'
    for i, x in enumerate(range(104, 222, 13)):
        steps = [(0, "opacity:0;transform:translateY(0) scale(.5)")]
        for at in (3, 16.5):
            t = at + 1.5 * ((x - 95) / 127) ** .5
            steps += [(t, "opacity:0;transform:translateY(0) scale(.5)"), (t + .25, "opacity:.5;transform:translateY(-1px) scale(1)"),
                      (t + 2.6, "opacity:0;transform:translateY(-9px) scale(1.9)"), (t + 2.62, "opacity:0;transform:translateY(0) scale(.5)")]
        steps.append((ROUND, steps[0][1]))
        css += keyframes(f"st{i}", steps) + f".st{i}{{transform-origin:{x}px -2px}}"
        out += f'<ellipse class="st{i} mv" cx="{x}" cy="-2" rx="6" ry="2.6" fill="#8a8a8a" filter="url(#soft)"/>'
    return css, out


def person(shirt, walking=True):
    """About as tall next to a jet as a real person is."""
    a, b = (' class="la"', ' class="lb"') if walking else ("", "")
    return (f'<path{a} d="M0 -2.3L.75 0" stroke="#b0b0b0" stroke-width=".75"/><path{b} d="M0 -2.3L-.75 0" stroke="#8c8c8c" stroke-width=".75"/>'
            f'<path d="M0 -2.2V-4" stroke="{shirt}" stroke-width="1.35" stroke-linecap="round"/><circle cy="-5.3" r=".85" fill="#fff"/>')


def crew():
    """People crossing the deck, going behind the tower, plus one who waves the jets off."""
    css = ".la{animation:la .42s ease-in-out infinite alternate}.lb{animation:la .42s ease-in-out infinite alternate-reverse}.la,.lb{transform-origin:0 -2.3px}@keyframes la{from{transform:rotate(-24deg)}to{transform:rotate(42deg)}}"
    out = ""
    for i, (x0, x1, seconds, late, shirt) in enumerate([(-66, 62, 30, 4, "#fff"), (74, -58, 36, 11, "#d0d0d0"), (-50, 48, 22.5, 15, "#e8e8e8"),
                                                        (66, -30, 27, 2, "#fff"), (-208, -160, 18, 7, "#dcdcdc")]):
        turn = 1 if x1 > x0 else -1
        there, back = f"scaleX({turn})", f"scaleX({-turn})"
        css += (f".p{i}{{transform:translateX({x0}px) {there};animation:p{i} {seconds}s linear -{late}s infinite}}@keyframes p{i}{{0%{{transform:translateX({x0}px) {there}}}"
                f"49.5%{{transform:translateX({x1}px) {there}}}50%{{transform:translateX({x1}px) {back}}}99.5%{{transform:translateX({x0}px) {back}}}100%{{transform:translateX({x0}px) {there}}}}}")
        out += f'<g class="p{i} mv">{person(shirt)}</g>'
    out += f'<g transform="translate(49)">{person("#fff", False)}</g><g transform="translate(53.5) scale(-1 1)">{person("#cfcfcf", False)}</g>'      # two having a chat
    css += switch("arm", [(1.6, 3.1), (15.1, 16.6)], .3, "transform:rotate(-100deg)", "transform:rotate(0deg)") + ".arm{transform-origin:0 -3.8px}"
    out += f'<g transform="translate(143)">{person("#fff", False)}<path class="arm mv" d="M0 -3.8L1 -1.9" stroke="#fff" stroke-width=".7" stroke-linecap="round"/></g>'
    return css, out


def flybys():
    """Three in formation past the moon, and later two far away going the other way."""
    css, out, trail = "", "", ""
    for i, (dx, dy, slow, push) in enumerate([(0, 0, .62, 1.0), (-48, 15, .52, 1.25), (-92, -19, .58, 1.12)]):
        # speed: rush in, ease off near the moon, then light the burners. Each pilot does it a little differently.
        s = np.linspace(0, 1, 401)
        speed = 1.35 - (1.35 - slow) * np.exp(-((s - .5 - .03 * i) / .17) ** 2) + push * ease(np.clip((s - .62) / .38, 0, 1))
        way = np.concatenate([[0], np.cumsum((speed[1:] + speed[:-1]) / 2)])
        way /= way[-1]
        legs = []
        for k in range(0, 401, 10):
            x = -40 + dx + (1090 - dx) * way[k]
            y = 128 + dy - 46 * way[k] - 14 * np.sin(np.pi * way[k]) + 2.2 * np.sin(way[k] * 9 + i * 2)
            legs.append((21 + 4.3 * s[k], x, y, -2.5 - 3 * np.cos(np.pi * way[k])))
        place = [f"transform:translate({x:.1f}px,{y:.1f}px) rotate({r:.1f}deg)" for _, x, y, r in legs]
        steps = [(0, "opacity:0;" + place[0]), (20.98, "opacity:0;" + place[0])] + [(q[0], "opacity:1;" + m) for q, m in zip(legs, place)]
        steps += [(25.32, "opacity:0;" + place[-1]), (25.4, "opacity:0;" + place[0]), (ROUND, "opacity:0;" + place[0])]     # vanish first, then go back
        css += keyframes(f"fa{i}", steps) + f".fa{i}{{transform-origin:0 0}}"
        css += switch(f"fl{i}", [(23.5 + .12 * i, 25.4)], .4, "transform:scaleX(1.25)", "transform:scaleX(.4)") + f".fl{i}{{transform-origin:-39px 0}}"
        trail += smoke(legs, 21, 25.3, 13, 7, .9, .85, 1, 0)
        out += f'<g class="fa{i} mv"><g transform="scale(.85)"><g class="fl{i} mv">{FLAME}</g>{BODY}</g></g>'
    for i, (dx, dy) in enumerate([(0, 0), (30, 7)]):
        a, b = (W + 20 + dx, 36 + dy), (-110 + dx, 59 + dy)
        start, end = (f"transform:translate({x}px,{y}px)" for x, y in (a, b))
        css += keyframes(f"fb{i}", [(0, "opacity:0;" + start), (9.98, "opacity:0;" + start), (10, "opacity:1;" + start),
                                    (14.4, "opacity:1;" + end), (14.42, "opacity:0;" + end), (14.5, "opacity:0;" + start), (ROUND, "opacity:0;" + start)])
        trail += smoke([(10, *a, -1.4), (14.4, *b, -1.4)], 10, 14.4, 9, 3.4, .7, .36, -1, 0)
        out += f'<g class="fb{i} mv"><g transform="rotate(-1.4) scale(-.36 .36)">{FLAME}{BODY}</g></g>'
    return css, trail + out


def life():
    """Everything above, riding on the ship as it rocks. Returns css and svg."""
    parts = [catapult(), crew(), carrier_jets()]
    parked = "".join(f'<g transform="translate({x} .8)">{WHEELS}{BODY}</g>' for x in (-124, -82, -40))
    steps = []
    for t in np.linspace(0, SHIP_LOOP, 49):
        lean, lift = rocking(t / SHIP_LOOP)
        steps.append((t, f"transform:translateY({lift:.2f}px) rotate({-lean:.3f}deg)"))
    css = keyframes("rock", steps, SHIP_LOOP) + f".rock{{transform-origin:0 {-DECK}px}}"
    css += ".flick{animation:flick .11s linear infinite alternate}@keyframes flick{to{opacity:.72}}"
    css += (f".puff{{visibility:hidden;animation:puff {ROUND}s linear infinite}}@keyframes puff{{0%{{visibility:visible;opacity:0;transform:scale(1,.4)}}.2%{{visibility:visible;opacity:.5;transform:scale(1.15,.5)}}"
            "2.5%{visibility:visible;opacity:.3;transform:translateY(-1.5px) scale(1.45,1.2)}7%{visibility:visible;opacity:0;transform:translateY(-5px) scale(2)}7.01%,100%{visibility:hidden;opacity:0;transform:scale(1,.4)}}")
    fly_css, fly_svg = flybys()
    svg = (f'<clipPath id="behind"><path clip-rule="evenodd" d="M-600 -400H900V200H-600z{TOWER}"/></clipPath><filter id="soft" x="-50%" y="-100%" width="200%" height="300%"><feGaussianBlur stdDeviation="1.6"/></filter>'
           '<radialGradient id="puff"><stop stop-color="#a6a6a6"/><stop offset=".45" stop-color="#8c8c8c" stop-opacity=".6"/><stop offset="1" stop-color="#777" stop-opacity="0"/></radialGradient>'
           f'{fly_svg}<g transform="translate({SHIP[0]} {SHIP[1] + DECK})"><g class="rock mv"><g clip-path="url(#behind)">{"".join(p[1] for p in parts)}</g>{parked}</g></g>')
    return css + fly_css + "".join(p[0] for p in parts), svg
