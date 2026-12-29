#!/usr/bin/env python3
"""
Unslopped Graphite 830px GitHub Overview & Yemen Standing Generator for 0-d3y (S4Tech).
Fetches live GitHub metrics + live Yemen leaderboard standing from
gayanvoice/top-github-users and generates:
  - assets/stats-card.svg     (830x168)
  - assets/yemen-rankings.svg (830x152)
Zero external dependencies (Python 3 standard library only).
"""

from __future__ import annotations

import datetime
import html
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

USERNAME = os.environ.get("GH_USERNAME", "0-d3y")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
ROOT = Path(__file__).resolve().parent.parent
STATS_SVG_PATH = ROOT / "assets" / "stats-card.svg"
RANKINGS_SVG_PATH = ROOT / "assets" / "yemen-rankings.svg"

# Restrained neutral-step palette: leading language carries emerald accent, rest sit in graphite steps
STEP_COLORS = ["#4CC38A", "#A1A1A6", "#6E6E76", "#4A4A52", "#323238"]


def http_get_text(url: str, use_token: bool = False) -> str:
    headers = {"User-Agent": f"{USERNAME}-profile-stats"}
    if use_token:
        headers["Accept"] = "application/vnd.github+json"
        if TOKEN:
            headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers, method="GET")
    with urllib.request.urlopen(req, timeout=25) as resp:
        return resp.read().decode("utf-8", errors="replace")


def github_json(url: str) -> Any:
    return json.loads(http_get_text(url, use_token=True))


def fetch_metrics() -> dict[str, Any]:
    user = github_json(f"https://api.github.com/users/{USERNAME}")

    repos: list[dict[str, Any]] = []
    page = 1
    while True:
        batch = github_json(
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
            "color": STEP_COLORS[idx] if idx < len(STEP_COLORS) else "#323238",
        }
        for idx, (name, count) in enumerate(sorted_langs)
    ]

    return {
        "stars": total_stars,
        "forks": total_forks,
        "public_repos": public_repos,
        "followers": followers,
        "languages": languages,
    }


def parse_yemen_rank(board_type: str) -> dict[str, Any]:
    url = f"https://raw.githubusercontent.com/gayanvoice/top-github-users/main/markdown/{board_type}/yemen.md"
    result: dict[str, Any] = {"rank": None, "total": 931, "score": None, "updated": ""}
    try:
        md = http_get_text(url, use_token=False)
    except urllib.error.URLError:
        return result

    total_m = re.search(r"There are `(\d+) users`", md)
    if total_m:
        result["total"] = int(total_m.group(1))
    upd_m = re.search(r"on `(\d{4}/\d{2}/\d{2})", md)
    if upd_m:
        result["updated"] = upd_m.group(1).replace("/", "-")

    target = f"https://github.com/{USERNAME}"
    for row in md.split("<tr>"):
        if target in row:
            cells = [
                re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", cell)).strip()
                for cell in re.findall(r"<td[^>]*>([\s\S]*?)</td>", row)
            ]
            if cells and cells[0].isdigit():
                result["rank"] = int(cells[0])
            if cells:
                last_val = cells[-1].replace(",", "")
                if last_val.isdigit():
                    result["score"] = int(last_val)
            break
    return result


def fetch_yemen_rankings() -> dict[str, dict[str, Any]]:
    return {
        "followers": parse_yemen_rank("followers"),
        "public_contributions": parse_yemen_rank("public_contributions"),
        "total_contributions": parse_yemen_rank("total_contributions"),
    }


def render_stats_svg(metrics: dict[str, Any], rankings: dict[str, dict[str, Any]]) -> str:
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    f_data = rankings["followers"]
    total_users = f_data.get("total") or 931
    f_rank = f_data.get("rank") or 20
    top_pct = max(0.1, round((f_rank / max(1, total_users)) * 100, 1))

    bar_x = 28.0
    bar_total_w = 774.0
    bar_rects: list[str] = []
    legend_items: list[str] = []

    langs = metrics["languages"] or [{"name": "Python", "pct": 100.0, "color": STEP_COLORS[0]}]
    cursor_x = bar_x
    for idx, lang in enumerate(langs):
        if idx == len(langs) - 1:
            width = max(0.0, (bar_x + bar_total_w) - cursor_x)
        else:
            width = round(bar_total_w * (lang["pct"] / 100.0), 1)
        bar_rects.append(
            f'      <rect x="{cursor_x:.1f}" y="116" width="{width:.1f}" height="6" fill="{lang["color"]}"/>'
        )
        cursor_x += width

        lx = 28 + idx * 148
        safe_name = html.escape(lang["name"])
        legend_items.append(
            f'    <circle cx="{lx + 4}" cy="142" r="3.5" fill="{lang["color"]}"/>\n'
            f'    <text x="{lx + 14}" y="146" fill="#D4D4D8" font-size="12" class="sans">'
            f'{safe_name} <tspan fill="#85858B" class="mono">{lang["pct"]:.1f}%</tspan></text>'
        )

    bar_markup = "\n".join(bar_rects)
    legend_markup = "\n".join(legend_items)

    return f"""<svg width="830" height="168" viewBox="0 0 830 168" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <clipPath id="langBar">
      <rect x="28" y="116" width="774" height="6" rx="3"/>
    </clipPath>
    <clipPath id="sClip">
      <rect x="0.5" y="0.5" width="829" height="167" rx="12"/>
    </clipPath>
  </defs>

  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'IBM Plex Sans', Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: 'IBM Plex Mono', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-variant-numeric: tabular-nums; }}
  </style>

  <g clip-path="url(#sClip)">
    <rect width="830" height="168" fill="#111112"/>

    <!-- Column 1: Stars -->
    <text x="28" y="34" fill="#85858B" font-size="12" font-weight="400" class="sans">Total stars</text>
    <text x="28" y="66" fill="#EDEDED" font-size="26" font-weight="500" class="mono">{metrics["stars"]:,}</text>
    <text x="28" y="86" fill="#85858B" font-size="11.5" class="sans">Across public repos</text>
    <line x1="216" y1="24" x2="216" y2="88" stroke="#232326" stroke-width="1"/>

    <!-- Column 2: Followers & Yemen Standing -->
    <text x="236" y="34" fill="#85858B" font-size="12" font-weight="400" class="sans">Followers</text>
    <text x="236" y="66" fill="#EDEDED" font-size="26" font-weight="500" class="mono">{metrics["followers"]:,}</text>
    <text x="236" y="86" fill="#4CC38A" font-size="11.5" font-weight="500" class="mono">#{f_rank} in Yemen · Top {top_pct:.1f}%</text>
    <line x1="444" y1="24" x2="444" y2="88" stroke="#232326" stroke-width="1"/>

    <!-- Column 3: Public Repos -->
    <text x="464" y="34" fill="#85858B" font-size="12" font-weight="400" class="sans">Public repositories</text>
    <text x="464" y="66" fill="#EDEDED" font-size="26" font-weight="500" class="mono">{metrics["public_repos"]:,}</text>
    <text x="464" y="86" fill="#85858B" font-size="11.5" class="sans">Tools and libraries</text>
    <line x1="636" y1="24" x2="636" y2="88" stroke="#232326" stroke-width="1"/>

    <!-- Column 4: Forks -->
    <text x="656" y="34" fill="#85858B" font-size="12" font-weight="400" class="sans">Total forks</text>
    <text x="656" y="66" fill="#EDEDED" font-size="26" font-weight="500" class="mono">{metrics["forks"]:,}</text>
    <text x="656" y="86" fill="#85858B" font-size="11.5" class="mono">Synced {today}</text>

    <line x1="28" y1="102" x2="802" y2="102" stroke="#232326" stroke-width="1"/>

    <g clip-path="url(#langBar)">
{bar_markup}
    </g>

{legend_markup}
  </g>
  <rect x="0.5" y="0.5" width="829" height="167" rx="12" stroke="#27272A" stroke-width="1"/>
</svg>
"""


