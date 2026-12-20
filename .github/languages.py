"""Build language charts from public repositories and indexed author commits."""
from collections import Counter
import json
import os
from pathlib import Path
import time
from urllib.request import Request, urlopen
from urllib.error import URLError
from xml.etree import ElementTree as ET

USER = "Preksha-shah01"


def api(path):
    headers = {"User-Agent": "profile-charts"}
    if os.getenv("GH_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    for delay in (1, 3, 0):
        try:
            with urlopen(Request("https://api.github.com/" + path, headers=headers), timeout=15) as response:
                return json.load(response)
        except URLError:
            if not delay:
                raise
            time.sleep(delay)


def collect():
    projects = set()
    page = 1
    while True:
        rows = api(f"users/{USER}/repos?per_page=100&page={page}")
        projects.update(r["full_name"] for r in rows if not r["private"])
        if len(rows) < 100:
            break
        page += 1
    commits = {}
    for page in range(1, 11):
        result = api(f"search/commits?q=author:{USER}+is:public&sort=committer-date&order=desc&per_page=100&page={page}")
        if result["incomplete_results"]:
            raise ValueError("Incomplete commit search")
        for item in result["items"]:
            if not item["repository"]["private"]:
                commits[item["sha"]] = item["repository"]["full_name"]
        if page * 100 >= result["total_count"]:
            break
    if not commits or not projects:
        raise ValueError("Missing public data")
    projects.update(commits.values())
    languages = Counter()
    primary = {}
    for name in sorted(projects):
        sizes = api(f"repos/{name}/languages")
        languages.update(sizes.keys())
        primary[name] = max(sizes, key=sizes.get) if sizes else "Unclassified"
    return len(projects), languages, Counter(primary[n] for n in commits.values())


def render(n, languages, commits):
    height = 68 + 28 * max(len(languages), len(commits))
    svg = ET.Element("svg", xmlns="http://www.w3.org/2000/svg", viewBox=f"0 0 900 {height}",
                     fill="#e6edf3", **{"font-family": "Segoe UI,Arial,sans-serif"})
    ET.SubElement(svg, "rect", width="900", height=str(height), fill="#0d1117")
    colors = dict(JavaScript="#f1e05a", HTML="#ef6946", CSS="#458bff", Python="#63c6d5",
                  Dockerfile="#8aca82", Unclassified="#8492a1")
    for x, title, values in [(26, f"Languages across {n} projects", languages),
                             (466, f"{sum(commits.values())} indexed commits by project language", commits)]:
        ET.SubElement(svg, "text", x=str(x), y="28", **{"font-size":"17"}).text = title
        for i, (name, value) in enumerate(values.most_common()):
            y = 60 + 28*i
            ET.SubElement(svg, "text", x=str(x), y=str(y), **{"font-size":"14"}).text = name
            ET.SubElement(svg, "rect", x=str(x+145), y=str(y-10), rx="3", height="10",
                          width=str(round(205*value/max(values.values()), 2)), fill=colors.get(name, "#79c0ff"))
            ET.SubElement(svg, "text", x=str(x+365), y=str(y)).text = str(value)
    return ET.tostring(svg, encoding="utf-8")


if __name__ == "__main__":
    Path("languages.svg").write_bytes(render(*collect()))
