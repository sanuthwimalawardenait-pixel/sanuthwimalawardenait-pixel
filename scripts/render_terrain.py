"""Render the last 16 weeks of public contributions as an animated SVG terrain."""

from collections import defaultdict
from datetime import date, timedelta
import json
from math import exp
from pathlib import Path
import sys

ASSET = Path(__file__).resolve().parents[1] / "assets" / "activity-terrain.svg"
GOLD = "#C7A65A"
WHITE = "#FFFFFF"
MUTED = "#D0C6B0"
WEEKS = 16
SAMPLES = 49


def week_start(day):
    return day - timedelta(days=day.weekday())


def read_weeks(calendar):
    counts = defaultdict(lambda: [0] * 7)
    latest = max(date.fromisoformat(record["date"]) for record in calendar)
    first = week_start(latest) - timedelta(weeks=WEEKS - 1)
    for record in calendar:
        day = date.fromisoformat(record["date"])
        if day >= first:
            counts[week_start(day)][day.weekday()] = record["count"]
    return [
        (first + timedelta(weeks=i), counts[first + timedelta(weeks=i)])
        for i in range(WEEKS)
    ]


def terrain_rows(weeks):
    peak_count = max(1, max(sum(days) for _, days in weeks))
    rows = []
    for index, (_, days) in enumerate(weeks):
        depth = index / (len(weeks) - 1)
        total = sum(days)
        width = 286 + depth * 224
        center = 500 + depth * 105
        baseline = 290 + depth * 233
        amplitude = 182 * (0.59 + depth * 0.41) * (total / peak_count) ** 0.72
        weekday_center = sum(i * count for i, count in enumerate(days)) / max(total, 1)
        crest_x = (weekday_center - 3) * 0.12 if total else 0
        points = []
        for i in range(SAMPLES):
            u = -1 + 2 * i / (SAMPLES - 1)
            main_ridge = exp(-((u - crest_x) / 0.30) ** 2)
            left_slope = 0.37 * exp(-((u - crest_x + 0.42) / 0.24) ** 2)
            right_slope = 0.23 * exp(-((u - crest_x - 0.39) / 0.30) ** 2)
            elevation = amplitude * (main_ridge + left_slope + right_slope)
            y = baseline - elevation + u * 27 * (0.45 + depth * 0.55)
            points.append((center + u * width, y))
        rows.append(points)
    return rows


def path(points):
    return "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in points)


def short(day):
    return f"{day:%b} {day.day}"


