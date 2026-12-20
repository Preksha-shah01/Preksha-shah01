"""Render a public profile card from a GitHub GraphQL response on stdin."""
import json
import sys
from datetime import date, timedelta
from pathlib import Path
from xml.etree import ElementTree as ET


def render(user):
    calendar = user["contributionsCollection"]["contributionCalendar"]
    weeks = calendar["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    dates = [date.fromisoformat(d["date"]) for d in days]
    counts = [d["contributionCount"] for d in days]
    if not 365 <= len(days) <= 373 or any(n < 0 for n in counts):
        raise ValueError("Incomplete calendar")
    # GitHub can include contributions outside the visible calendar cells.
    total = calendar["totalContributions"]
    if total != sum(counts):
        print(f"GitHub reports {total} contributions; visible days sum to {sum(counts)}", file=sys.stderr)
    if total < 0:
        raise ValueError("Incomplete calendar")
    if any(b - a != timedelta(days=1) for a, b in zip(dates, dates[1:])):
        raise ValueError("Calendar contains missing days")
    run = longest = 0
    for count in counts:
        run = run + 1 if count else 0
        longest = max(run, longest)

    svg = ET.Element("svg", xmlns="http://www.w3.org/2000/svg", viewBox="0 0 900 348",
                     fill="#e6edf3", **{"font-family": "Segoe UI,Arial,sans-serif"})

    def rect(x, y, width, height, color, radius=2):
        return ET.SubElement(svg, "rect", x=str(x), y=str(y), width=str(width),
                             height=str(height), fill=color, rx=str(radius))

    def text(x, y, value, size=15, color="#b1bac4"):
        ET.SubElement(svg, "text", x=str(x), y=str(y), fill=color,
                      **{"font-size": str(size)}).text = str(value)

    rect(0, 0, 900, 348, "#0d1117", 12)
    stats = [("Contributions", total), ("Active days", sum(n > 0 for n in counts)),
             ("Current streak", f"{run} days" if run != 1 else "1 day"),
             ("Longest streak", f"{longest} days" if longest != 1 else "1 day")]
    for i, (label, value) in enumerate(stats):
        text(26 + i * 215, 31, label)
        text(26 + i * 215, 67, value, 29, "#f0f6fc")

    colors = ["#202932", "#0e4429", "#006d32", "#26a641", "#39d353"]
    last_label = -50
    totals = []
    for i, week in enumerate(weeks):
        x = 26 + 15 * i
        totals.append(sum(d["contributionCount"] for d in week["contributionDays"]))
        for day in week["contributionDays"]:
            stamp = date.fromisoformat(day["date"])
            if stamp.day == 1 and x - last_label >= 45 and x < 855:
                text(x, 99, stamp.strftime("%b"), 13)
                last_label = x
            count = day["contributionCount"]
            level = sum(count >= cutoff for cutoff in (1, 3, 6, 10))
            cell = rect(x, 110 + 16 * day["weekday"], 13, 13, colors[level])
            ET.SubElement(cell, "title").text = f"{stamp} · {count}"
    points = " ".join(f"{32+15*i},{274-round(42*n/max(1,max(totals)))}"
                      for i, n in enumerate(totals))
    ET.SubElement(svg, "polyline", points=points, fill="none", stroke="#58a6ff",
                  **{"stroke-width": "2"})
    text(26, 303, f"{dates[0]:%d %b %Y} – {dates[-1]:%d %b %Y}    ·    Weekly contributions", 14)
    for i, key in enumerate(("repositories", "followers", "following")):
        label = "public repositories" if key == "repositories" else key
        text(26 + i * 215, 330, f"{user[key]['totalCount']} {label}")
    return ET.tostring(svg, encoding="utf-8")


if __name__ == "__main__":
    result = json.load(sys.stdin)
    if result.get("errors"):
        raise ValueError(result["errors"])
    Path("github-stats.svg").write_bytes(render(result["data"]["user"]))
