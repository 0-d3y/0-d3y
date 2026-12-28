#!/usr/bin/env python3
"""
Automated GitHub Profile Intelligence Generator for 0-d3y (S4Tech).
Fetches live GitHub metrics via REST + GraphQL APIs, regenerates
assets/stats-card.svg, and updates the Recent Activity section in README.md.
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
README_PATH = ROOT / "README.md"

LANG_COLORS = {
    "Python": "#3572A5",
    "Shell": "#89E051",
    "PHP": "#4F5D95",
    "JavaScript": "#F1E05A",
    "TypeScript": "#3178C6",
    "Go": "#00ADD8",
    "HTML": "#E34C26",
    "CSS": "#563D7C",
    "C": "#555555",
    "Ruby": "#701516",
    "Rust": "#DEA584",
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

    sorted_langs = sorted(lang_counts.items(), key=lambda item: item[1], reverse=True)[:5]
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
    bar_total_w = 856.0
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
            f'      <rect x="{cursor_x:.1f}" y="196" width="{width:.1f}" height="10" fill="{lang["color"]}"/>'
        )
        cursor_x += width

        leg_x = 38 + idx * 155
        safe_name = html.escape(lang["name"])
        legend_items.append(
            f'    <circle cx="{leg_x}" cy="226" r="4.5" fill="{lang["color"]}"/>\n'
            f'    <text x="{leg_x + 11}" y="230" fill="#E6EDF3" font-size="12" class="font-mono">'
            f'{safe_name} {lang["pct"]:.1f}%</text>'
        )

    bar_markup = "\n".join(bar_rects)
    legend_markup = "\n\n".join(legend_items)

    return f"""<svg width="920" height="250" viewBox="0 0 920 250" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="cardBg" x1="0" y1="0" x2="920" y2="250" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#090D16"/>
      <stop offset="100%" stop-color="#0F172A"/>
    </linearGradient>
    <linearGradient id="topAccent" x1="0" y1="0" x2="920" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#FF2E63"/>
      <stop offset="50%" stop-color="#9B5DE5"/>
      <stop offset="100%" stop-color="#00F5D4"/>
    </linearGradient>
    <clipPath id="statsClip">
      <rect x="1" y="1" width="918" height="248" rx="16"/>
    </clipPath>
    <clipPath id="langBarClip">
      <rect x="32" y="196" width="856" height="10" rx="5"/>
    </clipPath>
  </defs>

  <style>
    .font-sans {{ font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, sans-serif; }}
    .font-mono {{ font-family: 'JetBrains Mono', 'Fira Code', Consolas, monospace; }}
  </style>

  <g clip-path="url(#statsClip)">
    <rect width="920" height="250" fill="url(#cardBg)"/>
    <rect width="920" height="3" fill="url(#topAccent)"/>

    <text x="32" y="40" fill="#E6EDF3" font-size="16" font-weight="700" class="font-sans">{html.escape(USERNAME)} // GitHub Live Intelligence</text>
    <text x="888" y="40" text-anchor="end" fill="#64748B" font-size="11.5" class="font-mono">AUTO-UPDATED DAILY  •  {today}</text>

    <rect x="32" y="60" width="202" height="94" rx="12" fill="#111827" stroke="#1E293B" stroke-width="1.2"/>
    <text x="50" y="86" fill="#94A3B8" font-size="11.5" font-weight="600" letter-spacing="1" class="font-mono">TOTAL STARS</text>
    <text x="50" y="124" fill="#FBBF24" font-size="30" font-weight="800" class="font-sans">{metrics["stars"]:,}</text>
    <text x="50" y="143" fill="#64748B" font-size="11" class="font-mono">across public repos</text>

    <rect x="250" y="60" width="202" height="94" rx="12" fill="#111827" stroke="#1E293B" stroke-width="1.2"/>
    <text x="268" y="86" fill="#94A3B8" font-size="11.5" font-weight="600" letter-spacing="1" class="font-mono">FOLLOWERS</text>
    <text x="268" y="124" fill="#00F5D4" font-size="30" font-weight="800" class="font-sans">{metrics["followers"]:,}</text>
    <text x="268" y="143" fill="#00F5D4" font-size="11" class="font-mono">Yemen Leaderboard</text>

    <rect x="468" y="60" width="202" height="94" rx="12" fill="#111827" stroke="#1E293B" stroke-width="1.2"/>
    <text x="486" y="86" fill="#94A3B8" font-size="11.5" font-weight="600" letter-spacing="1" class="font-mono">PUBLIC REPOS</text>
    <text x="486" y="124" fill="#E6EDF3" font-size="30" font-weight="800" class="font-sans">{metrics["public_repos"]:,}</text>
    <text x="486" y="143" fill="#64748B" font-size="11" class="font-mono">{metrics["forks"]:,} total forks</text>

    <rect x="686" y="60" width="202" height="94" rx="12" fill="#111827" stroke="#1E293B" stroke-width="1.2"/>
    <text x="704" y="86" fill="#94A3B8" font-size="11.5" font-weight="600" letter-spacing="1" class="font-mono">CONTRIBUTIONS</text>
    <text x="704" y="124" fill="#FF2E63" font-size="30" font-weight="800" class="font-sans">{metrics["contributions"]:,}</text>
    <text x="704" y="143" fill="#64748B" font-size="11" class="font-mono">rolling 12 months</text>

    <text x="32" y="184" fill="#94A3B8" font-size="11.5" font-weight="600" letter-spacing="1" class="font-mono">PRIMARY LANGUAGES DISTRIBUTION</text>
    <g clip-path="url(#langBarClip)">
{bar_markup}
    </g>

{legend_markup}
  </g>
  <rect x="1" y="1" width="918" height="248" rx="16" stroke="#1E293B" stroke-width="1.5"/>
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
        lines.append("- ⚡ Actively building open-source security & web automation tools at **S4Tech**.")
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
    print(f"Updated stats card & activity for {USERNAME}: {metrics}")


if __name__ == "__main__":
    main()
