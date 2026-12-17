#!/usr/bin/env python3
"""Generate the pixel-style profile assets (assets/*.svg).

Usage:
    python scripts/generate.py            # live data (set GH_TOKEN for GitHub API)
    python scripts/generate.py --offline  # sample data, no network

Only the Python standard library is used.
"""
import argparse
import base64
import colorsys
import hashlib
import json
import math
import os
import random
import sys
import textwrap
import urllib.request
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

# ----------------------------------------------------------------- config
USER = "ThanhQuy-coder"
DISPLAY_NAME = "Huỳnh Thanh Quý"
BANNER_NAME = "ENGLISH IS KEY TO SUCCESS"  # ASCII on purpose: drawn in pixel plaque style
BIO = "Currently an IT student at University of Transport Ho Chi Minh City."
LOCATION = "Ho Chi Minh City"
LAT, LON = 10.8231, 106.6297             # for the weather outside the window
TZ = timezone(timedelta(hours=7))

# Repos shown as project cards (edit freely). `desc` is used if the repo has no description.
PROJECTS = [
    {"repo": "RepairShop", "desc": "Full-stack electronics repair and warranty management system with AI consultation."},
    {"repo": "SAP", "desc": "Local-first Windows desktop app: encrypted Vault, Markdown Notepad and Dev Scratchpad."},
    {"repo": "PPE.LandingPage", "desc": "Responsive company and product catalog landing page."},
    {"repo": "my-portfolio", "desc": "Personal portfolio built with React, TypeScript, Vite and Tailwind CSS."},
]

OUT = Path(__file__).resolve().parent.parent / "assets"
FONT = 'ui-monospace,SFMono-Regular,Menlo,Consolas,"DejaVu Sans Mono","Liberation Mono",monospace'

LANG_COLORS = {
    "C#": "#9b4fc4", "TypeScript": "#3178c6", "JavaScript": "#f1e05a", "Python": "#f0c83c",
    "HTML": "#e34c26", "CSS": "#7a54b8", "Java": "#b07219", "Go": "#00add8", "Rust": "#dea584",
    "C++": "#f34b7d", "C": "#8a8a8a", "Shell": "#89e051", "Dockerfile": "#384d54", "PLpgSQL": "#336790",
}

# ---------------------------------------------------------------- helpers
def lang_color(name):
    if name in LANG_COLORS:
        return LANG_COLORS[name]
    h = hashlib.sha256(name.encode()).digest()
    r, g, b = colorsys.hls_to_rgb(h[0] / 255, 0.6, 0.55)
    return "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))


def http(url, token=None, payload=None, raw=False):
    headers = {"User-Agent": "pixel-profile-generator", "Accept": "application/vnd.github+json"}
    if token and "api.github.com" in url:
        headers["Authorization"] = "Bearer " + token
    body = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = resp.read()
    return data if raw else json.loads(data)


def trunc(text, n):
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[: n - 1] + "…"


def write(name, content, out_dir=OUT):
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / name).write_text(content, encoding="utf-8", newline="\n")
    print("wrote", out_dir / name)


def hex_from_hls(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))


def load_dotenv():
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if not env_path.is_file():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key:
            os.environ.setdefault(key, val)


# ------------------------------------------------------------ data layer
def sample_data():
    rnd = random.Random(7)
    weeks = []
    today = datetime.now(TZ).date()
    start = today - timedelta(days=52 * 7 + (today.weekday() + 1) % 7)
    d = start
    while d <= today:
        wd = (d.weekday() + 1) % 7  # Sunday = 0 like GitHub
        if not weeks or wd == 0:
            weeks.append([])
        c = 0 if rnd.random() < 0.55 else rnd.randint(1, 9)
        weeks[-1].append((wd, c))
        d += timedelta(days=1)
    return {
        "commits": 258, "prs": 9, "stars": 0, "followers": 2, "repos": 13,
        "weeks": weeks, "langs": ["C#", "TypeScript", "Python", "JavaScript", "HTML", "CSS"],
        "avatar_url": None,
    }


def load_github(token):
    query = """
    query($login:String!){ user(login:$login){
      avatarUrl followers{totalCount}
      repositories(ownerAffiliations:OWNER, privacy:PUBLIC, first:100){
        totalCount
        nodes{ stargazerCount languages(first:3, orderBy:{field:SIZE, direction:DESC}){ edges{ size node{ name } } } }
      }
      contributionsCollection{
        totalCommitContributions totalPullRequestContributions
        contributionCalendar{ weeks{ contributionDays{ weekday contributionCount } } }
      }
    }}"""
    res = http("https://api.github.com/graphql", token, {"query": query, "variables": {"login": USER}})
    u = res["data"]["user"]
    cc = u["contributionsCollection"]
    langs = {}
    stars = 0
    for r in u["repositories"]["nodes"]:
        stars += r["stargazerCount"]
        for e in r["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    weeks = [[(d["weekday"], d["contributionCount"]) for d in w["contributionDays"]]
             for w in cc["contributionCalendar"]["weeks"]]
    return {
        "commits": cc["totalCommitContributions"], "prs": cc["totalPullRequestContributions"],
        "stars": stars, "followers": u["followers"]["totalCount"], "repos": u["repositories"]["totalCount"],
        "weeks": weeks, "langs": [k for k, _ in sorted(langs.items(), key=lambda kv: -kv[1])],
        "avatar_url": u["avatarUrl"],
    }


