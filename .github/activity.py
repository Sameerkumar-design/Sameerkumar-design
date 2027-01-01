"""Render the last twelve calendar months, including the current partial month."""
import calendar
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import urllib.request
import xml.etree.ElementTree as ET

USER = "Sameerkumar-design"
PROFILE = f"https://github.com/{USER}"
QUERY = """
query($login: String!, $start: DateTime!, $end: DateTime!) {
  user(login: $login) {
    repositories(privacy: PUBLIC, ownerAffiliations: [OWNER]) { totalCount }
    contributionsCollection(from: $start, to: $end) {
      contributionCalendar {
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


def fetch(start, now):
    variables = dict(login=USER, start=f"{start}T00:00:00Z", end=now.strftime("%Y-%m-%dT%H:%M:%SZ"))
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps(dict(query=QUERY, variables=variables)).encode(),
        {"Authorization": "Bearer " + os.environ["GH_TOKEN"], "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)
    if result.get("errors"):
        raise ValueError([err["message"] for err in result["errors"]])
    return result["data"]["user"]


def month_range(today):
    months = [today.replace(day=1)]
    for _ in range(11):
        months.insert(0, (months[0] - dt.timedelta(days=1)).replace(day=1))
    return months


def render(today, user):
    months = month_range(today)
    weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"]
    days = {dt.date.fromisoformat(d["date"]): d["contributionCount"]
            for week in weeks for d in week["contributionDays"]}
    totals = dict.fromkeys(months, 0)
    active = 0
    for offset in range((today - months[0]).days + 1):
        day = today - dt.timedelta(days=offset)
        count = days[day]  # Missing dates must fail before replacing the previous graph.
        totals[day.replace(day=1)] += count
        active += count > 0
    repos = user["repositories"]["totalCount"]
    total = sum(totals.values())
    period = f"{months[0]:%b %Y} – {today:%d %b %Y}"
    summary = f"{total} contributions · {active} active days"
    alt = ", ".join(f"{m:%b} {n}" for m, n in totals.items())
    chart = Path(".github/footer.svg.in").read_text(encoding="utf-8")
    chart = chart.replace("TITLE", f"{period} · {summary}")
    def label(x, y, value, size=21, color="#b2d4ee"):
        return f'<text x="{x}" y="{y}" text-anchor="middle" font-family="monospace" font-size="{size}" fill="{color}">{value}</text>'

    chart += label(262, 52, period.upper(), 25, "#65faff")
    chart += label(801, 52, summary, 24, "#effaff")
    peak = max(1, max(totals.values()))
    for i, (month, n) in enumerate(totals.items()):
        x = 77 + i * 87
        height = max(2, round(108 * n / peak))
        chart += f'\n<rect x="{x-22}" y="{224-height}" width="44" height="{height}" rx="3" fill="url(#ice)"/>'
        chart += label(x, 260, calendar.month_abbr[month.month])
        chart += label(x, 211-height, n, 21, "#65faff")
    chart += "\n</svg>\n"
    ET.fromstring(chart)
    version = hashlib.sha256(chart.encode()).hexdigest()[:12]
    md = Path("README.md").read_text(encoding="utf-8")
    prefix, tail = md.split("<!-- activity:start -->")
    _, suffix = tail.split("<!-- activity:end -->")
    block = f"""**{summary}** · [**{repos} public repositories**]({PROFILE}?tab=repositories)

[![Monthly contributions from {period}. {alt}.](https://raw.githubusercontent.com/{USER}/{USER}/main/assets/nexus-footer.svg?v={version})]({PROFILE}?tab=overview&from={months[0]}&to={today})

{period} · Updated daily in UTC · [Live calendar]({PROFILE})"""
    Path("assets/nexus-footer.svg").write_text(chart, encoding="utf-8")
    Path("README.md").write_text(prefix + "<!-- activity:start -->\n" + block +
                                 "\n<!-- activity:end -->" + suffix, encoding="utf-8")
    print(period, summary, repos, "public repositories")


if __name__ == "__main__":
    now = dt.datetime.now(dt.timezone.utc)
    render(now.date(), fetch(month_range(now.date())[0], now))
