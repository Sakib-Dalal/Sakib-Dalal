"""Builds the profile plates: one two-ink system, outlined type, SMIL motion.

Type is shaped with HarfBuzz and written as paths, so the sheet looks identical
on every machine GitHub serves it to. Motion is SMIL, because Chromium runs SMIL
inside an <img> and ignores CSS animations there. The static state is the finished
poster: no animation still leaves a complete plate.
"""

import io
import math
import os
import random

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
import uharfbuzz as hb

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts")
OUT = os.path.join(HERE, "..", "assets")

_faces = {}

# Google's own static instances, one per optical size and weight we actually use.
# The variable file's hairlines collapse at heavy weights (a 0.2 % crossbar at 900),
# and instancing it here reproduced the same degenerate geometry.
STATIC = {
    (700, 48): "BodoniModa-d700-o48.ttf",
    (800, 24): "BodoniModa-d800-o24.ttf",
    (900, 96): "BodoniModa-d900-o96.ttf",
}


def face(filename, wght=None, opsz=None):
    """A HarfBuzz font with variations applied. Outlines and advances both come from
    HarfBuzz, so they cannot disagree: fontTools instancing corrupted this variable font's
    glyphs (letters cut flat at the baseline), which is why the drawing path is hb's own."""
    key = (filename, wght, opsz)
    if key in _faces:
        return _faces[key]
    static = STATIC.get((wght, opsz))
    if static:
        filename, wght, opsz = static, None, None
    data = open(os.path.join(FONTS, filename), "rb").read()
    font = TTFont(io.BytesIO(data))
    upem = font["head"].unitsPerEm
    hbfont = hb.Font(hb.Face(data))
    hbfont.scale = (upem, upem)
    axes = {}
    if wght is not None:
        axes["wght"] = float(wght)
    if opsz is not None:
        axes["opsz"] = float(opsz)
    if axes:
        hbfont.set_variations(axes)
    _faces[key] = (hbfont, upem)
    return _faces[key]


def outline(gid, hbfont):
    """Glyph outline as SVG path commands, straight out of HarfBuzz."""
    funcs = hb.DrawFuncs()
    out = []

    def move_to(x, y, *_):
        out.append(f"M{x:.1f} {y:.1f}")

    def line_to(x, y, *_):
        out.append(f"L{x:.1f} {y:.1f}")

    def quad_to(cx, cy, x, y, *_):
        out.append(f"Q{cx:.1f} {cy:.1f} {x:.1f} {y:.1f}")

    def cubic_to(c1x, c1y, c2x, c2y, x, y, *_):
        out.append(f"C{c1x:.1f} {c1y:.1f} {c2x:.1f} {c2y:.1f} {x:.1f} {y:.1f}")

    def close(*_):
        out.append("Z")

    funcs.set_move_to_func(move_to)
    funcs.set_line_to_func(line_to)
    funcs.set_quadratic_to_func(quad_to)
    funcs.set_cubic_to_func(cubic_to)
    funcs.set_close_path_func(close)
    hbfont.draw_glyph(gid, funcs, None)
    return "".join(out)


def _shape(text, fnt):
    hbfont, upem = fnt
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(hbfont, buf, {"kern": True, "liga": True, "calt": True})
    return list(zip(buf.glyph_infos, buf.glyph_positions)), upem


def measure(text, fnt, size, tracking=0.0):
    glyphs, upem = _shape(text, fnt)
    s = size / upem
    w = sum(p.x_advance for _, p in glyphs) * s
    w += tracking * size * max(0, len(glyphs) - 1)
    return w


def text_path(text, fnt, size, x, y, tracking=0.0, anchor="start", fill="#000"):
    hbfont, upem = fnt
    glyphs, _ = _shape(text, fnt)
    s = size / upem
    if anchor != "start":
        w = measure(text, fnt, size, tracking)
        x -= w if anchor == "end" else w / 2
    parts = []
    pen_x = 0.0
    for info, pos in glyphs:
        d = outline(info.codepoint, hbfont)
        if d:
            gx = x + (pen_x + pos.x_offset) * s
            gy = y - pos.y_offset * s
            parts.append(
                f'<path transform="translate({gx:.2f} {gy:.2f}) scale({s:.5f} {-s:.5f})" d="{d}"/>'
            )
        pen_x += pos.x_advance + tracking * upem
    return f'<g fill="{fill}">{"".join(parts)}</g>'


def fit(text, fnt, target_w, tracking=-0.02):
    return target_w * 100 / measure(text, fnt, 100, tracking)


# ---------------------------------------------------------------- halftone

