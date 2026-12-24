"""Draws the README art.      pip install numpy pillow fonttools

Run it with: python assets/art.py

The banner is a flat 2D scene (see scene.py): an aircraft carrier on a calm sea under the moon. Each
drawing is a smooth picture with ASCII characters laid over the top. The jets and the crew
(deck.py), and the clouds, spray and foam (drift.py), are SVG shapes on top of that.

Under it are a few dark panels. The project and certification lists are each one panel cut
into many images, because an image in a README can only have one link.
"""
import base64
import io
import os
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from pathlib import Path

import numpy as np
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from deck import life
from drift import clouds, wake
from scene import SHIP_LOOP, render

OUT = Path(__file__).parent
FRAMES, SECONDS = 84,  SHIP_LOOP                   # drawings per loop, and how long a loop lasts
SHARP = 1.5                                 # image pixels per SVG unit
CW, CH = 4, 7                               # size of one ASCII character
RAMP = " .,:;-=+*#%@"
LETTERS = .75                               # how strongly the characters show over the smooth picture
W, H = 860, 420                             # banner size
BACK = "#050409"
BAR, GAP = 64, 14                           # panels: height, and space below
ROW, EDGE = 58, 7                           # lists: height of a row, and extra space at the top and bottom
PANEL = "#0b0b0d"
COLOURS = ["#b8b8bb", "#ff4d1a", "#10b981"]  # gray, red, green
STAY, FADE = 5, 1.6                         # seconds each colour takes, and how much of that is fading in
LOOP = STAY * len(COLOURS)


