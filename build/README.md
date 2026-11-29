# Build

The plates are generated, not drawn by hand. Two scripts:

```
python3 plate.py     # writes ../assets/*.svg  (hero + six work rows, light and dark)
python3 preview.py   # renders ../README.md to preview-light.html / preview-dark.html
```

`plate.py` needs `fonttools`, `uharfbuzz` and the two fonts in `fonts/` (Bodoni Moda
and JetBrains Mono, both SIL Open Font License, licences included). Type is shaped
with HarfBuzz at the exact weight and optical size, then written out as paths, so
the SVGs carry no font dependency and look the same on every machine.

Motion is SMIL. Chromium runs SMIL inside an `<img>` tag and ignores CSS animations
there, which is the whole reason the animations are written as `<animate>` and
`<animateTransform>` rather than `@keyframes`. Every animation starts from the
finished state, so a client that drops the animation still gets the full plate.

Measurements worth keeping if you change the layout:

- sheet is 1200 x 560, trim inset 24, text measure 62 to 1138
- name is fitted to 1040 px wide at tracking -0.022 em
- aperture is r 160 at (1150, 142), cell 13 px, screen angle 15 degrees
- work rows are 1200 x 124, name baseline 56, description baseline 93

Screenshots in `preview/` come from Chrome at `--window-size=1076` (the width a
GitHub README actually renders at) with light and dark emulation.
