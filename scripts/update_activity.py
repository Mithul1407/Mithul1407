#!/usr/bin/env python3
"""Build the profile activity card from GitHub's authenticated contribution calendar."""
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen
import json
import os

USER = "Mithul1407"
OUT = Path("cards/activity.svg")

def fetch_days(start, end):
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise RuntimeError("GITHUB_TOKEN is missing; enable workflow token access.")
    query = """query($login:String!, $from:DateTime!, $to:DateTime!) {
      user(login:$login) {
        contributionsCollection(from:$from, to:$to) {
          contributionCalendar {
            totalContributions
            weeks { contributionDays { date contributionCount } }
          }
        }
      }
    }"""
    variables = {
        "login": USER,
        "from": datetime.combine(start, datetime.min.time(), tzinfo=timezone.utc).isoformat().replace("+00:00","Z"),
        "to": datetime.combine(end + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc).isoformat().replace("+00:00","Z")
    }
    payload = json.dumps({"query": query, "variables": variables}).encode()
    req = Request("https://api.github.com/graphql", data=payload, headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": "profile-activity-card"
    })
    with urlopen(req, timeout=30) as response:
        result = json.loads(response.read())
    if result.get("errors"):
        raise RuntimeError("GitHub GraphQL error: " + json.dumps(result["errors"]))
    calendar = result["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    if calendar is None:
        raise RuntimeError("GitHub returned no contribution calendar.")
    days = {}
    for week in calendar["weeks"]:
        for item in week["contributionDays"]:
            d = date.fromisoformat(item["date"])
            if start <= d <= end:
                days[d] = int(item["contributionCount"])
    if not days:
        raise RuntimeError("GitHub returned an empty contribution calendar.")
    return days, int(calendar["totalContributions"])

def main():
    end = date.today()
    start = end - timedelta(days=364)
    raw, _ = fetch_days(start, end)
    days = {start + timedelta(days=i): raw.get(start + timedelta(days=i), 0) for i in range(365)}
    total = sum(days.values())
    active = [d for d,n in days.items() if n > 0]
    cursor = end if days[end] else end - timedelta(days=1)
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
        months.append((y,m,sum(n for d,n in days.items() if d.year == y and d.month == m)))
    max_month = max((n for _,_,n in months), default=1) or 1
    bars = "".join(
      f'<rect x="{65+i*72}" y="{120-(n/max_month)*53:.1f}" width="34" height="{max((n/max_month)*53,1):.1f}" rx="5" fill="#FFB454"><title>{y}-{m:02d}: {n} contributions</title></rect><text x="{82+i*72}" y="139" fill="#9da7b3" font-size="10" text-anchor="middle">{datetime(y,m,1).strftime("%b")}</text>'
      for i,(y,m,n) in enumerate(months))
    cells = []
    for i,(d,n) in enumerate(days.items()):
        x, y = 65+(i//7)*12, 183+(i%7)*12
        opacity = .12 if n == 0 else min(.35+n*.12,1)
        cells.append(f'<rect x="{x}" y="{y}" width="8" height="8" rx="2" fill="#FFB454" opacity="{opacity:.2f}"><title>{d}: {n} contributions</title></rect>')
    busiest_text = busiest.strftime("%d %b %Y") if busiest else "No public activity yet"
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="285" viewBox="0 0 1000 285">
<defs><style>.bg{{fill:#0D1117;stroke:#30363d;stroke-width:1.5}}.t{{fill:#f0f6fc;font-family:Arial,Helvetica,sans-serif}}.m{{fill:#9da7b3;font-family:Arial,Helvetica,sans-serif}}.a{{fill:#FFB454}}@keyframes rise{{from{{opacity:0;transform:translateY(10px)}}to{{opacity:1;transform:translateY(0)}}}}.bars{{animation:rise .9s ease both}}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style></defs>
<rect class="bg" x="1" y="1" width="998" height="283" rx="22"/>
<text x="28" y="38" class="a" font-size="14" letter-spacing="3">GITHUB ACTIVITY · LAST 12 MONTHS</text>
<text x="28" y="77" class="t" font-size="27" font-weight="700">{total:,}</text><text x="28" y="99" class="m" font-size="12">contributions</text>
<text x="210" y="77" class="t" font-size="27" font-weight="700">{streak}</text><text x="210" y="99" class="m" font-size="12">contribution streak (days)</text>
<text x="390" y="77" class="t" font-size="27" font-weight="700">{len(active)}</text><text x="390" y="99" class="m" font-size="12">active days</text>
<text x="570" y="77" class="t" font-size="16" font-weight="700">{busiest_text}</text><text x="570" y="99" class="m" font-size="12">busiest day</text>
<g class="bars">{bars}</g><g>{''.join(cells)}</g>
<text x="28" y="275" class="m" font-size="10">Qualifying GitHub contributions only · logins are not counted · refreshed {end.isoformat()}</text>
</svg>"""
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(svg, encoding="utf-8")
    print(f"Updated activity card: {total} contributions, {len(active)} active days, {streak}-day streak.")

if __name__ == "__main__":
    main()