def load_weather():
    url = ("https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s"
           "&current=weather_code,is_day,temperature_2m&timezone=auto" % (LAT, LON))
    cur = http(url)["current"]
    code = cur["weather_code"]
    if code in (95, 96, 99):
        kind = "storm"
    elif code in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82):
        kind = "rain"
    elif code in (71, 73, 75, 77, 85, 86):
        kind = "snow"
    elif code in (2, 3, 45, 48):
        kind = "cloudy"
    else:
        kind = "clear"
    return kind, bool(cur["is_day"]), round(cur["temperature_2m"])


def load_projects(token, offline):
    out = []
    for p in PROJECTS:
        item = {"name": p["repo"], "desc": p["desc"], "stars": 0, "lang": None, "commits": []}
        if not offline:
            try:
                r = http("https://api.github.com/repos/%s/%s" % (USER, p["repo"]), token)
                item["desc"] = r.get("description") or p["desc"]
                item["stars"] = r.get("stargazers_count", 0)
                item["lang"] = r.get("language")
                cs = http("https://api.github.com/repos/%s/%s/commits?author=%s&per_page=5" % (USER, p["repo"], USER), token)
                for c in cs:
                    item["commits"].append((c["commit"]["author"]["date"], c["commit"]["message"].splitlines()[0]))
            except Exception as exc:  # keep going with the fallback values
                print("warn: repo %s: %s" % (p["repo"], exc))
        out.append(item)
    if offline or not any(i["lang"] for i in out):
        for item, lang in zip(out, ["C#", "Python", "HTML", "TypeScript"]):
            item["lang"] = item["lang"] or lang
    return out


# -------------------------------------------------------------- streaks
def streaks(weeks):
    days = [c for w in weeks for _, c in w]
    best = run = 0
    for c in days:
        run = run + 1 if c > 0 else 0
        best = max(best, run)
    cur = 0
    seq = days[:]
    if seq and seq[-1] == 0:      # today may not have a contribution yet
        seq = seq[:-1]
    for c in reversed(seq):
        if c > 0:
            cur += 1
        else:
            break
    return cur, best, sum(days)


# ================================================================ SVGs
ASCII_BANNER = (
    r" _____  _                 _     ___                              _           ",
    r"|_   _|| |_   __ _  _ _  | |_  / _ \  _  _  _  _     __  ___  __| | ___  _ _ ",
    r"  | |  | ' \ / _` || ' \ | ' \| (_) || || || || |---/ _|/ _ \/ _` |/ -_)| '_|",
    r"  |_|  |_||_|\__,_||_||_||_||_|\__\_\ \_,_| \_, |   \__|\___/\__,_|\___||_|  ",
    r"                                            |__/                             ",
)
ASCII_BANNER_COLORS = ("#38bdf8", "#38bdf8", "#2dd4bf", "#4ade80", "#4ade80")


def time_phase(hour):
    if 6 <= hour < 8:
        return "dawn"       # 06:00-07:59
    if 8 <= hour < 15:
        return "day"        # 08:00-14:59
    if 15 <= hour < 18:
        return "afternoon"  # 15:00-17:59
    return "night"          # 18:00-05:59