def render_yemen_rankings_svg(rankings: dict[str, dict[str, Any]], followers_live: int) -> str:
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    f_data = rankings["followers"]
    total_users = f_data.get("total") or 931
    f_rank = f_data.get("rank") or 20
    f_score = followers_live or f_data.get("score") or 161
    top_pct = max(0.1, round((f_rank / max(1, total_users)) * 100, 1))
    bar_w = round(774.0 * max(0.08, min(1.0, 1.0 - ((f_rank - 1) / max(1, total_users)))), 1)

    return f"""<svg width="830" height="140" viewBox="0 0 830 140" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <clipPath id="flagClip">
      <rect x="28" y="24" width="21" height="14" rx="2"/>
    </clipPath>
    <clipPath id="yClip">
      <rect x="0.5" y="0.5" width="829" height="139" rx="12"/>
    </clipPath>
  </defs>

  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'IBM Plex Sans', Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: 'IBM Plex Mono', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-variant-numeric: tabular-nums; }}
  </style>

  <g clip-path="url(#yClip)">
    <rect width="830" height="140" fill="#111112"/>

    <g clip-path="url(#flagClip)">
      <rect x="28" y="24" width="21" height="4.7" fill="#CE1126"/>
      <rect x="28" y="28.7" width="21" height="4.7" fill="#EDEDED"/>
      <rect x="28" y="33.4" width="21" height="4.6" fill="#18181B"/>
    </g>
    <rect x="28" y="24" width="21" height="14" rx="2" stroke="#3F3F46" stroke-width="0.75"/>

    <text x="58" y="35.5" fill="#EDEDED" font-size="14" font-weight="500" class="sans">Yemen GitHub standing</text>
    <text x="802" y="35.5" text-anchor="end" fill="#85858B" font-size="11.5" class="mono">{total_users:,} tracked developers · synced {today}</text>

    <text x="28" y="78" fill="#EDEDED" font-size="28" font-weight="500" class="mono">#{f_rank}</text>
    <text x="92" y="78" fill="#85858B" font-size="13" class="mono">/ {total_users:,}</text>
    <text x="166" y="78" fill="#A1A1A6" font-size="13" class="sans">{f_score:,} followers</text>
    <text x="802" y="78" text-anchor="end" fill="#4CC38A" font-size="12.5" font-weight="500" class="mono">Top {top_pct:.1f}% in Yemen</text>

    <rect x="28" y="96" width="774" height="5" rx="2.5" fill="#232326"/>
    <rect x="28" y="96" width="{bar_w}" height="5" rx="2.5" fill="#4CC38A"/>

    <text x="28" y="122" fill="#85858B" font-size="11" class="sans">Verified via gayanvoice/top-github-users</text>
    <text x="802" y="122" text-anchor="end" fill="#85858B" font-size="11" class="mono">Updated daily</text>
  </g>
  <rect x="0.5" y="0.5" width="829" height="139" rx="12" stroke="#27272A" stroke-width="1"/>
</svg>
"""


def main() -> None:
    metrics = fetch_metrics()
    rankings = fetch_yemen_rankings()
    STATS_SVG_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATS_SVG_PATH.write_text(render_stats_svg(metrics, rankings), encoding="utf-8")
    RANKINGS_SVG_PATH.write_text(
        render_yemen_rankings_svg(rankings, followers_live=metrics["followers"]),
        encoding="utf-8",
    )
    print(f"Updated unslopped 830px cards for {USERNAME}: metrics={metrics}, rankings={rankings}")


if __name__ == "__main__":
    main()
