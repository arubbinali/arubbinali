"""Draws the README art.      pip install numpy pillow fonttools

Run it with: python assets/art.py

The banner is a flat 2D scene (see scene.py): an aircraft carrier on a calm sea under the moon. Each
drawing is a smooth picture with ASCII characters laid over the top. The jets, the crew
(deck.py) and the clouds, spray and foam (drift.py) are SVG shapes on top. The water (sea.py) is
worked out as a real surface that mirrors the moon and the sky.

Under it are a few dark panels, cut into many images that sit edge to edge, because an image in a
README can only have one link. Only the buttons are links. This also writes README.md, since the
size of every piece has to match.
"""
import base64
import io
import os
import re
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
from scene import DECK, HORIZON, SHIP, SHIP_LOOP, render
from sea import DRIFT, SEA_FRAMES, SEA_LOOP, SEA_SHARP, SPARE, water

OUT = Path(__file__).parent
FRAMES, SECONDS = 84, SHIP_LOOP                   # drawings per loop, and how long a loop lasts
SHARP = 1.5                                 # image pixels per SVG unit
CW, CH = 4, 7                               # size of one ASCII character
RAMP = " .,:;-=+*#%@"
LETTERS = .75                               # how strongly the characters show over the smooth picture
W, H = 860, 420                             # banner size
BACK = "#050409"
BAR, GAP = 50, 14                           # bottom buttons: height, and space between panels
ROW, CAP, PILL = 50, 14, 26                 # lists: height of a row (any less and phones show gaps), rounded top and bottom, height of a button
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
    """One moment of the scene: the smooth picture, and the characters."""
    light, solid = render(SHARP, i / FRAMES)
    smooth, letters = shaded(light), typed(light, solid)
    data = io.BytesIO()
    letters.point([min(255, round(v / 34) * 34) for v in range(256)]).convert("RGB").save(data, "WEBP", lossless=True, quality=50, method=4)
    letters = "data:image/webp;base64," + base64.b64encode(data.getvalue()).decode()
    return [f'<image width="{W}" height="{H}" href="{webp(grey(smooth), 30)}"/>', f'<image width="{W}" height="{H}" href="{letters}"/>']


def sea(i):
    """One moment of the water."""
    return f'<image x="{-SPARE}" y="{HORIZON}" width="{W + 2 * SPARE}" height="{H - HORIZON}" href="{webp(grey(water(SEA_SHARP, i / SEA_FRAMES)), 27)}"/>'


def grey(picture):
    return np.repeat(picture[..., None], 3, 2)


def shaded(light):
    """The smooth picture, with a soft glow round anything bright."""
    sharp = Image.fromarray((light * 255).astype(np.uint8))
    return light * .74 + sum(np.asarray(sharp.filter(ImageFilter.GaussianBlur(b)), float) * k for b, k in ((6, .10), (24, .06))) / 255


def typed(light, solid):
    """The same picture in ASCII characters."""
    h, w = light.shape
    size = round(w / SHARP / CW), round(h / SHARP / CH)
    cells, keep = (np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize(size, Image.BOX)) / 255 for a in (light, solid))
    cells = cells * keep                    # none in the open sky
    level = np.clip((cells ** .8 * len(RAMP)).astype(int), 0, len(RAMP) - 1)
    page = Image.new("L", (w, h))
    pen, font = ImageDraw.Draw(page), load_font(round(7.1 * SHARP))
    for r, c in zip(*np.nonzero(level)):
        pen.text((c * CW * SHARP, r * CH * SHARP), RAMP[level[r, c]], font=font, fill=int(70 + 185 * min(1, cells[r, c] * 1.2)))
    return page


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