def pixel_room(weather, lines, langs, now):
    kind, _is_day, temp = weather
    phase = time_phase(now.hour)
    wall = {
        "night": "#141a2c",
        "dawn": "#232844",
        "day": "#2a3250",
        "afternoon": "#2c2640",
    }[phase]
    lamp_opacity = {
        "night": ".15",
        "dawn": ".08",
        "day": ".04",
        "afternoon": ".10",
    }[phase]
    sky = {
        "night":     {"clear": "#0f1635", "cloudy": "#1a2038", "rain": "#18203a", "storm": "#10142a", "snow": "#26304a"},
        "dawn":      {"clear": "#4a5182", "cloudy": "#6b6885", "rain": "#555c78", "storm": "#3f435c", "snow": "#7e7d96"},
        "day":       {"clear": "#7fb8ec", "cloudy": "#9aaec4", "rain": "#6f819b", "storm": "#4b5568", "snow": "#aab8c8"},
        "afternoon": {"clear": "#5c6794", "cloudy": "#7a738a", "rain": "#5b5c73", "storm": "#434257", "snow": "#8b8396"},
    }[phase][kind]
    if kind in ("rain", "storm"):
        cloud_col = {"night": "#2c3552", "dawn": "#8a7c8f", "day": "#8793a6", "afternoon": "#857580"}[phase]
    elif kind == "cloudy":
        cloud_col = {"night": "#3a4466", "dawn": "#f2c6b8", "day": "#f4f7fb", "afternoon": "#f2b98a"}[phase]
    else:
        cloud_col = {"night": "#3a4466", "dawn": "#c8a5a8", "day": "#c9d3e0", "afternoon": "#cfb09c"}[phase]

    def cloud(x, y, col, dur, delay):
        return ('<g class="drift" style="animation-duration:%ds;animation-delay:%ds" fill="%s">'
                '<rect x="%d" y="%d" width="18" height="6"/><rect x="%d" y="%d" width="34" height="8"/>'
                '<rect x="%d" y="%d" width="10" height="5"/></g>') % (dur, delay, col, x + 8, y, x, y + 5, x + 4, y + 12)

    weather_bits = []
    if phase == "night":
        if kind in ("clear", "cloudy"):
            weather_bits.append('<rect x="24" y="92" width="96" height="20" fill="#182246" opacity=".45"/>')
        if kind == "clear":
            weather_bits.append('<circle cx="100" cy="56" r="9" fill="#f4f1de"/><circle cx="105" cy="53" r="8" fill="%s"/>' % sky)
            for sx, sy in [(34, 50), (58, 72), (84, 92), (110, 70), (46, 100), (96, 44)]:
                weather_bits.append('<rect class="twinkle" x="%d" y="%d" width="2" height="2" fill="#fff" style="animation-delay:-%ds"/>' % (sx, sy, (sx * 7) % 5))
    elif phase == "dawn":
        if kind == "clear":
            weather_bits.append('<rect x="24" y="62" width="96" height="18" fill="#9c6a88"/>')
            weather_bits.append('<rect x="24" y="80" width="96" height="16" fill="#e08e79"/>')
            weather_bits.append('<rect x="24" y="96" width="96" height="16" fill="#f7c588"/>')
            weather_bits.append('<rect x="98" y="48" width="2" height="2" fill="#fff" opacity=".45"/>')
            weather_bits.append('<rect x="110" y="56" width="2" height="2" fill="#fff" opacity=".45"/>')
            weather_bits.append('<circle cx="48" cy="100" r="13" fill="#ffe194" opacity=".35"/><circle cx="48" cy="100" r="9" fill="#ffcf66"/>')
        else:
            weather_bits.append('<rect x="24" y="88" width="96" height="24" fill="#c98f82" opacity=".35"/>')
    elif phase == "day":
        if kind == "clear":
            weather_bits.append('<rect x="24" y="92" width="96" height="20" fill="#a8d5f7" opacity=".45"/>')
            weather_bits.append('<circle cx="100" cy="56" r="12" fill="#ffe885" opacity=".25"/><circle cx="100" cy="56" r="9" fill="#ffd84d"/>')
    else:  # afternoon (15:00-17:59)
        if kind == "clear":
            weather_bits.append('<rect x="24" y="60" width="96" height="18" fill="#b86b64"/>')
            weather_bits.append('<rect x="24" y="78" width="96" height="18" fill="#e38b4f"/>')
            weather_bits.append('<rect x="24" y="96" width="96" height="16" fill="#f5b85b"/>')
            weather_bits.append('<circle cx="96" cy="94" r="13" fill="#ffae42" opacity=".35"/><circle cx="96" cy="94" r="9" fill="#ff7b3b"/>')
        else:
            weather_bits.append('<rect x="24" y="88" width="96" height="24" fill="#d98c5f" opacity=".35"/>')

    if kind in ("cloudy", "rain", "storm", "snow"):
        weather_bits.append(cloud(26, 48, cloud_col, 14, 0))
        weather_bits.append(cloud(74, 66, cloud_col, 18, -6))
    if kind in ("rain", "storm"):
        for i in range(18):
            x = 28 + (i * 5) % 90
            weather_bits.append('<rect class="drop" x="%d" y="40" width="2" height="6" fill="#bcd4f0" style="animation-delay:-%.2fs"/>' % (x, (i * 0.17) % 0.9))
    if kind == "storm":
        weather_bits.append('<polygon class="flash" points="52,52 62,52 56,70 66,70 48,100 54,76 46,76" fill="#ffe86b"/>')
    if kind == "snow":
        for i in range(14):
            x = 28 + (i * 7) % 90
            weather_bits.append('<rect class="flake" x="%d" y="40" width="2" height="2" fill="#fff" style="animation-delay:-%.2fs"/>' % (x, (i * 0.5) % 5))

    # single always-on monitor: centered ASCII Art Banner + scrolling CLI & live commits
    banner_svg = "".join(
        '<text x="142" y="%.1f" font-size="3.6" font-weight="700" fill="%s" xml:space="preserve">%s</text>'
        % (74.0 + i * 4.2, ASCII_BANNER_COLORS[i], escape(row))
        for i, row in enumerate(ASCII_BANNER)
    )

    commit_lines = [trunc(l, 52) for l in lines[:6]] or ["git log --oneline"]
    term_lines = [
        [("#4ade80", "$ "), ("#e2e8f0", "docker ps --format")],
        [("#38bdf8", "repairshop-api "), ("#4ade80", "Up 4h"), ("#64748b", " · "), ("#38bdf8", "postgres:16 "), ("#4ade80", "Up 4h")],
        [("#4ade80", "$ "), ("#e2e8f0", "dotnet test -q")],
        [("#4ade80", "Passed! "), ("#94a3b8", "42/42 (0.8s)")],
        [("#4ade80", "$ "), ("#e2e8f0", "kubectl get pods")],
        [("#cbd5e1", "api-7d9f "), ("#4ade80", "1/1 Running"), ("#64748b", " · "), ("#cbd5e1", "worker-2a "), ("#4ade80", "1/1 Running")],
        [("#4ade80", "$ "), ("#e2e8f0", "git log --oneline -n %d" % len(commit_lines))],
    ]
    for c_line in commit_lines:
        term_lines.append([("#facc15", "* "), ("#4ade80", c_line)])

    lh = 7
    total = lh * len(term_lines)

    def render_term_block(offset_y):
        parts = []
        for idx, spans in enumerate(term_lines):
            tspans = "".join('<tspan fill="%s">%s</tspan>' % (col, escape(txt)) for col, txt in spans)
            parts.append('<text x="2" y="%d">%s</text>' % (offset_y + lh * (idx + 1), tspans))
        return "".join(parts)

    term_a = render_term_block(0)
    term_b = render_term_block(total)

    # books (one per language)
    books = []
    bx = 346
    heights = [34, 28, 36, 30, 33, 27, 35, 29]
    for i, lang in enumerate(langs[:8]):
        h = heights[i % len(heights)]
        col = lang_color(lang)
        books.append('<rect x="%d" y="%d" width="9" height="%d" fill="%s"/><rect x="%d" y="%d" width="9" height="2" fill="#ffffff" opacity=".35"/>' % (bx, 82 - h, h, col, bx, 82 - h + 4))
        bx += 11

    # near-real-time clock (UTC+7)
    hour_deg = (now.hour % 12) * 30 + now.minute * 0.5 + now.second / 120.0
    min_deg = now.minute * 6 + now.second * 0.1
    sec_deg = now.second * 6
    clock_ticks = [
        '<rect x="397" y="29" width="2" height="2" fill="#2a2f3b"/>',
        '<rect x="407" y="39" width="2" height="2" fill="#2a2f3b"/>',
        '<rect x="397" y="49" width="2" height="2" fill="#2a2f3b"/>',
        '<rect x="387" y="39" width="2" height="2" fill="#2a2f3b"/>',
    ]
    for h in (1, 2, 4, 5, 7, 8, 10, 11):
        ang = math.radians(h * 30)
        tx = round(398 + 9.5 * math.sin(ang))
        ty = round(40 - 9.5 * math.cos(ang))
        clock_ticks.append('<rect x="%d" y="%d" width="1" height="1" fill="#7c7a70"/>' % (tx, ty))

    place = "%s · %s ICT · %d°C · %s" % (LOCATION, now.strftime("%H:%M"), temp, kind)

    is_morning = 6 <= now.hour < 12
    if is_morning:
        cat_svg = (
            '<g transform="translate(402,0)"><g class="cat-patrol"><g class="cat-flip">'
            '<g class="paw-b"><rect x="-5" y="210" width="4" height="8" fill="#c87b30"/><rect x="-6" y="216" width="5" height="2" fill="#e6be8a"/>'
            '<rect x="4" y="210" width="4" height="8" fill="#c87b30"/><rect x="3" y="216" width="5" height="2" fill="#e6be8a"/></g>'
            '<g class="cat-body">'
            '<g transform="translate(15,200)"><g class="tail-up"><rect x="0" y="-2" width="12" height="3" fill="#e0913f"/><rect x="9" y="-6" width="3" height="5" fill="#e0913f"/></g></g>'
            '<rect x="-12" y="197" width="27" height="13" fill="#e0913f"/><rect x="-4" y="197" width="3" height="11" fill="#b8702b"/><rect x="2" y="197" width="3" height="11" fill="#b8702b"/><rect x="8" y="197" width="3" height="11" fill="#b8702b"/>'
            '<rect x="-8" y="208" width="19" height="2" fill="#f3b668"/>'
            '<rect x="-22" y="190" width="16" height="14" fill="#e0913f"/><rect x="-21" y="186" width="4" height="4" fill="#e0913f"/><rect x="-11" y="186" width="4" height="4" fill="#e0913f"/>'
            '<rect x="-20" y="187" width="2" height="2" fill="#f2a6a6"/><rect x="-10" y="187" width="2" height="2" fill="#f2a6a6"/>'
            '<rect class="cat-eye" x="-20" y="195" width="3" height="3" fill="#1d1d1d"/><rect class="cat-eye" x="-13" y="195" width="3" height="3" fill="#1d1d1d"/>'
            '<rect x="-19" y="195" width="1" height="1" fill="#ffffff"/><rect x="-12" y="195" width="1" height="1" fill="#ffffff"/>'
            '<rect x="-18" y="199" width="2" height="2" fill="#f2a6a6"/>'
            '</g>'
            '<g class="paw-a"><rect x="-10" y="210" width="4" height="8" fill="#e0913f"/><rect x="-11" y="216" width="5" height="2" fill="#f5d3a1"/>'
            '<rect x="9" y="210" width="4" height="8" fill="#e0913f"/><rect x="8" y="216" width="5" height="2" fill="#f5d3a1"/></g>'
            '</g></g></g>'
        )
        cat_desc = "a morning tabby cat walking back and forth across the floor"
    else:
        cat_svg = (
            '<rect class="tail" x="364" y="205" width="16" height="4" fill="#e0913f"/>'
            '<rect x="376" y="198" width="46" height="15" fill="#e0913f"/><rect x="384" y="198" width="4" height="15" fill="#b8702b"/><rect x="394" y="198" width="4" height="15" fill="#b8702b"/><rect x="404" y="198" width="4" height="15" fill="#b8702b"/>'
            '<rect x="416" y="191" width="18" height="16" fill="#e0913f"/>'
            '<rect x="416" y="187" width="4" height="5" fill="#e0913f"/><rect x="430" y="187" width="4" height="5" fill="#e0913f"/>'
            '<rect x="420" y="198" width="4" height="1" fill="#1d1d1d"/><rect x="428" y="198" width="4" height="1" fill="#1d1d1d"/><rect x="425" y="201" width="2" height="2" fill="#f2a6a6"/>'
            '<text class="zz" x="440" y="184" font-size="11" font-weight="700" fill="#aab3d0">Z</text>'
            '<text class="zz" x="450" y="172" font-size="8" font-weight="700" fill="#aab3d0" style="animation-delay:-2s">z</text>'
        )
        cat_desc = "a sleeping cat"

    aria_label = (
        "Animated pixel room: %s weather window, ENGLISH IS KEY TO SUCCESS sign, near-real-time clock, "
        "always-on Linux terminal with ThanhQuy-coder ASCII art banner, CLI and commits, a bookshelf with one book per language and %s"
    ) % (phase, cat_desc)

    css = """
    text{font-family:%s}
    .scroll{animation:scroll %ds linear infinite}
    @keyframes scroll{from{transform:translateY(0)}to{transform:translateY(-%dpx)}}
    .cursor{animation:blink 1s steps(1) infinite}
    @keyframes blink{0%%,49%%{opacity:1}50%%,100%%{opacity:0}}
    .clk-h{animation:spin 43200s linear infinite}
    .clk-m{animation:spin 3600s linear infinite}
    .clk-s{animation:spin 60s steps(60) infinite}
    @keyframes spin{from{transform:rotate(0deg)}to{transform:rotate(360deg)}}
    .drop{animation:fall .9s linear infinite}
    @keyframes fall{from{transform:translateY(0)}to{transform:translateY(76px)}}
    .flake{animation:snow 5s linear infinite}
    @keyframes snow{from{transform:translate(0,0)}to{transform:translate(8px,76px)}}
    .drift{animation:drift 14s ease-in-out infinite alternate}
    @keyframes drift{from{transform:translateX(-6px)}to{transform:translateX(22px)}}
    .twinkle{animation:tw 3s ease-in-out infinite}
    @keyframes tw{0%%,100%%{opacity:1}50%%{opacity:.2}}
    .flash{animation:fl 5s steps(1) infinite;opacity:0}
    @keyframes fl{0%%,88%%{opacity:0}90%%{opacity:1}92%%{opacity:0}94%%{opacity:1}96%%,100%%{opacity:0}}
    .tail{transform-box:fill-box;transform-origin:100%% 50%%;animation:tail 2.4s ease-in-out infinite alternate}
    @keyframes tail{from{transform:rotate(0deg)}to{transform:rotate(-22deg)}}
    .zz{animation:zz 4s ease-in infinite;opacity:0}
    @keyframes zz{0%%{opacity:0;transform:translate(0,0)}15%%{opacity:1}100%%{opacity:0;transform:translate(8px,-18px)}}
    .cat-patrol{animation:patrol 24s linear infinite}
    @keyframes patrol{0%%{transform:translateX(0)}46%%,50%%{transform:translateX(-320px)}96%%,100%%{transform:translateX(0)}}
    .cat-flip{animation:flip 24s steps(1) infinite}
    @keyframes flip{0%%{transform:scaleX(1)}50%%{transform:scaleX(-1)}100%%{transform:scaleX(1)}}
    .cat-body{animation:bob .55s ease-in-out infinite}
    @keyframes bob{0%%,100%%{transform:translateY(0)}50%%{transform:translateY(-1px)}}
    .paw-a{animation:stepA .55s ease-in-out infinite}
    .paw-b{animation:stepB .55s ease-in-out infinite}
    @keyframes stepA{0%%,100%%{transform:translate(0,0)}50%%{transform:translate(-2px,-2px)}}
    @keyframes stepB{0%%,100%%{transform:translate(-2px,-2px)}50%%{transform:translate(0,0)}}
    .tail-up{animation:tailUp 1.8s ease-in-out infinite alternate}
    @keyframes tailUp{from{transform:rotate(-8deg)}to{transform:rotate(12deg)}}
    .cat-eye{transform-box:fill-box;transform-origin:center;animation:eyeBlink 4.5s ease-in-out infinite}
    @keyframes eyeBlink{0%%,92%%,100%%{transform:scaleY(1)}96%%{transform:scaleY(.15)}}
    .steam{animation:steam 3s ease-in infinite;opacity:0}
    @keyframes steam{0%%{opacity:0;transform:translateY(0)}30%%{opacity:.7}100%%{opacity:0;transform:translateY(-10px)}}
    @media (prefers-reduced-motion:reduce){*{animation:none!important}}
    """ % (FONT, max(total // 4, 14), total)

    glow = '<polygon points="98,112 120,112 152,144 88,144" fill="#ffd966" opacity="%s"/>' % lamp_opacity

    return """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 480 240" width="830" height="415" role="img" aria-label="%s" shape-rendering="crispEdges">
<defs>
<clipPath id="win"><rect x="24" y="40" width="96" height="72"/></clipPath>
<clipPath id="mon"><rect x="134" y="69" width="184" height="57"/></clipPath>
<clipPath id="scr"><rect x="135" y="95" width="182" height="23"/></clipPath>
<clipPath id="round"><rect width="480" height="240" rx="10"/></clipPath>
<style>%s</style>
</defs>
<g clip-path="url(#round)">
<rect width="480" height="240" fill="%s"/>
<rect y="0" width="480" height="6" fill="#000" opacity=".15"/>
<rect y="186" width="480" height="4" fill="#3b2616"/>
<rect y="190" width="480" height="50" fill="#5b3a24"/>
<rect y="202" width="480" height="2" fill="#4a2e1c"/><rect y="214" width="480" height="2" fill="#4a2e1c"/><rect y="226" width="480" height="2" fill="#4a2e1c"/>
<rect x="90" y="190" width="2" height="12" fill="#4a2e1c"/><rect x="250" y="202" width="2" height="12" fill="#4a2e1c"/><rect x="170" y="214" width="2" height="12" fill="#4a2e1c"/><rect x="380" y="190" width="2" height="12" fill="#4a2e1c"/><rect x="330" y="214" width="2" height="12" fill="#4a2e1c"/>

<!-- window -->
<rect x="18" y="34" width="108" height="84" fill="#3b4260"/>
<rect x="24" y="40" width="96" height="72" fill="%s"/>
<g clip-path="url(#win)">%s</g>
<rect x="70" y="40" width="4" height="72" fill="#3b4260"/>
<rect x="28" y="44" width="4" height="22" fill="#ffffff" opacity=".12"/><rect x="78" y="44" width="4" height="22" fill="#ffffff" opacity=".12"/>
<rect x="12" y="118" width="120" height="6" fill="#5b4630"/><rect x="12" y="118" width="120" height="2" fill="#7a5d3c"/>

<!-- banner sign -->
<rect x="136" y="20" width="234" height="26" fill="#2a2f3b"/>
<rect x="139" y="23" width="228" height="20" fill="#f3ecd2"/>
<rect x="141" y="25" width="2" height="2" fill="#c2b799"/><rect x="363" y="25" width="2" height="2" fill="#c2b799"/>
<rect x="141" y="39" width="2" height="2" fill="#c2b799"/><rect x="363" y="39" width="2" height="2" fill="#c2b799"/>
<text x="253" y="37" font-size="10.5" font-weight="700" letter-spacing="0.8" text-anchor="middle" fill="#1d1d1d">%s</text>

<!-- clock -->
<circle cx="398" cy="40" r="15" fill="#2a2f3b"/><circle cx="398" cy="40" r="12" fill="#ece6d4"/>
%s
<g transform="translate(398,40)">
<g transform="rotate(%.1f)"><g class="clk-h"><line x1="0" y1="1.5" x2="0" y2="-7.5" stroke="#1d1d1d" stroke-width="2" stroke-linecap="round"/></g></g>
<g transform="rotate(%.1f)"><g class="clk-m"><line x1="0" y1="2" x2="0" y2="-10" stroke="#2a2f3b" stroke-width="1.4" stroke-linecap="round"/></g></g>
<g transform="rotate(%.1f)"><g class="clk-s"><line x1="0" y1="2.5" x2="0" y2="-10.5" stroke="#c0392b" stroke-width="0.9"/></g></g>
<circle cx="0" cy="0" r="1.4" fill="#c0392b"/>
</g>

<!-- bookshelf -->
%s
<rect x="340" y="82" width="116" height="5" fill="#7a4f27"/><rect x="340" y="82" width="116" height="2" fill="#97663a"/>
<rect x="340" y="124" width="116" height="5" fill="#7a4f27"/><rect x="340" y="124" width="116" height="2" fill="#97663a"/>
<rect x="436" y="108" width="14" height="16" fill="#3b4260"/><rect x="438" y="104" width="10" height="4" fill="#4a5578"/>

<!-- chair -->
<rect x="211" y="118" width="30" height="44" fill="#232733"/><rect x="209" y="164" width="34" height="7" fill="#2f3441"/>
<rect x="224" y="171" width="4" height="15" fill="#1c1f28"/><rect x="212" y="186" width="28" height="3" fill="#1c1f28"/>

<!-- lamp glow + lamp -->
%s
<rect x="100" y="140" width="16" height="4" fill="#2a2f3b"/><rect x="107" y="112" width="3" height="28" fill="#2a2f3b"/>
<polygon points="96,100 122,100 116,112 102,112" fill="#f2c94c"/><rect x="96" y="98" width="26" height="3" fill="#d9a92a"/>

<!-- single always-on Linux terminal monitor -->
<rect x="128" y="58" width="196" height="74" fill="#2a2f3b"/>
<rect x="133" y="63" width="186" height="64" fill="#0b101b"/>
<rect x="133" y="63" width="186" height="6" fill="#1a2234"/>
<rect x="136" y="65" width="2" height="2" fill="#ff5f56"/><rect x="140" y="65" width="2" height="2" fill="#ffbd2e"/><rect x="144" y="65" width="2" height="2" fill="#27c93f"/>
<text x="315" y="67.8" font-size="4.2" text-anchor="end" fill="#8b9bb4">quy@linux:~</text>
<g clip-path="url(#mon)">%s<rect x="135" y="94" width="182" height="1" fill="#1e293b"/>
<g clip-path="url(#scr)"><g class="scroll" font-size="4.8" transform="translate(135,95)">%s%s</g></g>
</g>
<rect x="133" y="118" width="186" height="9" fill="#0b101b"/>
<rect x="133" y="118" width="186" height="1" fill="#1a2234"/>
<text x="137" y="124.8" font-size="4.6"><tspan fill="#38bdf8">quy@linux</tspan><tspan fill="#94a3b8">:~$</tspan></text>
<rect class="cursor" x="173" y="120.5" width="3.5" height="4.8" fill="#4ade80"/>
<text x="315" y="124.8" font-size="4.2" text-anchor="end" fill="#4ade80">[ONLINE]</text>
<rect x="133" y="63" width="186" height="64" fill="#38bdf8" opacity=".04"/>
<rect x="315" y="129" width="3" height="2" fill="#4ade80"/>
<rect x="218" y="132" width="16" height="9" fill="#2a2f3b"/><rect x="200" y="140" width="52" height="4" fill="#2a2f3b"/>

<!-- desk -->
<rect x="96" y="144" width="252" height="9" fill="#8b5a2b"/><rect x="96" y="144" width="252" height="2" fill="#a8703a"/>
<rect x="104" y="153" width="6" height="37" fill="#6e4522"/><rect x="334" y="153" width="6" height="37" fill="#6e4522"/>
<rect x="290" y="153" width="40" height="24" fill="#6e4522"/><rect x="306" y="163" width="8" height="3" fill="#d9b36c"/>
<rect x="196" y="141" width="54" height="3" fill="#3a4152"/><rect x="198" y="141" width="50" height="1" fill="#525c73"/>
<rect x="256" y="141" width="8" height="3" fill="#4a5368"/>
<rect x="330" y="134" width="10" height="10" fill="#e8e0d0"/><rect x="340" y="137" width="3" height="5" fill="#e8e0d0"/>
<rect class="steam" x="332" y="128" width="2" height="4" fill="#ffffff"/><rect class="steam" x="336" y="128" width="2" height="4" fill="#ffffff" style="animation-delay:-1.4s"/>

<!-- plant -->
<rect x="46" y="132" width="3" height="30" fill="#2f8f46"/>
<rect x="37" y="138" width="10" height="5" fill="#3fb55a"/><rect x="49" y="130" width="12" height="5" fill="#3fb55a"/>
<rect x="39" y="150" width="8" height="5" fill="#2f8f46"/><rect x="49" y="146" width="12" height="5" fill="#2f8f46"/>
<rect x="34" y="160" width="28" height="5" fill="#c96a40"/><rect x="36" y="165" width="24" height="21" fill="#b5532f"/>

<!-- cat -->
%s

<text x="470" y="233" font-size="6" text-anchor="end" fill="#8d97b8" opacity=".8">%s</text>
</g>
</svg>
""" % (escape(aria_label), css, wall, sky, "".join(weather_bits), escape(BANNER_NAME),
       "".join(clock_ticks), hour_deg, min_deg, sec_deg,
       "".join(books), glow, banner_svg, term_a, term_b, cat_svg, escape(place))


def card_open(w, h, extra=""):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" role="img">'
            '<style>text{font-family:%s}%s</style>\n'
            '<rect x=".5" y=".5" width="%d" height="%d" rx="8" fill="#0d1420" stroke="#1f2c40"/>\n') % (w, h, w, h, FONT, extra, w - 1, h - 1)


def about_card(data, working_on, avatar_b64):
    meta = "%s · %d followers · %d repositories · ★ %d stars" % (LOCATION, data["followers"], data["repos"], data["stars"])
    bio = BIO + (" Working on %s right now." % working_on if working_on else "")
    lines = textwrap.wrap(bio, 92)[:2]
    bio_svg = "".join('<text x="24" y="%d" font-size="11" fill="#aab4c8">%s</text>' % (74 + i * 15, escape(l)) for i, l in enumerate(lines))
    if avatar_b64:
        avatar = '<image href="data:image/png;base64,%s" x="728" y="20" width="80" height="80" preserveAspectRatio="xMidYMid slice" style="image-rendering:pixelated"/>' % avatar_b64
    else:
        avatar = identicon(USER, 728, 20, 10)
    return (card_open(830, 120) +
            '<text x="24" y="26" font-size="10" letter-spacing="2" fill="#3fb950">&gt; ABOUT</text>\n'
            '<text x="24" y="56" font-size="22" font-weight="700" fill="#f0f6fc">%s</text>\n%s\n'
            '<text x="24" y="%d" font-size="10" fill="#6b7890">%s</text>\n'
            '<rect x="725" y="17" width="86" height="86" fill="none" stroke="#d0d7de" stroke-width="2"/>\n%s\n</svg>\n'
            ) % (escape(DISPLAY_NAME), bio_svg, 74 + len(lines) * 15 + 8, escape(meta), avatar)


def stats_card(data, best):
    items = [(str(data["commits"]), "COMMITS"), (str(data["prs"]), "PULL REQS"), (str(data["stars"]), "STARS"), ("%dD" % best, "BEST STREAK")]
    svg = card_open(830, 70)
    for i, (num, label) in enumerate(items):
        x = 32 + i * 200
        svg += '<text x="%d" y="38" font-size="28" font-weight="700" fill="#f0f6fc">%s</text>\n<text x="%d" y="56" font-size="9" letter-spacing="1.5" fill="#6b7890">%s</text>\n' % (x, escape(num), x, label)
        if i:
            svg += '<rect x="%d" y="14" width="1" height="42" fill="#1f2c40"/>\n' % (x - 16)
    return svg + "</svg>\n"


def section_header(label):
    w = 14 + len(label) * 14
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 830 30" width="830" height="30" role="img" aria-label="%s">'
            '<style>text{font-family:%s}</style>'
            '<text x="4" y="21" font-size="14" letter-spacing="3" fill="#3fb950">&gt; %s</text>'
            '<line x1="%d" y1="16" x2="826" y2="16" stroke="#2a3a52" stroke-width="1" stroke-dasharray="2 4"/></svg>\n'
            ) % (escape(label), FONT, escape(label), w + 40)


