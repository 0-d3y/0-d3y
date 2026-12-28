#!/usr/bin/env python3
"""
Minimal GitHub-native Overview Card generator for 0-d3y.
Renders at 830x164 (1:1 with GitHub's desktop README width) using
GitHub's native dark-surface palette for crisp, clean readability.
"""

from __future__ import annotations

import datetime
import html
import json
import os
import urllib.request
from pathlib import Path
from typing import Any

USERNAME = os.environ.get("GH_USERNAME", "0-d3y")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
ROOT = Path(__file__).resolve().parent.parent
STATS_SVG_PATH = ROOT / "assets" / "stats-card.svg"

LANG_COLORS = {
    "Python": "#3572A5",
    "TypeScript": "#3178C6",
    "JavaScript": "#F1E05A",
    "Shell": "#89E051",
    "PHP": "#4F5D95",
    "Go": "#00ADD8",
    "HTML": "#E34C26",
    "CSS": "#563D7C",
    "C": "#555555",
    "Ruby": "#701516",
}


def github_request(url: str) -> Any:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{USERNAME}-profile-stats",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers, method="GET")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_metrics() -> dict[str, Any]:
    user = github_request(f"https://api.github.com/users/{USERNAME}")

    repos: list[dict[str, Any]] = []
    page = 1
    while True:
        batch = github_request(
            f"https://api.github.com/users/{USERNAME}/repos?type=owner&per_page=100&page={page}"
        )
        if not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1

    total_stars = sum(r.get("stargazers_count", 0) for r in repos)
    total_forks = sum(r.get("forks_count", 0) for r in repos)
    public_repos = user.get("public_repos", len(repos))
    followers = user.get("followers", 0)

    lang_counts: dict[str, int] = {}
    for repo in repos:
        if repo.get("fork"):
            continue
        lang = repo.get("language")
        if lang:
            lang_counts[lang] = lang_counts.get(lang, 0) + 1

    sorted_langs = sorted(lang_counts.items(), key=lambda item: item[1], reverse=True)[:5]
    total_lang_repos = sum(c for _, c in sorted_langs) or 1
    languages = [
        {
            "name": name,
            "pct": round((count / total_lang_repos) * 100, 1),
            "color": LANG_COLORS.get(name, "#8B949E"),
        }
        for name, count in sorted_langs
    ]

    return {
        "stars": total_stars,
        "forks": total_forks,
        "public_repos": public_repos,
        "followers": followers,
        "languages": languages,
    }


def render_stats_svg(metrics: dict[str, Any]) -> str:
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    bar_x = 24.0
    bar_total_w = 782.0
    bar_rects: list[str] = []
    legend_items: list[str] = []

    langs = metrics["languages"] or [{"name": "Python", "pct": 100.0, "color": "#3572A5"}]
    cursor_x = bar_x
    for idx, lang in enumerate(langs):
        if idx == len(langs) - 1:
            width = max(0.0, (bar_x + bar_total_w) - cursor_x)
        else:
            width = round(bar_total_w * (lang["pct"] / 100.0), 1)
        bar_rects.append(
            f'    <rect x="{cursor_x:.1f}" y="116" width="{width:.1f}" height="8" fill="{lang["color"]}"/>'
        )
        cursor_x += width

        lx = 24 + idx * 142
        safe_name = html.escape(lang["name"])
        legend_items.append(
            f'  <circle cx="{lx + 5}" cy="142" r="4" fill="{lang["color"]}"/>\n'
            f'  <text x="{lx + 15}" y="146" fill="#C9D1D9" font-size="12" class="sans">'
            f'{safe_name} <tspan fill="#8B949E">{lang["pct"]:.1f}%</tspan></text>'
        )

    bar_markup = "\n".join(bar_rects)
    legend_markup = "\n".join(legend_items)

    return f"""<svg width="830" height="164" viewBox="0 0 830 164" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <clipPath id="langBar">
      <rect x="24" y="116" width="782" height="8" rx="4"/>
    </clipPath>
  </defs>

  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace; }}
  </style>

  <!-- Native GitHub Dark Surface -->
  <rect x="0.5" y="0.5" width="829" height="163" rx="8" fill="#0D1117" stroke="#30363D"/>

  <!-- Top Metric Columns (4 equal dividers across 782px) -->
  <!-- Column 1: Stars -->
  <text x="24" y="34" fill="#8B949E" font-size="12" font-weight="500" class="sans">Total Stars</text>
  <text x="24" y="66" fill="#F0F6FC" font-size="26" font-weight="600" class="sans">{metrics["stars"]:,}</text>
  <text x="24" y="84" fill="#8B949E" font-size="11.5" class="sans">across public repos</text>
  <line x1="215" y1="22" x2="215" y2="88" stroke="#21262D" stroke-width="1"/>

  <!-- Column 2: Followers -->
  <text x="235" y="34" fill="#8B949E" font-size="12" font-weight="500" class="sans">Followers</text>
  <text x="235" y="66" fill="#F0F6FC" font-size="26" font-weight="600" class="sans">{metrics["followers"]:,}</text>
  <text x="235" y="84" fill="#58A6FF" font-size="11.5" class="sans">Top 20 in Yemen</text>
  <line x1="415" y1="22" x2="415" y2="88" stroke="#21262D" stroke-width="1"/>

  <!-- Column 3: Public Repos -->
  <text x="435" y="34" fill="#8B949E" font-size="12" font-weight="500" class="sans">Public Repositories</text>
  <text x="435" y="66" fill="#F0F6FC" font-size="26" font-weight="600" class="sans">{metrics["public_repos"]:,}</text>
  <text x="435" y="84" fill="#8B949E" font-size="11.5" class="sans">open-source tools</text>
  <line x1="615" y1="22" x2="615" y2="88" stroke="#21262D" stroke-width="1"/>

  <!-- Column 4: Forks -->
  <text x="635" y="34" fill="#8B949E" font-size="12" font-weight="500" class="sans">Total Forks</text>
  <text x="635" y="66" fill="#F0F6FC" font-size="26" font-weight="600" class="sans">{metrics["forks"]:,}</text>
  <text x="635" y="84" fill="#8B949E" font-size="11.5" class="mono">updated {today}</text>

  <!-- Divider -->
  <line x1="24" y1="100" x2="806" y2="100" stroke="#21262D" stroke-width="1"/>

  <!-- Language Distribution Bar -->
  <g clip-path="url(#langBar)">
{bar_markup}
  </g>

  <!-- Language Legend -->
{legend_markup}
</svg>
"""


def main() -> None:
    metrics = fetch_metrics()
    STATS_SVG_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATS_SVG_PATH.write_text(render_stats_svg(metrics), encoding="utf-8")
    print(f"Updated clean 830x164 GitHub overview card for {USERNAME}: {metrics}")


if __name__ == "__main__":
    main()
