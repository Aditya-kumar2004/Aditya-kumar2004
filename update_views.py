import json
import os
from pathlib import Path

import requests

GITHUB_USERNAME = "Aditya-kumar2004"
REPO_NAME = "Aditya-kumar2004"
TRAFFIC_TOKEN = os.environ.get("TRAFFIC_TOKEN", "")
DATA_PATH = Path("assets/views-data.json")
SVG_PATH = Path("assets/profile-views.svg")


def load_data():
    if DATA_PATH.exists():
        return json.loads(DATA_PATH.read_text(encoding="utf-8"))
    return {"base_views": 252, "daily_uniques": {}}


def fetch_traffic_uniques():
    if not TRAFFIC_TOKEN:
        print("TRAFFIC_TOKEN secret not configured; skipping GitHub Traffic API fetch.")
        return None

    url = f"https://api.github.com/repos/{GITHUB_USERNAME}/{REPO_NAME}/traffic/views"
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {TRAFFIC_TOKEN}",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    response = requests.get(url, headers=headers, params={"per": "day"}, timeout=20)
    if response.status_code != 200:
        print(f"Traffic API returned HTTP {response.status_code}: {response.text[:200]}")
        return None
    return response.json().get("views", [])


def render_badge_svg(total):
    num_text = str(total)
    left_w = 150
    right_w = max(58, 28 + len(num_text) * 9)
    total_w = left_w + right_w
    num_cx = left_w + right_w / 2
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="28" viewBox="0 0 {total_w} 28" role="img" aria-label="UNIQUE VISITORS: {num_text}">
  <rect x="0" y="0" width="{left_w}" height="28" rx="0" fill="#161b22"/>
  <rect x="{left_w}" y="0" width="{right_w}" height="28" rx="0" fill="#6ee7b7"/>
  <rect x="0.5" y="0.5" width="{total_w - 1}" height="27" rx="0" fill="none" stroke="#30363d" stroke-width="1"/>
  <text x="{left_w / 2}" y="18" text-anchor="middle" font-family="Verdana, Geneva, DejaVu Sans, sans-serif" font-size="10.5" font-weight="700" letter-spacing="0.9" fill="#e6edf3">UNIQUE VISITORS</text>
  <text x="{num_cx}" y="18.2" text-anchor="middle" font-family="Verdana, Geneva, DejaVu Sans, sans-serif" font-size="11.5" font-weight="800" fill="#0a0d12">{num_text}</text>
</svg>
"""


def main():
    data = load_data()
    daily = data.setdefault("daily_uniques", {})
    base = int(data.get("base_views", 252))

    views = fetch_traffic_uniques()
    if views is not None:
        for entry in views:
            day = str(entry.get("timestamp", ""))[:10]
            if not day:
                continue
            uniques = int(entry.get("uniques", 0))
            if uniques > int(daily.get(day, 0)):
                daily[day] = uniques

    total = base + sum(int(v) for v in daily.values())
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    DATA_PATH.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    SVG_PATH.write_text(render_badge_svg(total), encoding="utf-8")
    print(f"Updated {SVG_PATH} with total unique visitors: {total}")


if __name__ == "__main__":
    main()
