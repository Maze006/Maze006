"""Draw commits.svg, my commits in public projects over the last 26 weeks,
and list the latest commit of each project in README.md.

Run with: python scripts/commit_chart.py
Set GITHUB_TOKEN to avoid GitHub's low limit for anonymous requests.
"""
import collections
import datetime as dt
import html
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request

USER = "Maze006"
WEEKS = 26
MAX_ROWS = 12
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "commits.svg"
README = ROOT / "README.md"
START, END = "<!-- commits:start -->", "<!-- commits:end -->"
LISTED = 8

# Names to show. A repo that isn't listed shows its own name.
NAMES = {
    "smirk-vol-surface": "Smirk",
    "crab-fight-till-death": "Crab Fight",
    "IdeationX": "LifeGraph",
    "solvex_hackthon": "Repo Builder",
    "Game-Manager": "Game Library",
    "Woxhack": "STEMSense",
    "DBMS_COURSE_PROJECT": "SUB MAG",
    "Badge-verification": "Skill-Badge Portal",
    "webscraper-project": "Internship Finder",
    "portfolio-watchdog": "Portfolio Watchdog",
    "model-hub": "Model Hub",
    "manga-overlay": "Manga Overlay",
}
# Repos to leave off the chart.
SKIP = {
    USER, "demo-fixed", "demo-broken", "DAA-project", "CSP-project",
    "dbms-project1", "apple-live-stock-analysis-for-50days",
}


def get_all(path):
    """Fetch every page of a GitHub API list."""
    items, page = [], 1
    while True:
        sep = "&" if "?" in path else "?"
        req = urllib.request.Request(
            f"https://api.github.com/{path}{sep}per_page=100&page={page}",
            headers={"Accept": "application/vnd.github+json", "User-Agent": "commit-chart"},
        )
        if os.environ.get("GITHUB_TOKEN"):
            req.add_header("Authorization", "Bearer " + os.environ["GITHUB_TOKEN"])
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                batch = json.load(res)
        except urllib.error.HTTPError as err:
            if err.code == 409:  # the repo has no commits yet
                return items
            raise
        items += batch
        if len(batch) < 100:
            return items
        page += 1


def mine(commit):
    login = (commit.get("author") or {}).get("login")
    return login == USER or commit["commit"]["author"]["email"].endswith(f"+{USER}@users.noreply.github.com")


def draw(weeks, last, start, end, today):
    width, left, right, top, row = 840, 170, 80, 64, 34
    rows = sorted(weeks, key=lambda r: last[r], reverse=True)[:MAX_ROWS]
    total = sum(sum(weeks[r].values()) for r in rows)
    bottom = top + row * len(rows)
    height = bottom + 34

    def x(day):
        return left + (width - left - right) * (day - start).days / (end - start).days

    title = f"{total} commits across {len(rows)} public projects"
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{title} in the last six months">',
        '<style>.b{fill:#fff;stroke:#d1d9e0}text{font-family:-apple-system,"Segoe UI",Helvetica,Arial,sans-serif;font-size:13px;fill:#1f2328}'
        ".m{fill:#59636e;font-size:12px}.t{font-size:16px;font-weight:600}.g{stroke:#d1d9e0}.l{stroke:#0969da;stroke-width:2;opacity:.35}"
        ".d{fill:#0969da}.n{fill:#fff;font-size:11px;font-weight:600}"
        "@media(prefers-color-scheme:dark){.b{fill:#0d1117;stroke:#3d444d}text{fill:#f0f6fc}.m{fill:#9198a1}.g{stroke:#3d444d}"
        ".l{stroke:#4493f8}.d{fill:#4493f8}.n{fill:#0d1117}}</style>",
        f'<rect class="b" x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="6"/>',
        f'<text class="t" x="14" y="22">{title}</text>',
        '<text class="m" x="14" y="42">Each dot is a week, with the number of commits I made in it. '
        f"Last six months, to {today.day} {today:%B %Y}.</text>",
    ]
    month = (start.replace(day=1) + dt.timedelta(days=32)).replace(day=1)
    while month <= end:
        at = x(month)
        out.append(f'<line class="g" x1="{at:.1f}" x2="{at:.1f}" y1="{top}" y2="{bottom}"/>')
        if width - right - at > 24:
            out.append(f'<text class="m" x="{at + 4:.1f}" y="{bottom + 18}">{month:%b}</text>')
        month = (month + dt.timedelta(days=32)).replace(day=1)
    for i, repo in enumerate(rows):
        y = top + row * i + row / 2
        days = sorted(weeks[repo])
        name = NAMES.get(repo, repo)
        name = name if len(name) <= 20 else name[:19] + "…"
        out.append(f'<text x="14" y="{y + 4.5}">{html.escape(name)}</text>')
        out.append(f'<line class="l" x1="{x(days[0]):.1f}" x2="{x(days[-1]):.1f}" y1="{y}" y2="{y}"/>')
        for day in days:
            n = weeks[repo][day]
            out.append(f'<circle class="d" cx="{x(day):.1f}" cy="{y}" r="{6.5 + min(n, 12) * 0.4:.1f}"/>')
            out.append(f'<text class="n" text-anchor="middle" x="{x(day):.1f}" y="{y + 4}">{n}</text>')
        out.append(f'<text class="m" text-anchor="end" x="{width - 14}" y="{y + 4.5}">{sum(weeks[repo].values())} total</text>')
    return "\n".join(out + ["</svg>", ""])


