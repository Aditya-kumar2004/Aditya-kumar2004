import base64
import html
import io
import os
import re
import textwrap
import zlib
from datetime import datetime
from pathlib import Path

import requests
from PIL import Image

GITHUB_USERNAME = "Aditya-kumar2004"
GITHUB_TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN", "")
API_URL = f"https://api.github.com/users/{GITHUB_USERNAME}/repos"
CARDS_DIR = Path("assets/projects")
TOP_LANGS_PATH = Path("assets/top-langs.svg")

# Vibrant rotating card border/icon accent palettes (no plain orange spam)
CARD_THEMES = [
    ("#22d3ee", "#0b2430"),  # Cyan
    ("#10b981", "#0a291f"),  # Emerald
    ("#f472b6", "#2b1222"),  # Rose Pink
    ("#38bdf8", "#0d2233"),  # Sky
    ("#4ade80", "#0d2a18"),  # Mint Green
    ("#fb7185", "#2d131a"),  # Coral
    ("#2dd4bf", "#0a2825"),  # Teal
    ("#a78bfa", "#1f1833"),  # Soft Violet
]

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


SKIP_LOGOS = {
    "vite.svg", "react.svg", "next.svg", "vercel.svg",
    "default.png", "placeholder.png", "placeholder.svg",
}

MIME_BY_EXT = {
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}


