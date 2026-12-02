#!/usr/bin/env python3
"""Draw the cartridge labels, one picture in three shapes.

    make labels

Six flasks, one in each of the game's colours, fly across the label, and what
each one is holding streams out behind it as a stripe. The reagents fly with
them. Everything is drawn here as flat vector shapes, so a label is the same at
any size, and the words are outlines, so no font is needed to open or print one.

The sizes are labels/labels.json's. What the labels borrow is in labels/art/:
the A.C. Wright Design circle from the boards, the AC6502's cartridge symbols
(6502-VCS generates them) and two fonts, each with its licence.

Outputs, all under labels/:

    WizardsLab-<machine>.svg   the label with its bleed, at full size
    WizardsLab-<machine>.png   the label as cut, at 600 dpi: a preview
    WizardsLab-labels.pdf      all three on US Letter with cut marks. Print it
                               at 100% and check the 50 mm bar

Run from the repository root. Needs fontTools, brotli and rsvg-convert.
"""
import json
import math
import os
import re
import subprocess

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "labels")
ART = os.path.join(OUT, "art")
SPEC = json.load(open(os.path.join(OUT, "labels.json")))

INK, NIGHT, DUSK, MOON, GLOW = "#12082b", "#25124f", "#321a66", "#5a2a8c", "#7a3aa8"
CREAM, PINK, GLASS = "#fff4d2", "#ee3f86", "#d9f1fb"
# Each potion colour and its shade, in the order the game numbers them.
COLOUR = {"red": ("#f0473e", "#b3243a"), "yellow": ("#ffcb3d", "#e08a1e"),
          "green": ("#55c45a", "#24874f"), "cyan": ("#45d3d6", "#1c8fa8"),
          "blue": ("#4480f2", "#2349b8"), "purple": ("#b463ea", "#7431b5")}
ORDER = list(COLOUR)


def n(v):
    return f"{v:.3f}".rstrip("0").rstrip(".")


# -----------------------------------------------------------------------------
#   Words
# -----------------------------------------------------------------------------
class Font:
    def __init__(self, name):
        f = TTFont(os.path.join(ART, name))
        self.gs, self.cmap = f.getGlyphSet(), f.getBestCmap()

    def run(self, text, pen, k=1, x=0, y=0, track=0):
        for ch in text:
            g = self.gs[self.cmap[ord(ch)]]
            g.draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
            x += g.width * k + track
        return x

    def path(self, text, x, y, w=None, h=None, track=0, anchor="start"):
        """Text as a path: its ink's left (or middle, or right) at x and its ink's
        bottom at y, sized to h tall and, if w is given, no wider than w."""
        def box(k):
            b = BoundsPen(self.gs)
            self.run(text, b, k, track=track * k)
            return b.bounds
        x0, y0, x1, y1 = box(1)
        k = min(v for v in (h and h / (y1 - y0), w and w / (x1 - x0)) if v)
        wide = (x1 - x0) * k
        left = x - {"start": 0, "middle": wide / 2, "end": wide}[anchor]
        pen = SVGPathPen(self.gs, n)
        self.run(text, pen, k, left - x0 * k, y - y1 * k, track * k)
        return pen.getCommands(), wide, (y1 - y0) * k


TITLE, SMALL = Font("Shrikhand-Regular.ttf"), Font("BebasNeue-Regular.woff2")


def title(text, x, y, w=None, h=None, anchor="start", deep=0.7, edge=0.8):
    """The game's name: cream letters, dark edge, and a pink side falling down and left."""
    d, wide, high = TITLE.path(text, x, y, w, h, anchor=anchor)
    steps = 6
    side = "".join(f'<path d="{d}" transform="translate({n(-deep * i / steps)} {n(deep * i / steps)})"/>' for i in range(steps + 1))
    return (f'<g fill="{INK}" stroke="{INK}" stroke-width="{n(edge)}" stroke-linejoin="round">{side}</g>'
            f'<g fill="{PINK}">{side}</g><path d="{d}" fill="{CREAM}" stroke="{INK}" stroke-width="{n(edge * 0.28)}" '
            f'stroke-linejoin="round" paint-order="stroke"/>'), wide, high


def small(text, x, y, h, fill=CREAM, anchor="start", w=None):
    return f'<path d="{SMALL.path(text, x, y, w, h, track=40, anchor=anchor)[0]}" fill="{fill}"/>'


