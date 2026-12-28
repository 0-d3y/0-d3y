#!/usr/bin/env python3
"""
Studio-grade 830px GitHub Overview & Yemen Rankings Generator for 0-d3y (S4Tech).
Fetches live GitHub metrics + live Yemen leaderboard positions from
gayanvoice/top-github-users (followers, public_contributions, total_contributions)
and generates:
  - assets/yemen-rankings.svg (830x226)
  - assets/stats-card.svg     (830x164)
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


def render_yemen_rankings_svg(rankings: dict[str, dict[str, Any]], followers_live: int) -> str:
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")

    f_data = rankings["followers"]
    p_data = rankings["public_contributions"]
    t_data = rankings["total_contributions"]

    total_users = f_data.get("total") or p_data.get("total") or 931
    f_rank = f_data.get("rank") or 20
    p_rank = p_data.get("rank") or 592
    t_rank = t_data.get("rank") or 668

    f_score = followers_live or f_data.get("score") or 161
    p_score = p_data.get("score") if p_data.get("score") is not None else 2
    t_score = t_data.get("score") if t_data.get("score") is not None else 2

    def top_pct(rank: int, total: int) -> str:
        pct = max(0.1, round((rank / max(1, total)) * 100, 1))
        return f"TOP {pct:.1f}%"

    def bar_width(rank: int, total: int, max_w: float = 216.0) -> float:
        ratio = max(0.08, min(1.0, 1.0 - ((rank - 1) / max(1, total))))
        return round(max_w * ratio, 1)

    f_pct_label = top_pct(f_rank, total_users)
    p_pct_label = top_pct(p_rank, total_users)
    t_pct_label = top_pct(t_rank, total_users)

    f_bar_w = bar_width(f_rank, total_users)
    p_bar_w = bar_width(p_rank, total_users)
    t_bar_w = bar_width(t_rank, total_users)

    return f"""<svg width="830" height="226" viewBox="0 0 830 226" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="rBg" x1="0" y1="0" x2="830" y2="226" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#0A0E17"/>
      <stop offset="100%" stop-color="#0F1624"/>
    </linearGradient>
    <clipPath id="flagClip">
      <rect x="24" y="21" width="24" height="16" rx="3"/>
    </clipPath>
    <clipPath id="rClip">
      <rect x="0.5" y="0.5" width="829" height="225" rx="12"/>
    </clipPath>
  </defs>

  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace; }}
  </style>

  <g clip-path="url(#rClip)">
    <rect width="830" height="226" fill="url(#rBg)"/>

    <!-- Yemen Flag Vector -->
    <g clip-path="url(#flagClip)">
      <rect x="24" y="21" width="24" height="5.4" fill="#CE1126"/>
      <rect x="24" y="26.4" width="24" height="5.3" fill="#FFFFFF"/>
      <rect x="24" y="31.7" width="24" height="5.3" fill="#111827"/>
    </g>
    <rect x="24" y="21" width="24" height="16" rx="3" stroke="#334155" stroke-width="0.8"/>

    <!-- Header -->
    <text x="58" y="34" fill="#F8FAFC" font-size="14.5" font-weight="600" class="sans">Yemen GitHub Rankings</text>
    <text x="806" y="34" text-anchor="end" fill="#64748B" font-size="11.5" class="mono">{total_users:,} tracked developers · synced {today}</text>

    <!-- Tile 1: Followers Rank in Yemen -->
    <g transform="translate(24, 52)">
      <rect width="250" height="136" rx="10" fill="#111827" stroke="#222E44" stroke-width="1"/>
      <text x="16" y="26" fill="#94A3B8" font-size="11" font-weight="600" letter-spacing="0.8" class="mono">FOLLOWERS RANK</text>
      <rect x="168" y="12" width="66" height="20" rx="5" fill="#07271E" stroke="#10B981" stroke-opacity="0.4"/>
      <text x="201" y="25.5" text-anchor="middle" fill="#34D399" font-size="10" font-weight="700" class="mono">{f_pct_label}</text>

      <text x="16" y="72" fill="#F8FAFC" font-size="34" font-weight="700" class="sans">#{f_rank}</text>
      <text x="86" y="72" fill="#64748B" font-size="13" font-weight="500" class="mono">/ {total_users}</text>

      <text x="16" y="96" fill="#CBD5E1" font-size="12" class="sans">{f_score:,} followers in Yemen</text>

      <rect x="16" y="112" width="218" height="6" rx="3" fill="#1E293B"/>
      <rect x="16" y="112" width="{f_bar_w}" height="6" rx="3" fill="#10B981"/>
    </g>

    <!-- Tile 2: Public Contributions Rank in Yemen -->
    <g transform="translate(290, 52)">
      <rect width="250" height="136" rx="10" fill="#111827" stroke="#222E44" stroke-width="1"/>
      <text x="16" y="26" fill="#94A3B8" font-size="11" font-weight="600" letter-spacing="0.8" class="mono">PUBLIC COMMITS</text>
      <rect x="164" y="12" width="70" height="20" rx="5" fill="#0B1E33" stroke="#38BDF8" stroke-opacity="0.4"/>
      <text x="199" y="25.5" text-anchor="middle" fill="#7DD3FC" font-size="10" font-weight="700" class="mono">{p_pct_label}</text>

      <text x="16" y="72" fill="#F8FAFC" font-size="34" font-weight="700" class="sans">#{p_rank}</text>
      <text x="104" y="72" fill="#64748B" font-size="13" font-weight="500" class="mono">/ {total_users}</text>

      <text x="16" y="96" fill="#CBD5E1" font-size="12" class="sans">{p_score:,} indexed public contribs</text>

      <rect x="16" y="112" width="218" height="6" rx="3" fill="#1E293B"/>
      <rect x="16" y="112" width="{p_bar_w}" height="6" rx="3" fill="#38BDF8"/>
    </g>

    <!-- Tile 3: Total Contributions Rank in Yemen -->
    <g transform="translate(556, 52)">
      <rect width="250" height="136" rx="10" fill="#111827" stroke="#222E44" stroke-width="1"/>
      <text x="16" y="26" fill="#94A3B8" font-size="11" font-weight="600" letter-spacing="0.8" class="mono">TOTAL COMMITS</text>
      <rect x="164" y="12" width="70" height="20" rx="5" fill="#171636" stroke="#818CF8" stroke-opacity="0.4"/>
      <text x="199" y="25.5" text-anchor="middle" fill="#C7D2FE" font-size="10" font-weight="700" class="mono">{t_pct_label}</text>

      <text x="16" y="72" fill="#F8FAFC" font-size="34" font-weight="700" class="sans">#{t_rank}</text>
      <text x="104" y="72" fill="#64748B" font-size="13" font-weight="500" class="mono">/ {total_users}</text>

      <text x="16" y="96" fill="#CBD5E1" font-size="12" class="sans">{t_score:,} indexed total contribs</text>

      <rect x="16" y="112" width="218" height="6" rx="3" fill="#1E293B"/>
      <rect x="16" y="112" width="{t_bar_w}" height="6" rx="3" fill="#818CF8"/>
    </g>

    <!-- Bottom Caption -->
    <text x="24" y="210" fill="#64748B" font-size="11" class="sans">Source: gayanvoice/top-github-users (Yemen Leaderboard)</text>
    <text x="806" y="210" text-anchor="end" fill="#64748B" font-size="11" class="mono">AUTO-UPDATED DAILY</text>
  </g>
  <rect x="0.5" y="0.5" width="829" height="225" rx="12" stroke="#222E44" stroke-width="1"/>