def load_font(size):
    for name in ("consola.ttf", "Menlo.ttc", "DejaVuSansMono.ttf", "LiberationMono-Regular.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    raise SystemExit("No monospaced font found. Add one to load_font().")


def drawing(i):
    """One moment of the scene: the smooth picture with its glow, and the characters."""
    w, h = int(W * SHARP), int(H * SHARP)
    light, solid = render(SHARP, i / FRAMES)
    light *= 1 - .55 * np.clip((np.arange(h)[:, None] / SHARP - 345) / 40, 0, 1)      # dim behind the text
    sharp = Image.fromarray((light * 255).astype(np.uint8))
    glow = sum(np.asarray(sharp.filter(ImageFilter.GaussianBlur(b)), float) * k for b, k in ((6, .10), (24, .06))) / 255
    smooth = webp(np.repeat((light * .74 + glow)[..., None], 3, 2), 30)

    cells = np.asarray(sharp.resize((W // CW, H // CH), Image.BOX)) / 255
    cells = cells * np.asarray(Image.fromarray((solid * 255).astype(np.uint8)).resize((W // CW, H // CH), Image.BOX)) / 255    # none in the open sky
    level = np.clip((cells ** .8 * len(RAMP)).astype(int), 0, len(RAMP) - 1)
    page = Image.new("L", (w, h))
    pen, font = ImageDraw.Draw(page), load_font(round(7.1 * SHARP))
    for r, c in zip(*np.nonzero(level)):
        pen.text((c * CW * SHARP, r * CH * SHARP), RAMP[level[r, c]], font=font, fill=int(70 + 185 * min(1, cells[r, c] * 1.2)))
    data = io.BytesIO()
    page.point([min(255, round(v / 34) * 34) for v in range(256)]).convert("RGB").save(data, "WEBP", lossless=True, quality=50, method=4)
    letters = "data:image/webp;base64," + base64.b64encode(data.getvalue()).decode()
    return [f'<image width="{W}" height="{H}" href="{href}"/>' for href in (smooth, letters)]


@cache
def montserrat(weight):
    from fontTools.varLib.instancer import instantiateVariableFont
    font = instantiateVariableFont(TTFont(OUT / "font" / "Montserrat.ttf"), {"wght": weight})
    return font.getGlyphSet(), font.getBestCmap(), font["head"].unitsPerEm


def width(text, size, weight, spacing=0):
    glyphs, cmap, em = montserrat(weight)
    return sum(glyphs[cmap[ord(ch)]].width * size / em + spacing for ch in text)


def words(text, x, y, size, weight=500, spacing=0, end=False):
    """Text as an outline, because images in a README can't load fonts. end=True ends it at x."""
    glyphs, cmap, em = montserrat(weight)
    k, names = size / em, [cmap[ord(ch)] for ch in text]
    if end:
        x -= width(text, size, weight, spacing) - spacing
    pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
    for n in names:
        glyphs[n].draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
        x += glyphs[n].width * k + spacing
    return pen.getCommands()


def webp(rgb, quality=60):
    data = io.BytesIO()
    Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8)).save(data, "WEBP", quality=quality, method=4)
    return "data:image/webp;base64," + base64.b64encode(data.getvalue()).decode()


def layers(pictures, seconds, name):
    """Loop through pictures, fading each into the next.

    Each one fades in while the one before it fades out. The two are added together,
    so brightness stays even, and the browser redraws the blend on every refresh
    instead of jumping from drawing to drawing.
    """
    n = len(pictures)
    a, b, gap = 100 / n, 200 / n, seconds / n
    css = (f".{name}{{opacity:0;visibility:hidden;mix-blend-mode:plus-lighter;animation:{name} {seconds}s linear infinite}}"
           f"@keyframes {name}{{0%{{opacity:0;visibility:visible}}{a:.4f}%{{opacity:1;visibility:visible}}"
           f"{b:.4f}%{{opacity:0;visibility:visible}}{b + .001:.4f}%,100%{{opacity:0;visibility:hidden}}}}"
           f"@media (prefers-reduced-motion:reduce){{.{name}{{animation:none}}.{name}:first-child{{opacity:1;visibility:visible}}}}")
    return css, "".join(f'<g class="{name}" style="animation-delay:{i * gap - seconds:.4f}s">{p}</g>' for i, p in enumerate(pictures))


def theme(name, prop, tint=lambda c: c):
    """CSS that walks through the colours."""
    steps = []
    for i, colour in enumerate(COLOURS):
        steps.append(f"{(i * STAY + FADE / 2) / LOOP * 100:g}%{{{prop}:{tint('#8c8c8c')}}}")      # through gray, so red to green isn't yellow
        for at in (i * STAY + FADE, (i + 1) * STAY):
            steps.append(f"{at / LOOP * 100:g}%{{{prop}:{tint(colour)}}}")
    return f".{name}{{animation:{name} {LOOP}s linear infinite}}@keyframes {name}{{0%{{{prop}:{tint(COLOURS[-1])}}}{''.join(steps)}}}"


def hero():
    with ProcessPoolExecutor(min(12, max(1, (os.cpu_count() or 2) - 4))) as pool:
        smooth, letters = zip(*pool.map(drawing, range(FRAMES), chunksize=4))
    sea_css, sea = layers(smooth, SECONDS, "d")
    type_css, type_ = layers(letters, SECONDS, "a")
    deck_css, deck = life()
    cloud_css, cloud = clouds()
    wake_css, foam = wake()
    name = words("arub", 32, 390, 34, 500, 2.5)
    line = words("I build clean software.", 828, 388, 18, 500, .2, True)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H + 16}" viewBox="0 0 {W} {H + 16}" role="img" aria-label="An ASCII aircraft carrier on a calm sea at night. Jets take off, land and fly past the moon while the crew walk the deck. arub. I build clean software.">
<style>{sea_css}{type_css}{deck_css}{cloud_css}{wake_css}{theme("hue", "fill")}
.i{{isolation:isolate}}.add{{mix-blend-mode:screen}}.hue{{mix-blend-mode:color}}
.br{{animation:br 6s ease-in-out infinite}}@keyframes br{{50%{{opacity:.6}}}}
@media (prefers-reduced-motion:reduce){{.br,.hue,.mv,.puff,.flick,.la,.lb{{animation:none}}}}</style>
<defs><clipPath id="card"><rect width="{W}" height="{H}" rx="14"/></clipPath>
<filter id="glow" x="-20%" y="-150%" width="140%" height="400%"><feGaussianBlur stdDeviation="7"/></filter><filter id="tight" x="-20%" y="-100%" width="140%" height="300%"><feGaussianBlur stdDeviation="2.2"/></filter></defs>
<g clip-path="url(#card)"><g class="i"><rect width="{W}" height="{H}" fill="{BACK}"/>
<g class="i add">{sea}</g><g class="i add" opacity="{LETTERS}">{type_}</g>
{cloud}{foam}{deck}
<g fill="#9a6bff"><path class="br" filter="url(#glow)" d="{line}{name}"/><path filter="url(#tight)" opacity=".8" d="{line}"/><path filter="url(#tight)" opacity=".45" d="{name}"/></g>
<path d="{name}" fill="#fff"/><path d="{line}" fill="#e9e0ff"/>
<rect class="hue" width="{W}" height="{H}" fill="{COLOURS[-1]}"/></g></g>
<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="13.5" fill="none" stroke="#fff" stroke-opacity=".09"/>
</svg>'''
    (OUT / "night-sea.svg").write_text(svg, encoding="utf-8")
    print("night-sea.svg", len(svg) // 1024, "KB")


PROJECTS = [                                # file, name
    ("query-visualizer", "Query Visualizer"),
    ("islamic-inheritance-calculator", "Islamic Inheritance Calculator"),
    ("mathlab-gui", "MathLab GUI"),
    ("school-website", "Enhanced School Website"),
    ("dank-memer-simulators", "Dank Memer Simulators"),
]
CERTIFICATIONS = [                          # file, name, who gave it and when, whether the site has notes for it
    ("ibm-ai-developer", "IBM AI Developer Professional", "IBM and Coursera, February 2026", False),
    ("linux-unhatched", "Linux Unhatched", "Cisco and NDG, November 2026", False),
    ("pcap", "PCAP: Associate Python Programmer", "Python Institute, August 2024", True),
    ("pcep", "PCEP: Entry-Level Python Programmer", "Python Institute, July 2023", True),
]


def bar(label, body, w=730, pad=(0, 0)):
    """A dark panel with a hairline outline.

    The gap is empty space at the bottom of the image, because GitHub strips spacing
    styles. pad leaves space left and right, for bars that share a row.
    """
    x, inner = pad[0], w - sum(pad)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{BAR + GAP}" viewBox="0 0 {w} {BAR + GAP}" role="img" aria-label="{label}">
<rect x="{x}" width="{inner}" height="{BAR}" rx="14" fill="{PANEL}"/><rect x="{x + .5}" y=".5" width="{inner - 1}" height="{BAR - 1}" rx="13.5" fill="none" stroke="#fff" stroke-opacity=".09"/>
{body}</svg>'''


MID = BAR / 2
ARROW = '<path d="M{0} {1}l9-9m-7.5 0h7.5v7.5" fill="none" stroke="#fff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>'


def save(name, svg):
    (OUT / f"{name}.svg").write_text(svg, encoding="utf-8")


def cell(file, label, x, w, place, draw):
    """One piece of a list, x to x + w across a panel 730 wide. draw(mid) gives what goes in it."""
    top, end = EDGE * (place == "top"), EDGE * (place == "bottom")
    tall = top + ROW + end
    up, down = 0 if place == "top" else -30, 0 if place == "bottom" else 30        # push the rounded corners out of sight on inner edges
    full = tall + GAP * (place == "bottom")
    box = f'x="{-x}" y="{up}" width="730" height="{tall - up + down}" rx="14"'
    line = f'x="{.5 - x}" y="{up + .5}" width="729" height="{tall - up + down - 1}" rx="13.5"'
    save(file, f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{full}" viewBox="0 0 {w} {full}" role="img" aria-label="{label}">
<clipPath id="c"><rect width="{w}" height="{tall}"/></clipPath><g clip-path="url(#c)"><rect {box} fill="{PANEL}"/><rect {line} fill="none" stroke="#fff" stroke-opacity=".09"/></g>
{draw(top + ROW / 2)}</svg>''')


def button(text, w, right, mid):
    """A pill with an arrow, ending at right."""
    long = width(text, 13.5, 600) + 44
    x = right - long
    return (f'<rect x="{x:.1f}" y="{mid - 16}" width="{long:.1f}" height="32" rx="16" fill="#1a1a1e" stroke="#fff" stroke-opacity=".16"/>'
            f'<path d="{words(text, x + 15, mid + 4.8, 13.5, 600)}" fill="#ececf1"/>'
            f'<path transform="translate({right - 22:.1f} {mid + 3.6}) scale(.8)" d="M0 0l9-9m-7.5 0h7.5v7.5" fill="none" stroke="#ececf1" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>')


NAME, FIRST, SECOND = 434, 156, 140         # widths: name, then two buttons


def places(rows):
    return ["top"] + ["middle"] * (len(rows) - 2) + ["bottom"]


def projects():
    for i, ((file, name), place) in enumerate(zip(PROJECTS, places(PROJECTS))):
        def draw(mid):
            return f'''<style>.o{{animation:o 6s linear infinite;animation-delay:-{i * 1.3:.1f}s;transform-origin:36px {mid}px}}@keyframes o{{to{{transform:rotate(360deg)}}}}@media (prefers-reduced-motion:reduce){{.o{{animation:none}}}}</style>
<circle cx="36" cy="{mid}" r="11" fill="none" stroke="#fff" stroke-opacity=".6"/><circle cx="36" cy="{mid}" r="4.5" stroke="#e6e6f0"/><circle class="o" cx="47" cy="{mid}" r="2.6" fill="#fff"/>
<path d="{words(name, 64, mid + 6, 18, 600)}" fill="#fff"/>'''
        cell(file, name, 0, NAME, place, draw)
    for place in ("top", "middle"):
        cell(f"view-project-{place}", "View project", NAME, FIRST, place, lambda mid: button("View project", FIRST, FIRST - 5, mid))
        cell(f"view-docs-{place}", "View docs", NAME + FIRST, SECOND, place, lambda mid: button("View docs", SECOND, SECOND - 20, mid))
    cell("view-on-github", "View on GitHub", NAME, FIRST + SECOND, "bottom", lambda mid: button("View on GitHub", FIRST + SECOND, FIRST + SECOND - 20, mid))      # not on the website


def certifications():
    docs, credential = 126, 178
    for (file, name, about, notes), place in zip(CERTIFICATIONS, places(CERTIFICATIONS)):
        def draw(mid):
            return (f'<g fill="none" stroke="#fff" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round"><path stroke-opacity=".6" d="M31 {mid + 4}v9l5-3 5 3v-9"/><circle cx="36" cy="{mid - 3}" r="8.2" fill="{PANEL}"/><path d="M32.6 {mid - 3}l2.4 2.4 4.4-4.6"/></g>'
                    f'<path d="{words(name, 64, mid - 1.5, 17, 600)}" fill="#fff"/><path d="{words(about, 64, mid + 16.5, 13, 500)}" fill="#a0a0aa"/>')
        cell(file, f"{name}. {about}", 0, 730 - credential - docs * notes, place, draw)
    for place in ("top", "middle", "bottom"):
        cell(f"view-credential-{place}", "View credential", 730 - credential, credential, place, lambda mid: button("View credential", credential, credential - 20, mid))
    for place in ("middle", "bottom"):
        cell(f"cert-docs-{place}", "View docs", 730 - credential - docs, docs, place, lambda mid: button("View docs", docs, docs - 5, mid))


THEMES = [("", "#b9b9c2", "#fff"), ("-light", "#59636e", "#1f2328")]      # text outside a panel: the README picks one to suit GitHub's theme


def headings():
    """A title and one line about it. The lines are the ones doaor.com uses."""
    for file, title, line in (("projects", "Projects", "Selected work, prototypes, and deployed builds."),
                              ("certifications", "Certifications", "Professional credentials and learning milestones.")):
        for ending, faint, strong in THEMES:
            save(file + ending, f'''<svg xmlns="http://www.w3.org/2000/svg" width="730" height="88" viewBox="0 0 730 88" role="img" aria-label="{title}. {line}">
<path fill="{strong}" d="{words(title, 3, 40, 25, 600)}"/><path fill="{faint}" d="{words(line, 4, 66, 15.5, 500)}"/></svg>''')


def khan():
    """The Khan Academy line: only text, with the two parts that matter brighter."""
    line = [("A compilation of my ", 0), ("mini projects", 1), (" on Khan Academy in ", 0), ("JavaScript", 1), (" from when I was 12.", 0)]
    size, soft, bright = 15.5, "", ""
    x = (730 - sum(width(t, size, 600 if b else 500) for t, b in line)) / 2
    for text, strong in line:
        path = words(text, x, 30, size, 600 if strong else 500)
        x += width(text, size, 600 if strong else 500)
        soft, bright = (soft, bright + path) if strong else (soft + path, bright)
    label = "".join(t for t, _ in line)
    for ending, faint, strong in THEMES:
        save("khan-academy" + ending, f'''<svg xmlns="http://www.w3.org/2000/svg" width="730" height="56" viewBox="0 0 730 56" role="img" aria-label="{label}">
<path fill="{faint}" d="{soft}"/><path fill="{strong}" d="{bright}"/></svg>''')


DISCORD = (                                 # icon from simpleicons.org
    "M20.317 4.3698a19.7913 19.7913 0 00-4.8851-1.5152.0741.0741 0 00-.0785.0371c-.211.3753-.4447.8648-.6083 1.2495"
    "-1.8447-.2762-3.68-.2762-5.4868 0-.1636-.3933-.4058-.8742-.6177-1.2495a.077.077 0 00-.0785-.037 19.7363 19.736"
    "3 0 00-4.8852 1.515.0699.0699 0 00-.0321.0277C.5334 9.0458-.319 13.5799.0992 18.0578a.0824.0824 0 00.0312.0561"
    "c2.0528 1.5076 4.0413 2.4228 5.9929 3.0294a.0777.0777 0 00.0842-.0276c.4616-.6304.8731-1.2952 1.226-1.9942a.07"
    "6.076 0 00-.0416-.1057c-.6528-.2476-1.2743-.5495-1.8722-.8923a.077.077 0 01-.0076-.1277c.1258-.0943.2517-.1923"
    ".3718-.2914a.0743.0743 0 01.0776-.0105c3.9278 1.7933 8.18 1.7933 12.0614 0a.0739.0739 0 01.0785.0095c.1202.099"
    ".246.1981.3728.2924a.077.077 0 01-.0066.1276 12.2986 12.2986 0 01-1.873.8914.0766.0766 0 00-.0407.1067c.3604.6"
    "98.7719 1.3628 1.225 1.9932a.076.076 0 00.0842.0286c1.961-.6067 3.9495-1.5219 6.0023-3.0294a.077.077 0 00.0313"
    "-.0552c.5004-5.177-.8382-9.6739-3.5485-13.6604a.061.061 0 00-.0312-.0286zM8.02 15.3312c-1.1825 0-2.1569-1.0857"
    "-2.1569-2.419 0-1.3332.9555-2.4189 2.157-2.4189 1.2108 0 2.1757 1.0952 2.1568 2.419 0 1.3332-.9555 2.4189-2.15"
    "69 2.4189zm7.9748 0c-1.1825 0-2.1569-1.0857-2.1569-2.419 0-1.3332.9554-2.4189 2.1569-2.4189 1.2108 0 2.1757 1."
    "0952 2.1568 2.419 0 1.3332-.946 2.4189-2.1568 2.4189Z"
)


def links():
    """Three buttons that share the last row, a third each."""
    third, side = 730 / 3, 2 * GAP / 3
    chain = ('<path transform="scale(1.35) translate(-8 -8)" fill="#fff" d="m7.775 3.275 1.25-1.25a3.5 3.5 0 1 1 4.95 4.95l-2.5 2.5a3.5 3.5 0 0 1-4.95 0 .751.751 0 0 1 .018-1.042.751.751 0 0 1 1.042-.018 1.998 1.998 0 0 0 2.83 0l2.5-2.5a2.002 2.002 0 0 0-2.83-2.83l-1.25 1.25a.751.751 0 0 1-1.042-.018.751.751 0 0 1-.018-1.042Zm-4.69 9.64a1.998 1.998 0 0 0 2.83 0l1.25-1.25a.7'
             '51.751 0 0 1 1.042.018.751.751 0 0 1 .018 1.042l-1.25 1.25a3.5 3.5 0 1 1-4.95-4.95l2.5-2.5a3.5 3.5 0 0 1 4.95 0 .751.751 0 0 1-.018 1.042.751.751 0 0 1-1.042.018 1.998 1.998 0 0 0-2.83 0l-2.5 2.5a1.998 1.998 0 0 0 0 2.83Z"/>')     # GitHub's own link icon (Octicons)
    badge = f'<rect x="-10.5" y="-10.5" width="21" height="21" rx="5" fill="#fff"/><path d="{words("in", -6.6, 5.2, 14.5, 700)}" fill="#14141c"/>'
    discord = f'<path transform="translate(-12 -12)" d="{DISCORD}" fill="#fff"/>'
    buttons = [("website", "doaor.com", "doaor.com", chain, (0, side)),
               ("linkedin", "LinkedIn", "LinkedIn", badge, (side / 2, side / 2)),
               ("discord", "doaor", "Discord: doaor", discord, (side, 0))]
    for name, text, label, icon, pad in buttons:
        left, right = pad[0], third - pad[1]
        body = f'''<g transform="translate({left + 31:.1f} {MID})">{icon}</g>
<path d="{words(text, left + 54, MID + 6, 17.5, 600)}" fill="#fff"/>{ARROW.format(f"{right - 29:.1f}", MID + 4.5)}'''
        save(name, bar(label, body, third, pad))


if __name__ == "__main__":
    khan()
    projects()
    certifications()
    headings()
    links()
    hero()
