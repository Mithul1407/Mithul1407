#!/usr/bin/env python3
"""Refresh the public GitHub contribution card without third-party dependencies."""
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from pathlib import Path
import os\nimport re

USER = "Mithul1407"
OUT = Path("cards/activity.svg")

class Cells(HTMLParser):
    """Read GitHub contribution cells, including counts exposed in tooltip labels."""
    def __init__(self):
        super().__init__()
        self.days = {}
        self.current_date = None
        self.current_count = 0
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "td" and a.get("data-date"):
            try:
                self.current_date = date.fromisoformat(a["data-date"])
                self.current_count = int(a.get("data-count", "0"))
                label = a.get("aria-label", "")
                match = re.search(r"(\\d+) contributions?", label)
                if match:
                    self.current_count = int(match.group(1))
            except ValueError:
                self.current_date = None
        elif self.current_date and tag in ("tool-tip", "span"):
            label = a.get("aria-label", "") or a.get("title", "")
            match = re.search(r"(\\d+) contributions?", label)
            if match:
                self.current_count = int(match.group(1))
    def handle_data(self, data):
        if self.current_date:
            match = re.search(r"(\\d+) contributions?", data)
            if match:
                self.current_count = int(match.group(1))
    def handle_endtag(self, tag):
        if tag == "td" and self.current_date:
            self.days[self.current_date] = self.current_count
            self.current_date = None

def main():
    end = date.today()
    start = end - timedelta(days=364)
    url = f"https://github.com/users/{USER}/contributions?from={start}&to={end}"
    req = Request(url, headers={"User-Agent": "profile-activity-card/1.0"})
    with urlopen(req, timeout=30) as response:
        html = response.read().decode("utf-8", "replace")
    parser = Cells()
    parser.feed(html)
    days = {start + timedelta(days=i): parser.days.get(start + timedelta(days=i), 0) for i in range(365)}
    active = [d for d, n in days.items() if n > 0]
    total = sum(days.values())
    today = date.today()
    cursor = today if days.get(today, 0) else today - timedelta(days=1)
    streak = 0
    while cursor >= start and days.get(cursor, 0) > 0:
        streak += 1
        cursor -= timedelta(days=1)
    busiest = max(days, key=days.get) if active else None
    months = []
    for offset in range(11, -1, -1):
        y, m = end.year, end.month - offset
        while m <= 0:
            y -= 1
            m += 12
        months.append((y, m, sum(n for d, n in days.items() if d.year == y and d.month == m)))
    max_month = max((n for _, _, n in months), default=1) or 1
    bars = "".join(f'<rect x="{65+i*72}" y="{120-(n/max_month)*53:.1f}" width="34" height="{(n/max_month)*53:.1f}" rx="5" fill="#FFB454"><title>{y}-{m:02d}: {n} contributions</title></rect><text x="{82+i*72}" y="139" fill="#9da7b3" font-size="10" text-anchor="middle">{datetime(y,m,1).strftime("%b")}</text>' for i,(y,m,n) in enumerate(months))
    cells = []
    for i, (d, n) in enumerate(days.items()):
        x = 65 + (i // 7) * 12
        y = 183 + (i % 7) * 12
        opacity = .12 if n == 0 else min(.35 + n * .12, 1)
        cells.append(f'<rect x="{x}" y="{y}" width="8" height="8" rx="2" fill="#FFB454" opacity="{opacity:.2f}"><title>{d}: {n} contributions</title></rect>')
    busiest_text = busiest.strftime("%d %b %Y") if busiest else "No public activity yet"
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="285" viewBox="0 0 1000 285">
<defs><style>.bg{{fill:#0D1117;stroke:#30363d;stroke-width:1.5}}.t{{fill:#f0f6fc;font-family:Arial,Helvetica,sans-serif}}.m{{fill:#9da7b3;font-family:Arial,Helvetica,sans-serif}}.a{{fill:#FFB454}}@keyframes rise{{from{{opacity:0;transform:translateY(10px)}}to{{opacity:1;transform:translateY(0)}}}}.bars{{animation:rise .9s ease both}}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style></defs>
<rect class="bg" x="1" y="1" width="998" height="283" rx="22"/>
<text x="28" y="38" class="a" font-size="14" letter-spacing="3">GITHUB ACTIVITY · LAST 12 MONTHS</text>
<text x="28" y="77" class="t" font-size="27" font-weight="700">{total:,}</text><text x="28" y="99" class="m" font-size="12">public contributions</text>
<text x="210" y="77" class="t" font-size="27" font-weight="700">{streak}</text><text x="210" y="99" class="m" font-size="12">current streak (days)</text>
<text x="390" y="77" class="t" font-size="27" font-weight="700">{len(active)}</text><text x="390" y="99" class="m" font-size="12">active days</text>
<text x="570" y="77" class="t" font-size="16" font-weight="700">{busiest_text}</text><text x="570" y="99" class="m" font-size="12">busiest day</text>
<g class="bars">{bars}</g><g>{''.join(cells)}</g>
<text x="28" y="275" class="m" font-size="10">Public GitHub contribution calendar · refreshed daily · {end.isoformat()}</text>
</svg>'''
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(svg, encoding="utf-8")

if __name__ == "__main__":
    main()
