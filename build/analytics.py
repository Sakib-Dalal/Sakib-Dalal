"""Draws the record plates from real GitHub data, in the same two inks.

    python3 analytics.py            # fetch, then write assets/record-*.svg and rhythm-*.svg
    python3 analytics.py --cached   # redraw from .cache.json without hitting the API
"""

import json
import os
import subprocess
import sys
from collections import Counter, OrderedDict

import plate

HERE = plate.HERE
OUT = plate.OUT
CACHE = os.path.join(HERE, "analytics.cache.json")

QUERY = """
query {
  user(login:"Sakib-Dalal"){
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      totalRepositoryContributions
      contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
    }
    repositories(first:100, ownerAffiliations:OWNER, isFork:false, privacy:PUBLIC){
      nodes { stargazerCount primaryLanguage { name } }
    }
  }
}
"""

MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


def fetch():
    if "--cached" in sys.argv and os.path.exists(CACHE):
        return json.load(open(CACHE))
    out = subprocess.run(["gh", "api", "graphql", "-f", "query=" + QUERY],
                         capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit(out.stderr)
    data = json.loads(out.stdout)["data"]["user"]
    json.dump(data, open(CACHE, "w"))
    return data


def rail(p, left, right, ink, soft, rule, y=40, cls="d"):
    mono = plate.face("JetBrainsMono.ttf", wght=400)
    s = [f'<path d="M62 1H1138" stroke="{ink}" stroke-width="1" opacity="0.3"/>']
    s.append(plate.text_path(left, mono, 12.5, 62, y, 0.13, fill=ink))
    s.append(plate.text_path(right, mono, 12.5, 1138, y, 0.13, "end", fill=soft))
    return "".join(s)


# ---------------------------------------------------------------- heatmap

def record(data, p):
    ink, soft, sig = p["ink"], p["soft"], p["signal"]
    mono = plate.face("JetBrainsMono.ttf", wght=400)
    mono_m = plate.face("JetBrainsMono.ttf", wght=500)
    cal = data["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"]
    total = cal["totalContributions"]

    W, H = 1200, 292
    left, right = 100, 1138
    cols = len(weeks)
    step = (right - left) / cols
    top = 92
    cell = 19.4
    peak = max(d["contributionCount"] for w in weeks for d in w["contributionDays"]) or 1

    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="a d">']
    s.append('<title id="a">Contribution record, last twelve months</title>')
    s.append(f'<desc id="d">{total} contributions in the last twelve months, drawn as a screened grid of dots, one dot per day, dot size set by the number of contributions that day.</desc>')
    s.append('<style>.d{stroke-dasharray:1076;stroke-dashoffset:0}</style>')
    s.append(rail(p, "RECORD / LAST 12 MONTHS",
                  f"{total} CONTRIBUTIONS · {data['contributionsCollection']['totalCommitContributions']} COMMITS",
                  ink, soft, p["rule"]))

    # month labels, at the first column whose Sunday starts a new month
    seen = None
    last_label = -99
    for i, w in enumerate(weeks):
        month = int(w["contributionDays"][0]["date"][5:7])
        if month != seen:
            if i < cols - 6 and i - last_label >= 3:
                x = left + i * step + step / 2
                s.append(plate.text_path(MONTHS[month - 1], mono, 9.5, x, 76, 0.14, "middle", fill=soft))
                last_label = i
            seen = month

    # weekday rail
    for row, label in ((1, "MON"), (3, "WED"), (5, "FRI")):
        s.append(plate.text_path(label, mono, 8.5, 88, top + row * cell + 4, 0.1, "end", fill=soft))

    # the year, week by week
    for i, w in enumerate(weeks):
        x = left + i * step + step / 2
        dots = []
        for row, day in enumerate(w["contributionDays"]):
            n = day["contributionCount"]
            y = top + row * cell + cell / 2
            if n == 0:
                dots.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="2.1"/>')
            else:
                r = 3.2 + 6.0 * (n / peak) ** 0.55
                dots.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{min(8.8, r):.2f}"/>')
        s.append(f'<g fill="{ink}">{"".join(dots)}</g>')

    # legend
    lx = 900
    s.append(plate.text_path("LESS", mono, 9, lx, 268, 0.14, "end", fill=soft))
    for k in range(5):
        r = 2.1 + (8.2 - 2.1) * (k / 4) ** 0.7
        s.append(f'<circle cx="{lx + 22 + k * 17:.1f}" cy="264" r="{r:.2f}" fill="{ink}"/>')
    s.append(plate.text_path("MORE", mono, 9, lx + 22 + 4 * 17 + 18, 268, 0.14, fill=soft))

    s.append(plate.text_path(f"{data['contributionsCollection']['totalPullRequestContributions']} PULL REQUESTS", mono, 12.5, 62, 268, 0.13, fill=soft))
    s.append(plate.text_path(f"{data['contributionsCollection']['totalRepositoryContributions']} REPOSITORIES STARTED", mono, 12.5, 368, 268, 0.13, fill=soft))
    s.append("</svg>")
    return "\n".join(s)


# ---------------------------------------------------------------- monthly bars

def rhythm(data, p):
    ink, soft, sig = p["ink"], p["soft"], p["signal"]
    mono = plate.face("JetBrainsMono.ttf", wght=400)
    cal = data["contributionsCollection"]["contributionCalendar"]
    by_month = OrderedDict()
    for w in cal["weeks"]:
        for d in w["contributionDays"]:
            key = d["date"][:7]
            by_month[key] = by_month.get(key, 0) + d["contributionCount"]
    keys = list(by_month.keys())[-12:]
    values = [by_month[k] for k in keys]
    peak = max(values)
    busiest = keys[values.index(peak)]

    W, H = 1200, 270
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="a d">']
    s.append('<title id="a">Monthly rhythm, last twelve months</title>')
    s.append(f'<desc id="d">Contributions by month as dotted columns. Busiest month {MONTHS[int(busiest[5:7]) - 1]} with {peak}.</desc>')
    s.append('<style>.d{stroke-dasharray:1076;stroke-dashoffset:0}</style>')
    s.append(rail(p, "RHYTHM / MONTH BY MONTH",
                  f"BUSIEST / {MONTHS[int(busiest[5:7]) - 1]} {peak}", ink, soft, p["rule"]))

    step = (1138 - 62) / 12
    base = 208
    dot = 4.3
    pitch = 9.6
    for i, (k, v) in enumerate(zip(keys, values)):
        cx = 62 + step * i + step / 2
        n = max(1, round(v / peak * 11))
        dots = []
        for j in range(n):
            cy = base - j * pitch
            dots.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{dot}"/>')
        s.append(f'<g fill="{ink}">{"".join(dots)}</g>')
        s.append(plate.text_path(str(v), mono, 11, cx, base - n * pitch - 10, 0.06, "middle", fill=soft))
        s.append(plate.text_path(MONTHS[int(k[5:7]) - 1], mono, 11.5, cx, base + 26, 0.12, "middle", fill=ink))

    s.append(f'<path d="M62 {base + 10}H1138" stroke="{ink}" stroke-width="1" opacity="0.3"/>')
    s.append(f'<path d="M62 254H1138" stroke="{ink}" stroke-width="1" opacity="0.3"/>')
    s.append("</svg>")
    return "\n".join(s)


def main():
    data = fetch()
    for slug, p in (("light", plate.LIGHT), ("dark", plate.DARK)):
        open(os.path.join(OUT, f"record-{slug}.svg"), "w").write(record(data, p))
        open(os.path.join(OUT, f"rhythm-{slug}.svg"), "w").write(rhythm(data, p))
    print("wrote record and rhythm plates")


if __name__ == "__main__":
    main()