def layers(pictures, seconds, name, start="", end=""):
    """Loop through pictures, fading each into the next.

    Each one fades in while the one before it fades out. The two are added together,
    so brightness stays even, and the browser redraws the blend on every refresh
    instead of jumping from drawing to drawing. start and end can also move each one while it shows.
    """
    n = len(pictures)
    a, b, gap = 100 / n, 200 / n, seconds / n
    css = (f".{name}{{opacity:0;visibility:hidden;mix-blend-mode:plus-lighter;animation:{name} {seconds}s linear infinite}}"
           f"@keyframes {name}{{0%{{opacity:0;visibility:visible{start}}}{a:.4f}%{{opacity:1;visibility:visible}}"
           f"{b:.4f}%{{opacity:0;visibility:visible{end}}}{b + .001:.4f}%,100%{{opacity:0;visibility:hidden}}}}"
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
        seas = list(pool.map(sea, range(SEA_FRAMES), chunksize=2))
    smooth_css, pictures = layers(smooth, SECONDS, "d")
    type_css, type_ = layers(letters, SECONDS, "a")
    # each drawing of the sea slides back with the water while it shows: the nearer, the faster, which is a slant
    slant = np.degrees(np.arctan(DRIFT * SEA_LOOP / SEA_FRAMES))
    sea_css, seas = layers(seas, SEA_LOOP, "s", f";transform:skewX({slant:.3f}deg)", f";transform:skewX({-slant:.3f}deg)")
    sea_css += f".s{{transform-origin:0 {HORIZON}px}}"
    deck_css, deck = life()
    cloud_css, cloud = clouds()
    wake_css, foam = wake()
    # the water goes over everything except the ship, down to its waterline
    hull = f"M{SHIP[0] - 212} {SHIP[1] + DECK + 4}h425c-15 13 -28 24 -36 45h-370l-7 -22z"
    name = words("arub", 32, 390, 34, 500, 2.5)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H + 16}" viewBox="0 0 {W} {H + 16}" role="img" aria-label="An ASCII aircraft carrier on a calm sea at night. Jets take off, land and fly past the moon while the crew walk the deck. arub.">
<style>{smooth_css}{type_css}{deck_css}{cloud_css}{wake_css}{sea_css}{theme("hue", "fill")}
.i{{isolation:isolate}}.add{{mix-blend-mode:screen}}.hue{{mix-blend-mode:color}}
.br{{animation:br 6s ease-in-out infinite}}@keyframes br{{50%{{opacity:.6}}}}
@media (prefers-reduced-motion:reduce){{.br,.hue,.mv,.puff,.flick,.la,.lb{{animation:none}}}}</style>
<defs><radialGradient id="under"><stop stop-opacity=".5"/><stop offset=".6" stop-opacity=".3"/><stop offset="1" stop-opacity="0"/></radialGradient><clipPath id="sea"><path clip-rule="evenodd" d="M0 0H{W}V{H}H0z{hull}"/></clipPath><clipPath id="card"><rect width="{W}" height="{H}" rx="14"/></clipPath>
<filter id="glow" x="-20%" y="-150%" width="140%" height="400%"><feGaussianBlur stdDeviation="7"/></filter><filter id="tight" x="-20%" y="-100%" width="140%" height="300%"><feGaussianBlur stdDeviation="2.2"/></filter></defs>
<g clip-path="url(#card)"><g class="i"><rect width="{W}" height="{H}" fill="{BACK}"/>
<g class="i add">{pictures}</g><g class="i add" opacity="{LETTERS}">{type_}</g>
{cloud}<g class="i" clip-path="url(#sea)">{seas}<ellipse cx="{SHIP[0] - 7}" cy="{SHIP[1] + 5}" rx="205" ry="30" fill="url(#under)"/></g>
{foam}{deck}
<g fill="#9a6bff"><path class="br" filter="url(#glow)" d="{name}"/><path filter="url(#tight)" opacity=".45" d="{name}"/></g>
<path d="{name}" fill="#fff"/>
<rect class="hue" width="{W}" height="{H}" fill="{COLOURS[-1]}"/></g></g>
<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="13.5" fill="none" stroke="#fff" stroke-opacity=".09"/>
</svg>'''
    (OUT / "night-sea.svg").write_text(svg, encoding="utf-8")
    print("night-sea.svg", len(svg) // 1024, "KB")


SITE, CREDLY = "https://doaor.com/works/", "https://www.credly.com/badges/"
PROJECTS = [                                # name, its section on the website, its docs there, or a repo if it isn't on the website
    ("Query Visualizer", "mysql", "mysql-docs", None),
    ("Islamic Inheritance Calculator", "inheritance", "inheritance-docs", None),
    ("MathLab GUI", "mathlab", "gui-docs", None),
    ("Enhanced School Website", "school", "school-docs", None),
    ("Dank Memer Simulators", None, None, "https://github.com/arubbinali/dank-memer-simulators"),
]
CERTIFICATIONS = [                          # name, who gave it and when, its docs on the website, the certificate
    ("IBM AI Developer Professional", "IBM and Coursera, February 2026", None, "https://www.coursera.org/account/accomplishments/specialization/certificate/KZ08H9YHRFNF"),
    ("Linux Unhatched", "Cisco and NDG, November 2026", None, CREDLY + "aa2f8985-daec-40ad-9b8c-e14785037826"),
    ("PCAP: Associate Python Programmer", "Python Institute, August 2024", "pcap-docs", CREDLY + "fe90d652-5440-431e-ae78-8781988a27a7"),
    ("PCEP: Entry-Level Python Programmer", "Python Institute, July 2023", "pcep-docs", CREDLY + "3c618000-5b62-40a0-96db-f98c1a3b77bd"),
]
INTRO = ["I write code, mostly Python, SQL and whatever the problem needs.",
         "Lately I've been working with Linux and AI.",
         "Software Engineering major at Monash University."]
KHAN = "https://www.khanacademy.org/computer-programming/a-compilation-of-my-mini-js-programs-2017-2020/6623482539327488"
THEMES = [("", "#b9b9c2", "#fff"), ("-light", "#59636e", "#1f2328")]      # text outside a panel: the README picks one to suit GitHub's theme


def save(name, w, h, body, label="", x=0, y=0):
    """An image that shows x to x + w and y to y + h of whatever body draws."""
    (OUT / f"{name}.svg").write_text(f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="{x} {y} {w} {h}" role="img" aria-label="{label}">
{body}</svg>''', encoding="utf-8")