def render(weeks, latest):
    rows = terrain_rows(weeks)
    totals = [sum(days) for _, days in weeks]
    peak_count = max(totals)
    peak_index = max(range(len(totals)), key=lambda i: (totals[i], i))
    peak_day = weeks[peak_index][0]
    peak_end = min(peak_day + timedelta(days=6), latest)
    peak_range = f"{short(peak_day)} – {short(peak_end)}" if peak_day != peak_end else short(peak_day)
    date_range = f"{short(weeks[0][0])} – {short(latest)}, {latest.year}"
    definitions = []
    ridge_layers = []
    mask_layers = []
    for i, row in enumerate(rows):
        definitions.append(f'<path id="r{i}" pathLength="1" d="{path(row)}"/>')
        opacity = .30 + .045 * i
        ridge_layers.append(
            f'<use href="#r{i}" class="ridge" style="--delay:{.14 + i * .055:.2f}s" opacity="{opacity:.2f}"/>'
        )
        mask_layers.append(f'<use href="#r{i}"/>')
    threads = [
        f'<path d="{path([row[i] for row in rows])}"/>'
        for i in range(0, SAMPLES, 4)
    ]
    marker = ""
    if peak_count:
        x, y = min(rows[peak_index], key=lambda point: point[1])
        marker = f"""
    <g class="marker">
      <path d="M{x:.1f} {y-2:.1f}v-40" fill="none" stroke="{GOLD}" stroke-width="1.25" stroke-dasharray="3 3"/>
      <circle class="ping" cx="{x:.1f}" cy="{y:.1f}" r="9" fill="none" stroke="{GOLD}" stroke-width="1.4" style="transform-origin:{x:.1f}px {y:.1f}px"/>
      <circle cx="{x:.1f}" cy="{y:.1f}" r="10" fill="#080807" stroke="{GOLD}" stroke-width="1.3"/>
      <circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="#FFF2C8"/>
      <path d="M{x:.1f} {y-47:.1f}l4 4-4 4-4-4Z" fill="{GOLD}"/>
    </g>"""
    description = (
        f"Gold terrain built from {WEEKS} weeks of public GitHub contributions. "
        f"Peak week: {peak_range}, {peak_count:,} contributions."
        if peak_count
        else f"Public GitHub activity terrain. No contributions across the latest {WEEKS} weeks."
    )
    peak_label = f"{peak_range} · {peak_count:,} contributions" if peak_count else "No contributions in this period"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="634" viewBox="0 0 1200 634" role="img" aria-labelledby="title description">
  <title id="title">Contribution terrain</title>
  <desc id="description">{description}</desc>
  <defs>
    <radialGradient id="glow">
      <stop stop-color="{GOLD}" stop-opacity=".13"/>
      <stop offset="1" stop-color="{GOLD}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="beam" x2="0" y2="1">
      <stop stop-color="#FFF2C8" stop-opacity="0"/>
      <stop offset=".42" stop-color="#FFF2C8" stop-opacity=".2"/>
      <stop offset=".53" stop-color="#FFF2C8"/>
      <stop offset="1" stop-color="#FFF2C8" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="viewport"><rect x="24" y="136" width="1152" height="426"/></clipPath>
    {''.join(definitions)}
    <mask id="mesh" maskUnits="userSpaceOnUse" x="0" y="0" width="1200" height="634">
      <g fill="none" stroke="#FFFFFF" stroke-width="2.3">{''.join(mask_layers)}</g>
    </mask>
  </defs>
  <style>
    @media (prefers-reduced-motion: no-preference) {{
      .camera {{ transform-origin: 58% 69%; animation: flyover 2.65s cubic-bezier(.2,.67,.28,1) both; }}
      .ridge {{ stroke-dasharray: 1; animation: trace 1.35s var(--delay) ease-out both; }}
      .threads {{ animation: fade 1.3s .9s ease-out both; }}
      .marker, .peak-label {{ animation: fade .65s 2.05s ease-out both; }}
      .sweep {{ animation: sweep 8s 2.4s linear infinite; }}
      .ping {{ fill: none; animation: ping 4s 2.2s ease-out infinite; }}
    }}
    @keyframes flyover {{
      from {{ transform: translate(-32px, 26px) scale(1.17, 1.23); }}
      to {{ transform: translate(0, 0) scale(1); }}
    }}
    @keyframes trace {{ from {{ stroke-dashoffset: 1; }} to {{ stroke-dashoffset: 0; }} }}
    @keyframes fade {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
    @keyframes sweep {{
      0% {{ transform: translateY(-125px); opacity: 0; }}
      8% {{ opacity: 1; }}
      55%, 100% {{ transform: translateY(480px); opacity: 0; }}
    }}
    @keyframes ping {{
      0% {{ transform: scale(.9); opacity: .8; }}
      42%, 100% {{ transform: scale(2.8); opacity: 0; }}
    }}
  </style>
  <rect width="1200" height="634" rx="13" fill="#080807"/>
  <rect x="12" y="12" width="1176" height="610" rx="8" fill="none" stroke="{GOLD}" stroke-opacity=".48"/>
  <path d="M26 55V26h29m1090 0h29v29M26 579v29h29m1090 0h29v-29" fill="none" stroke="{GOLD}" stroke-width="1.7"/>
  <ellipse cx="625" cy="364" rx="550" ry="234" fill="url(#glow)"/>
  <text x="52" y="81" fill="{WHITE}" font-family="Georgia, 'Times New Roman', serif" font-size="44">Contribution terrain</text>
  <text x="54" y="111" fill="{MUTED}" font-family="Arial, Helvetica, sans-serif" font-size="18">{WEEKS} weeks of public GitHub activity</text>
  <g class="peak-label" text-anchor="end" font-family="Arial, Helvetica, sans-serif">
    <text x="1144" y="66" fill="{GOLD}" font-size="15" letter-spacing="2">BUSIEST WEEK</text>
    <text x="1144" y="101" fill="{WHITE}" font-size="25">{peak_label}</text>
  </g>
  <path d="M52 133h1096" stroke="{GOLD}" stroke-opacity=".35"/>
  <g clip-path="url(#viewport)">
    <g class="camera">
      <g class="threads" fill="none" stroke="{GOLD}" stroke-width="1" stroke-opacity=".22">{''.join(threads)}</g>
      <g fill="none" stroke="{GOLD}" stroke-width="1.25" stroke-linecap="round">{''.join(ridge_layers)}</g>
      <g mask="url(#mesh)"><rect class="sweep" x="24" y="133" width="1152" height="96" fill="url(#beam)" opacity="0"/></g>
      {marker}
    </g>
  </g>
  <path d="M52 562h1096" stroke="{GOLD}" stroke-opacity=".35"/>
  <g fill="{MUTED}" font-family="Arial, Helvetica, sans-serif" font-size="17">
    <text x="53" y="592">Each ridge is one week · height shows contribution volume</text>
    <text x="1146" y="592" text-anchor="end">{date_range}</text>
  </g>
</svg>
"""


def main():
    calendar = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    latest = max(date.fromisoformat(record["date"]) for record in calendar)
    ASSET.write_text(render(read_weeks(calendar), latest), encoding="utf-8")


if __name__ == "__main__":
    main()
