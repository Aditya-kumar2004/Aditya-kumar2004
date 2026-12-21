import html
import os
import re
from datetime import datetime
from urllib.parse import quote

import requests

GITHUB_USERNAME = "Aditya-kumar2004"
GITHUB_TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN", "")
API_URL = f"https://api.github.com/users/{GITHUB_USERNAME}/repos"

LANGUAGE_COLORS = {
    "JavaScript": "F7DF1E", "TypeScript": "3178C6", "Python": "3776AB",
    "Java": "ED8B00", "C++": "00599C", "PHP": "777BB4",
    "HTML": "E34F26", "CSS": "1572B6", "Shell": "89E051",
    "Blade": "F7523F", "PLpgSQL": "336791", "Jupyter Notebook": "DA5B0B",
    "Ruby": "CC342D", "Go": "00ADD8", "C": "555555", "Dart": "0175C2",
    "Kotlin": "7F52FF", "Swift": "F05138", "Rust": "DEA584",
}

LANGUAGE_ICONS = {
    "JavaScript": "javascript", "TypeScript": "typescript", "Python": "python",
    "Java": "openjdk", "C++": "cplusplus", "PHP": "php", "HTML": "html5",
    "CSS": "css3", "Shell": "gnubash", "Blade": "laravel",
    "PLpgSQL": "postgresql", "Jupyter Notebook": "jupyter", "Ruby": "ruby",
    "Go": "go", "C": "c", "Dart": "dart", "Kotlin": "kotlin",
    "Swift": "swift", "Rust": "rust",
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
            params={"sort": "updated", "direction": "desc", "per_page": 100,
                    "type": "owner", "page": page},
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

    # Public repositories owned by the account; exclude forks and the profile repo.
    return [
        repo for repo in repos
        if not repo.get("private", False)
        and not repo.get("fork", False)
        and repo["name"].lower() != GITHUB_USERNAME.lower()
    ]


def language_badge(language):
    if not language:
        return "<sub>Language not detected</sub>"
    color = LANGUAGE_COLORS.get(language, "858585")
    logo = LANGUAGE_ICONS.get(language, "github")
    label = quote(language, safe="")
    safe_language = html.escape(language)
    return (
        f'<img src="https://img.shields.io/badge/{label}-{color}'
        f'?style=flat-square&logo={logo}&logoColor=white" '
        f'alt="{safe_language}" />'
    )


def format_date(value):
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).strftime("%b %Y")
    except (AttributeError, ValueError):
        return "Unknown"


def project_card(repo):
    name = html.escape(repo.get("name", "Unnamed repository"))
    description = html.escape(repo.get("description") or "No description provided.")
    if len(description) > 150:
        description = description[:147] + "..."

    url = html.escape(repo.get("html_url", ""), quote=True)
    homepage_raw = repo.get("homepage") or ""
    homepage = homepage_raw if homepage_raw.startswith(("https://", "http://")) else ""
    homepage = html.escape(homepage, quote=True)
    language = repo.get("language")
    stars = repo.get("stargazers_count", 0)
    forks = repo.get("forks_count", 0)
    updated = format_date(repo.get("updated_at"))

    live_link = f' · <a href="{homepage}">Live demo ↗</a>' if homepage else ""

    return f"""<h3><a href="{url}">{name} ↗</a></h3>
<p>{description}</p>
<p>{language_badge(language)}</p>
<p><a href="{url}">Repository</a>{live_link}</p>
<sub>⭐ {stars} · Forks: {forks} · Updated: {updated}</sub>"""


def generate_project_cards(repos):
    if not repos:
        return '<p align="center">No public non-fork repositories found.</p>'

    rows = []
    for index in range(0, len(repos), 2):
        left = project_card(repos[index])
        right = project_card(repos[index + 1]) if index + 1 < len(repos) else ""
        rows.append(
            f"<tr><td width=\"50%\" valign=\"top\">{left}</td>"
            f"<td width=\"50%\" valign=\"top\">{right}</td></tr>"
        )

    return (
        '<table width="100%">' + "".join(rows) + "</table>"
        + f'<p align="center"><sub>Automatically synchronized · {len(repos)} public repositories</sub></p>'
    )


def update_readme(content):
    path = "README.md"
    with open(path, "r", encoding="utf-8") as file:
        readme = file.read()

    pattern = re.compile(r"<!-- PROJECTS:START -->.*?<!-- PROJECTS:END -->", re.DOTALL)
    if not pattern.search(readme):
        raise ValueError("README.md is missing PROJECTS:START / PROJECTS:END markers.")

    replacement = "<!-- PROJECTS:START -->\n" + content + "\n<!-- PROJECTS:END -->"
    updated = pattern.sub(lambda _: replacement, readme, count=1)

    if updated == readme:
        print("README project section is already up to date.")
        return False

    with open(path, "w", encoding="utf-8") as file:
        file.write(updated)
    print("README.md project section updated.")
    return True


def main():
    print(f"Fetching public repositories for {GITHUB_USERNAME}...")
    repos = get_repos()
    print(f"Found {len(repos)} public, non-fork repositories.")
    update_readme(generate_project_cards(repos))


if __name__ == "__main__":
    main()