def aperture(cx, cy, r, cell=13, angle=15, ink="#FF5F00", gamma=2.6,
             jitter=0.2, seed=11, clip_id="lens"):
    """Circular halftone. Constant pitch, diameter carries tone, solid core."""
    rnd = random.Random(seed)
    a = math.radians(angle)
    ca, sa = math.cos(a), math.sin(a)
    n = int((r + cell * 2) / cell) + 2
    dots = []
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            lx, ly = i * cell, j * cell + (cell / 2 if i % 2 else 0)
            px = lx * ca - ly * sa
            py = lx * sa + ly * ca
            d = math.hypot(px, py)
            if d > r + cell:
                continue
            u = min(1.0, d / r)
            t = 0.68 - (u ** gamma) * 0.68
            t = max(0.0, min(1.0, t + rnd.uniform(-1, 1) * jitter * 0.06))
            if t <= 0.03:
                continue
            rad = math.sqrt(t) * cell * 0.64
            jx = rnd.uniform(-1, 1) * cell * 0.03
            jy = rnd.uniform(-1, 1) * cell * 0.03
            dots.append(f'<circle cx="{px + jx:.2f}" cy="{py + jy:.2f}" r="{rad:.2f}"/>')

    return (f'<g transform="translate({cx} {cy})" clip-path="url(#{clip_id})" fill="{ink}">'
            '<g>'
            '<animateTransform attributeName="transform" type="translate" '
            'values="0 0;1.5 -0.9;-0.7 0.5;0 0" keyTimes="0;0.42;0.7;1" dur="14s" repeatCount="indefinite"/>'
            '<animate attributeName="opacity" values="1;0.9;1" dur="9s" repeatCount="indefinite"/>'
            f'{"".join(dots)}'
            '</g></g>')


def particles(x0, y0, x1, y1, ink, count=40, seed=3, rise=(70, 150), size=(0.9, 2.2),
              peak=(0.3, 0.62), fast=False):
    """A continuous field of ink specks: each one rises, fades in and out, and repeats
    on its own clock, staggered so the field never empties and never pulses together."""
    rnd = random.Random(seed)
    parts = [f'<g fill="{ink}">']
    for _ in range(count):
        x = rnd.uniform(x0, x1)
        y = rnd.uniform(y0, y1)
        r = rnd.uniform(*size)
        dur = rnd.uniform(6.5, 13.0) if fast else rnd.uniform(9.0, 18.0)
        begin = -rnd.uniform(0, dur * 2)
        dy = -rnd.uniform(*rise)
        dx = rnd.uniform(-26, 26)
        op = rnd.uniform(*peak)
        parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.2f}" opacity="0">'
            f'<animateTransform attributeName="transform" type="translate" '
            f'values="0 0;{dx / 2:.1f} {dy / 2:.1f};{dx:.1f} {dy:.1f}" keyTimes="0;0.55;1" '
            f'dur="{dur:.2f}s" begin="{begin:.2f}s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0;{op:.2f};{op * 0.55:.2f};0" '
            f'keyTimes="0;0.18;0.72;1" dur="{dur:.2f}s" begin="{begin:.2f}s" '
            f'repeatCount="indefinite"/>'
            '</circle>'
        )
    parts.append("</g>")
    return "".join(parts)


def wedge(x, y, w, h, ink, steps=6, gap=2.5):
    out = []
    bw = (w - gap * (steps - 1)) / steps
    for i in range(steps):
        t = 1 - i / (steps - 1)
        out.append(
            f'<rect x="{x + i * (bw + gap):.2f}" y="{y}" width="{bw:.2f}" height="{h}" '
            f'fill="{ink}" opacity="{0.12 + 0.88 * t:.2f}"/>'
        )
    return "".join(out)


# ---------------------------------------------------------------- palettes

LIGHT = dict(board="#DCDCD8", ink="#131313", soft="#56564F", rule="#BDBDB7",
             signal="#FF5F00")
DARK = dict(board="#131313", ink="#E4E2DC", soft="#8C8C86", rule="#333331",
            signal="#FF5F00")


