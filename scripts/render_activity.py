"""Render the contribution counts visible on the public GitHub profile."""

from argparse import ArgumentParser
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
import json
import re
from urllib.request import Request, urlopen

PROFILE = "sanuthwimalawardenait-pixel"
OUTPUT = Path(__file__).resolve().parents[1] / "assets" / "activity.svg"
GOLD = "#C7A65A"
WHITE = "#FFFFFF"
MUTED = "#D0C6B0"


class CalendarParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.dates = {}
        self.counts = {}
        self.tooltip = None
        self.label = []

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "td" and attrs.get("data-date") and attrs.get("id"):
            self.dates[attrs["id"]] = date.fromisoformat(attrs["data-date"])
        if tag == "tool-tip":
            self.tooltip = attrs.get("for")
            self.label = []

    def handle_data(self, value):
        if self.tooltip:
            self.label.append(value)

    def handle_endtag(self, tag):
        if tag == "tool-tip" and self.tooltip:
            label = "".join(self.label).strip()
            match = re.match(r"(No|[\d,]+) contributions? on\b", label)
            if match:
                count = match[1].replace(",", "")
                self.counts[self.tooltip] = 0 if count == "No" else int(count)
            self.tooltip = None


def read_calendar(today):
    request = Request(
        f"https://github.com/users/{PROFILE}/contributions",
        headers={
            "User-Agent": "GitHub profile activity card",
            "Accept-Language": "en",
            "Cache-Control": "no-cache",
        },
    )
    with urlopen(request, timeout=30) as response:
        parser = CalendarParser()
        parser.feed(response.read().decode("utf-8"))

    counts = {
        day: parser.counts[cell]
        for cell, day in parser.dates.items()
        if cell in parser.counts and day <= today
    }
    if len(counts) < 31:
        raise ValueError("GitHub returned too few contribution dates")
    start, end = min(counts), max(counts)
    if today - end > timedelta(days=1) or (end - start).days + 1 != len(counts):
        raise ValueError("GitHub returned a stale or incomplete contribution calendar")
    return sorted(counts.items())


def streaks(calendar, today):
    longest = run = 0
    for _, count in calendar:
        run = run + 1 if count else 0
        longest = max(longest, run)
    current = 0
    today_is_empty = calendar[-1] == (today, 0)
    completed = calendar[:-1] if today_is_empty else calendar
    for _, count in reversed(completed):
        if not count:
            break
        current += 1
    return current, longest


def label(day):
    return f"{day:%b} {day.day}"


def duration(days):
    return f"{days} day" if days == 1 else f"{days} days"


