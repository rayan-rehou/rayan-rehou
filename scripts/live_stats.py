"""Builds assets/live-stats.svg from the GitHub GraphQL API (run daily by a GitHub Action)."""
import json, os, sys, urllib.request, datetime

USER = os.environ.get("GH_USER", "rayan-rehou")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = os.environ.get("OUT", "assets/live-stats.svg")

QUERY = """
query($login:String!){
  user(login:$login){
    contributionsCollection{
      totalCommitContributions
      totalPullRequestContributions
      contributionCalendar{ totalContributions weeks{ contributionDays{ date contributionCount } } }
    }
    repositories(ownerAffiliations:OWNER, isFork:false, first:100){
      nodes{ stargazerCount languages(first:10, orderBy:{field:SIZE, direction:DESC}){ edges{ size node{ name } } } }
    }
  }
}"""

def fetch():
    req = urllib.request.Request("https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r:
        data = json.load(r)
    if "errors" in data:
        sys.exit(f"GraphQL error: {data['errors']}")
    return data["data"]["user"]

def summarize(u):
    cc = u["contributionsCollection"]
    days = [d for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    counts = [d["contributionCount"] for d in days]
    best = run = 0
    for c in counts:
        run = run + 1 if c > 0 else 0
        best = max(best, run)
    cur, i = 0, len(counts) - 1
    if i >= 0 and counts[i] == 0:   # today not done yet: count from yesterday
        i -= 1
    while i >= 0 and counts[i] > 0:
        cur += 1; i -= 1
    langs = {}
    stars = 0
    for repo in u["repositories"]["nodes"]:
        stars += repo["stargazerCount"]
        for e in repo["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    return {
        "contributions": cc["contributionCalendar"]["totalContributions"],
        "current": cur, "best": best,
        "commits": cc["totalCommitContributions"],
        "prs": cc["totalPullRequestContributions"],
        "stars": stars, "langs": langs,
    }

# ---------- dot-matrix font (5 wide x 7 tall) ----------
FONT = {
 "0":["01110","10001","10011","10101","11001","10001","01110"],
 "1":["00100","01100","00100","00100","00100","00100","01110"],
 "2":["01110","10001","00001","00010","00100","01000","11111"],
 "3":["11110","00001","00001","01110","00001","00001","11110"],
 "4":["00010","00110","01010","10010","11111","00010","00010"],
 "5":["11111","10000","11110","00001","00001","10001","01110"],
 "6":["00110","01000","10000","11110","10001","10001","01110"],
 "7":["11111","00001","00010","00100","01000","01000","01000"],
 "8":["01110","10001","10001","01110","10001","10001","01110"],
 "9":["01110","10001","10001","01111","00001","00010","01100"],
 "L":["10000","10000","10000","10000","10000","10000","11111"],
 "I":["01110","00100","00100","00100","00100","00100","01110"],
 "V":["10001","10001","10001","10001","10001","01010","00100"],
 "E":["11111","10000","10000","11110","10000","10000","11111"],
 "S":["01111","10000","10000","01110","00001","00001","11110"],
 "T":["11111","00100","00100","00100","00100","00100","00100"],
 "A":["01110","10001","10001","11111","10001","10001","10001"],
 "K":["10001","10010","10100","11000","10100","10010","10001"],
 ",":["00000","00000","00000","00000","00110","00100","01000"],
 " ":["00000"]*7,
}

def dots(text, x, y, pitch, r, color, anchor="start"):
    width = len(text) * 6 * pitch - pitch
    if anchor == "middle":
        x -= width / 2
    out = []
    for k, ch in enumerate(text):
        g = FONT.get(ch, FONT[" "])
        for row in range(7):
            for col in range(5):
                if g[row][col] == "1":
                    cx = x + (k * 6 + col) * pitch + pitch / 2
                    cy = y + row * pitch + pitch / 2
                    out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r}" fill="{color}"/>')
    return "".join(out)

def fmt(n):
    return f"{n:,}" if n < 100000 else f"{n // 1000}K"

BG, PANEL, LINE = "#050b18", "#0a1526", "#16304f"
CYAN, BLUE, MUTED, LABEL = "#00FFFF", "#1E90FF", "#5f7fa6", "#7fb8ff"
LANG_COLORS = ["#00FFFF", "#1E90FF", "#5aa9ff", "#2b5fd9", "#7fd4ff", "#3d4f6b"]
MONO = "Consolas, 'Courier New', monospace"

def render(s, today):
    W, H = 900, 284
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">',
         f'<rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="12" fill="{BG}" stroke="{LINE}"/>',
         dots("LIVE STATS", 28, 22, 3.2, 1.25, CYAN),
         f'<text x="{W-28}" y="40" text-anchor="end" font-family="{MONO}" font-size="10" letter-spacing="1.5" fill="{MUTED}">UPDATED {today}</text>',
         f'<line x1="28" y1="58" x2="{W-28}" y2="58" stroke="{LINE}"/>',
         f'<text x="28" y="80" font-family="{MONO}" font-size="10.5" font-weight="bold" letter-spacing="1.2" fill="{LABEL}">GITHUB · {USER.upper()} · LAST 12 MONTHS</text>']
    tiles = [("CONTRIBUTIONS", s["contributions"]), ("CURRENT STREAK", s["current"]),
             ("BEST STREAK", s["best"]), ("COMMITS", s["commits"]),
             ("PULL REQUESTS", s["prs"]), ("STARS", s["stars"])]
    gap, tw, th, ty = 10, (W - 56 - 5 * 10) / 6, 82, 92
    for i, (label, val) in enumerate(tiles):
        tx = 28 + i * (tw + gap)
        cx = tx + tw / 2
        o.append(f'<rect x="{tx:.1f}" y="{ty}" width="{tw:.1f}" height="{th}" rx="6" fill="{PANEL}" stroke="{LINE}"/>')
        txt = fmt(val)
        pitch = 4.2 if len(txt) <= 4 else 3.4
        o.append(dots(txt, cx, ty + 14, pitch, pitch * 0.38, CYAN, "middle"))
        o.append(f'<text x="{cx:.1f}" y="{ty + th - 13}" text-anchor="middle" font-family="{MONO}" font-size="8.5" letter-spacing="1.2" fill="{MUTED}">{label}</text>')
    # languages bar
    o.append(f'<text x="28" y="212" font-family="{MONO}" font-size="10.5" font-weight="bold" letter-spacing="1.2" fill="{LABEL}">LANGUAGES · SHARE OF CODE IN MY REPOS</text>')
    total = sum(s["langs"].values()) or 1
    top = sorted(s["langs"].items(), key=lambda kv: -kv[1])
    parts = [(n, b / total) for n, b in top[:5]]
    other = 1 - sum(p for _, p in parts)
    if other > 0.005:
        parts.append(("Other", other))
    bx, by, bw, bh = 28, 224, W - 56, 12
    o.append(f'<clipPath id="bar"><rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="6"/></clipPath><g clip-path="url(#bar)">')
    x = bx
    for k, (name, p) in enumerate(parts):
        w = bw * p
        o.append(f'<rect x="{x:.1f}" y="{by}" width="{w + 0.6:.1f}" height="{bh}" fill="{LANG_COLORS[k % 6]}"/>')
        x += w
    o.append('</g>')
    lx = 28
    for k, (name, p) in enumerate(parts):
        label = f"{name.upper()} {round(p * 100)}%"
        o.append(f'<circle cx="{lx + 4}" cy="257" r="3.5" fill="{LANG_COLORS[k % 6]}"/>')
        o.append(f'<text x="{lx + 13}" y="260.5" font-family="{MONO}" font-size="9" letter-spacing="1" fill="{MUTED}">{label}</text>')
        lx += 22 + len(label) * 6.6
    o.append('</svg>')
    return "\n".join(o)

if __name__ == "__main__":
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    if os.environ.get("MOCK"):
        s = {"contributions": 219, "current": 6, "best": 14, "commits": 187, "prs": 3, "stars": 2,
             "langs": {"Python": 52000, "C++": 30000, "HTML": 21000, "CSS": 9000, "JavaScript": 6000, "Kotlin": 4000, "C": 1500}}
    else:
        s = summarize(fetch())
    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    with open(OUT, "w") as f:
        f.write(render(s, today))
    print("wrote", OUT, {k: v for k, v in s.items() if k != "langs"})