</svg>
"""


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
            f'  <text x="{lx + 15}" y="146" fill="#CBD5E1" font-size="12" class="sans">'
            f'{safe_name} <tspan fill="#64748B">{lang["pct"]:.1f}%</tspan></text>'
        )

    bar_markup = "\n".join(bar_rects)
    legend_markup = "\n".join(legend_items)

    return f"""<svg width="830" height="164" viewBox="0 0 830 164" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="oBg" x1="0" y1="0" x2="830" y2="164" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#0A0E17"/>
      <stop offset="100%" stop-color="#0F1624"/>
    </linearGradient>
    <clipPath id="langBar">
      <rect x="24" y="116" width="782" height="8" rx="4"/>
    </clipPath>
    <clipPath id="oClip">
      <rect x="0.5" y="0.5" width="829" height="163" rx="12"/>
    </clipPath>
  </defs>

  <style>
    .sans {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, Helvetica, Arial, sans-serif; }}
    .mono {{ font-family: ui-monospace, SFMono-Regular, 'SF Mono', Menlo, Consolas, monospace; }}
  </style>

  <g clip-path="url(#oClip)">
    <rect width="830" height="164" fill="url(#oBg)"/>

    <!-- Column 1: Stars -->
    <text x="24" y="34" fill="#94A3B8" font-size="11.5" font-weight="500" class="sans">Total Stars</text>
    <text x="24" y="66" fill="#F8FAFC" font-size="26" font-weight="700" class="sans">{metrics["stars"]:,}</text>
    <text x="24" y="84" fill="#64748B" font-size="11.5" class="sans">across public repos</text>
    <line x1="215" y1="22" x2="215" y2="88" stroke="#1E293B" stroke-width="1"/>

    <!-- Column 2: Followers -->
    <text x="235" y="34" fill="#94A3B8" font-size="11.5" font-weight="500" class="sans">Followers</text>
    <text x="235" y="66" fill="#F8FAFC" font-size="26" font-weight="700" class="sans">{metrics["followers"]:,}</text>
    <text x="235" y="84" fill="#10B981" font-size="11.5" class="sans">Top 20 in Yemen</text>
    <line x1="415" y1="22" x2="415" y2="88" stroke="#1E293B" stroke-width="1"/>

    <!-- Column 3: Public Repos -->
    <text x="435" y="34" fill="#94A3B8" font-size="11.5" font-weight="500" class="sans">Public Repositories</text>
    <text x="435" y="66" fill="#F8FAFC" font-size="26" font-weight="700" class="sans">{metrics["public_repos"]:,}</text>
    <text x="435" y="84" fill="#64748B" font-size="11.5" class="sans">open-source tools</text>
    <line x1="615" y1="22" x2="615" y2="88" stroke="#1E293B" stroke-width="1"/>

    <!-- Column 4: Forks -->
    <text x="635" y="34" fill="#94A3B8" font-size="11.5" font-weight="500" class="sans">Total Forks</text>
    <text x="635" y="66" fill="#F8FAFC" font-size="26" font-weight="700" class="sans">{metrics["forks"]:,}</text>
    <text x="635" y="84" fill="#64748B" font-size="11.5" class="mono">updated {today}</text>

    <line x1="24" y1="100" x2="806" y2="100" stroke="#1E293B" stroke-width="1"/>

    <g clip-path="url(#langBar)">
{bar_markup}
    </g>

{legend_markup}
  </g>
  <rect x="0.5" y="0.5" width="829" height="163" rx="12" stroke="#222E44" stroke-width="1"/>
</svg>
"""


def main() -> None:
    metrics = fetch_metrics()
    rankings = fetch_yemen_rankings()
    STATS_SVG_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATS_SVG_PATH.write_text(render_stats_svg(metrics), encoding="utf-8")
    RANKINGS_SVG_PATH.write_text(
        render_yemen_rankings_svg(rankings, followers_live=metrics["followers"]),
        encoding="utf-8",
    )
    print(f"Updated 830px studio cards for {USERNAME}: metrics={metrics}, rankings={rankings}")


if __name__ == "__main__":
    main()