def render(calendar, today):
    recent = calendar[-30:]
    counts = [count for _, count in recent]
    total = sum(count for _, count in calendar)
    current, longest = streaks(calendar, today)
    metrics = [
        (f"{total:,}", "Calendar total"),
        (f"{sum(counts):,}", "Last 30 days"),
        (duration(current), "Current streak"),
        (duration(longest), "Longest streak"),
    ]
    peak = max(counts)
    maximum = max(4, ((peak + 3) // 4) * 4)
    left, right, top, bottom = 89, 918, 298, 493
    points = [
        (left + (right - left) * i / 29, bottom - (bottom - top) * value / maximum)
        for i, value in enumerate(counts)
    ]
    line = "M" + " L".join(f"{x:.2f} {y:.2f}" for x, y in points)
    area = f"{line} L{right} {bottom} H{left}Z"
    grid = []
    for quarter in range(5):
        y = bottom - (bottom - top) * quarter / 4
        grid.append(f'<path d="M{left} {y:.2f}H{right}" stroke="{GOLD}" opacity=".19"/>')
        grid.append(f'<text x="75" y="{y + 6:.2f}" text-anchor="end">{maximum * quarter // 4}</text>')
    for index in (0, 7, 14, 21, 29):
        day = recent[index][0]
        x, _ = points[index]
        anchor = "start" if index == 0 else "end" if index == 29 else "middle"
        grid.append(f'<text x="{x:.2f}" y="522" text-anchor="{anchor}">{label(day)}</text>')

    x_peak, y_peak = points[counts.index(peak)]
    peak_marker = (
        f'<circle cx="{x_peak:.2f}" cy="{y_peak:.2f}" r="5" fill="{WHITE}" stroke="{GOLD}" stroke-width="2"/>'
        if peak else ""
    )
    kpis = []
    for index, (value, name) in enumerate(metrics):
        x = 44 + 227 * index
        center = x + 95
        kpis.append(f"""
    <rect x="{x}" y="121" width="190" height="93" fill="#11100C" stroke="{GOLD}" stroke-opacity=".34"/>
    <text x="{center}" y="161" text-anchor="middle" fill="{WHITE}" font-family="Georgia, serif" font-size="32">{value}</text>
    <text x="{center}" y="190" text-anchor="middle" fill="{MUTED}" font-size="17">{name}</text>""")

    description = f"{total:,} contributions on the profile calendar, {sum(counts):,} in the last 30 days, current streak {duration(current)}, longest streak {duration(longest)}."
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="960" height="579" viewBox="0 0 960 579" role="img" aria-labelledby="title desc">
  <title id="title">GitHub contribution dashboard</title>
  <desc id="desc">{description}</desc>
  <defs>
    <linearGradient id="area" x1="0" y1="0" x2="0" y2="1">
      <stop stop-color="{GOLD}" stop-opacity=".31"/>
      <stop offset="1" stop-color="{GOLD}" stop-opacity=".035"/>
    </linearGradient>
  </defs>
  <style>
    @media (prefers-reduced-motion: no-preference) {{
      .trace {{ stroke-dasharray: 1; animation: trace 1.7s .2s ease-out both; }}
      .chart-fill {{ animation: appear 1.2s .55s ease-out both; }}
    }}
    @keyframes trace {{ from {{ stroke-dashoffset: 1; }} to {{ stroke-dashoffset: 0; }} }}
    @keyframes appear {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
  </style>
  <rect width="960" height="579" fill="#080807"/>
  <rect x="12" y="12" width="936" height="555" fill="none" stroke="{GOLD}" stroke-opacity=".62"/>
  <path d="M44 45h33m833 0h-33" stroke="{GOLD}" stroke-width="2"/>
  <g font-family="Arial, Helvetica, sans-serif">
    <text x="44" y="87" fill="{WHITE}" font-family="Georgia, serif" font-size="34">GitHub activity</text>
    <text x="916" y="85" text-anchor="end" fill="{MUTED}" font-size="17">{label(calendar[0][0])}, {calendar[0][0].year} – {label(calendar[-1][0])}, {calendar[-1][0].year}</text>
    {''.join(kpis)}
    <text x="44" y="263" fill="{WHITE}" font-size="22">Daily contributions · 30 days</text>
    <text x="916" y="263" text-anchor="end" fill="{GOLD}" font-size="17">Peak · {peak:,}</text>
    <g fill="{MUTED}" font-size="16">{''.join(grid)}</g>
    <g class="chart-fill">
      <path d="{area}" fill="url(#area)"/>
      {peak_marker}
    </g>
    <path class="trace" pathLength="1" d="{line}" fill="none" stroke="{GOLD}" stroke-width="2.8" stroke-linejoin="round" stroke-linecap="round"/>
    <text x="44" y="549" fill="{MUTED}" font-size="15">Source · GitHub public profile calendar</text>
    <text x="916" y="549" text-anchor="end" fill="{MUTED}" font-size="15">Updated {label(today)}, {today.year} (UTC)</text>
  </g>
</svg>
"""


def main():
    arguments = ArgumentParser()
    arguments.add_argument("--calendar-json", type=Path)
    options = arguments.parse_args()

    today = datetime.now(timezone.utc).date()
    calendar = read_calendar(today)
    OUTPUT.write_text(render(calendar, today), encoding="utf-8")

    if options.calendar_json:
        records = [{"date": day.isoformat(), "count": count} for day, count in calendar]
        options.calendar_json.write_text(json.dumps(records), encoding="utf-8")


if __name__ == "__main__":
    main()
