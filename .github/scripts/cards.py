"""Build the profile cards (stats, languages, activity) as SVG files in dist/."""
import json, os, urllib.request
from html import escape

QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      nodes {
        name stargazerCount
        languages(first: 20) { edges { size node { name color } } }
      }
    }
    contributionsCollection {
      totalCommitContributions totalPullRequestContributions totalIssueContributions
      contributionCalendar { totalContributions weeks { contributionDays { contributionCount date } } }
    }
  }
}"""

BG, FG, MUTED, ACCENT = "#0d1117", "#e6edf3", "#8b949e", "#00b8a9"


def fetch(login, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}"},
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        body = json.load(res)
    if body.get("errors"):
        raise SystemExit(body["errors"])
    return body["data"]["user"]


def text(x, y, value, size=14, color=FG, anchor="start", weight=400):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}" '
            f'font-weight="{weight}">{escape(str(value))}</text>')


def card(width, height, title, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" font-family="Segoe UI, Ubuntu, Arial, sans-serif">'
            f'<rect width="{width}" height="{height}" rx="12" fill="{BG}"/>'
            f'{text(24, 34, title, 16, ACCENT, weight=700)}{body}</svg>')


def stats_card(user):
    c, repos = user["contributionsCollection"], user["repositories"]
    rows = [
        ("Contributions (last year)", c["contributionCalendar"]["totalContributions"]),
        ("Commits (last year)", c["totalCommitContributions"]),
        ("Pull requests (last year)", c["totalPullRequestContributions"]),
        ("Issues (last year)", c["totalIssueContributions"]),
        ("Public repositories", repos["totalCount"]),
        ("Stars earned", sum(r["stargazerCount"] for r in repos["nodes"])),
    ]
    body = "".join(text(24, 66 + i * 22, k) + text(396, 66 + i * 22, v, anchor="end", weight=700)
                   for i, (k, v) in enumerate(rows))
    return card(420, 200, "GitHub Stats", body)


def languages_card(user, login):
    sizes, colors = {}, {}
    for repo in user["repositories"]["nodes"]:
        if repo["name"].lower() == login.lower():  # skip the profile repo itself
            continue
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            sizes[name] = sizes.get(name, 0) + edge["size"]
            colors[name] = edge["node"]["color"] or MUTED
    total = sum(sizes.values())
    body = "" if total else text(24, 70, "No code published yet", color=MUTED)
    for i, (name, size) in enumerate(sorted(sizes.items(), key=lambda p: -p[1])[:6]):
        y, share = 62 + i * 23, size / total
        body += (text(24, y + 4, name, 13)
                 + f'<rect x="140" y="{y - 4}" width="190" height="8" rx="4" fill="#21262d"/>'
                 + f'<rect x="140" y="{y - 4}" width="{max(8, 190 * share):.1f}" height="8" rx="4" fill="{colors[name]}"/>'
                 + text(396, y + 4, f"{share:.1%}", 13, MUTED, "end"))
    return card(420, 200, "Top Languages", body)


def activity_card(user):
    weeks = user["contributionsCollection"]["contributionCalendar"]["weeks"][-26:]
    totals = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks]
    peak = max(totals + [1])
    step = 792 / max(len(totals), 1)
    body = text(816, 34, f"{sum(totals)} contributions", 13, MUTED, "end")
    for i, n in enumerate(totals):
        h = max(3, 110 * n / peak)
        body += (f'<rect x="{24 + i * step:.1f}" y="{170 - h:.1f}" width="{step - 6:.1f}" height="{h:.1f}" '
                 f'rx="3" fill="{ACCENT if n else "#21262d"}"/>')
    if weeks:
        body += (text(24, 190, weeks[0]["contributionDays"][0]["date"], 11, MUTED)
                 + text(816, 190, weeks[-1]["contributionDays"][-1]["date"], 11, MUTED, "end"))
    return card(840, 204, "Activity: last 26 weeks", body)


def build(user, login, out="dist"):
    os.makedirs(out, exist_ok=True)
    for name, svg in (("stats", stats_card(user)), ("languages", languages_card(user, login)),
                      ("activity", activity_card(user))):
        with open(f"{out}/{name}.svg", "w", encoding="utf-8") as f:
            f.write(svg)


if __name__ == "__main__":
    login = os.environ["GITHUB_REPOSITORY_OWNER"]
    build(fetch(login, os.environ["GITHUB_TOKEN"]), login)
