#!/usr/bin/env python3
"""
Automated 1200px Bento GitHub Intelligence Generator for 0-d3y (S4Tech).
Fetches live GitHub metrics via REST + GraphQL APIs, regenerates
assets/stats-card.svg in the synchronized 1200px obsidian glass grid,
and updates the Recent Activity section in README.md.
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
README_PATH = ROOT / "README.md"

LANG_COLORS = {
    "Python": "#38BDF8",
    "TypeScript": "#3178C6",
    "JavaScript": "#FACC15",
    "Shell": "#00E5A0",
    "PHP": "#818CF8",
    "Go": "#22D3EE",
    "HTML": "#FB7185",
    "CSS": "#A78BFA",
    "C": "#94A3B8",
    "Ruby": "#F43F5E",
    "Rust": "#FB923C",
}


def github_request(url: str, payload: dict[str, Any] | None = None) -> Any:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{USERNAME}-profile-bot",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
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

    sorted_langs = sorted(lang_counts.items(), key=lambda item: item[1], reverse=True)[:6]
    total_lang_repos = sum(c for _, c in sorted_langs) or 1
    languages = [
        {
            "name": name,
            "pct": round((count / total_lang_repos) * 100, 1),
            "color": LANG_COLORS.get(name, "#94A3B8"),
        }
        for name, count in sorted_langs
    ]

    contributions = 0
    if TOKEN:
        query = """
        query($login: String!) {
          user(login: $login) {
            contributionsCollection {
              contributionCalendar {
                totalContributions
              }
            }
          }
        }
        """
        try:
            gql = github_request(
                "https://api.github.com/graphql",
                payload={"query": query, "variables": {"login": USERNAME}},
            )
            contributions = (
                gql.get("data", {})
                .get("user", {})
                .get("contributionsCollection", {})
                .get("contributionCalendar", {})
                .get("totalContributions", 0)
            )
        except urllib.error.URLError:
            contributions = 0

    return {
        "stars": total_stars,
        "forks": total_forks,
        "public_repos": public_repos,
        "followers": followers,
        "contributions": contributions,
        "languages": languages,
    }


def render_stats_svg(metrics: dict[str, Any]) -> str:
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d UTC")
    bar_x = 32.0
    bar_total_w = 1136.0
    bar_rects: list[str] = []
    legend_items: list[str] = []

    langs = metrics["languages"] or [{"name": "Python", "pct": 100.0, "color": "#38BDF8"}]
    cursor_x = bar_x
    for idx, lang in enumerate(langs):
        if idx == len(langs) - 1:
            width = max(0.0, (bar_x + bar_total_w) - cursor_x)
        else:
            width = round(bar_total_w * (lang["pct"] / 100.0), 1)
        bar_rects.append(
            f'      <rect x="{cursor_x:.1f}" y="218" width="{width:.1f}" height="10" fill="{lang["color"]}"/>'
        )
        cursor_x += width

        pill_x = 32 + idx * 176
        safe_name = html.escape(lang["name"])
        legend_items.append(
            f'    <rect x="{pill_x}" y="242" width="164" height="24" rx="6" fill="#0D1424" stroke="#1E293B"/>\n'
            f'    <circle cx="{pill_x + 14}" cy="254" r="4" fill="{lang["color"]}"/>\n'
            f'    <text x="{pill_x + 25}" y="258" fill="#E2E8F0" font-size="11.5" font-weight="600" class="mono">'
            f'{safe_name} {lang["pct"]:.1f}%</text>'
        )

    bar_markup = "\n".join(bar_rects)
    legend_markup = "\n\n".join(legend_items)

    return f"""<svg width="1200" height="288" viewBox="0 0 1200 288" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="sBg" x1="0" y1="0" x2="1200" y2="288" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#060911"/>
      <stop offset="100%" stop-color="#0B1120"/>
    </linearGradient>
    <linearGradient id="sTop" x1="0" y1="0" x2="1200" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#F43F5E"/>
      <stop offset="50%" stop-color="#38BDF8"/>
      <stop offset="100%" stop-color="#00E5A0"/>
    </linearGradient>
    <clipPath id="sClip">
      <rect x="1" y="1" width="1198" height="286" rx="16"/>
    </clipPath>
    <clipPath id="langClip">
      <rect x="32" y="218" width="1136" height="10" rx="5"/>
    </clipPath>
  </defs>

  <style>
    .sans {{ font-family: 'Inter', 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, sans-serif; }}
    .mono {{ font-family: 'JetBrains Mono', 'Fira Code', Consolas, monospace; }}
  </style>

  <g clip-path="url(#sClip)">
    <rect width="1200" height="288" fill="url(#sBg)"/>
    <rect width="1200" height="2.5" fill="url(#sTop)"/>

    <!-- Header -->
    <circle cx="40" cy="36" r="4.5" fill="#00E5A0"/>
    <text x="54" y="41" fill="#F8FAFC" font-size="15.5" font-weight="700" class="sans">{html.escape(USERNAME)} // Live GitHub Telemetry</text>
    <text x="1168" y="41" text-anchor="end" fill="#64748B" font-size="11.5" letter-spacing="1" class="mono">SYNCED DAILY  ·  {today}</text>

    <!-- 4 KPI Bento Tiles -->
    <!-- Tile 1: Total Stars -->
    <g transform="translate(32, 64)">
      <rect width="272" height="110" rx="12" fill="#0D1424" stroke="#1E293B" stroke-width="1.2"/>
      <rect x="18" y="18" width="32" height="32" rx="8" fill="#1F180B" stroke="#F59E0B" stroke-opacity="0.35"/>
      <path d="M34 26L36.4 30.8L41.7 31.6L37.8 35.3L38.8 40.6L34 38.1L29.2 40.6L30.2 35.3L26.3 31.6L31.6 30.8L34 26Z" stroke="#F59E0B" stroke-width="1.5" stroke-linejoin="round"/>
      <text x="62" y="38" fill="#94A3B8" font-size="11" font-weight="700" letter-spacing="1.2" class="mono">TOTAL STARS</text>
      <text x="18" y="84" fill="#FBBF24" font-size="34" font-weight="800" class="sans">{metrics["stars"]:,}</text>
      <text x="18" y="100" fill="#64748B" font-size="11" class="mono">across public repos</text>
    </g>

    <!-- Tile 2: Followers -->
    <g transform="translate(320, 64)">
      <rect width="272" height="110" rx="12" fill="#0D1424" stroke="#1E293B" stroke-width="1.2"/>
      <rect x="18" y="18" width="32" height="32" rx="8" fill="#07221B" stroke="#00E5A0" stroke-opacity="0.35"/>
      <circle cx="34" cy="31" r="4" stroke="#00E5A0" stroke-width="1.5"/>
      <path d="M26.5 41C27.5 37.8 30.4 36.2 34 36.2C37.6 36.2 40.5 37.8 41.5 41" stroke="#00E5A0" stroke-width="1.5" stroke-linecap="round"/>
      <text x="62" y="38" fill="#94A3B8" font-size="11" font-weight="700" letter-spacing="1.2" class="mono">FOLLOWERS</text>
      <text x="18" y="84" fill="#00E5A0" font-size="34" font-weight="800" class="sans">{metrics["followers"]:,}</text>
      <text x="18" y="100" fill="#00E5A0" font-size="11" class="mono">Top 20 Yemen Leaderboard</text>
    </g>

    <!-- Tile 3: Public Repos -->
    <g transform="translate(608, 64)">
      <rect width="272" height="110" rx="12" fill="#0D1424" stroke="#1E293B" stroke-width="1.2"/>
      <rect x="18" y="18" width="32" height="32" rx="8" fill="#0B192C" stroke="#38BDF8" stroke-opacity="0.35"/>
      <rect x="27" y="27" width="14" height="14" rx="3" stroke="#38BDF8" stroke-width="1.5"/>
      <path d="M27 32H41" stroke="#38BDF8" stroke-width="1.5"/>
      <text x="62" y="38" fill="#94A3B8" font-size="11" font-weight="700" letter-spacing="1.2" class="mono">PUBLIC REPOS</text>
      <text x="18" y="84" fill="#38BDF8" font-size="34" font-weight="800" class="sans">{metrics["public_repos"]:,}</text>
      <text x="18" y="100" fill="#64748B" font-size="11" class="mono">{metrics["forks"]:,} total forks</text>
    </g>

    <!-- Tile 4: Contributions -->
    <g transform="translate(896, 64)">
      <rect width="272" height="110" rx="12" fill="#0D1424" stroke="#1E293B" stroke-width="1.2"/>
      <rect x="18" y="18" width="32" height="32" rx="8" fill="#230E1A" stroke="#F43F5E" stroke-opacity="0.35"/>
      <path d="M25 34H29L31.5 28L35 40L37.5 34H43" stroke="#F43F5E" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>
      <text x="62" y="38" fill="#94A3B8" font-size="11" font-weight="700" letter-spacing="1.2" class="mono">CONTRIBUTIONS</text>
      <text x="18" y="84" fill="#F43F5E" font-size="34" font-weight="800" class="sans">{metrics["contributions"]:,}</text>
      <text x="18" y="100" fill="#64748B" font-size="11" class="mono">rolling 12-month window</text>
    </g>

    <!-- Language Spectrum -->
    <text x="32" y="204" fill="#94A3B8" font-size="11" font-weight="700" letter-spacing="1.2" class="mono">PRIMARY REPOSITORY LANGUAGES</text>
    <g clip-path="url(#langClip)">
{bar_markup}
    </g>

