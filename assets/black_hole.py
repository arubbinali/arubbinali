"""Draws the README art: python assets/black_hole.py   (needs numpy)

Every character is a light ray traced backwards from the camera. Near the black
hole the ray bends (Schwarzschild metric), which is why the far side of the disk
shows up as an arch over the top. The dark middle is where rays never come back.
"""
from html import escape
from pathlib import Path

import numpy as np

OUT = Path(__file__).parent
COLS, ROWS, CW, CH = 165, 38, 5.0, 8.6      # character grid and cell size
FRAMES, SECONDS = 48, 8
RAMP = " .,:;-=+*#%@"
COLOURS = ["#2c2547", "#54447f", "#8a74bd", "#c3b2ea", "#ffffff"]
INNER, OUTER = 2.7, 10.5                    # disk edges, in black hole radii
FONT = 'ui-monospace,SFMono-Regular,Menlo,Consolas,&quot;Liberation Mono&quot;,monospace'


def trace(samples=2):
    """Return the disk crossings (radius, angle) for every ray, plus the shadow."""
    w, h = COLS * samples, ROWS * samples
    x = (np.arange(w) + .5) / samples * CW - COLS * CW / 2
    y = ROWS * CH / 2 - (np.arange(h) + .5) / samples * CH
    X, Y = np.meshgrid(x, y)
    tilt, dist, zoom = np.radians(9), 24.0, 0.00134
    roll = np.radians(-7)
    X, Y = X * np.cos(roll) - Y * np.sin(roll), X * np.sin(roll) + Y * np.cos(roll)
    fwd = np.array([-np.cos(tilt), 0, -np.sin(tilt)])
    right, up = np.array([0, 1., 0]), np.array([-np.sin(tilt), 0, np.cos(tilt)])
    pos = np.tile(-fwd * dist, (w * h, 1))
    vel = fwd + X.reshape(-1, 1) * zoom * right + Y.reshape(-1, 1) * zoom * up
    vel /= np.linalg.norm(vel, axis=1, keepdims=True)
    h2 = (np.cross(pos, vel) ** 2).sum(1, keepdims=True)
    alive, shadow, hits = np.ones(w * h, bool), np.zeros(w * h, bool), []
    for _ in range(900):
        r = np.linalg.norm(pos, axis=1, keepdims=True)
        step = np.clip(r * .035, .02, .5) * alive[:, None]
        vel_next = vel - 1.5 * h2 * pos / r ** 5 * step
        new = pos + vel_next * step
        cross = alive & (pos[:, 2] * new[:, 2] < 0)
        if cross.any():
            t = (pos[:, 2] / (pos[:, 2] - new[:, 2] + 1e-12))[:, None]
            p = pos + (new - pos) * t
            rad = np.hypot(p[:, 0], p[:, 1])
            ok = cross & (rad > INNER) & (rad < OUTER)
            hits.append((np.flatnonzero(ok), rad[ok], np.arctan2(p[ok, 1], p[ok, 0])))
        pos, vel = new, vel_next
        r = np.linalg.norm(pos, axis=1)
        shadow |= alive & (r < 1.02)
        alive &= (r > 1.02) & (r < 40)
        if not alive.any():
            break
    return w, h, samples, hits, shadow


def glow(rad, ang, t):
    """Brightness of the disk. Whole turns per loop, so the last frame meets the first."""
    turn = 2 * np.pi * t
    streaks = sum(a * np.cos(m * ang + s * rad + k * turn + p) for a, m, s, k, p in [
        (.30, 2, 2.1, 2, 0.4), (.24, 3, -3.4, 3, 2.0), (.20, 5, 4.6, 4, 4.1), (.16, 1, 6.3, 1, 1.2), (.14, 7, 1.7, 6, 5.0)])
    body = (INNER / rad) ** .95 * np.clip((OUTER - rad) / 3.2, 0, 1) * np.clip((rad - INNER) / .25, .25, 1)
    doppler = (1 - .36 * np.sin(ang) * np.sqrt(INNER / rad)) ** 2.2   # the side coming at us is brighter
    return body * doppler * np.clip(.95 + .62 * streaks, .1, None)


def frame(scene, t):
    w, h, s, hits, _ = scene
    light = np.zeros(w * h)
    for idx, rad, ang in hits:
        light[idx] += glow(rad, ang, t)
    light = light.reshape(ROWS, s, COLS, s).mean((1, 3))
    return 1 - np.exp(-1.7 * light)


