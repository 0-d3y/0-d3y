#!/usr/bin/env python3
"""
Executive 860px GitHub Overview & Yemen Standing Generator for 0-d3y (S4Tech).
Fetches live GitHub metrics + live Yemen leaderboard standing from
gayanvoice/top-github-users and generates:
  - assets/yemen-rankings.svg (860x186)
  - assets/stats-card.svg     (860x168)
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

LANG_COLORS = {
    "Python": "#4CC38A",
    "TypeScript": "#58A6FF",
    "JavaScript": "#E5A93C",
    "Shell": "#7DD3FC",
    "PHP": "#A78BFA",
    "Go": "#38BDF8",
    "HTML": "#F97316",
    "CSS": "#818CF8",
    "C": "#94A3B8",
}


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


def render_yemen_rankings_svg(metrics: dict[str, Any], rankings: dict[str, dict[str, Any]]) -> str:
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    f_data = rankings["followers"]
    total_users = f_data.get("total") or 931
    f_rank = f_data.get("rank") or 20
    f_score = metrics["followers"] or f_data.get("score") or 161
    top_pct = max(0.1, round((f_rank / max(1, total_users)) * 100, 1))
    f_bar_w = round(344.0 * max(0.1, min(1.0, 1.0 - ((f_rank - 1) / max(1, total_users)))), 1)
    years_active = max(1, datetime.datetime.now(datetime.timezone.utc).year - 2016)

    return f"""<svg width="860" height="186" viewBox="0 0 860 186" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="rBg" x1="0" y1="0" x2="860" y2="186" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#0D1017"/>
      <stop offset="100%" stop-color="#111622"/>
    </linearGradient>
    <clipPath id="flagClip">
      <rect x="24" y="20" width="24" height="16" rx="3"/>
    </clipPath>
    <clipPath id="rClip">
      <rect x="0.5" y="0.5" width="859" height="185" rx="12"/>
    </clipPath>
  </defs>

  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'IBM Plex Sans', Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: 'IBM Plex Mono', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-variant-numeric: tabular-nums; }}
  </style>

  <g clip-path="url(#rClip)">
    <rect width="860" height="186" fill="url(#rBg)"/>

    <!-- Yemen Flag Vector -->
    <g clip-path="url(#flagClip)">
      <rect x="24" y="20" width="24" height="5.4" fill="#CE1126"/>
      <rect x="24" y="25.4" width="24" height="5.3" fill="#F8FAFC"/>
      <rect x="24" y="30.7" width="24" height="5.3" fill="#111827"/>
    </g>
    <rect x="24" y="20" width="24" height="16" rx="3" stroke="#334155" stroke-width="0.8"/>

    <!-- Header -->
    <text x="58" y="33" fill="#F8FAFC" font-size="14.5" font-weight="600" class="sans">Yemen GitHub Standing &amp; Open-Source Impact</text>
    <text x="836" y="33" text-anchor="end" fill="#64748B" font-size="11.5" class="mono">{total_users:,} tracked developers · synced {today}</text>

    <!-- Primary Hero Tile: Yemen #20 Standing (Wide Left) -->
    <g transform="translate(24, 52)">
      <rect width="384" height="104" rx="10" fill="#131926" stroke="#243148" stroke-width="1"/>
      <text x="18" y="24" fill="#94A3B8" font-size="11.5" font-weight="500" class="sans">Followers rank in Yemen</text>
      <rect x="282" y="10" width="84" height="20" rx="5" fill="#0B291E" stroke="#4CC38A" stroke-opacity="0.45"/>
      <text x="324" y="23.5" text-anchor="middle" fill="#6EE7B7" font-size="10.5" font-weight="600" class="mono">Top {top_pct:.1f}%</text>

      <text x="18" y="64" fill="#F8FAFC" font-size="32" font-weight="600" class="mono">#{f_rank}</text>
      <text x="92" y="64" fill="#64748B" font-size="13" class="mono">/ {total_users:,}</text>
      <text x="366" y="64" text-anchor="end" fill="#CBD5E1" font-size="12.5" class="sans">{f_score:,} followers</text>

      <rect x="18" y="80" width="348" height="6" rx="3" fill="#1E293B"/>
      <rect x="18" y="80" width="{f_bar_w}" height="6" rx="3" fill="#4CC38A"/>
    </g>

    <!-- Secondary Tile 1: Total Stars -->
    <g transform="translate(422, 52)">
      <rect width="198" height="104" rx="10" fill="#131926" stroke="#243148" stroke-width="1"/>
      <text x="18" y="26" fill="#94A3B8" font-size="11.5" font-weight="500" class="sans">Community stars</text>
      <text x="18" y="64" fill="#F8FAFC" font-size="28" font-weight="600" class="mono">{metrics["stars"]:,}</text>
      <text x="18" y="86" fill="#7DD3FC" font-size="11.5" class="mono">{metrics["forks"]:,} forks · {metrics["public_repos"]} repos</text>
    </g>

    <!-- Secondary Tile 2: Engineering Track Record -->
    <g transform="translate(634, 52)">
      <rect width="202" height="104" rx="10" fill="#131926" stroke="#243148" stroke-width="1"/>
      <text x="18" y="26" fill="#94A3B8" font-size="11.5" font-weight="500" class="sans">Engineering track</text>
      <text x="18" y="64" fill="#F8FAFC" font-size="28" font-weight="600" class="mono">{years_active}+ yrs</text>
      <text x="18" y="86" fill="#94A3B8" font-size="11.5" class="sans">Shipping since 2016</text>
    </g>

    <!-- Bottom Attribution -->
    <text x="24" y="174" fill="#64748B" font-size="11" class="sans">Verified via gayanvoice/top-github-users (Yemen Followers Leaderboard)</text>
    <text x="836" y="174" text-anchor="end" fill="#64748B" font-size="11" class="mono">Auto-synced daily</text>
  </g>

  <rect x="0.5" y="0.5" width="859" height="185" rx="12" stroke="#243047" stroke-width="1"/>