{legend_markup}
  </g>
  <rect x="1" y="1" width="1198" height="286" rx="16" stroke="#1E293B" stroke-width="1.2"/>
</svg>
"""


def fetch_recent_activity(limit: int = 5) -> list[str]:
    events = github_request(f"https://api.github.com/users/{USERNAME}/events/public?per_page=30")
    lines: list[str] = []
    seen: set[str] = set()

    for ev in events:
        etype = ev.get("type", "")
        repo = ev.get("repo", {}).get("name", "")
        if not repo or repo.endswith(f"/{USERNAME}"):
            continue
        date_str = ev.get("created_at", "")[:10]
        repo_link = f"[`{repo}`](https://github.com/{repo})"

        entry = ""
        if etype == "PushEvent":
            count = ev.get("payload", {}).get("size", 1)
            entry = f"- 🚀 Pushed `{count}` commit(s) to {repo_link} — *{date_str}*"
        elif etype == "PullRequestEvent":
            action = ev.get("payload", {}).get("action", "updated")
            pr = ev.get("payload", {}).get("pull_request", {})
            title = pr.get("title", "Pull Request")
            url = pr.get("html_url", f"https://github.com/{repo}")
            entry = f"- 🔀 {action.capitalize()} PR [{title}]({url}) in {repo_link} — *{date_str}*"
        elif etype == "ReleaseEvent":
            rel = ev.get("payload", {}).get("release", {})
            tag = rel.get("tag_name", "release")
            url = rel.get("html_url", f"https://github.com/{repo}")
            entry = f"- 🏷️ Published release [`{tag}`]({url}) in {repo_link} — *{date_str}*"
        elif etype == "CreateEvent":
            ref_type = ev.get("payload", {}).get("ref_type", "repository")
            if ref_type == "repository":
                entry = f"- ✨ Created repository {repo_link} — *{date_str}*"
        elif etype == "IssuesEvent":
            action = ev.get("payload", {}).get("action", "updated")
            issue = ev.get("payload", {}).get("issue", {})
            title = issue.get("title", "Issue")
            url = issue.get("html_url", f"https://github.com/{repo}")
            entry = f"- 📌 {action.capitalize()} issue [{title}]({url}) in {repo_link} — *{date_str}*"

        if entry and entry not in seen:
            seen.add(entry)
            lines.append(entry)
        if len(lines) >= limit:
            break

    if not lines:
        lines.append("- ⚡ Building full-stack React/TypeScript web apps & open-source security tools at **S4Tech**.")
    return lines


def update_readme_activity(lines: list[str]) -> None:
    if not README_PATH.exists():
        return
    content = README_PATH.read_text(encoding="utf-8")
    pattern = re.compile(
        r"(<!-- RECENT_ACTIVITY:START -->)(.*?)(<!-- RECENT_ACTIVITY:END -->)",
        re.DOTALL,
    )
    if not pattern.search(content):
        return
    updated = pattern.sub(
        lambda m: f"{m.group(1)}\n" + "\n".join(lines) + f"\n{m.group(3)}",
        content,
    )
    if updated != content:
        README_PATH.write_text(updated, encoding="utf-8")


def main() -> None:
    metrics = fetch_metrics()
    STATS_SVG_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATS_SVG_PATH.write_text(render_stats_svg(metrics), encoding="utf-8")
    activity_lines = fetch_recent_activity(limit=5)
    update_readme_activity(activity_lines)
    print(f"Updated 1200px Bento stats card & activity for {USERNAME}: {metrics}")


if __name__ == "__main__":
    main()
