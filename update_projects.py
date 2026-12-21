import html
import os
import re
import textwrap
from datetime import datetime
from pathlib import Path

import requests

GITHUB_USERNAME = "Aditya-kumar2004"
GITHUB_TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN", "")
API_URL = f"https://api.github.com/users/{GITHUB_USERNAME}/repos"
CARDS_DIR = Path("assets/projects")

LANGUAGE_COLORS = {
    "JavaScript": "#F7DF1E",
    "TypeScript": "#3178C6",
    "Python": "#3776AB",
    "Java": "#ED8B00",
    "C++": "#00599C",
    "PHP": "#8993BE",
    "HTML": "#E34F26",
    "CSS": "#2965F1",
    "Shell": "#89E051",
    "Blade": "#F7523F",
    "PLpgSQL": "#336791",
    "Jupyter Notebook": "#DA5B0B",
    "Ruby": "#CC342D",
    "Go": "#00ADD8",
    "C": "#A8B9CC",
    "Dart": "#0175C2",
    "Kotlin": "#7F52FF",
    "Swift": "#F05138",
    "Rust": "#DEA584",
}


def get_repos():
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"

    repos = []
    page = 1
    while True:
        response = requests.get(
            API_URL,
            headers=headers,
            params={
                "sort": "updated",
                "direction": "desc",
                "per_page": 100,
                "type": "owner",
                "page": page,
            },
            timeout=30,
        )
        response.raise_for_status()
        batch = response.json()
        if not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1

    return [
        repo
        for repo in repos
        if not repo.get("private", False)
        and not repo.get("fork", False)
        and repo["name"].lower() != GITHUB_USERNAME.lower()
    ]


def safe_slug(name):
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", name).strip("-").lower()
    return slug or "repo"


def format_date(value):
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).strftime("%b %Y")
    except (AttributeError, ValueError):
        return "Unknown"


def render_card_svg(repo):
    raw_name = repo.get("name", "Unnamed repository")
    display_name = raw_name if len(raw_name) <= 26 else raw_name[:24] + "..."
    name = html.escape(display_name)

    raw_desc = (repo.get("description") or "No description provided.").strip()
    wrapped = textwrap.wrap(raw_desc, width=48)
    if len(wrapped) > 2:
        line2 = wrapped[1][:45].rstrip() + "..."
        lines = [wrapped[0], line2]
    else:
        lines = wrapped or ["No description provided."]

    desc_svg = ""
    for i, line in enumerate(lines):
        y = 80 + i * 19
        desc_svg += (
            f'<text x="72" y="{y}" font-family="-apple-system, BlinkMacSystemFont, '
            f'\'Segoe UI\', Helvetica, Arial, sans-serif" font-size="12.5" '
            f'fill="#9ca3af">{html.escape(line)}</text>'
        )

    language = repo.get("language") or "Code"
    lang_color = LANGUAGE_COLORS.get(language, "#f59e0b")
    lang_label = html.escape(language if len(language) <= 13 else language[:11] + "..")
    pill_w = max(68, 28 + len(lang_label) * 7)
    pill_x = 440 - 18 - pill_w

    stars = repo.get("stargazers_count", 0)
    forks = repo.get("forks_count", 0)
    updated = format_date(repo.get("updated_at"))

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 166" width="440" height="166">
  <defs>
    <linearGradient id="cardBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#11141a"/>
      <stop offset="100%" stop-color="#090b0f"/>
    </linearGradient>
    <linearGradient id="topAccent" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#f59e0b" stop-opacity="0.85"/>
      <stop offset="55%" stop-color="#f59e0b" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#30363d" stop-opacity="0.0"/>
    </linearGradient>
  </defs>

  <!-- Matte black rounded card -->
  <rect x="1" y="1" width="438" height="164" rx="14" fill="url(#cardBg)" stroke="#262c36" stroke-width="1.4"/>
  <!-- Subtle warm amber top accent line -->
  <rect x="18" y="1.5" width="220" height="2" rx="1" fill="url(#topAccent)"/>

  <!-- Left dark icon box -->
  <rect x="18" y="22" width="40" height="40" rx="10" fill="#161412" stroke="#f59e0b" stroke-opacity="0.45" stroke-width="1.2"/>
  <text x="38" y="47" text-anchor="middle" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="15" font-weight="700" fill="#f59e0b">&lt;/&gt;</text>

  <!-- Repo title -->
  <text x="72" y="45" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif" font-size="16" font-weight="700" fill="#f0f6fc">{name}</text>

  <!-- Language pill badge -->
  <rect x="{pill_x}" y="26" width="{pill_w}" height="24" rx="12" fill="#161b22" stroke="#30363d" stroke-width="1"/>
  <circle cx="{pill_x + 13}" cy="38" r="4.5" fill="{lang_color}"/>
  <text x="{pill_x + 23}" y="42" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif" font-size="11.5" font-weight="600" fill="#e6edf3">{lang_label}</text>

  <!-- Wrapped 2-line description -->
  {desc_svg}

  <!-- Subtle bottom divider -->
  <line x1="18" y1="120" x2="422" y2="120" stroke="#1f242d" stroke-width="1"/>

  <!-- Footer stats -->
  <text x="18" y="144" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif" font-size="11.5" fill="#9ca3af">
    <tspan fill="#f59e0b">★</tspan> {stars}  ·  Forks: {forks}  ·  {html.escape(updated)}
  </text>

  <!-- Repository pill button -->
  <rect x="320" y="128" width="102" height="25" rx="7" fill="#161b22" stroke="#363d48" stroke-width="1"/>
  <text x="371" y="144.5" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif" font-size="11.5" font-weight="600" fill="#e6edf3">Repository ↗</text>