# -----------------------------------------------------------------------------
#   The pieces
# -----------------------------------------------------------------------------
def at(x, y, r, body, turn=0):
    """A piece drawn round 0,0 at radius 1, put at x,y at radius r."""
    return f'<g transform="translate({n(x)} {n(y)}) rotate({n(turn)}) scale({n(r)})">{body}</g>'


def flask(colour):
    """A round glass flask flying to the right, its neck behind it, half full and pouring."""
    c, d = COLOUR[colour]
    glass = "M-1.8 -0.64h0.42v0.26H-0.92A1 1 0 1 1 -0.92 0.38H-1.38v0.26H-1.8z"
    return (f'<path d="{glass}" fill="{GLASS}" stroke="{INK}" stroke-width="0.27" stroke-linejoin="round"/>'
            f'<path d="M-1.36 -0.1H-0.95Q-0.4 0.06 0.06 -0.18T0.97 -0.1A0.97 0.97 0 0 1 -0.9 0.37H-1.36z" fill="{c}"/>'
            f'<path d="M-0.78 0.56A0.96 0.96 0 0 0 0.96 -0.06A1.3 1.3 0 0 1 -0.78 0.56z" fill="{d}"/>'
            f'<path d="M-1.38 -0.38V0.38" stroke="{INK}" stroke-width="0.12"/>'
            f'<path d="M-0.5 -0.56A0.74 0.74 0 0 1 0.1 -0.73" fill="none" stroke="#fff" stroke-width="0.22" stroke-linecap="round"/>'
            f'<circle cx="0.42" cy="-0.6" r="0.09" fill="#fff"/><g fill="{CREAM}"><circle cx="-0.34" cy="0.26" r="0.13"/><circle cx="0.08" cy="0.42" r="0.09"/><circle cx="0.28" cy="0.1" r="0.11"/></g>')


EDGE = f'stroke="{INK}" stroke-width="0.26" stroke-linejoin="round"'


def fireball():
    return (f'<path d="M1 0.1A1 1 0 0 1 -0.5 0.86L-1.5 0.95L-1.05 0.45L-2.1 0.1L-1.1 -0.15L-1.6 -0.85L-0.5 -0.78A1 1 0 0 1 1 0.1z" fill="#f0473e" {EDGE}/>'
            f'<path d="M0.8 0.1A0.72 0.72 0 0 1 -0.3 0.58L-0.95 0.1L-0.3 -0.48A0.72 0.72 0 0 1 0.8 0.1z" fill="#ff9a2e"/><circle cx="0.24" cy="0.08" r="0.38" fill="#ffe27a"/>')


def bolt():
    return f'<path d="M0.45 -1.25L-0.75 0.2H-0.08L-0.45 1.25L0.8 -0.28H0.1z" fill="#ffcb3d" {EDGE}/>'


def bomb():
    return (f'<path d="M0.35 -0.75Q0.6 -1.35 1.1 -1.2" fill="none" stroke="{INK}" stroke-width="0.5" stroke-linecap="round"/><path d="M0.35 -0.75Q0.6 -1.35 1.1 -1.2" fill="none" stroke="{CREAM}" stroke-width="0.2" stroke-linecap="round"/>'
            f'<circle cx="0" cy="0.12" r="0.92" fill="#24874f" {EDGE}/><path d="M-0.5 -0.12A0.62 0.62 0 0 1 0 -0.46" fill="none" stroke="#b8f0a0" stroke-width="0.22" stroke-linecap="round"/>'
            f'<path d="{burst(1.15, -1.2, 0.5, 0.2, 6)}" fill="#ffcb3d" stroke="{INK}" stroke-width="0.12"/>')


def star():
    return f'<path d="{burst(0, 0.06, 1.12, 0.5, 5)}" fill="#45d3d6" {EDGE}/><path d="{burst(-0.02, 0.02, 0.6, 0.27, 5)}" fill="#c9fbf4"/>'


def prism():
    return (f'<path d="M0 -1.2L0.78 -0.5V0.5L0 1.2L-0.78 0.5V-0.5z" fill="#fff" {EDGE}/><path d="M0 -0.98V0.98L-0.6 0.42V-0.42z" fill="#ffd3ea"/>'
            f'<path d="M0.02 -0.95L0.34 -0.66V0.66L0.02 0.95z" fill="#a8e6ff"/><path d="M0.34 -0.66L0.62 -0.4V0.4L0.34 0.66z" fill="#fff0a8"/>')


