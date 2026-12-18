"""Generate a GitHub stats panel from the public REST API and contribution calendar."""

import argparse
import datetime as dt
import html
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
ASSET = ROOT / "assets" / "github-stats.svg"
USERNAME = "ThePrince047"


def request_json(url, token=None, payload=None):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "ThePrince047-profile-dashboard"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if payload is not None:
        headers["Content-Type"] = "application/json"
    req = Request(url, headers=headers, data=json.dumps(payload).encode() if payload is not None else None)
    with urlopen(req, timeout=30) as response:
        return json.load(response)


def fetch_stats(username, token):
    user = request_json(f"https://api.github.com/users/{quote(username)}", token)
    repos = []
    for page in range(1, 101):
        items = request_json(
            f"https://api.github.com/users/{quote(username)}/repos?type=owner&per_page=100&page={page}",
            token,
        )
        if not isinstance(items, list):
            raise RuntimeError("Unexpected GitHub repository response")
        repos.extend(items)
        if len(items) < 100:
            break
    else:
        raise RuntimeError("Pagination limit reached")
    count = None
    if token:
        try:
            query = """query($login:String!){
                user(login:$login){
                    contributionsCollection{
                        contributionCalendar{totalContributions}
                    }
                }
            }"""
            result = request_json("https://api.github.com/graphql", token, {
                "query": query, "variables": {"login": username}
            })
            if result.get("errors"):
                raise RuntimeError("GitHub GraphQL query returned errors")
            count = int(result["data"]["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"])
        except (HTTPError, URLError, TimeoutError, KeyError, TypeError, ValueError, RuntimeError) as e:
            print(f"Contribution calendar unavailable ({type(e).__name__}); showing unavailable.")
    return [int(user["public_repos"]), sum(int(repo["stargazers_count"]) for repo in repos),
            int(user["followers"]), count]


def render_stats(values, label):
    labels = ["PUBLIC REPOS", "STARS RECEIVED", "FOLLOWERS", "YEAR CONTRIBUTIONS"]
    colors = ["#67E8F9", "#FCD34D", "#A78BFA", "#67E8F9"]
    cards = []
    for i, (value, title, color) in enumerate(zip(values, labels, colors)):
        x = 28 + 289 * i
        shown = "—" if value is None else f"{value:,}"
        cards.append(f'''<g>
  <rect x="{x}" y="76" width="277" height="115" rx="14" fill="#111d31" stroke="#29415b"/>
  <rect x="{x+16}" y="91" width="24" height="3" rx="1.5" fill="{color}"/>
  <text x="{x+17}" y="118" fill="#9badc4" font-size="15" font-weight="600" letter-spacing="1.3">{title}</text>
  <text x="{x+16}" y="165" fill="{color}" font-size="40" font-weight="700">{shown}</text>
</g>''')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 248" role="img" aria-label="GitHub activity statistics">
  <title>GitHub activity statistics</title>
  <rect x="1" y="1" width="1198" height="246" rx="20" fill="#080f1e" stroke="#263b54"/>
  <g font-family="Arial, Helvetica, sans-serif">
    <text x="28" y="48" fill="#e7f0fd" font-size="27" font-weight="700">GitHub activity</text>
    <text x="1173" y="47" text-anchor="end" fill="#67e8f9" font-size="14" font-weight="600">PUBLIC PROFILE</text>
    {"".join(cards)}
    <text x="29" y="222" fill="#9badc4" font-size="15">{html.escape(label)} • Contribution totals depend on GitHub visibility and token access.</text>
  </g>
</svg>'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", action="store_true", help="Render the initial profile-audit snapshot")
    args = parser.parse_args()
    if args.snapshot:
        values, label = [52, 15, 9, 103], "Snapshot: 18 Dec 2026"
    else:
        values = fetch_stats(USERNAME, os.environ.get("GH_TOKEN"))
        label = f"Updated: {dt.datetime.now(dt.timezone.utc).date().isoformat()} UTC"
    ASSET.parent.mkdir(parents=True, exist_ok=True)
    ASSET.write_text(render_stats(values, label), encoding="utf-8")
    print(f"Generated {ASSET.name}")


if __name__ == "__main__":
    main()