def show(file, w, label="", link=None, themed=False):
    """The README's code for one piece, w wide out of 730.

    GitHub makes every bare image a link to itself, except inside <picture>, so that is where the
    ones that aren't links go. It also pads align="left" and "right", so pieces only use "top".
    """
    size = "100" if w == 730 else f"{int(w / 730 * 1e6) / 10000:g}"
    code = f'<img src="./assets/{file}.svg" alt="{label}" width="{size}%" align="top" />'
    if themed:
        code = f'<source media="(prefers-color-scheme: light)" srcset="./assets/{file}-light.svg" />{code}'
    if themed or not link:
        code = f"<picture>{code}</picture>"
    return f'<a href="{link}">{code}</a>' if link else code


PILLS = {"view-project": "View project", "view-docs": "View docs", "view-credential": "View credential", "view-on-github": "View on GitHub"}
SIDE, MARGIN = 4, 16                        # space on both sides of a button, and right of the last one


def long(pill):
    return round(width(PILLS[pill], 11.5, 600)) + 36 + 2 * SIDE


def panel(y, h):
    """A list's background. It runs through several images, each showing a part of it."""
    return (f'<rect y="{y}" width="730" height="{h}" rx="14" fill="{PANEL}"/>'
            f'<rect x=".5" y="{y + .5}" width="729" height="{h - 1}" rx="13.5" fill="none" stroke="#fff" stroke-opacity=".09"/>')


INSIDE = panel(-50, ROW + 100)              # a row's background, with the rounded corners out of sight


def pills():
    top, mid = (ROW - PILL) / 2, ROW / 2
    for name, text in PILLS.items():
        w = long(name)
        save(name, w, ROW, f'''<rect width="{w}" height="{ROW}" fill="{PANEL}"/><rect x="{SIDE + .5}" y="{top + .5}" width="{w - 2 * SIDE - 1}" height="{PILL - 1}" rx="{PILL / 2 - .5}" fill="#1a1a1e" stroke="#fff" stroke-opacity=".16"/>
<path d="{words(text, SIDE + 12, mid + 4.1, 11.5, 600)}" fill="#ececf1"/><path transform="translate({w - SIDE - 18.5} {mid + 3.1}) scale(.68)" d="M0 0l9-9m-7.5 0h7.5v7.5" fill="none" stroke="#ececf1" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>''', text)
    save("row-end", MARGIN, ROW, INSIDE, x=730 - MARGIN)