def burst(x, y, r, q, points):
    """A star's path: points tips at r and points notches at q."""
    p = [(x + (q if i % 2 else r) * math.sin(math.pi * i / points), y - (q if i % 2 else r) * math.cos(math.pi * i / points)) for i in range(2 * points)]
    return "M" + "L".join(f"{n(a)} {n(b)}" for a, b in p) + "z"


PIECE = {"fireball": fireball, "bolt": bolt, "bomb": bomb, "star": star, "prism": prism}


# -----------------------------------------------------------------------------
#   The ribbon: six stripes side by side, then each bending off to its flask
# -----------------------------------------------------------------------------
def ribbon(y, wide, turn, bend, r, flasks):
    """y: the band's middle where it comes in from the left. wide: one stripe. turn: where
    the first and last stripes leave the band. bend: how far each curve leans on its two
    ends. r: the flasks' radius. flasks: each one's centre and heading, in COLOUR's order."""
    edge, fill, heads = [], [], []
    for i, (name, (fx, fy, a)) in enumerate(zip(ORDER, flasks)):
        a = math.radians(a)
        ux, uy = math.cos(a), math.sin(a)
        y0, x0 = y + (i - 2.5) * wide, turn[0] + (turn[1] - turn[0]) * i / 5
        mx, my = fx - 1.62 * r * ux, fy - 1.62 * r * uy
        reach = math.hypot(mx - x0, my - y0)
        p = [(x0, y0), (x0 + bend[0] * reach, y0), (mx - bend[1] * reach * ux, my - bend[1] * reach * uy), (mx, my)]
        steps = 48
        pts = [(-6, y0, 0)]
        for k in range(steps + 1):
            t = k / steps
            q = [(1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3]
            pts.append((sum(m * v[0] for m, v in zip(q, p)), sum(m * v[1] for m, v in zip(q, p)), t * t * (3 - 2 * t)))
        left, right = [], []
        for k, (x, yy, s) in enumerate(pts):
            (ax, ay, _), (bx, by, _) = pts[max(0, k - 1)], pts[min(len(pts) - 1, k + 1)]
            m = math.hypot(bx - ax, by - ay)
            half = (wide * 1.04 * (1 - s) + r * 0.74 * s) / 2
            left.append((x - (by - ay) / m * half, yy + (bx - ax) / m * half))
            right.append((x + (by - ay) / m * half, yy - (bx - ax) / m * half))
        d = "M" + "L".join(f"{n(v)} {n(q)}" for v, q in left + right[::-1]) + "z"
        edge.append(f'<path d="{d}"/>')
        fill.append(f'<path d="{d}" fill="{COLOUR[name][0]}"/>')
        heads.append(at(fx, fy, r, flask(name), math.degrees(a)))
    return (f'<g stroke="{INK}" stroke-width="{n(r * 0.36)}" stroke-linejoin="round">{"".join(edge)}</g>' + "".join(fill) + "".join(heads))


# -----------------------------------------------------------------------------
#   The background
# -----------------------------------------------------------------------------
def sky(x0, y0, x1, y1, moon, rays=None):
    o = [f'<rect x="{n(x0)}" y="{n(y0)}" width="{n(x1 - x0)}" height="{n(y1 - y0)}" fill="{NIGHT}"/>']
    if rays:
        cx, cy, k, far = *rays, 160
        o.append(f'<g fill="{DUSK}">' + "".join(
            f'<path d="M{n(cx)} {n(cy)}L{n(cx + far * math.cos(a))} {n(cy + far * math.sin(a))}L{n(cx + far * math.cos(a + math.pi / k))} {n(cy + far * math.sin(a + math.pi / k))}z"/>'
            for a in (2 * math.pi * i / k for i in range(k))) + "</g>")
    mx, my, mr = moon
    o.append(f'<circle cx="{n(mx)}" cy="{n(my)}" r="{n(mr)}" fill="{MOON}"/><circle cx="{n(mx)}" cy="{n(my)}" r="{n(mr * 0.8)}" fill="{GLOW}"/>')
    return "".join(o)


def twinkle(spots):
    return f'<g fill="{CREAM}">' + "".join(f'<path d="{burst(x, y, r, r * 0.22, 4)}"/>' for x, y, r in spots) + "</g>"


def picture(name):
    return re.search(r"(?s)<svg[^>]*>(.*)</svg>", open(os.path.join(ART, name + ".svg")).read())[1]


def logo(x, y, d):
    """The boards' white circle, d across, centred on x,y."""
    return f'<g transform="translate({n(x)} {n(y)}) scale({n(d / 10)})"><circle r="5.4" fill="{INK}"/>{picture("acwd-logo")}</g>'


# -----------------------------------------------------------------------------
#   The three labels: each returns its artwork, 0,0 at the cut label's corner
# -----------------------------------------------------------------------------
def ac6502(s, b):
    w, h = s["size"]
    floor = h - s["strip"]
    o = [sky(-b, -b, w + b, floor, (60.5, 11.5, 13.5), (60.5, 11.5, 22))]
    o.append(twinkle([(73.4, 10.6, 0.7), (55.4, 9.4, 0.6), (47.6, 24.6, 0.6), (11, 2.8, 0.6), (55.6, 2.2, 0.6)]))
    o.append(ribbon(23, 0.95, (30, 40), (0.5, 0.42), 2.7,
                    [(50.3, 5.4, -52), (60.2, 5.2, -36), (70.6, 5.6, -24), (62.6, 13.2, -20), (71, 14.4, -22), (60.8, 21.6, -8)]))
    for k, x, y, r, t in (("bolt", 44.6, 4.5, 1.9, 14), ("star", 39.9, 13.7, 1.35, -12), ("prism", 4.4, 16.7, 1.65, 10), ("bomb", 8.8, 17.1, 1.55, -6), ("fireball", 14.6, 16.6, 1.5, -18)):
        o.append(at(x, y, r, PIECE[k](), t))
    o.append(title("Wizards", 3.4, 11, h=8.2, w=38)[0])
    o.append(title("Lab", 17.8, 19, h=7.2)[0])
    o.append(logo(w - s["safe"] - 3.3, floor - 1.2 - 3.3, 6.2))
    # nothing dark under the white strip: it would show as a hairline at the cut
    o = [f'<clipPath id="above"><rect x="{n(-b)}" y="{n(-b)}" width="{n(w + 2 * b)}" height="{n(floor + b)}"/></clipPath><g clip-path="url(#above)">', *o, "</g>"]
    o.append(f'<rect x="{n(-b)}" y="{n(floor)}" width="{n(w + 2 * b)}" height="{n(s["strip"] + b)}" fill="#fff"/>')
    tiles = []
    for t in s["symbols"]:
        head = open(os.path.join(ART, t + ".svg")).read()
        tw, th = (float(v) for v in re.search(r'width="([\d.]+)mm" height="([\d.]+)mm"', head).groups())
        tiles.append((t, tw, th))
    x = (w - sum(t[1] for t in tiles) - s["gap"] * (len(tiles) - 1)) / 2
    for t, tw, th in tiles:
        o.append(f'<g transform="translate({n(x)} {n(floor + (s["strip"] - th) / 2)})">{picture(t)}</g>')
        x += tw + s["gap"]
    return "".join(o)


def c64(s, b):
    w, h = s["size"]
    o = [sky(-b, -b, w + b, h + b, (44, 8.4, 9.6), (44, 8.4, 20))]
    o.append(twinkle([(3, 10.4, 0.5), (53, 8.6, 0.5), (8, 2, 0.4)]))
    o.append(ribbon(15.1, 0.64, (21, 29), (0.5, 0.42), 1.85,
                    [(38.1, 3.8, -50), (45, 3.7, -36), (51.6, 5, -26), (46.2, 9.4, -20), (38.8, 13.5, -10), (45.6, 14.9, -6)]))
    for k, x, y, r, t in (("star", 27, 10.4, 1.2, -12), ("prism", 5.4, 11.2, 1.05, 10)):
        o.append(at(x, y, r, PIECE[k](), t))
    o.append(title("Wizards", 2.5, 7.3, h=5.5, w=31, deep=0.5, edge=0.6)[0])
    o.append(title("Lab", 10, 12.7, h=4.8, deep=0.5, edge=0.6)[0])
    o.append(logo(w - s["safe"] - 2.6, h - s["safe"] - 2.7, 5))
    return "".join(o)


def vic20(s, b):
    w, h = s["size"]
    o = [sky(-b, -b, w + b, h + b, (30, 6.5, 8.6), (30, 6.5, 24))]
    o.append(twinkle([(39.6, 2, 0.45), (89, 11, 0.45), (62, 11.8, 0.4), (70.5, 1.8, 0.4)]))
    o.append(ribbon(6.5, 1.3, (8, 8), (0.5, 0.45), 1.35,
                    [(33.8, 2.4, -4), (27, 4.05, -2), (33.8, 5.7, 0), (27, 7.35, 2), (33.8, 9, 3), (27, 10.65, 4)]))
    for k, x, y, r, t in (("star", 88.7, 2.9, 1.05, -12),):
        o.append(at(x, y, r, PIECE[k](), t))
    o.append(title("Wizards Lab", 38.2, 9.4, w=49.6, deep=0.5, edge=0.6)[0])
    o.append(logo(w - s["safe"] - 3.9, h / 2, 7.4))
    return "".join(o)


DRAW = {"AC6502": ac6502, "C64": c64, "VIC20": vic20}


def svg(body, x, y, w, h, title_):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{n(w)}mm" height="{n(h)}mm" viewBox="{n(x)} {n(y)} {n(w)} {n(h)}">'
            f"<!-- Made by tools/labels.py. Edit that, not this file. --><title>{title_}</title>{body}</svg>\n")