def identicon(name, x, y, cell):
    h = hashlib.sha256(name.encode()).digest()
    hue = h[0] / 255
    bg = hex_from_hls(hue, 0.18, 0.5)
    c1 = hex_from_hls(hue, 0.58, 0.7)
    c2 = hex_from_hls((hue + 0.08) % 1, 0.42, 0.7)
    out = '<rect x="%d" y="%d" width="%d" height="%d" fill="%s"/>' % (x, y, cell * 8, cell * 8, bg)
    for r in range(8):
        for c in range(4):
            bit = (h[1 + r] >> c) & 1
            if bit:
                col = c1 if (h[9 + r] >> c) & 1 else c2
                for cx in (c, 7 - c):
                    out += '<rect x="%d" y="%d" width="%d" height="%d" fill="%s"/>' % (x + cx * cell, y + r * cell, cell, cell, col)
    return '<g shape-rendering="crispEdges">%s</g>' % out


def project_card(p):
    desc = textwrap.wrap(p["desc"], 50)
    if len(desc) > 3:
        desc = desc[:3]
        desc[-1] = trunc(desc[-1] + " …", 50)
    desc_svg = "".join('<text x="92" y="%d" font-size="9" fill="#8b96a9">%s</text>' % (44 + i * 12, escape(l)) for i, l in enumerate(desc))
    svg = card_open(410, 96)
    svg += identicon(p["name"], 14, 16, 8) + "\n"
    svg += '<text x="92" y="28" font-size="12" font-weight="700" fill="#f0f6fc">%s</text>\n%s\n' % (escape(trunc(p["name"], 30)), desc_svg)
    svg += '<text x="92" y="86" font-size="9" fill="#e3b341">★ %d</text>\n' % p["stars"]
    if p["lang"]:
        svg += ('<rect x="%d" y="78" width="8" height="8" fill="%s"/><text x="394" y="86" font-size="9" text-anchor="end" fill="#8b96a9">%s</text>\n'
                % (394 - 8 - 6 - int(len(p["lang"]) * 5.4), lang_color(p["lang"]), escape(p["lang"])))
    return svg + "</svg>\n"