def listing(rows, icon, buttons):
    """A line for each row: the name, then the buttons. The images above and below draw the panel's top and bottom."""
    code = []
    for i, row in enumerate(rows):
        file, pair = re.sub(r"\W+", "-", row[0].lower()), buttons(row)
        name = 730 - MARGIN - sum(long(b) for b, _ in pair)
        save(file, name, ROW, INSIDE + "\n" + icon(i, ROW / 2, row), row[0])
        code.append(show(file, name, row[0]) + "".join(show(b, long(b), f"{PILLS[b]}: {row[0]}", link) for b, link in pair)
                    + show("row-end", MARGIN))
    return code


def projects():
    def icon(i, mid, row):
        return f'''<circle cx="32" cy="{mid}" r="9" fill="none" stroke="#fff" stroke-opacity=".6"/><circle cx="32" cy="{mid}" r="3.7" fill="none" stroke="#e6e6f0"/><circle class="o" style="animation-delay:-{i * 1.3:.1f}s;transform-origin:32px {mid}px" cx="41" cy="{mid}" r="2.2" fill="#fff"/>
<path d="{words(row[0], 55, mid + 5, 14.5, 600)}" fill="#fff"/>''' + "<style>.o{animation:o 6s linear infinite}@keyframes o{to{transform:rotate(360deg)}}@media (prefers-reduced-motion:reduce){.o{animation:none}}</style>"

    def buttons(row):
        _, section, docs, repo = row
        return [("view-on-github", repo)] if repo else [("view-project", f"{SITE}projects.html#{section}"), ("view-docs", f"{SITE}docs.html#{docs}")]
    return listing(PROJECTS, icon, buttons)


def certifications():
    def icon(i, mid, row):
        return (f'<g transform="translate(32 {mid}) scale(.84)" fill="none" stroke="#fff" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"><path stroke-opacity=".6" d="M-5 4v9l5-3 5 3v-9"/><circle cy="-3" r="8.2" fill="{PANEL}"/><path d="M-3.4-3l2.4 2.4 4.4-4.6"/></g>'
                f'<path d="{words(row[0], 55, mid - 1.5, 14, 600)}" fill="#fff"/><path d="{words(row[1], 55, mid + 13.5, 11, 500)}" fill="#a0a0aa"/>')

    def buttons(row):
        return ([("view-docs", f"{SITE}docs.html#{row[2]}")] if row[2] else []) + [("view-credential", row[3])]
    return listing(CERTIFICATIONS, icon, buttons)


def intro():
    """A few lines about me, the first one brighter."""
    first, *rest = [words(line, 2.5, 24 + 22 * i, 13.5, 500 if i else 600) for i, line in enumerate(INTRO)]
    for ending, faint, strong in THEMES:
        save("intro" + ending, 730, 22 * len(INTRO) + 14, f'<path fill="{strong}" d="{first}"/><path fill="{faint}" d="{"".join(rest)}"/>', " ".join(INTRO))
    return [show("intro", 730, " ".join(INTRO), themed=True)]


def heading(title, line, after=False):
    """A title and one line about it, then the top of the list below, and before it the bottom of the list above."""
    file, y = f"{title.lower()}-title", (CAP + GAP) * after
    for ending, faint, strong in THEMES:
        save(file + ending, 730, y + 66 + CAP, f'''{panel(CAP - 100, 100) if after else ""}{panel(y + 66, 100)}
<path fill="{strong}" d="{words(title, 2, y + 30, 19, 600)}"/><path fill="{faint}" d="{words(line, 2.5, y + 50, 12.5, 500)}"/>''', f"{title}. {line}")
    return [show(file, 730, f"{title}. {line}", themed=True)]