def marks(p, w, h, inset=24, arm=11):
    x0, y0, x1, y1 = inset, inset, w - inset, h - inset
    seg = []
    for (x, y, dx, dy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        seg.append(f'<path d="M{x} {y}h{dx * arm}M{x} {y}v{dy * arm}"/>')
    return f'<g stroke="{p["ink"]}" stroke-width="1" opacity="0.5" fill="none">{"".join(seg)}</g>'


DRAW_CSS = ".d{stroke-dasharray:1076;stroke-dashoffset:0}"

W, H = 1200, 560


def hero(p):
    ink, soft, sig = p["ink"], p["soft"], p["signal"]
    didone = face("BodoniModa.ttf", wght=800, opsz=24)
    didone_t = face("BodoniModa.ttf", wght=700, opsz=48)
    mono = face("JetBrainsMono.ttf", wght=400)
    mono_m = face("JetBrainsMono.ttf", wght=500)

    L, R = 62, 1138
    cx, cy, r = 1150, 142, 160

    s = []
    s.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="ttl dsc">')
    s.append('<title id="ttl">Sakib Dalal — AI systems engineer</title>')
    s.append('<desc id="dsc">A two-ink press sheet. The name Sakib Dalal runs across the sheet under the line "I build AI systems from the model up." An orange halftone aperture sits at the upper right, with a printer step wedge along the bottom rule.</desc>')
    s.append(f'<style>{DRAW_CSS}</style>')
    s.append(f'<rect width="{W}" height="{H}" fill="{p["board"]}"/>')

    s.append(f'<defs><clipPath id="trim"><rect x="24" y="24" width="1152" height="512"/></clipPath>'
             f'<clipPath id="lens"><circle cx="0" cy="0" r="{r}"/></clipPath></defs>')
    s.append('<g clip-path="url(#trim)">')
    s.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{p["board"]}"/>')
    s.append(aperture(cx, cy, r, cell=13, angle=15, ink=sig))
    s.append(f'<circle cx="{cx + 3}" cy="{cy + 2}" r="{r + 9}" fill="none" stroke="{ink}" '
             'stroke-width="0.8" opacity="0.45">'
             '<animateTransform attributeName="transform" type="translate" '
             'values="0 0;-2.4 1.5;0 0" dur="17s" repeatCount="indefinite"/></circle>')
    s.append('</g>')

    s.append(particles(462, 104, 962, 318, ink, count=38, seed=5, rise=(90, 190),
                       size=(1.2, 2.7), peak=(0.34, 0.62)))
    s.append(particles(905, 20, 1190, 336, sig, count=20, seed=9, rise=(70, 150),
                       size=(1.0, 2.3), peak=(0.4, 0.75), fast=True))

    s.append(f'<path d="M{cx - r - 12} {cy}H{cx - r - 56}" stroke="{soft}" stroke-width="0.8"/>')
    s.append(text_path("SCREEN 15° / 13 PX", mono, 10.5, cx - r - 62, cy + 4, 0.14, "end", fill=soft))

    s.append(f'<rect x="24" y="24" width="{W - 48}" height="{H - 48}" fill="none" stroke="{p["rule"]}"/>')
    s.append(marks(p, W, H))

    s.append(text_path("AI SYSTEMS ENGINEER", mono, 13.5, L, 68, 0.16, fill=ink))
    s.append(text_path("PORTFOLIO / 2026", mono, 13.5, 880, 68, 0.16, "end", fill=soft))
    s.append(f'<path class="d" d="M{L} 88H{R}" stroke="{p["rule"]}">'
             '<animate attributeName="stroke-dashoffset" values="1076;1076;0" '
             'keyTimes="0;0.08;1" dur="1.5s" fill="freeze"/></path>')

    s.append(text_path("I build AI systems", didone_t, 46, L, 176, -0.015, fill=ink))
    s.append(text_path("from the model up.", didone_t, 46, L, 226, -0.015, fill=ink))

    tr = -0.012
    w_s = measure("SAKIB", didone, 100, tr)
    w_d = measure("DALAL", didone, 100, tr)
    size = (R - L) * 100 / (w_s + w_d + 24)
    s.append(text_path("SAKIB", didone, size, L, 430, tr, fill=ink))
    s.append(text_path("DALAL", didone, size, R, 430, tr, "end", fill=ink))

    s.append(f'<path class="d" d="M{L} 458H{R}" stroke="{ink}" stroke-width="2.4">'
             '<animate attributeName="stroke-dashoffset" values="1076;1076;0" '
             'keyTimes="0;0.2;1" dur="1.7s" fill="freeze"/></path>')
    s.append(text_path("FOCUS / MODELS, SYSTEMS, INTERFACES", mono, 12.5, L, 492, 0.13, fill=soft))
    s.append(text_path("STACK / PYTHON · RUST · GO · TYPESCRIPT", mono, 12.5, L + 380, 492, 0.13, fill=soft))
    s.append(text_path("PLATE 001", mono_m, 12.5, R, 492, 0.16, "end", fill=ink))
    s.append(wedge(R - 128, 506, 128, 8, sig))
    s.append("</svg>")
    return "\n".join(s)


# ---------------------------------------------------------------- work rows

RW, RH = 1200, 132

ROW_CSS = ".d{stroke-dasharray:1200;stroke-dashoffset:0}"


def row(p, num, name, desc, stack, close=False):
    ink, soft, sig = p["ink"], p["soft"], p["signal"]
    didone = face("BodoniModa.ttf", wght=800, opsz=24)
    mono = face("JetBrainsMono.ttf", wght=400)

    L, R = 62, 1138
    s = []
    s.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{RW}" height="{RH}" viewBox="0 0 {RW} {RH}" role="img" aria-labelledby="t{num}">')
    s.append(f'<title id="t{num}">{name}. {desc} Stack: {stack}.</title>')
    s.append(f'<style>{ROW_CSS}</style>')
    s.append(f'<path class="d" d="M0 1H{RW}" stroke="{ink}" stroke-width="1" opacity="0.3">'
             '<animate attributeName="stroke-dashoffset" values="1200;1200;0" '
             'keyTimes="0;0.1;1" dur="1.2s" fill="freeze"/></path>')
    if close:
        s.append(f'<path class="d" d="M0 {RH - 1}H{RW}" stroke="{ink}" stroke-width="1" opacity="0.3">'
                 '<animate attributeName="stroke-dashoffset" values="1200;1200;0" '
                 'keyTimes="0;0.1;1" dur="1.2s" fill="freeze"/></path>')
    s.append(f'<path d="M1012 20V110" stroke="{ink}" stroke-width="1" opacity="0.16"/>')
    s.append(f'<rect x="{L}" y="35" width="7" height="7" fill="{sig}"/>')
    s.append(text_path(num, mono, 12.5, L + 17, 44, 0.12, fill=soft))
    s.append(text_path(name, didone, 52, 132, 59, -0.012, fill=ink))
    s.append(text_path(desc, mono, 15, 132, 101, 0.002, fill=ink))
    s.append(text_path(stack, mono, 12, R, 53, 0.12, "end", fill=soft))
    s.append('<g>'
             '<animateTransform attributeName="transform" type="translate" '
             'values="0 0;0 0;4 0;4 0;0 0" keyTimes="0;0.84;0.9;0.94;1" dur="6s" repeatCount="indefinite"/>'
             + text_path("→", mono, 22, R, 101, 0, "end", fill=sig) + '</g>')
    s.append("</svg>")
    return "\n".join(s)


WORK = [
    ("01", "Mammoth",
     "Durable memory for coding agents. Revisions, project isolation, bounded recall, over MCP.",
     "RUST · SQLITE · MCP", "https://github.com/ProjectOrcha/Mammoth"),
    ("02", "Mind-Nav",
     "Local-first brain-computer interface. Record EEG, train a model on the machine, type with it.",
     "RUST · TAURI · SVELTE", "https://github.com/Sakib-Dalal/Mind-Nav"),
    ("03", "RIHNO",
     "Intrusion detection for small mixed infrastructure. Agents, flow features, anomaly scoring.",
     "PYTHON · POSTGRES · ML", None),
    ("04", "CloudLab",
     "Self-hosted compute lab. Isolated Jupyter and code-server workspaces on machines you own.",
     "RUST · TAURI · DOCKER", "https://github.com/Sakib-Dalal/CloudLab"),
    ("05", "HalfTone Studio",
     "Halftone art engine for coding agents: CSS, canvas, SVG, die-cut stickers.",
     "SVG · CANVAS · SKILL", "https://github.com/Sakib-Dalal/HalfToneStudio"),
    ("06", "HealthBox",
     "Vitals box for blood pressure, ECG and temperature, streamed to a dashboard that reads it.",
     "ESP32 · FLASK · LLM", "https://github.com/Sakib-Dalal/HealthBox"),
    ("07", "Pixie",
     "Raspberry Pi Pico W developer board. Wi-Fi, GPS, sensors, open schematics and Gerbers.",
     "KICAD · MICROPYTHON", "https://github.com/Sakib-Dalal/Pixie_Developer_Board"),
]


def work_block():
    """The Selected work section as markdown, generated from WORK so the two never drift."""
    out = []
    for i, (num, name, desc, stack, url) in enumerate(WORK, start=1):
        alt = f"{num} {name}. {desc} Stack: {stack}."
        img = (f'<picture><source media="(prefers-color-scheme: dark)" '
               f'srcset="assets/work-{i}-dark.svg">'
               f'<img src="assets/work-{i}-light.svg" width="100%" alt="{alt}"></picture>')
        out.append(f'<p><a href="{url}">{img}</a></p>' if url else f'<p>{img}</p>')
        out.append("")
    return "\n".join(out).rstrip()


def main():
    os.makedirs(OUT, exist_ok=True)
    for slug, p in (("light", LIGHT), ("dark", DARK)):
        open(os.path.join(OUT, f"hero-{slug}.svg"), "w").write(hero(p))
        for i, (num, name, desc, stack, _url) in enumerate(WORK, start=1):
            open(os.path.join(OUT, f"work-{i}-{slug}.svg"), "w").write(
                row(p, num, name, desc, stack, close=(i == len(WORK))))
    print("wrote plates")


if __name__ == "__main__":
    main()