def activity_card(weeks, cur, best, total):
    levels = ["#131c2b", "#0e4429", "#006d32", "#26a641", "#39d353"]
    mx = max([c for w in weeks for _, c in w] + [1])

    def lvl(c):
        if c <= 0:
            return 0
        return min(4, 1 + int(3 * (c - 1) / max(mx - 1, 1) + 0.0001) if mx > 1 else 1)

    weeks = weeks[-52:]
    svg = card_open(830, 134)
    svg += '<text x="24" y="26" font-size="10" letter-spacing="2" fill="#3fb950">&gt; ACTIVITY</text>\n'
    for wi, w in enumerate(weeks):
        for wd, c in w:
            svg += '<rect x="%d" y="%d" width="8" height="8" fill="%s"/>' % (24 + wi * 10, 40 + wd * 11, levels[lvl(c)])
    svg += "\n"
    blocks = [("CURRENT STREAK", "%d days" % cur), ("BEST STREAK", "%d days" % best), ("THIS YEAR", str(total))]
    for i, (lab, val) in enumerate(blocks):
        y = 48 + i * 32
        svg += '<text x="640" y="%d" font-size="8" letter-spacing="1.5" fill="#6b7890">%s</text><text x="640" y="%d" font-size="15" font-weight="700" fill="#f0f6fc">%s</text>\n' % (y, lab, y + 15, escape(val))
    return svg + "</svg>\n"


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Generate pixel-style GitHub profile SVG assets.")
    parser.add_argument("--offline", action="store_true", help="Use sample data without network calls.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--room-only", action="store_true", help="Only generate pixel-room.svg.")
    mode.add_argument("--cards-only", action="store_true", help="Only generate profile/project/stats/activity cards (skip pixel-room.svg).")
    parser.add_argument("--hour", type=int, choices=range(24), metavar="0-23", help="Override UTC+7 hour.")
    parser.add_argument("--minute", type=int, choices=range(60), metavar="0-59", help="Override UTC+7 minute.")
    parser.add_argument("--out", type=Path, default=OUT, help="Override output directory.")
    return parser.parse_args(argv)