def khan():
    """The Khan Academy line. Only the underlined words are a link, so they are an image of their own."""
    parts = [("khan-before", [("A compilation of my ", 0)]),
             ("khan-link", [("mini projects on Khan Academy", 1)]),
             ("khan-after", [(" in ", 0), ("JavaScript", 1), (" from when I was 12.", 0)])]
    save("lists-end", 730, CAP + GAP + 10, panel(CAP - 100, 100))
    size = 12.5
    wide = [sum(width(t, size, 600 if b else 500) for t, b in runs) for _, runs in parts]
    side = (730 - sum(wide)) / 2
    code = ""
    for (file, runs), w in zip(parts, wide):
        w, x = round(w, 2), 0
        box = w if file == "khan-link" else round(w + side - .1, 2)
        if file == "khan-before":
            x = side - .1
        soft = bright = ""
        for text, strong in runs:
            path = words(text, x, 15, size, 600 if strong else 500)
            x += width(text, size, 600 if strong else 500)
            soft, bright = (soft, bright + path) if strong else (soft + path, bright)
        label = "".join(t for t, _ in runs).strip()
        for ending, faint, strong in THEMES:
            line = f'<rect y="18.2" width="{w}" height="1" fill="{strong}"/>' if file == "khan-link" else ""
            save(file + ending, box, 22 if file == "khan-link" else 38, f'<path fill="{faint}" d="{soft}"/><path fill="{strong}" d="{bright}"/>{line}', label)
        code += show(file, box, label, KHAN if file == "khan-link" else None, themed=True)
    return [show("lists-end", 730), code]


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
    """Three buttons that share the last row."""
    w, mid = (730 - 2 * GAP) / 3, BAR / 2
    chain = ('<path transform="scale(1.35) translate(-8 -8)" fill="#fff" d="m7.775 3.275 1.25-1.25a3.5 3.5 0 1 1 4.95 4.95l-2.5 2.5a3.5 3.5 0 0 1-4.95 0 .751.751 0 0 1 .018-1.042.751.751 0 0 1 1.042-.018 1.998 1.998 0 0 0 2.83 0l2.5-2.5a2.002 2.002 0 0 0-2.83-2.83l-1.25 1.25a.751.751 0 0 1-1.042-.018.751.751 0 0 1-.018-1.042Zm-4.69 9.64a1.998 1.998 0 0 0 2.83 0l1.25-1.25a.7'
             '51.751 0 0 1 1.042.018.751.751 0 0 1 .018 1.042l-1.25 1.25a3.5 3.5 0 1 1-4.95-4.95l2.5-2.5a3.5 3.5 0 0 1 4.95 0 .751.751 0 0 1-.018 1.042.751.751 0 0 1-1.042.018 1.998 1.998 0 0 0-2.83 0l-2.5 2.5a1.998 1.998 0 0 0 0 2.83Z"/>')     # GitHub's own link icon (Octicons)
    badge = f'<rect x="-10.5" y="-10.5" width="21" height="21" rx="5" fill="#fff"/><path d="{words("in", -6.6, 5.2, 14.5, 700)}" fill="#14141c"/>'
    discord = f'<path transform="translate(-12 -12)" d="{DISCORD}" fill="#fff"/>'
    code = []
    for name, text, icon, link in (("website", "doaor.com", chain, "https://doaor.com/"),
                                   ("linkedin", "LinkedIn", badge, "https://www.linkedin.com/in/arubbinali/"),
                                   ("discord", "doaor", discord, "https://discord.com/invite/MhAPygZpQQ")):
        save(name, w, BAR, f'''<rect width="{w}" height="{BAR}" rx="14" fill="{PANEL}"/><rect x=".5" y=".5" width="{w - 1}" height="{BAR - 1}" rx="13.5" fill="none" stroke="#fff" stroke-opacity=".09"/>
<g transform="translate(27 {mid}) scale(.82)">{icon}</g><path d="{words(text, 46, mid + 5, 14, 600)}" fill="#fff"/>
<path transform="translate({w - 28} {mid + 3.8}) scale(.85)" d="M0 0l9-9m-7.5 0h7.5v7.5" fill="none" stroke="#fff" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>''', text)
        code.append(show(name, w, "Discord: doaor" if name == "discord" else text, link))
    save("space-between", GAP - .02, BAR, "")
    return [show("space-between", GAP - .02).join(code)]


def readme():
    pills()
    banner = ("An ASCII aircraft carrier on a calm sea at night. Jets take off, land and fly past the moon while the crew walk the deck. "
              "arub.")
    code = [show("night-sea", 730, banner), *intro(),
            *heading("Projects", "Selected work, prototypes, and deployed builds."), *projects(),
            *heading("Certifications", "Professional credentials and learning milestones.", after=True), *certifications(),
            *khan(), *links()]
    (OUT.parent / "README.md").write_text("<p>\n" + "".join(f"  {line}\n" for line in code) + "</p>\n", encoding="utf-8")


if __name__ == "__main__":
    readme()
    hero()