def rsvg(text, path, *args):
    subprocess.run(["rsvg-convert", *args, "-o", path], input=text.encode(), check=True, env={**os.environ, "SOURCE_DATE_EPOCH": "0"})


def main():
    b = SPEC["bleed"]
    sheet, y = [], 48
    for name, s in SPEC["labels"].items():
        w, h = s["size"]
        art = DRAW[name](s, b)
        clip = lambda i, x, yy, ww, hh, r: f'<clipPath id="{i}"><rect x="{n(x)}" y="{n(yy)}" width="{n(ww)}" height="{n(hh)}" rx="{n(r)}"/></clipPath>'
        bled = f'{clip("bleed", -b, -b, w + 2 * b, h + 2 * b, 0)}<g clip-path="url(#bleed)">{art}</g>'
        open(os.path.join(OUT, f"WizardsLab-{name}.svg"), "w").write(svg(bled, -b, -b, w + 2 * b, h + 2 * b, f"Wizards Lab, the {name} cartridge label, with {b} mm of bleed"))
        rsvg(svg(f'{clip("cut", 0, 0, w, h, s["radius"])}<g clip-path="url(#cut)">{art}</g>', 0, 0, w, h, name),
             os.path.join(OUT, f"WizardsLab-{name}.png"), "-d", "600", "-p", "600")
        # the sheet: the label with its bleed, and marks at the cut's edges outside it
        x = (215.9 - w) / 2
        marks = "".join(f"M{n(a)} {n(-b - 1)}v-4M{n(a)} {n(h + b + 1)}v4" for a in (0, w)) + "".join(f"M{n(-b - 1)} {n(a)}h-4M{n(w + b + 1)} {n(a)}h4" for a in (0, h))
        note = f"{name}: {w:g} x {h:g} mm, corners R{s['radius']:g}" + ("" if s["confirmed"] else ". SIZE UNCONFIRMED: MEASURE THE SHELL FIRST")
        sheet.append(f'<g transform="translate({n(x)} {n(y)})">{clip("s" + name, -b, -b, w + 2 * b, h + 2 * b, 0)}<g clip-path="url(#s{name})">{art}</g>'
                     f'<path d="{marks}" stroke="#000" stroke-width="0.15"/>{small(note, w / 2, h + b + 10, 2.6, "#333", "middle")}</g>')
        y += h + 34
    head = small("WIZARDS LAB CARTRIDGE LABELS", 107.95, 20, 6, "#000", "middle") + small("PRINT AT 100%. THE BAR IS 50 MM. CUT AT THE MARKS.", 107.95, 27, 2.8, "#333", "middle")
    head += '<path d="M82.95 31v3M132.95 31v3M82.95 32.5h50" stroke="#000" stroke-width="0.3"/>'
    rsvg(svg('<rect width="215.9" height="279.4" fill="#fff"/>' + head + "".join(sheet), 0, 0, 215.9, 279.4, "Wizards Lab cartridge labels"),
         os.path.join(OUT, "WizardsLab-labels.pdf"), "-f", "pdf")


if __name__ == "__main__":
    main()