def find_repo_logo_data_uri(repo):
    """Find a project's own logo/favicon inside its GitHub repo and return a data URI."""
    repo_name = repo.get("name", "")
    branch = repo.get("default_branch") or "main"
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"

    try:
        tree_url = f"https://api.github.com/repos/{GITHUB_USERNAME}/{repo_name}/git/trees/{branch}?recursive=1"
        r = requests.get(tree_url, headers=headers, timeout=15)
        if r.status_code != 200:
            return None
        tree = r.json().get("tree", [])
    except Exception:
        return None

    candidates = []
    for item in tree:
        if item.get("type") != "blob":
            continue
        path = item.get("path", "")
        pl = path.lower()
        if any(skip in pl for skip in ("node_modules/", ".git/", "dist/", "build/", "__pycache__/", "venv/")):
            continue
        fname = os.path.basename(pl)
        if fname in SKIP_LOGOS:
            continue
        ext = os.path.splitext(fname)[1]
        if ext not in MIME_BY_EXT:
            continue
        if any(k in fname for k in ("logo", "brand", "emblem", "favicon", "app-icon", "icon")):
            score = 0
            if "logo" in fname:
                score += 10
            elif "brand" in fname or "emblem" in fname:
                score += 8
            elif "app-icon" in fname:
                score += 7
            elif "favicon" in fname:
                score += 5
            elif "icon" in fname:
                score += 3
            if ext == ".png":
                score += 3
            elif ext == ".svg":
                score += 2
            elif ext == ".webp":
                score += 2
            # Prefer shallow / public paths
            if pl.startswith("public/") or pl.startswith("assets/") or "/" not in pl:
                score += 2
            size = item.get("size", 0)
            if 100 <= size <= 220_000:
                candidates.append((score, -size, path, ext))

    if not candidates:
        return None

    candidates.sort(reverse=True)
    best_path, best_ext = candidates[0][2], candidates[0][3]
    raw_url = f"https://raw.githubusercontent.com/{GITHUB_USERNAME}/{repo_name}/{branch}/{best_path}"
    try:
        img_r = requests.get(raw_url, timeout=15)
        if img_r.status_code != 200 or not img_r.content or len(img_r.content) > 220_000:
            return None
        if best_ext == ".svg":
            b64 = base64.b64encode(img_r.content).decode("ascii")
            return f"data:image/svg+xml;base64,{b64}"

        # Fit logo inside a 76x76 padded canvas without cropping wide/tall wordmarks
        im = Image.open(io.BytesIO(img_r.content)).convert("RGBA")
        # Trim empty transparent margins so the actual logo fills the box nicely
        alpha = im.getchannel("A")
        bbox = alpha.getbbox()
        if bbox:
            im = im.crop(bbox)

        # Detect dark logos on transparent backgrounds so they stay legible on dark cards
        pixels = [p for p in im.getdata() if p[3] > 40]
        is_transparent = len(pixels) < (im.width * im.height * 0.92)
        bg = (0, 0, 0, 0)
        if is_transparent and pixels:
            avg_lum = sum(0.299 * r + 0.587 * g + 0.114 * b for r, g, b, _ in pixels) / len(pixels)
            if avg_lum < 120:
                bg = (255, 255, 255, 255)

        pad = 6
        target = 76 - pad * 2
        im.thumbnail((target, target), Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA", (76, 76), bg)
        paste_x = (76 - im.width) // 2
        paste_y = (76 - im.height) // 2
        canvas.alpha_composite(im, (paste_x, paste_y))

        buf = io.BytesIO()
        canvas.save(buf, format="WEBP", quality=84, method=6)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/webp;base64,{b64}"
    except Exception:
        return None


def pick_icon_svg(repo_name, accent):
    n = repo_name.lower()
    if any(k in n for k in ["cert", "nptel", "doc", "verify", "vault", "book"]):
        return (
            f'<rect x="29" y="30" width="18" height="22" rx="2.5" fill="none" stroke="{accent}" stroke-width="1.9"/>'
            f'<line x1="33" y1="36" x2="43" y2="36" stroke="{accent}" stroke-width="1.6" stroke-linecap="round"/>'
            f'<line x1="33" y1="41" x2="43" y2="41" stroke="{accent}" stroke-width="1.6" stroke-linecap="round"/>'
            f'<circle cx="38" cy="47" r="2.2" fill="{accent}"/>'
        )
    if any(k in n for k in ["hospital", "health", "pharma", "heart", "care", "booking"]):
        return (
            f'<rect x="28" y="31" width="20" height="19" rx="3" fill="none" stroke="{accent}" stroke-width="1.9"/>'
            f'<line x1="28" y1="37" x2="48" y2="37" stroke="{accent}" stroke-width="1.6"/>'
            f'<line x1="38" y1="41" x2="38" y2="47" stroke="{accent}" stroke-width="2" stroke-linecap="round"/>'
            f'<line x1="35" y1="44" x2="41" y2="44" stroke="{accent}" stroke-width="2" stroke-linecap="round"/>'
        )
    if any(k in n for k in ["campus", "school", "hostel", "portal", "tracker", "syllabus"]):
        return (
            f'<polygon points="38,29 27,36 49,36" fill="none" stroke="{accent}" stroke-width="1.8" stroke-linejoin="round"/>'
            f'<line x1="31" y1="36" x2="31" y2="47" stroke="{accent}" stroke-width="1.8"/>'
            f'<line x1="38" y1="36" x2="38" y2="47" stroke="{accent}" stroke-width="1.8"/>'
            f'<line x1="45" y1="36" x2="45" y2="47" stroke="{accent}" stroke-width="1.8"/>'
            f'<line x1="28" y1="49" x2="48" y2="49" stroke="{accent}" stroke-width="1.9" stroke-linecap="round"/>'
        )
    if any(k in n for k in ["ai", "bot", "rag", "agent", "ml", "setu", "saas", "os"]):
        return (
            f'<circle cx="38" cy="40" r="9.5" fill="none" stroke="{accent}" stroke-width="1.8"/>'
            f'<circle cx="38" cy="40" r="3" fill="{accent}"/>'
            f'<line x1="38" y1="27" x2="38" y2="30.5" stroke="{accent}" stroke-width="1.8" stroke-linecap="round"/>'
            f'<line x1="38" y1="49.5" x2="38" y2="53" stroke="{accent}" stroke-width="1.8" stroke-linecap="round"/>'
            f'<line x1="25" y1="40" x2="28.5" y2="40" stroke="{accent}" stroke-width="1.8" stroke-linecap="round"/>'
            f'<line x1="47.5" y1="40" x2="51" y2="40" stroke="{accent}" stroke-width="1.8" stroke-linecap="round"/>'
        )
    return (
        f'<text x="38" y="46" text-anchor="middle" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" '
        f'font-size="16" font-weight="700" fill="{accent}">&lt;/&gt;</text>'
    )


def render_card_svg(repo):
    raw_name = repo.get("name", "Unnamed repository")
    # Stable color per repo name so adding/removing 1 repo never churns all other cards
    accent, icon_bg = CARD_THEMES[zlib.crc32(raw_name.lower().encode("utf-8")) % len(CARD_THEMES)]
    # Smart font sizing so longer names fit cleanly without ugly truncation
    if len(raw_name) <= 24:
        title_size = 15.8
        display_name = raw_name
    elif len(raw_name) <= 32:
        title_size = 13.6
        display_name = raw_name
    else:
        title_size = 13.0
        display_name = raw_name[:30] + "..."
    name = html.escape(display_name)

    raw_desc = (repo.get("description") or "No description provided.").strip()
    wrapped = textwrap.wrap(raw_desc, width=50)
    if len(wrapped) > 2:
        lines = [wrapped[0], wrapped[1][:47].rstrip() + "..."]
    else:
        lines = wrapped or ["No description provided."]

    desc_svg = ""
    for i, line in enumerate(lines):
        y = 76 + i * 18
        desc_svg += (
            f'<text x="72" y="{y}" font-family="-apple-system, BlinkMacSystemFont, '
            f'\'Segoe UI\', Helvetica, Arial, sans-serif" font-size="12.2" '
            f'fill="#9ca3af">{html.escape(line)}</text>'
        )

    language = repo.get("language") or "Code"
    lang_color = LANGUAGE_COLORS.get(language, accent)
    lang_label = html.escape(language if len(language) <= 13 else language[:11] + "..")
    pill_w = max(66, 28 + len(lang_label) * 6.8)
    pill_x = 460 - 18 - pill_w

    stars = repo.get("stargazers_count", 0)
    forks = repo.get("forks_count", 0)
    updated = format_date(repo.get("updated_at"))

    logo_uri = find_repo_logo_data_uri(repo)
    if logo_uri:
        icon_inner = (
            f'<defs><clipPath id="logoClip"><rect x="19" y="22" width="38" height="38" rx="8"/></clipPath></defs>'
            f'<image href="{logo_uri}" x="19" y="22" width="38" height="38" preserveAspectRatio="xMidYMid meet" clip-path="url(#logoClip)"/>'
        )
    else:
        icon_inner = pick_icon_svg(raw_name, accent)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 460 162" width="460" height="162">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#11151d"/>
      <stop offset="100%" stop-color="#090b10"/>
    </linearGradient>
    <linearGradient id="borderGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{accent}" stop-opacity="0.95"/>
      <stop offset="48%" stop-color="{accent}" stop-opacity="0.32"/>
      <stop offset="100%" stop-color="#2b3340" stop-opacity="0.7"/>
    </linearGradient>
    <radialGradient id="iconAura" cx="12%" cy="28%" r="36%">
      <stop offset="0%" stop-color="{accent}" stop-opacity="0.18"/>
      <stop offset="100%" stop-color="#0d1117" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <!-- Outer neon gradient border card -->
  <rect x="1.2" y="1.2" width="457.6" height="159.6" rx="14" fill="url(#bg)" stroke="url(#borderGrad)" stroke-width="1.6"/>
  <rect x="1.2" y="1.2" width="457.6" height="159.6" rx="14" fill="url(#iconAura)"/>

  <!-- Glowing accent icon box (real project logo when available) -->
  <rect x="17" y="20" width="42" height="42" rx="10" fill="{icon_bg}" stroke="{accent}" stroke-opacity="0.65" stroke-width="1.3"/>
  {icon_inner}

  <!-- Repo title -->
  <text x="72" y="42" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif" font-size="{title_size}" font-weight="700" fill="#f0f6fc">{name}</text>

  <!-- Language pill badge -->
  <rect x="{pill_x:.1f}" y="24" width="{pill_w:.1f}" height="23" rx="11.5" fill="#161b22" stroke="#30363d" stroke-width="1"/>
  <circle cx="{pill_x + 12.5:.1f}" cy="35.5" r="4.2" fill="{lang_color}"/>
  <text x="{pill_x + 22:.1f}" y="39.5" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif" font-size="11" font-weight="600" fill="#e6edf3">{lang_label}</text>

  <!-- Description -->
  {desc_svg}

  <!-- Divider -->
  <line x1="18" y1="115" x2="442" y2="115" stroke="#1e2430" stroke-width="1"/>

  <!-- Footer stats with crisp icons -->
  <g font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif" font-size="11.2" fill="#9ca3af">
    <text x="18" y="139"><tspan fill="#fbbf24">★</tspan> {stars}</text>
    <text x="58" y="139"><tspan fill="{accent}">⑂</tspan> {forks} Forks</text>
    <text x="128" y="139">Updated: {html.escape(updated)}</text>
  </g>

  <!-- Repository button with mini GitHub Octocat icon -->
  <rect x="334" y="123" width="108" height="25" rx="7" fill="#151b24" stroke="#3a4352" stroke-width="1"/>
  <g transform="translate(345, 128) scale(0.62)">
    <path d="M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12" fill="#e6edf3"/>
  </g>
  <text x="396" y="139.5" text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif" font-size="11.2" font-weight="600" fill="#e6edf3">Repository ↗</text>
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
        content_hash = f"{zlib.crc32(svg.encode('utf-8')) & 0xFFFFFFFF:08x}"
        card_paths[repo["name"]] = (
            f"https://raw.githubusercontent.com/{GITHUB_USERNAME}/{GITHUB_USERNAME}/main/"
            f"assets/projects/{filename}?v={content_hash}"
        )

    for existing in CARDS_DIR.glob("*.svg"):
        if existing.name not in expected:
            existing.unlink()

    return card_paths


VISIBLE_COUNT = 8


def build_rows(repos, card_paths):
    rows = []
    for index in range(0, len(repos), 2):
        cells = []
        for repo in repos[index : index + 2]:
            url = html.escape(repo.get("html_url", ""), quote=True)
            name = html.escape(repo.get("name", "Repository"), quote=True)
            img = card_paths[repo["name"]]
            cells.append(
                f'<td width="50%" align="center" valign="top">'
                f'<a href="{url}"><img src="{img}" width="460" height="162" alt="{name}" /></a>'
                f"</td>"
            )
        if len(cells) == 1:
            cells.append('<td width="50%"></td>')
        rows.append("<tr>" + "".join(cells) + "</tr>")
    return "".join(rows)


def generate_project_grid(repos, card_paths):
    if not repos:
        return '<p align="center">No public non-fork repositories found.</p>'

    featured = repos[:VISIBLE_COUNT]
    remaining = repos[VISIBLE_COUNT:]

    output = f'<table width="100%">{build_rows(featured, card_paths)}</table>'

    if remaining:
        output += (
            "\n<details>\n"
            f"<summary><b>See more repositories ({len(remaining)} more)</b></summary>\n"
            "<br />\n"
            f'<table width="100%">{build_rows(remaining, card_paths)}</table>\n'
            "</details>"
        )

    output += (
        f'\n<p align="center"><sub>Explore all {len(repos)} public repositories on '
        f'<a href="https://github.com/{GITHUB_USERNAME}?tab=repositories">GitHub</a></sub></p>'
    )
    return output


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


def render_top_langs_svg(lang_totals, limit=8):
    if not lang_totals:
        return None

    sorted_langs = sorted(lang_totals.items(), key=lambda x: x[1], reverse=True)[:limit]
    total_bytes = sum(v for _, v in sorted_langs)
    if total_bytes <= 0:
        return None

    width, height = 430, 178
    bar_x, bar_y, bar_w, bar_h = 24, 52, width - 48, 9

    # Stacked progress bar clipped to a rounded pill
    segments = []
    cur_x = bar_x
    for i, (lang, val) in enumerate(sorted_langs):
        seg_w = (val / total_bytes) * bar_w
        if i == len(sorted_langs) - 1:
            seg_w = max(0, (bar_x + bar_w) - cur_x)
        color = LANGUAGE_COLORS.get(lang, "#8b949e")
        segments.append(
            f'<rect x="{cur_x:.2f}" y="{bar_y}" width="{seg_w:.2f}" height="{bar_h}" fill="{color}" />'
        )
        cur_x += seg_w

    # Two-column legend
    legend_items = []
    col_x = [24, 224]
    start_y = 84
    row_h = 22
    for idx, (lang, val) in enumerate(sorted_langs):
        col = idx // 4
        row = idx % 4
        x = col_x[col]
        y = start_y + row * row_h
        pct = (val / total_bytes) * 100
        color = LANGUAGE_COLORS.get(lang, "#8b949e")
        label = html.escape(lang if len(lang) <= 14 else lang[:12] + "..")
        legend_items.append(
            f'<circle cx="{x + 5}" cy="{y - 4}" r="4.5" fill="{color}" />'
            f'<text x="{x + 17}" y="{y}" font-family="-apple-system, BlinkMacSystemFont, \'Segoe UI\', Helvetica, Arial, sans-serif" '
            f'font-size="12" fill="#e6edf3">{label} '
            f'<tspan fill="#8b949e">{pct:.2f}%</tspan></text>'
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Most Used Languages">\n'
        f'  <defs>\n'
        f'    <clipPath id="barClip"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4.5" /></clipPath>\n'
        f'  </defs>\n'
        f'  <rect x="0.75" y="0.75" width="{width - 1.5}" height="{height - 1.5}" rx="12" fill="#0d1117" stroke="#30363d" stroke-width="1.2" />\n'
        f'  <text x="24" y="34" font-family="-apple-system, BlinkMacSystemFont, \'Segoe UI\', Helvetica, Arial, sans-serif" font-size="16" font-weight="700" fill="#f0f6fc">Most Used <tspan fill="#f59e0b">Languages</tspan></text>\n'
        f'  <g clip-path="url(#barClip)">{"".join(segments)}</g>\n'
        f'  {"".join(legend_items)}\n'
        f'</svg>\n'
    )


def update_top_langs(repos):
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"

    lang_totals = {}
    for repo in repos:
        lang_url = repo.get("languages_url")
        if not lang_url:
            continue
        try:
            r = requests.get(lang_url, headers=headers, timeout=15)
            if r.status_code != 200:
                continue
            for lang, num_bytes in r.json().items():
                if isinstance(num_bytes, int) and num_bytes > 0:
                    lang_totals[lang] = lang_totals.get(lang, 0) + num_bytes
        except Exception:
            continue

    svg = render_top_langs_svg(lang_totals)
    if not svg:
        print("Skipping top-langs.svg update (no language data fetched).")
        return

    TOP_LANGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not TOP_LANGS_PATH.exists() or TOP_LANGS_PATH.read_text(encoding="utf-8") != svg:
        TOP_LANGS_PATH.write_text(svg, encoding="utf-8")
        print(f"Updated {TOP_LANGS_PATH}.")
    else:
        print(f"{TOP_LANGS_PATH} is already up to date.")


def main():
    print(f"Fetching public repositories for {GITHUB_USERNAME}...")
    repos = get_repos()
    print(f"Found {len(repos)} public, non-fork repositories.")
    card_paths = write_cards(repos)
    update_readme(generate_project_grid(repos, card_paths))
    update_top_langs(repos)


if __name__ == "__main__":
    main()