</svg>
"""


def write_cards(repos):
    CARDS_DIR.mkdir(parents=True, exist_ok=True)
    expected = set()

    card_paths = {}
    for repo in repos:
        slug = safe_slug(repo["name"])
        filename = f"{slug}.svg"
        path = CARDS_DIR / filename
        svg = render_card_svg(repo)
        if not path.exists() or path.read_text(encoding="utf-8") != svg:
            path.write_text(svg, encoding="utf-8")
        expected.add(filename)
        card_paths[repo["name"]] = f"assets/projects/{filename}"

    # Remove stale SVGs for deleted/renamed repos
    for existing in CARDS_DIR.glob("*.svg"):
        if existing.name not in expected:
            existing.unlink()

    return card_paths


def generate_project_grid(repos, card_paths):
    if not repos:
        return '<p align="center">No public non-fork repositories found.</p>'

    rows = []
    for index in range(0, len(repos), 2):
        cells = []
        for repo in repos[index : index + 2]:
            url = html.escape(repo.get("html_url", ""), quote=True)
            name = html.escape(repo.get("name", "Repository"), quote=True)
            img = card_paths[repo["name"]]
            cells.append(
                f'<td width="50%" align="center" valign="top">'
                f'<a href="{url}"><img src="{img}" width="100%" alt="{name}" /></a>'
                f"</td>"
            )
        if len(cells) == 1:
            cells.append('<td width="50%"></td>')
        rows.append("<tr>" + "".join(cells) + "</tr>")

    return (
        '<table width="100%">'
        + "".join(rows)
        + "</table>"
        + f'<p align="center"><sub>Automatically synchronized · {len(repos)} public repositories</sub></p>'
    )


def update_readme(content):
    path = Path("README.md")
    readme = path.read_text(encoding="utf-8")

    pattern = re.compile(r"<!-- PROJECTS:START -->.*?<!-- PROJECTS:END -->", re.DOTALL)
    if not pattern.search(readme):
        raise ValueError("README.md is missing PROJECTS:START / PROJECTS:END markers.")

    replacement = "<!-- PROJECTS:START -->\n" + content + "\n<!-- PROJECTS:END -->"
    updated = pattern.sub(lambda _: replacement, readme, count=1)

    if updated == readme:
        print("README project section is already up to date.")
        return False

    path.write_text(updated, encoding="utf-8")
    print("README.md project section updated.")
    return True


def main():
    print(f"Fetching public repositories for {GITHUB_USERNAME}...")
    repos = get_repos()
    print(f"Found {len(repos)} public, non-fork repositories.")
    card_paths = write_cards(repos)
    update_readme(generate_project_grid(repos, card_paths))


if __name__ == "__main__":
    main()
