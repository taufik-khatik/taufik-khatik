#!/usr/bin/env python3
"""Update the PINNED_REPOS block in README.md from GitHub's GraphQL API."""

import json
import os
import re
import sys
import urllib.request

USERNAME = os.environ.get("GH_USERNAME", "taufik-khatik")
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
README_PATH = os.environ.get("README_PATH", "README.md")

START_MARKER = "<!-- PINNED_REPOS:START -->"
END_MARKER = "<!-- PINNED_REPOS:END -->"

QUERY = """
query($login: String!) {
  user(login: $login) {
    pinnedItems(first: 6, types: REPOSITORY) {
      nodes {
        ... on Repository {
          name
          description
          url
          stargazerCount
          forkCount
          primaryLanguage {
            name
          }
        }
      }
    }
  }
}
"""


def fetch_pinned_repos(username: str, token: str) -> list[dict]:
    payload = json.dumps({"query": QUERY, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "pinned-repos-updater",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GraphQL errors: {data['errors']}")
    nodes = data["data"]["user"]["pinnedItems"]["nodes"]
    return [n for n in nodes if n]


def shorten(text: str | None, limit: int = 120) -> str:
    if not text:
        return "—"
    clean = " ".join(text.replace("|", "\\|").split())
    if len(clean) <= limit:
        return clean
    return clean[: limit - 1].rstrip() + "…"


def build_table(repos: list[dict]) -> str:
    if not repos:
        return "_No pinned repositories found right now._"
    lines = [
        "| Repository | Description | Language | Stats |",
        "|---|---|---|---|",
    ]
    for r in repos:
        name = r["name"]
        url = r["url"]
        desc = shorten(r.get("description"))
        lang = (r.get("primaryLanguage") or {}).get("name") or "—"
        stars = r.get("stargazerCount", 0)
        forks = r.get("forkCount", 0)
        lines.append(f"| [**{name}**]({url}) | {desc} | `{lang}` | ⭐ {stars} · 🍴 {forks} |")
    lines.append("")
    lines.append("_Auto-synced from GitHub pinned repositories._")
    return "\n".join(lines)


def main() -> int:
    if not TOKEN:
        print("Error: GITHUB_TOKEN or GH_TOKEN environment variable is required.", file=sys.stderr)
        return 1

    repos = fetch_pinned_repos(USERNAME, TOKEN)
    block = f"{START_MARKER}\n{build_table(repos)}\n{END_MARKER}"

    with open(README_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    pattern = re.compile(
        re.escape(START_MARKER) + r".*?" + re.escape(END_MARKER),
        re.DOTALL,
    )
    if not pattern.search(content):
        print(f"Error: Could not find {START_MARKER} ... {END_MARKER} in {README_PATH}", file=sys.stderr)
        return 1

    updated = pattern.sub(lambda _: block, content, count=1)
    if updated == content:
        print("No changes in pinned repositories.")
        return 0

    with open(README_PATH, "w", encoding="utf-8") as f:
        f.write(updated)
    print(f"Updated {README_PATH} with {len(repos)} pinned repositories.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