def rows_svg(img, top):
    """One <text> per run of same-coloured characters, stretched to the grid."""
    level = np.clip((img * len(RAMP)).astype(int), 0, len(RAMP) - 1)
    tone = np.clip((img * 5.2).astype(int), 0, 4)
    out = []
    for r in range(ROWS):
        c = 0
        while c < COLS:
            if not level[r, c]:
                c += 1
                continue
            e = c
            while e < COLS and level[r, e] and tone[r, e] == tone[r, c]:
                e += 1
            word = escape("".join(RAMP[i] for i in level[r, c:e]))
            size = f' textLength="{(e - c) * CW:g}"' if e - c > 1 else ""
            out.append(f'<text x="{c * CW:g}" y="{top + r * CH + 7:.1f}" class="c{tone[r, c]}"{size}>{word}</text>')
            c = e
    return "".join(out)


def stars(scene, lit):
    rng = np.random.default_rng(12)
    w, h, s, _, shadow = scene
    dark = shadow.reshape(ROWS, s, COLS, s).any((1, 3)) | lit
    out = []
    while len(out) < 95:
        r, c = rng.integers(ROWS), rng.integers(COLS)
        if dark[max(0, r - 1):r + 2, max(0, c - 2):c + 3].any():
            continue
        kind = rng.choice(["c1", "c2", "c1 tw", "c3 tw"], p=[.45, .25, .2, .1])
        delay = f' style="animation-delay:-{rng.random() * 5:.1f}s"' if "tw" in kind else ""
        out.append(f'<text x="{c * CW:g}" y="{r * CH + 7:.1f}" class="{kind}"{delay}>{rng.choice(list("..+*"), p=[.4, .3, .2, .1])}</text>')
    return "".join(out)


def hero():
    scene = trace()
    imgs = [frame(scene, i / FRAMES) for i in range(FRAMES)]
    lit = np.max(imgs, 0) * len(RAMP) >= 1
    H = ROWS * CH + 6
    strip = "".join(rows_svg(img, i * H) for i, img in enumerate(imgs))
    x0, y0 = (860 - COLS * CW) / 2, 16
    tones = "".join(f".c{i}{{fill:{c}}}" for i, c in enumerate(COLOURS))
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="860" height="420" viewBox="0 0 860 420" role="img" aria-label="An ASCII black hole with a glowing disk turning around it. arub. I build clean software.">
<style>text{{font-family:{FONT.replace("&quot;", '"')};font-size:8.2px;white-space:pre}}{tones}
.s{{animation:spin {SECONDS}s steps({FRAMES}) infinite}}@keyframes spin{{to{{transform:translateY(-{FRAMES * H:.1f}px)}}}}
.tw{{animation:tw 5s ease-in-out infinite}}@keyframes tw{{50%{{opacity:.15}}}}
.n{{font-size:27px;fill:#fff;letter-spacing:13px;font-weight:300}}.l{{font-size:16px;fill:#8a74bd}}
@media (prefers-reduced-motion:reduce){{.s,.tw{{animation:none}}}}</style>
<rect x=".5" y=".5" width="859" height="419" rx="12" fill="#050409" stroke="#241e38"/>
<clipPath id="v"><rect width="{COLS * CW:g}" height="{ROWS * CH:g}"/></clipPath>
<g transform="translate({x0:g} {y0})">{stars(scene, lit)}<g clip-path="url(#v)"><g class="s">{strip}</g></g></g>
<text x="32" y="388" class="n">arub</text><text x="828" y="386" class="l" text-anchor="end">I build clean software.</text>
</svg>'''
    (OUT / "black-hole.svg").write_text(svg, encoding="utf-8")
    print("black-hole.svg", len(svg) // 1024, "KB")


PROJECTS = [
    ("query-visualizer", "MySQL without living in a terminal"),
    ("islamic-inheritance-calculator", "2,221 lines, written in Grade 9"),
    ("mathlab-gui", "solves quartics, also has a notepad"),
    ("dank-memer-simulators", "proof that the lottery always wins"),
    ("emotion-detector", "reads the mood of a sentence"),
]


def cards():
    for i, (name, line) in enumerate(PROJECTS):
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="730" height="58" viewBox="0 0 730 58" role="img" aria-label="{name}: {line}">
<style>text{{font-family:{FONT.replace("&quot;", '"')};font-size:18px}}.o{{animation:o 6s linear infinite;animation-delay:-{i * 1.3:.1f}s;transform-origin:34px 29px}}@keyframes o{{to{{transform:rotate(360deg)}}}}
@media (prefers-reduced-motion:reduce){{.o{{animation:none}}}}</style>
<rect x=".5" y=".5" width="729" height="57" rx="10" fill="#050409" stroke="#241e38"/>
<circle cx="34" cy="29" r="11" fill="none" stroke="#54447f"/><circle cx="34" cy="29" r="4.5" fill="#000" stroke="#8a74bd"/><circle class="o" cx="45" cy="29" r="2.6" fill="#fff"/>
<text x="62" y="35" fill="#fff">{name}</text><text x="708" y="35" fill="#8a74bd" text-anchor="end" style="font-size:16px">{line}</text></svg>'''
        (OUT / f"{name}.svg").write_text(svg, encoding="utf-8")


if __name__ == "__main__":
    hero()
    cards()