def list_latest(latest):
    """Write the newest commit of each project between the two markers in README.md."""
    lines = ["| Date | Project | Commit |", "|---|---|---|"]
    newest = sorted(latest.items(), key=lambda item: item[1][0], reverse=True)[:LISTED]
    for repo, (when, sha, message) in newest:
        day = when.astimezone(IST)
        text = message if len(message) <= 90 else message[:89].rstrip() + "…"
        text = re.sub(r"([\\`*_\[\]|<>])", r"\\\1", text)
        lines.append(f"| {day.day} {day:%b} | {NAMES.get(repo, repo)} | [{text}](https://github.com/{USER}/{repo}/commit/{sha}) |")
    before, rest = README.read_text(encoding="utf-8").split(START)
    after = rest.split(END)[1]
    README.write_text(before + "\n".join([START, *lines, END]) + after, encoding="utf-8", newline="\n")


def main():
    today = dt.datetime.now(IST).date()
    monday = today - dt.timedelta(days=today.weekday())
    start = monday - dt.timedelta(weeks=WEEKS - 1)
    end = monday + dt.timedelta(days=6)
    weeks, last, latest = {}, {}, {}
    # Only public repos are read, and the visibility check keeps it that way.
    for repo in get_all(f"users/{USER}/repos?type=owner"):
        name = repo["name"]
        if repo["private"] or repo["fork"] or name in SKIP:
            continue
        count = collections.Counter()
        for commit in filter(mine, get_all(f"repos/{USER}/{name}/commits")):
            when = dt.datetime.fromisoformat(commit["commit"]["author"]["date"].replace("Z", "+00:00"))
            day = when.astimezone(IST).date()
            if start <= day <= end:
                count[day - dt.timedelta(days=day.weekday() - 3)] += 1
                last[name] = max(last.get(name, when), when)
                if len(commit["parents"]) < 2 and (name not in latest or when > latest[name][0]):
                    latest[name] = (when, commit["sha"][:7], commit["commit"]["message"].splitlines()[0])
        if count:
            weeks[name] = count
    if not weeks:
        sys.exit("No commits found, so the old chart was kept.")
    OUT.write_text(draw(weeks, last, start, end, today), encoding="utf-8", newline="\n")
    list_latest(latest)
    print(sum(sum(c.values()) for c in weeks.values()), "commits in", len(weeks), "projects")


if __name__ == "__main__":
    main()