# ------------------------------------------------------------------ main
def main():
    load_dotenv()
    args = parse_args()
    offline = args.offline
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    now = datetime.now(TZ)
    if args.hour is not None:
        now = now.replace(hour=args.hour)
    if args.minute is not None:
        now = now.replace(minute=args.minute)

    data = sample_data()
    if not offline:
        try:
            data = load_github(token)
        except Exception as exc:
            if args.cards_only:
                print("error: GitHub stats unavailable, aborting --cards-only to protect live cards:", exc)
                sys.exit(1)
            print("warn: GitHub stats unavailable, using sample data:", exc)
    weather = ("clear", 6 <= now.hour < 18, 30)
    if not offline and not args.cards_only:
        try:
            weather = load_weather()
        except Exception as exc:
            print("warn: weather unavailable:", exc)
    projects = load_projects(token, offline)

    commits = sorted((c for p in projects for c in [(d, "%s: %s" % (p["name"], m)) for d, m in p["commits"]]), reverse=True)
    lines = [m for _, m in commits[:10]]
    if not lines:
        lines = ["RepairShop: feat: add warranty lookup", "RepairShop: fix: ticket status filter",
                 "SAP: feat: vault auto-lock timer", "SAP: docs: update README", "PPE.LandingPage: fix: hotline number",
                 "my-portfolio: feat: case study page", "RepairShop: refactor: service layer", "SAP: test: crypto round-trip"]

    if not args.cards_only:
        write("pixel-room.svg", pixel_room(weather, lines, data["langs"], now), args.out)
    if args.room_only:
        return

    working_on = lines[0].split(":")[0] if lines and ":" in lines[0] else None

    avatar_b64 = None
    if not offline and data.get("avatar_url"):
        try:
            url = data["avatar_url"] + ("&" if "?" in data["avatar_url"] else "?") + "s=24"
            avatar_b64 = base64.b64encode(http(url, raw=True)).decode()
        except Exception as exc:
            print("warn: avatar unavailable:", exc)

    cur, best, total = streaks(data["weeks"])

    write("about.svg", about_card(data, working_on, avatar_b64), args.out)
    write("stats.svg", stats_card(data, best), args.out)
    write("section-projects.svg", section_header("PROJECTS"), args.out)
    for p in projects:
        write("project-%s.svg" % p["name"].lower().replace(".", "-"), project_card(p), args.out)
    write("activity.svg", activity_card(data["weeks"], cur, best, total), args.out)


if __name__ == "__main__":
    main()