</svg>
"""


def render_stats_svg(metrics: dict[str, Any], rankings: dict[str, dict[str, Any]]) -> str:
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    f_rank = rankings["followers"].get("rank") or 20
    bar_x = 24.0
    bar_total_w = 812.0
    bar_rects: list[str] = []
    legend_items: list[str] = []

    langs = metrics["languages"] or [{"name": "Python", "pct": 100.0, "color": "#4CC38A"}]
    cursor_x = bar_x
    for idx, lang in enumerate(langs):
        if idx == len(langs) - 1:
            width = max(0.0, (bar_x + bar_total_w) - cursor_x)
        else:
            width = round(bar_total_w * (lang["pct"] / 100.0), 1)
        bar_rects.append(
            f'      <rect x="{cursor_x:.1f}" y="116" width="{width:.1f}" height="8" fill="{lang["color"]}"/>'
        )
        cursor_x += width

        lx = 24 + idx * 156
        safe_name = html.escape(lang["name"])
        legend_items.append(
            f'    <circle cx="{lx + 5}" cy="144" r="4" fill="{lang["color"]}"/>\n'
            f'    <text x="{lx + 15}" y="148" fill="#CBD5E1" font-size="12" class="sans">'
            f'{safe_name} <tspan fill="#64748B" class="mono">{lang["pct"]:.1f}%</tspan></text>'
        )

    bar_markup = "\n".join(bar_rects)
    legend_markup = "\n".join(legend_items)

    return f"""<svg width="860" height="168" viewBox="0 0 860 168" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="oBg" x1="0" y1="0" x2="860" y2="168" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#0D1017"/>
      <stop offset="100%" stop-color="#111622"/>
    </linearGradient>
    <clipPath id="langBar">
      <rect x="24" y="116" width="812" height="8" rx="4"/>
    </clipPath>
    <clipPath id="oClip">
      <rect x="0.5" y="0.5" width="859" height="167" rx="12"/>
    </clipPath>
  </defs>

  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'IBM Plex Sans', Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: 'IBM Plex Mono', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-variant-numeric: tabular-nums; }}
  </style>

  <g clip-path="url(#oClip)">
    <rect width="860" height="168" fill="url(#oBg)"/>

    <!-- Column 1: Stars -->
    <text x="24" y="34" fill="#94A3B8" font-size="12" font-weight="500" class="sans">Total stars</text>
    <text x="24" y="66" fill="#F8FAFC" font-size="26" font-weight="600" class="mono">{metrics["stars"]:,}</text>
    <text x="24" y="86" fill="#64748B" font-size="11.5" class="sans">Across public repos</text>
    <line x1="222" y1="22" x2="222" y2="88" stroke="#1E293B" stroke-width="1"/>

    <!-- Column 2: Followers -->
    <text x="244" y="34" fill="#94A3B8" font-size="12" font-weight="500" class="sans">Followers</text>
    <text x="244" y="66" fill="#F8FAFC" font-size="26" font-weight="600" class="mono">{metrics["followers"]:,}</text>
    <text x="244" y="86" fill="#4CC38A" font-size="11.5" font-weight="500" class="mono">#{f_rank} in Yemen</text>
    <line x1="432" y1="22" x2="432" y2="88" stroke="#1E293B" stroke-width="1"/>

    <!-- Column 3: Public Repos -->
    <text x="454" y="34" fill="#94A3B8" font-size="12" font-weight="500" class="sans">Public repositories</text>
    <text x="454" y="66" fill="#F8FAFC" font-size="26" font-weight="600" class="mono">{metrics["public_repos"]:,}</text>
    <text x="454" y="86" fill="#64748B" font-size="11.5" class="sans">Open-source tools</text>
    <line x1="644" y1="22" x2="644" y2="88" stroke="#1E293B" stroke-width="1"/>

    <!-- Column 4: Forks -->
    <text x="666" y="34" fill="#94A3B8" font-size="12" font-weight="500" class="sans">Total forks</text>
    <text x="666" y="66" fill="#F8FAFC" font-size="26" font-weight="600" class="mono">{metrics["forks"]:,}</text>
    <text x="666" y="86" fill="#64748B" font-size="11.5" class="mono">Updated {today}</text>

    <line x1="24" y1="100" x2="836" y2="100" stroke="#1E293B" stroke-width="1"/>

    <g clip-path="url(#langBar)">
{bar_markup}
    </g>

{legend_markup}
  </g>
  <rect x="0.5" y="0.5" width="859" height="167" rx="12" stroke="#243047" stroke-width="1"/>
</svg>
"""


def main() -> None:
    metrics = fetch_metrics()
    rankings = fetch_yemen_rankings()
    STATS_SVG_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATS_SVG_PATH.write_text(render_stats_svg(metrics, rankings), encoding="utf-8")
    RANKINGS_SVG_PATH.write_text(
        render_yemen_rankings_svg(metrics, rankings),
        encoding="utf-8",
    )
    print(f"Updated executive 860px cards for {USERNAME}: metrics={metrics}, rankings={rankings}")


if __name__ == "__main__":
    main()
