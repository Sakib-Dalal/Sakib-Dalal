# Build

The plates are generated, not drawn by hand. Two scripts:

```
python3 plate.py      # hero + six work rows, light and dark -> ../assets/*.svg
python3 analytics.py  # contribution heatmap + monthly rhythm -> ../assets/record-*, rhythm-*
python3 preview.py    # renders ../README.md to preview-light.html / preview-dark.html
```

`analytics.py` needs `gh` signed in (it queries `contributionsCollection` and caches the response
in `analytics.cache.json`; pass `--cached` to redraw without the API).

`plate.py` needs `fonttools`, `uharfbuzz` and the fonts in `fonts/` (Bodoni Moda
and JetBrains Mono, both SIL Open Font License, licences included).

Bodoni is loaded from Google's own static instances, one per optical size
(`BodoniModa-d900-o96`, `d800-o24`, `d700-o48`), not from the variable file. Instancing
the variable file through fontTools produced degenerate geometry — a 4-unit crossbar on
the A at weight 800 — and the static files do not. JetBrains Mono is variable and is
happy with HarfBuzz's own variation support. Type is shaped
with HarfBuzz at the exact weight and optical size, then written out as paths, so
the SVGs carry no font dependency and look the same on every machine.

Motion is SMIL. Chromium runs SMIL inside an `<img>` tag and ignores CSS animations
there, which is the whole reason the animations are written as `<animate>` and
`<animateTransform>` rather than `@keyframes`. Every animation starts from the
finished state, so a client that drops the animation still gets the full plate.

Measurements worth keeping if you change the layout:

- sheet is 1200 x 560, trim inset 24, text measure 62 to 1138
- name: two words pinned to the measure at wght 800 / opsz 24, tracking -0.012, baseline 430
- aperture is r 160 at (1150, 142), cell 13 px, screen angle 15 degrees
- work rows are 1200 x 132, name 52 px at opsz 24, description baseline 101
- record plate is 1200 x 292, rhythm plate 1200 x 270
- nothing is authored below 12.5 px mono or 52 px Didone: the page is read at 84 %

Screenshots in `preview/` come from Chrome at `--window-size=1076` (the width a
GitHub README actually renders at) with light and dark emulation.
