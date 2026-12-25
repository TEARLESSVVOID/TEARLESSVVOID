#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Profile auto-maintenance (called daily by GitHub Actions, also runnable locally):
  1. Pick today's festival theme (lunar + solar calendar) — all copy in English
  2. Fetch GitHub repos / activity / profile, write README marker sections
  3. Generate theme-colored SVG assets with content-hashed filenames
     (headers, repo cards, activity rows) so GitHub image cache never freezes old colors
  4. Emit docs/festival.json, docs/theme.css and docs/github.json for GitHub Pages
"""
import datetime as dt
import hashlib
import json
import math
import os
import re
import urllib.request
from urllib.parse import quote

from lunardate import LunarDate

OWNER = "TEARLESSVVOID"
SITE_URL = "https://tearlessvvoid.github.io/TEARLESSVVOID/"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
README_PATH = os.path.join(ROOT, "README.md")
FESTIVAL_JSON_PATH = os.path.join(ROOT, "docs", "festival.json")
THEME_CSS_PATH = os.path.join(ROOT, "docs", "theme.css")
GITHUB_JSON_PATH = os.path.join(ROOT, "docs", "github.json")
HEADERS_DIR = os.path.join(ROOT, "assets", "headers")
MOTIF_DIR = os.path.join(ROOT, "assets", "festival")
CARDS_DIR = os.path.join(ROOT, "assets", "cards")

TZ_BJ = dt.timezone(dt.timedelta(hours=8))
TODAY = dt.datetime.now(TZ_BJ).date()

# --------------------------------------------------------------- Festival themes
THEMES = {
    "default":   {"name": "Void Wanderer", "tagline": "Building star maps out of the void with AI",
                  "detail": "On ordinary days the star map keeps unfolding — hand each idea to AI and watch it light up in the dark.",
                  "accent": "#8b7cf6", "gradient": "0:0f0c29,50:302b63,100:24243e"},
    "chunjie":   {"name": "Lunar New Year", "tagline": "A new year unfolds, may everything go your way",
                  "detail": "Fresh start, all things renewed. May every idea take root and bloom this year.",
                  "accent": "#e63946", "gradient": "0:c1121f,100:f8b500"},
    "chuxi":     {"name": "Lunar New Year's Eve", "tagline": "Lights warm, old and new meet",
                  "detail": "The last night of the year glows warmest. May families reunite and the new year outshine the old.",
                  "accent": "#f4a261", "gradient": "0:9d0208,100:d62828"},
    "yuanxiao":  {"name": "Lantern Festival", "tagline": "Lanterns and moonlight, full and bright",
                  "detail": "The fifteenth night of the first lunar month. May everything from here on be whole and bright.",
                  "accent": "#ff8c42", "gradient": "0:ff6b35,100:f7c548"},
    "qingren":   {"name": "Valentine's Day", "tagline": "Code and romance both deserve devotion",
                  "detail": "To love and be loved is a kind of luck. Share a little romance with your code today.",
                  "accent": "#ff70a6", "gradient": "0:ff70a6,100:ffaf7b"},
    "qingming":  {"name": "Qingming Festival", "tagline": "Clear skies, gentle breeze, quiet remembrance",
                  "detail": "The air is clear and all things shine. May those we miss be well.",
                  "accent": "#74a57f", "gradient": "0:134e5e,100:71b280"},
    "laodong":   {"name": "Labor Day", "tagline": "Hard work shines, rest feels best",
                  "detail": "Every great piece of work begins with unglamorous effort. Take a well-earned rest today.",
                  "accent": "#f77f00", "gradient": "0:f77f00,100:fcbf49"},
    "ertong":    {"name": "Children's Day", "tagline": "Stay curious, stay young",
                  "detail": "Keeping a child's heart is something to be proud of. May we always stay curious.",
                  "accent": "#ff6b9d", "gradient": "0:ff9a9e,100:fad0c4"},
    "duanwu":    {"name": "Dragon Boat Festival", "tagline": "Zongzi in the air, dragon boats on the river",
                  "detail": "A midsummer festival of mugwort and rice dumplings. May health and good fortune stay with you.",
                  "accent": "#2a9d8f", "gradient": "0:1d976c,100:93f9b9"},
    "qixi":      {"name": "Qixi Festival", "tagline": "The Milky Way bears witness to every wish",
                  "detail": "Across the silver river, may every pair of lovers find each other.",
                  "accent": "#c77dff", "gradient": "0:654ea3,100:eaafc8"},
    "zhongqiu":  {"name": "Mid-Autumn Festival", "tagline": "Bright moon above, one sky for all",
                  "detail": "The moon rises over the sea, shared from every shore. May reunion find you.",
                  "accent": "#ffd166", "gradient": "0:141e30,100:243b55"},
    "chongyang": {"name": "Double Ninth Festival", "tagline": "Climb high, look far, autumn in full glow",
                  "detail": "Cornel sprigs and distant hills. May the years be long and kind.",
                  "accent": "#e9c46a", "gradient": "0:b79891,100:94716b"},
    "guoqing":   {"name": "National Day", "tagline": "Vast land, peaceful nation",
                  "detail": "Celebrating with the nation, shining with the moon. May all be well.",
                  "accent": "#e63946", "gradient": "0:d31027,100:ea384d"},
    "wansheng":  {"name": "Halloween", "tagline": "Trick or treat",
                  "detail": "The jack-o'-lanterns are lit — tonight everything odd and adorable is allowed out.",
                  "accent": "#ff7518", "gradient": "0:2b0f3a,100:ff7518"},
    "shengdan":  {"name": "Christmas", "tagline": "Merry Christmas · peace and joy",
                  "detail": "Jingle bells and surprises in stockings. May peace and joy be with you.",
                  "accent": "#c1121f", "gradient": "0:c1121f,100:2a9d8f"},
    "kuannian":  {"name": "New Year's Eve", "tagline": "The old year closes, all things renew",
                  "detail": "Tonight's midnight bell is the finale of one year and the prelude of the next.",
                  "accent": "#ffd166", "gradient": "0:fc466b,100:3f5efb"},
    "yuandan":   {"name": "New Year's Day", "tagline": "First dawn, first page",
                  "detail": "The old page turns, a new chapter opens. May this year's effort become next year's surprise.",
                  "accent": "#4cc9f0", "gradient": "0:0093e9,100:80d0c7"},
}

# Festival → ambient effect (shared by README motif SVG and site canvas particles)
EFFECT_BY_KEY = {
    "default": "star",
    "chunjie": "lantern", "chuxi": "lantern", "yuanxiao": "lantern",
    "qingren": "petal", "qixi": "petal",
    "qingming": "leaf", "duanwu": "leaf", "chongyang": "leaf",
    "laodong": "ember", "wansheng": "ember",
    "kuannian": "firework", "yuandan": "firework", "guoqing": "firework",
    "zhongqiu": "moon",
    "ertong": "bubble",
    "shengdan": "snow",
}
MOTIF_EFFECTS = ("star", "snow", "lantern", "petal", "leaf", "firework", "moon", "ember", "bubble")


def effect_of(key: str) -> str:
    return EFFECT_BY_KEY.get(key, "star")

# --------------------------------------------------------------- Festival detection

LUNAR_KEYS = {"chuxi", "chunjie", "yuanxiao", "duanwu", "qixi", "zhongqiu", "chongyang"}
MONTHS_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def qingming_date(year: int) -> dt.date:
    y = year % 100
    day = int(y * 0.2422 + 4.81) - y // 4
    return dt.date(year, 4, day)


def lunar_ymd(d: dt.date) -> tuple[int, int]:
    ld = LunarDate.from_solar_date(d.year, d.month, d.day)
    return ld.month, ld.day


def is_chuxi(d: dt.date) -> bool:
    n = d + dt.timedelta(days=1)
    ln = LunarDate.from_solar_date(n.year, n.month, n.day)
    return (ln.month, ln.day) == (1, 1)


def detect_festival(d: dt.date) -> str:
    lm, lday = lunar_ymd(d)
    if is_chuxi(d):
        return "chuxi"
    lunar_map = {(1, 1): "chunjie", (1, 15): "yuanxiao", (5, 5): "duanwu",
                 (7, 7): "qixi", (8, 15): "zhongqiu", (9, 9): "chongyang"}
    if (lm, lday) in lunar_map:
        return lunar_map[(lm, lday)]
    solar_map = {(1, 1): "yuandan", (2, 14): "qingren", (5, 1): "laodong",
                 (6, 1): "ertong", (10, 1): "guoqing", (10, 31): "wansheng",
                 (12, 31): "kuannian"}
    if (d.month, d.day) in solar_map:
        return solar_map[(d.month, d.day)]
    if (d.month, d.day) in ((12, 24), (12, 25), (12, 26)):
        return "shengdan"
    if d == qingming_date(d.year):
        return "qingming"
    return "default"


def festival_date_label(key: str, d: dt.date) -> str:
    if key == "shengdan":
        return "Dec 24 – 26"
    if key in LUNAR_KEYS:
        lm, lday = lunar_ymd(d)
        return f"Lunar {lm}/{lday}"
    return f"{MONTHS_EN[d.month - 1]} {d.day}"


def next_festival(d: dt.date, current_key: str) -> tuple[str | None, int | None]:
    for i in range(1, 400):
        nd = d + dt.timedelta(days=i)
        key = detect_festival(nd)
        if key != "default" and key != current_key:
            return THEMES[key]["name"], i
    return None, None

# --------------------------------------------------------------- GitHub API & snapshot


def api(url: str):
    headers = {"User-Agent": f"{OWNER}-profile-bot",
               "Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _event_text(e) -> str | None:
    payload = e.get("payload", {})
    action = payload.get("action")
    kind = e.get("type")
    if kind == "PushEvent":
        n = payload.get("size", 1)
        return f"pushed {n} commit{'s' if n != 1 else ''} to"
    if kind == "CreateEvent":
        ref_type = payload.get("ref_type")
        if ref_type == "repository":
            return "created a new repository"
        return f"created {ref_type or 'branch'} {payload.get('ref') or ''} in"
    if kind == "WatchEvent":
        return "starred"
    if kind == "ForkEvent":
        return "forked"
    if kind == "IssuesEvent":
        return "opened an issue on" if action == "opened" else "updated an issue on"
    if kind == "PullRequestEvent":
        return "opened a pull request on" if action == "opened" else "updated a pull request on"
    if kind == "IssueCommentEvent":
        return "commented on"
    if kind == "ReleaseEvent":
        return "published a release of"
    if kind == "PublicEvent":
        return "open-sourced"
    return None


def _norm_repo(r: dict) -> dict:
    return {
        "name": r["name"],
        "html_url": r.get("html_url") or f"https://github.com/{OWNER}/{r['name']}",
        "description": (r.get("description") or "").strip(),
        "language": r.get("language") or "",
        "stars": r.get("stargazers_count") or 0,
        "pushed_at": r.get("pushed_at") or "",
    }


def _norm_activity(e: dict) -> dict | None:
    text = _event_text(e)
    if not text:
        return None
    full = e["repo"]["name"]
    when = (dt.datetime.strptime(e["created_at"], "%Y-%m-%dT%H:%M:%SZ")
            .replace(tzinfo=dt.timezone.utc).astimezone(TZ_BJ))
    return {"date": f"{MONTHS_EN[when.month - 1]} {when.day:02d} {when:%H:%M}", "verb": text,
            "repo": full.split("/")[-1], "repo_url": f"https://github.com/{full}"}


def _read_json(path: str):
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return None
    return None


def build_snapshot() -> tuple[dict, bool]:
    prev = _read_json(GITHUB_JSON_PATH) or {"updated_at": "", "profile": {}, "repos": [], "activity": []}
    try:
        user = api(f"https://api.github.com/users/{OWNER}")
        repos_raw = api(f"https://api.github.com/users/{OWNER}/repos?sort=pushed&per_page=100")
        events_raw = api(f"https://api.github.com/users/{OWNER}/events/public?per_page=40")
    except Exception:
        return prev, False

    repos = [_norm_repo(r) for r in repos_raw if r["name"] != OWNER][:12]
    activity = [a for a in (_norm_activity(e) for e in events_raw) if a][:10]
    profile = {
        "public_repos": user.get("public_repos", 0),
        "followers": user.get("followers", 0),
        "following": user.get("following", 0),
        "since": int(user["created_at"][:4]) if user.get("created_at") else None,
    }
    snap = {"updated_at": dt.datetime.now(TZ_BJ).strftime("%Y-%m-%d %H:%M UTC+8"),
            "profile": profile, "repos": repos, "activity": activity}
    return snap, True

# --------------------------------------------------------------- SVG helpers


def _esc(s: str) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _hash(s: str) -> str:
    return hashlib.md5(s.encode("utf-8")).hexdigest()[:8]


def _write_if_changed(path: str, content: str) -> bool:
    old = None
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            old = f.read()
    if content != old:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        return True
    return False


def _badge(label: str, value: str, color: str, logo: str = "") -> str:
    extra = f"&logo={logo}&logoColor=white" if logo else ""
    return (f"https://img.shields.io/badge/{quote(label, safe='')}-"
            f"{quote(value, safe='')}-{color}"
            f"?style=for-the-badge&labelColor=0d1117{extra}")


def _header_svg(text: str, accent: str) -> str:
    underline = min(int(len(text) * 16.5) + 8, 404)
    return f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="420" height="62" viewBox="0 0 420 62" role="img" aria-label="{text}">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="{accent}"/>
      <stop offset="1" stop-color="{accent}" stop-opacity="0.25"/>
    </linearGradient>
  </defs>
  <text x="6" y="38" font-family="Segoe UI,Helvetica,Arial,sans-serif" font-size="27" font-weight="800" letter-spacing="1.5" fill="url(#g)">{text}</text>
  <rect x="7" y="50" width="{underline}" height="2.5" rx="1.25" fill="{accent}" opacity="0.55"/>
</svg>
'''


def write_headers(key: str) -> tuple[dict, bool]:
    """Theme-colored section headings with content-hashed filenames."""
    t = THEMES[key]
    os.makedirs(HEADERS_DIR, exist_ok=True)
    names, keep, changed = {}, set(), False
    for slug, text in (("portal", "STELLAR PORTAL"), ("repos", "RECENTLY UPDATED"),
                       ("activity", "RECENT ACTIVITY")):
        svg = _header_svg(text, t["accent"])
        fname = f"{slug}-{_hash(svg)}.svg"
        keep.add(fname)
        names[slug] = fname
        changed |= _write_if_changed(os.path.join(HEADERS_DIR, fname), svg)
    for f in os.listdir(HEADERS_DIR):
        if f.endswith(".svg") and f not in keep:
            os.remove(os.path.join(HEADERS_DIR, f))
            changed = True
    return names, changed


def _star_path(x: float, y: float, r: float) -> str:
    k = r * 0.28
    return (f"M{x} {y-r}L{x+k} {y-k}L{x+r} {y}L{x+k} {y+k}"
            f"L{x} {y+r}L{x-k} {y+k}L{x-r} {y}L{x-k} {y-k}Z")


MAPLE_PATH = ("M0 -20 L4.5 -11 L12 -15 L8.5 -6 L17 -7 L11.5 -1 L19 4 L8 5.5 "
              "L9 13 L2 8 L0 15 L-2 8 L-9 13 L-8 5.5 L-19 4 L-11.5 -1 L-17 -7 "
              "L-8.5 -6 L-12 -15 L-4.5 -11 Z")
GINKGO_PATH = "M0 8 C -4 1 -14 -3 -17 -12 A 18 18 0 0 1 17 -12 C 14 -3 4 1 0 8 Z"


def _spark4(x: float, y: float, r: float, fill: str, opacity: float = 1.0,
            delay: float = 0) -> str:
    d = (f"M{x:.1f} {y - r:.1f} Q{x + r * 0.16:.1f} {y - r * 0.16:.1f} {x + r:.1f} {y:.1f} "
         f"Q{x + r * 0.16:.1f} {y + r * 0.16:.1f} {x:.1f} {y + r:.1f} "
         f"Q{x - r * 0.16:.1f} {y + r * 0.16:.1f} {x - r:.1f} {y:.1f} "
         f"Q{x - r * 0.16:.1f} {y - r * 0.16:.1f} {x:.1f} {y - r:.1f} Z")
    return (f'<path class="f" style="animation-delay:{delay}s" d="{d}" '
            f'fill="{fill}" opacity="{opacity}"/>')


def _anim_g(transform: str, inner: str, cls: str = "fl", delay: float = 0) -> str:
    return (f'<g transform="{transform}"><g class="{cls}" '
            f'style="animation-delay:{delay}s">{inner}</g></g>')


def _snowflake(x: float, y: float, r: float, opacity: float = 0.92, width: float = 1.6,
               color: str = "#9fd0ff", spin: bool = True) -> str:
    arms = []
    for a in range(0, 360, 60):
        segs = [f'<line x1="0" y1="0" x2="{r:.1f}" y2="0"/>']
        for t, br in ((0.56, 0.38), (0.84, 0.24)):
            bx, bl = r * t, r * br
            for s in (-1, 1):
                segs.append(f'<line x1="{bx:.1f}" y1="0" '
                            f'x2="{bx + bl * 0.5:.1f}" y2="{s * bl * 0.866:.1f}"/>')
        arms.append(f'<g transform="rotate({a})">' + "".join(segs) + "</g>")
    inner = "".join(arms)
    if spin:
        inner = f'<g class="rt">{inner}</g>'
    return (f'<g transform="translate({x} {y})" stroke="{color}" stroke-width="{width}" '
            f'stroke-linecap="round" fill="none" opacity="{opacity}">{inner}</g>')


def _blossom(x: float, y: float, r: float, color: str = "#ff8fab", delay: float = 0) -> str:
    petals = "".join(
        f'<ellipse cx="0" cy="{-r * 0.62:.1f}" rx="{r * 0.42:.1f}" ry="{r * 0.62:.1f}" '
        f'transform="rotate({a})"/>' for a in range(0, 360, 72))
    return (f'<g transform="translate({x} {y})"><g class="f" '
            f'style="animation-delay:{delay}s">'
            f'<g fill="{color}">{petals}</g>'
            f'<circle cx="0" cy="0" r="{r * 0.24:.1f}" fill="#ffd166"/>'
            f'<circle cx="0" cy="0" r="{r * 0.1:.1f}" fill="#fff3c4" opacity="0.8"/></g></g>')


def _lantern(x: float, y: float, s: float, color: str = "#e63946", delay: float = 0) -> str:
    return f'''<g transform="translate({x} {y}) scale({s})">
  <circle cx="0" cy="0" r="36" fill="url(#lglow)"/>
  <line x1="0" y1="-52" x2="0" y2="-22" stroke="#f7c548" stroke-width="1.2" opacity="0.75"/>
  <g class="sw" style="animation-delay:{delay}s">
    <rect x="-9" y="-23" width="18" height="5" rx="2" fill="url(#gold)"/>
    <ellipse cx="0" cy="-2" rx="16" ry="20" fill="url(#lbody)" stroke="{color}" stroke-opacity="0.55"/>
    <ellipse cx="0" cy="-2" rx="9" ry="19" fill="none" stroke="#ffd166" stroke-opacity="0.32" stroke-width="1"/>
    <ellipse cx="0" cy="-2" rx="4" ry="19" fill="none" stroke="#ffd166" stroke-opacity="0.22" stroke-width="1"/>
    <ellipse cx="-5" cy="-11" rx="4" ry="8" fill="#ffffff" opacity="0.22"/>
    <rect x="-9" y="17" width="18" height="5" rx="2" fill="url(#gold)"/>
    <line x1="0" y1="22" x2="0" y2="30" stroke="#f7c548" stroke-width="1.4"/>
    <path d="M-4 30 L0 38 L4 30 Z" fill="#ffd166" opacity="0.9"/>
    <line x1="-2" y1="38" x2="-2" y2="47" stroke="#ffd166" stroke-width="1" opacity="0.8"/>
    <line x1="0" y1="38" x2="0" y2="49" stroke="#ffd166" stroke-width="1" opacity="0.8"/>
    <line x1="2" y1="38" x2="2" y2="47" stroke="#ffd166" stroke-width="1" opacity="0.8"/>
  </g>
</g>'''


def _burst(cx: float, cy: float, rad: float, colors: list) -> str:
    rays, dots = [], []
    for i, a in enumerate(range(0, 360, 18)):
        ar = math.radians(a)
        c = colors[i % len(colors)]
        r1, r2 = rad * 0.24, rad * (0.82 + 0.18 * ((i * 7) % 3) / 2)
        rays.append(
            f'<line class="f" style="animation-delay:{-0.25 * (i % 6):.2f}s" '
            f'x1="{cx + r1 * math.cos(ar):.1f}" y1="{cy + r1 * math.sin(ar):.1f}" '
            f'x2="{cx + r2 * math.cos(ar):.1f}" y2="{cy + r2 * math.sin(ar):.1f}" '
            f'stroke="{c}" stroke-width="1.7" stroke-linecap="round" opacity="0.9"/>')
        r3 = rad * 1.08
        dots.append(f'<circle cx="{cx + r3 * math.cos(ar):.1f}" '
                    f'cy="{cy + r3 * math.sin(ar):.1f}" r="1.5" fill="{c}" opacity="0.85"/>')
    for a in range(9, 360, 36):
        ar = math.radians(a)
        r4 = rad * 0.55
        dots.append(f'<circle cx="{cx + r4 * math.cos(ar):.1f}" '
                    f'cy="{cy + r4 * math.sin(ar):.1f}" r="1.1" fill="#ffffff" opacity="0.6"/>')
    return (f'<circle cx="{cx}" cy="{cy}" r="{rad * 1.5:.0f}" fill="url(#fglow)"/>'
            + "".join(rays) + "".join(dots))


def _bubble(x: float, y: float, r: float, gid: str, delay: float = 0) -> str:
    return f'''<g class="fl" style="animation-delay:{delay}s">
  <circle cx="{x}" cy="{y}" r="{r}" fill="url(#{gid})" stroke="#ffffff" stroke-opacity="0.45" stroke-width="1"/>
  <path d="M{x - r * 0.62:.1f} {y - r * 0.28:.1f} A {r * 0.72:.1f} {r * 0.72:.1f} 0 0 1 {x - r * 0.12:.1f} {y - r * 0.68:.1f}" fill="none" stroke="#ffffff" stroke-opacity="0.85" stroke-width="{max(1.2, r * 0.09):.1f}" stroke-linecap="round"/>
  <circle cx="{x + r * 0.45:.1f}" cy="{y + r * 0.42:.1f}" r="{r * 0.12:.1f}" fill="#ffffff" opacity="0.55"/>
</g>'''


def _motif_svg(effect: str) -> str:
    W, H = 640, 100
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
            '<style>'
            '.f{animation:tw 2.8s ease-in-out infinite alternate}'
            '@keyframes tw{from{opacity:.5}to{opacity:1}}'
            '.sw{transform-box:fill-box;transform-origin:top center;animation:sw 5s ease-in-out infinite alternate}'
            '@keyframes sw{from{transform:rotate(-5deg)}to{transform:rotate(5deg)}}'
            '.fl{animation:fl 6s ease-in-out infinite alternate}'
            '@keyframes fl{from{transform:translateY(3px)}to{transform:translateY(-3px)}}'
            '.rt{transform-box:fill-box;transform-origin:center;animation:rt 22s linear infinite}'
            '@keyframes rt{from{transform:rotate(0)}to{transform:rotate(360deg)}}'
            '</style>')
    defs, body = "", []

    if effect == "snow":
        defs = ('<defs>'
                '<radialGradient id="sglow" cx="50%" cy="40%" r="60%">'
                '<stop offset="0" stop-color="#93c5fd" stop-opacity=".22"/>'
                '<stop offset="1" stop-color="#93c5fd" stop-opacity="0"/></radialGradient>'
                '</defs>')
        body.append(f'<rect x="0" y="0" width="{W}" height="{H}" fill="url(#sglow)"/>')
        body.append('<path d="M0 86 C 90 70 150 92 240 84 C 340 75 400 94 500 86 C 560 81 610 88 640 82 L640 100 L0 100 Z" fill="#bfdbfe" opacity="0.14"/>')
        body.append('<path d="M0 94 C 110 82 190 98 300 92 C 420 86 520 98 640 90 L640 100 L0 100 Z" fill="#bfdbfe" opacity="0.10"/>')
        for x, y, r, o, w, spin in ((108, 44, 20, 0.9, 1.8, True), (318, 32, 14, 0.75, 1.5, True),
                                    (520, 48, 18, 0.85, 1.7, True), (58, 70, 7, 0.6, 1.2, False),
                                    (222, 72, 6, 0.55, 1.1, False), (424, 74, 7, 0.6, 1.2, False),
                                    (604, 24, 6, 0.55, 1.1, False), (176, 22, 4, 0.5, 1.0, False)):
            body.append(_snowflake(x, y, r, opacity=o, width=w, spin=spin))
        for x, y, r, d in ((86, 20, 1.8, 0), (260, 58, 1.6, -0.8), (388, 20, 2, -1.4),
                           (470, 80, 1.6, -0.4), (574, 76, 1.8, -1.1), (150, 86, 1.4, -0.6)):
            body.append(_spark4(x, y, r, "#9fd0ff", 0.9, delay=d))

    elif effect == "lantern":
        defs = ('<defs>'
                '<radialGradient id="lbody" cx="38%" cy="32%" r="75%">'
                '<stop offset="0" stop-color="#ff7b6b"/><stop offset=".55" stop-color="#e63946"/>'
                '<stop offset="1" stop-color="#a4131c"/></radialGradient>'
                '<linearGradient id="gold" x1="0" y1="0" x2="0" y2="1">'
                '<stop offset="0" stop-color="#ffe08a"/><stop offset="1" stop-color="#e0a92e"/></linearGradient>'
                '<radialGradient id="lglow" cx="50%" cy="50%" r="50%">'
                '<stop offset="0" stop-color="#ffb703" stop-opacity=".28"/>'
                '<stop offset="1" stop-color="#ffb703" stop-opacity="0"/></radialGradient>'
                '</defs>')
        for x, y, s, d in ((96, 48, 1.0, 0), (262, 42, 0.8, -1.2), (436, 52, 1.08, -2.1), (570, 40, 0.82, -0.6)):
            body.append(_lantern(x, y, s, "#e63946", d))
        body.append('<path d="M0 92 C 14 78 36 74 52 82 C 62 70 88 68 102 80 C 118 72 140 78 144 92 Z" fill="#f7c548" opacity="0.16"/>')
        body.append('<path d="M640 94 C 626 82 604 78 588 86 C 578 74 552 72 538 84 C 522 76 500 82 496 94 Z" fill="#f7c548" opacity="0.16"/>')
        for x, y, r, d in ((180, 64, 2.2, 0), (350, 30, 2, -0.9), (512, 70, 2.4, -1.5), (44, 26, 1.8, -0.5), (614, 60, 1.8, -1.9)):
            body.append(_spark4(x, y, r, "#ffd166", 0.9, delay=d))

    elif effect == "petal":
        defs = ('<defs>'
                '<linearGradient id="branch" x1="0" y1="0" x2="1" y2="0">'
                '<stop offset="0" stop-color="#b9738a"/><stop offset="1" stop-color="#8a4a62"/></linearGradient>'
                '<linearGradient id="pgrad" x1="0" y1="0" x2="1" y2="1">'
                '<stop offset="0" stop-color="#ffd6e0"/><stop offset="1" stop-color="#ff8fab"/></linearGradient>'
                '<radialGradient id="pglow" cx="50%" cy="50%" r="50%">'
                '<stop offset="0" stop-color="#ff8fab" stop-opacity=".2"/>'
                '<stop offset="1" stop-color="#ff8fab" stop-opacity="0"/></radialGradient>'
                '</defs>')
        body.append(f'<rect x="0" y="0" width="{W}" height="{H}" fill="url(#pglow)"/>')
        body.append('<path d="M-10 86 C 70 74 120 58 190 52 C 270 45 330 26 420 28 C 500 30 560 44 650 34" fill="none" stroke="url(#branch)" stroke-width="3" stroke-linecap="round"/>')
        body.append('<path d="M190 52 C 210 38 226 30 250 26" fill="none" stroke="url(#branch)" stroke-width="2" stroke-linecap="round"/>')
        body.append('<path d="M330 34 C 350 46 372 52 396 54" fill="none" stroke="url(#branch)" stroke-width="2" stroke-linecap="round"/>')
        body.append('<path d="M470 34 C 492 22 516 18 542 20" fill="none" stroke="url(#branch)" stroke-width="2" stroke-linecap="round"/>')
        for x, y, r, c, d in ((96, 72, 15, "#ff8fab", 0), (240, 44, 13, "#ffb3c6", -0.7), (360, 32, 17, "#ff8fab", -1.4),
                              (452, 30, 12, "#ffc2d1", -2.0), (556, 36, 15, "#ff8fab", -0.4), (624, 32, 11, "#ffb3c6", -1.1)):
            body.append(_blossom(x, y, r, c, d))
        for x, y, rot, s, o in ((160, 22, 24, 1.0, 0.85), (300, 70, -32, 0.9, 0.75), (410, 76, 18, 1.1, 0.8),
                                (500, 64, -22, 0.8, 0.7), (70, 30, -40, 0.8, 0.75), (590, 76, 30, 0.9, 0.7)):
            body.append(_anim_g(
                f"translate({x} {y}) rotate({rot}) scale({s})",
                f'<path d="M0 -7 C 5 -4 5 4 0 7 C -5 4 -5 -4 0 -7 Z" fill="url(#pgrad)" opacity="{o}"/>',
                delay=-0.5 * (x % 5)))

    elif effect == "leaf":
        defs = ('<defs>'
                '<linearGradient id="lbr" x1="0" y1="0" x2="1" y2="0">'
                '<stop offset="0" stop-color="#8a5a2b"/><stop offset="1" stop-color="#5f3d1e"/></linearGradient>'
                '<linearGradient id="lgold" x1="0" y1="0" x2="1" y2="1">'
                '<stop offset="0" stop-color="#ffe08a"/><stop offset="1" stop-color="#f4a261"/></linearGradient>'
                '<linearGradient id="lgrn" x1="0" y1="0" x2="1" y2="1">'
                '<stop offset="0" stop-color="#a7d7a0"/><stop offset="1" stop-color="#5c9a6b"/></linearGradient>'
                '<linearGradient id="lred" x1="0" y1="0" x2="1" y2="1">'
                '<stop offset="0" stop-color="#ffb37a"/><stop offset="1" stop-color="#e05a3a"/></linearGradient>'
                '<radialGradient id="aglow" cx="50%" cy="50%" r="50%">'
                '<stop offset="0" stop-color="#f4a261" stop-opacity=".18"/>'
                '<stop offset="1" stop-color="#f4a261" stop-opacity="0"/></radialGradient>'
                '</defs>')
        body.append(f'<rect x="0" y="0" width="{W}" height="{H}" fill="url(#aglow)"/>')
        body.append('<path d="M650 84 C 560 74 500 58 420 54 C 330 49 260 32 170 34 C 100 36 40 46 -10 40" fill="none" stroke="url(#lbr)" stroke-width="3" stroke-linecap="round"/>')
        for x, y, rot, s, g in ((120, 58, -24, 1.1, "lgold"), (250, 40, 16, 1.0, "lred"),
                                (380, 48, -18, 1.15, "lgold"), (500, 56, 22, 0.95, "lgrn"), (592, 62, -14, 0.85, "lred")):
            body.append(_anim_g(
                f"translate({x} {y}) rotate({rot}) scale({s})",
                f'<path d="{MAPLE_PATH}" fill="url(#{g})" stroke="#ffffff" stroke-opacity="0.15"/>'
                f'<line x1="0" y1="8" x2="0" y2="22" stroke="#8a5a2b" stroke-width="1.6" stroke-linecap="round"/>',
                delay=-0.4 * (x % 7)))
        for x, y, rot, s, g, o in ((70, 26, 20, 0.8, "lgold", 0.85), (200, 78, -10, 0.75, "lgrn", 0.75),
                                   (330, 22, 30, 0.8, "lred", 0.8), (440, 84, 0, 0.7, "lgold", 0.75),
                                   (560, 26, -18, 0.75, "lgrn", 0.8), (612, 80, 24, 0.65, "lred", 0.7)):
            body.append(_anim_g(
                f"translate({x} {y}) rotate({rot}) scale({s})",
                f'<path d="{GINKGO_PATH}" fill="url(#{g})" opacity="{o}"/>'
                f'<line x1="0" y1="8" x2="0" y2="20" stroke="#8a5a2b" stroke-width="1.4" stroke-linecap="round"/>',
                delay=-0.5 * (x % 6)))

    elif effect == "firework":
        defs = ('<defs>'
                '<radialGradient id="fglow" cx="50%" cy="50%" r="50%">'
                '<stop offset="0" stop-color="#ffffff" stop-opacity=".22"/>'
                '<stop offset=".45" stop-color="#ffd166" stop-opacity=".10"/>'
                '<stop offset="1" stop-color="#ffd166" stop-opacity="0"/></radialGradient>'
                '</defs>')
        body.append(_burst(128, 52, 30, ["#ffd166", "#ff6b6b", "#ffe08a"]))
        body.append(_burst(322, 46, 38, ["#ff6b6b", "#ffd166", "#c77dff"]))
        body.append(_burst(516, 54, 28, ["#80d0ff", "#ffffff", "#ffd166"]))
        for x, y, r, c, d in ((60, 22, 2.4, "#ffd166", 0), (220, 78, 2, "#ff6b6b", -0.6),
                              (430, 22, 2.6, "#80d0ff", -1.2), (600, 30, 2.2, "#ffd166", -0.9),
                              (260, 22, 1.8, "#ffffff", -1.6), (580, 82, 1.8, "#c77dff", -0.3)):
            body.append(_spark4(x, y, r, c, 0.9, delay=d))

    elif effect == "moon":
        defs = ('<defs>'
                '<radialGradient id="mglow" cx="50%" cy="50%" r="50%">'
                '<stop offset="0" stop-color="#ffe8a3" stop-opacity=".38"/>'
                '<stop offset=".55" stop-color="#ffe8a3" stop-opacity=".10"/>'
                '<stop offset="1" stop-color="#ffe8a3" stop-opacity="0"/></radialGradient>'
                '<radialGradient id="mbody" cx="38%" cy="32%" r="75%">'
                '<stop offset="0" stop-color="#fffbe6"/><stop offset=".6" stop-color="#ffe8a3"/>'
                '<stop offset="1" stop-color="#e9c46a"/></radialGradient>'
                '</defs>')
        body.append('<circle cx="528" cy="48" r="92" fill="url(#mglow)"/>')
        body.append('<circle cx="528" cy="48" r="34" fill="none" stroke="#ffe8a3" stroke-opacity="0.22" stroke-width="1"/>')
        body.append('<circle cx="528" cy="48" r="28" fill="url(#mbody)"/>')
        body.append('<ellipse cx="518" cy="40" rx="6" ry="5" fill="#e6c97a" opacity="0.35"/>')
        body.append('<ellipse cx="538" cy="54" rx="8" ry="6.5" fill="#e6c97a" opacity="0.28"/>')
        body.append('<ellipse cx="524" cy="62" rx="3.6" ry="3" fill="#e6c97a" opacity="0.3"/>')
        body.append('<g class="fl" style="animation-delay:-1.2s" fill="#ffe8a3" opacity="0.11">'
                    '<ellipse cx="96" cy="82" rx="74" ry="10"/>'
                    '<ellipse cx="142" cy="74" rx="40" ry="8"/>'
                    '<ellipse cx="54" cy="74" rx="26" ry="6"/></g>')
        body.append('<g class="fl" style="animation-delay:-2.4s" fill="#ffe8a3" opacity="0.09">'
                    '<ellipse cx="410" cy="88" rx="86" ry="10"/>'
                    '<ellipse cx="462" cy="80" rx="44" ry="8"/></g>')
        body.append('<g class="fl" style="animation-delay:-0.6s" fill="#ffe8a3" opacity="0.08">'
                    '<ellipse cx="588" cy="86" rx="52" ry="8"/></g>')
        for x, y, r, d in ((64, 30, 4.5, 0), (150, 52, 3, -0.7), (232, 24, 3.8, -1.3),
                           (316, 58, 3, -0.4), (400, 30, 4.2, -1.0), (462, 68, 2.6, -1.6),
                           (590, 24, 3.2, -0.8), (100, 72, 2.4, -1.1), (612, 76, 2.4, -0.2)):
            body.append(_spark4(x, y, r, "#ffe8a3", 0.9, delay=d))

    elif effect == "ember":
        defs = ('<defs>'
                '<radialGradient id="eglow" cx="50%" cy="100%" r="70%">'
                '<stop offset="0" stop-color="#ff8c1a" stop-opacity=".42"/>'
                '<stop offset=".55" stop-color="#ff7518" stop-opacity=".14"/>'
                '<stop offset="1" stop-color="#ff7518" stop-opacity="0"/></radialGradient>'
                '<linearGradient id="flame" x1="0" y1="1" x2="0" y2="0">'
                '<stop offset="0" stop-color="#ff6a00" stop-opacity=".85"/>'
                '<stop offset=".55" stop-color="#ffb703" stop-opacity=".75"/>'
                '<stop offset="1" stop-color="#ffe08a" stop-opacity=".25"/></linearGradient>'
                '<radialGradient id="emg" cx="50%" cy="50%" r="50%">'
                '<stop offset="0" stop-color="#ffd166" stop-opacity=".9"/>'
                '<stop offset="1" stop-color="#ff7518" stop-opacity="0"/></radialGradient>'
                '</defs>')
        body.append('<ellipse cx="320" cy="104" rx="250" ry="66" fill="url(#eglow)"/>')
        body.append(_anim_g(
            "translate(320 100) scale(1.5)",
            '<path d="M0 0 C -22 -14 -19 -38 -2 -54 C 3 -40 18 -34 15 -16 C 13 -7 6 0 0 0 Z" fill="url(#flame)" opacity="0.9"/>',
            delay=0))
        body.append(_anim_g(
            "translate(320 100) scale(1.05)",
            '<path d="M0 0 C -14 -10 -12 -26 -1 -38 C 3 -27 11 -22 9 -11 C 8 -5 4 0 0 0 Z" fill="#ffb703" opacity="0.9"/>',
            delay=-0.8))
        body.append(_anim_g(
            "translate(320 100) scale(0.62)",
            '<path d="M0 0 C -9 -7 -7 -16 -1 -24 C 2 -17 7 -13 5 -7 C 4 -3 2 0 0 0 Z" fill="#ffe08a" opacity="0.95"/>',
            delay=-1.5))
        for x, s, o, d in ((232, 0.6, 0.55, -0.4), (402, 0.68, 0.6, -1.1),
                           (166, 0.42, 0.45, -1.7), (474, 0.45, 0.45, -0.9)):
            body.append(_anim_g(
                f"translate({x} 100) scale({s})",
                f'<path d="M0 0 C -16 -16 -8 -34 0 -46 C 4 -33 15 -25 10 -10 C 8 -4 4 0 0 0 Z" fill="url(#flame)" opacity="{o}"/>',
                delay=d))
        for x, y, r, c in ((70, 62, 2.6, "#ffb703"), (128, 34, 2, "#ff7518"), (186, 72, 2.4, "#ffd166"),
                           (236, 40, 1.8, "#ff7518"), (388, 30, 2.4, "#ffb703"), (438, 66, 2.2, "#ffd166"),
                           (492, 42, 2, "#ff7518"), (548, 70, 2.6, "#ffb703"), (596, 36, 2, "#ffd166"),
                           (92, 22, 1.6, "#ffd166"), (412, 78, 1.8, "#ff7518"), (574, 20, 1.6, "#ff7518")):
            d = -0.35 * (x % 8)
            body.append(f'<circle class="f" style="animation-delay:{d:.2f}s" cx="{x}" cy="{y}" r="{r * 3:.1f}" fill="url(#emg)" opacity="0.55"/>')
            body.append(f'<circle class="f" style="animation-delay:{d:.2f}s" cx="{x}" cy="{y}" r="{r}" fill="{c}" opacity="0.95"/>')

    elif effect == "bubble":
        cols = [("#ffd166", "bg1"), ("#ff8fab", "bg2"), ("#80d0ff", "bg3"), ("#c77dff", "bg4"), ("#74c69d", "bg5")]
        defs = '<defs>' + "".join(
            f'<radialGradient id="{gid}" cx="36%" cy="30%" r="78%">'
            f'<stop offset="0" stop-color="#ffffff" stop-opacity=".38"/>'
            f'<stop offset=".38" stop-color="#ffffff" stop-opacity=".06"/>'
            f'<stop offset=".78" stop-color="{c}" stop-opacity=".16"/>'
            f'<stop offset="1" stop-color="{c}" stop-opacity=".62"/></radialGradient>'
            for c, gid in cols) + '</defs>'
        for x, y, r, gid, d in ((84, 54, 19, "bg1", 0), (190, 34, 11, "bg2", -1.2), (296, 60, 23, "bg3", -0.4),
                                (408, 38, 14, "bg4", -1.8), (512, 56, 20, "bg5", -0.9), (602, 32, 10, "bg1", -2.2)):
            body.append(_bubble(x, y, r, gid, d))
        for x, y, r, gid in ((140, 78, 5, "bg3"), (248, 20, 4, "bg1"), (358, 80, 6, "bg2"), (464, 22, 4, "bg4"), (562, 80, 5, "bg5")):
            body.append(_bubble(x, y, r, gid, -1.0))
        for x, y, r, c, d in ((56, 24, 2.6, "#ffd166", 0), (232, 52, 2.2, "#ff8fab", -0.8), (360, 26, 2.8, "#80d0ff", -1.5),
                              (470, 72, 2.2, "#c77dff", -0.5), (588, 66, 2.4, "#74c69d", -1.1)):
            body.append(_spark4(x, y, r, c, 0.9, delay=d))

    else:  # star
        defs = ('<defs>'
                '<linearGradient id="neb" x1="0" y1="0" x2="1" y2="0">'
                '<stop offset="0" stop-color="#8b7cf6" stop-opacity="0"/>'
                '<stop offset=".5" stop-color="#8b7cf6" stop-opacity=".20"/>'
                '<stop offset="1" stop-color="#4cc9f0" stop-opacity="0"/></linearGradient>'
                '<radialGradient id="sgl" cx="50%" cy="50%" r="50%">'
                '<stop offset="0" stop-color="#b9a8ff" stop-opacity=".75"/>'
                '<stop offset="1" stop-color="#b9a8ff" stop-opacity="0"/></radialGradient>'
                '</defs>')
        body.append(f'<rect x="0" y="30" width="{W}" height="40" fill="url(#neb)"/>')
        pts = [(72, 54), (176, 32), (286, 58), (396, 30), (506, 50), (606, 64)]
        body.append('<polyline points="' + " ".join(f"{x},{y}" for x, y in pts)
                    + '" fill="none" stroke="#b9a8ff" stroke-opacity="0.45" stroke-width="1.2" stroke-dasharray="3 4"/>')
        for i, (x, y) in enumerate(pts):
            r = 5.5 if i % 2 == 0 else 4
            body.append(f'<circle cx="{x}" cy="{y}" r="{r * 3.2:.1f}" fill="url(#sgl)" opacity="0.5"/>')
            body.append(_spark4(x, y, r, "#e6e0ff", 0.95, delay=-0.4 * i))
        for x, y, r, c, d in ((120, 76, 2.2, "#b9a8ff", 0), (232, 20, 1.8, "#ffffff", -0.7), (338, 76, 2.4, "#80d0ff", -1.3),
                              (448, 20, 2, "#b9a8ff", -0.4), (560, 26, 2.2, "#ffffff", -1.0), (632, 40, 1.8, "#80d0ff", -1.6),
                              (36, 36, 1.8, "#b9a8ff", -0.9), (300, 16, 1.4, "#ffffff", -1.2)):
            body.append(_spark4(x, y, r, c, 0.85, delay=d))

    return head + defs + "".join(body) + '</svg>\n'


def write_motifs() -> tuple[dict, bool]:
    """Write festival decoration SVGs with content-hashed filenames (cache-proof)."""
    os.makedirs(MOTIF_DIR, exist_ok=True)
    names, keep, changed = {}, set(), False
    for effect in MOTIF_EFFECTS:
        svg = _motif_svg(effect)
        fname = f"{effect}-{_hash(svg)}.svg"
        keep.add(fname)
        names[effect] = fname
        changed |= _write_if_changed(os.path.join(MOTIF_DIR, fname), svg)
    for f in os.listdir(MOTIF_DIR):
        if f.endswith(".svg") and f not in keep:
            os.remove(os.path.join(MOTIF_DIR, f))
            changed = True
    return names, changed


# --------------------------------------------------------------- Themed cards


def _repo_card_svg(r: dict, accent: str) -> str:
    name = r["name"]
    if len(name) > 26:
        name = name[:25] + "…"
    desc = r.get("description") or "No description"
    if len(desc) > 54:
        desc = desc[:51] + "…"
    lang = r.get("language") or ""
    stars = r.get("stars") or 0
    try:
        w = (dt.datetime.strptime(r.get("pushed_at") or "", "%Y-%m-%dT%H:%M:%SZ")
             .replace(tzinfo=dt.timezone.utc).astimezone(TZ_BJ))
        when = f"{MONTHS_EN[w.month - 1]} {w.day:02d} {w:%H:%M}"
    except Exception:
        when = "—"
    pill, star_x = "", 20
    if lang:
        pw = int(len(lang) * 6.6) + 20
        pill = (f'<rect x="18" y="72" width="{pw}" height="20" rx="10" fill="{accent}" fill-opacity="0.16"/>'
                f'<text x="{18 + pw/2:.0f}" y="86" text-anchor="middle" font-family="Segoe UI,Helvetica,Arial,sans-serif" '
                f'font-size="10.5" font-weight="700" fill="{accent}">{_esc(lang)}</text>')
        star_x = 18 + pw + 14
    star = (f'<text x="{star_x}" y="86" font-family="Segoe UI,Helvetica,Arial,sans-serif" font-size="11" '
            f'fill="#9b9ab0">★ {stars}</text>') if stars else ""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="410" height="104" viewBox="0 0 410 104" role="img" aria-label="{_esc(r['name'])}">
  <defs>
    <linearGradient id="a" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="{accent}" stop-opacity="0.20"/>
      <stop offset="1" stop-color="{accent}" stop-opacity="0.02"/>
    </linearGradient>
  </defs>
  <rect x="1" y="1" width="408" height="102" rx="12" fill="#0d1117" stroke="{accent}" stroke-opacity="0.38"/>
  <rect x="1" y="1" width="408" height="102" rx="12" fill="url(#a)"/>
  <rect x="14" y="17" width="3" height="19" rx="1.5" fill="{accent}"/>
  <text x="26" y="33" font-family="Segoe UI,Helvetica,Arial,sans-serif" font-size="16.5" font-weight="700" fill="#e6e6f0">{_esc(name)}</text>
  <text x="392" y="31" text-anchor="end" font-family="Segoe UI,Helvetica,Arial,sans-serif" font-size="15" fill="{accent}">↗</text>
  <text x="20" y="57" font-family="Segoe UI,Helvetica,Arial,sans-serif" font-size="12.5" fill="#9b9ab0">{_esc(desc)}</text>
  {pill}
  {star}
  <text x="392" y="86" text-anchor="end" font-family="Segoe UI,Helvetica,Arial,sans-serif" font-size="11" fill="#9b9ab0">Updated {when}</text>
</svg>
'''


def _activity_row_svg(a: dict, accent: str) -> str:
    date, verb, repo = a["date"], a["verb"], a["repo"]
    repo_x = 132 + int(len(verb) * 7.1) + 10
    if len(repo) > 34:
        repo = repo[:33] + "…"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="860" height="38" viewBox="0 0 860 38" role="img" aria-label="{_esc(date + ' ' + verb + ' ' + repo)}">
  <rect x="0.5" y="0.5" width="859" height="37" rx="9" fill="#0d1117" stroke="#ffffff" stroke-opacity="0.08"/>
  <rect x="1" y="8" width="3" height="22" rx="1.5" fill="{accent}"/>
  <text x="18" y="24" font-family="Consolas,Menlo,monospace" font-size="12" fill="#8b90a0">{date}</text>
  <path d="{_star_path(116, 19, 5)}" fill="{accent}"/>
  <text x="132" y="24" font-family="Segoe UI,Helvetica,Arial,sans-serif" font-size="13" fill="#c9d1d9">{_esc(verb)}</text>
  <text x="{repo_x}" y="24" font-family="Segoe UI,Helvetica,Arial,sans-serif" font-size="13" font-weight="700" fill="{accent}">{_esc(repo)}</text>
</svg>
'''


def write_cards(key: str, snap: dict) -> tuple[list, list, bool]:
    """Theme-colored repo cards + activity rows, content-hashed filenames (cache-proof)."""
    accent = THEMES[key]["accent"]
    os.makedirs(CARDS_DIR, exist_ok=True)
    changed, keep = False, set()
    repo_files, act_files = [], []
    for i, r in enumerate(snap.get("repos", [])[:6], 1):
        svg = _repo_card_svg(r, accent)
        fname = f"repo-{i:02d}-{_hash(svg)}.svg"
        repo_files.append((fname, r))
        keep.add(fname)
        changed |= _write_if_changed(os.path.join(CARDS_DIR, fname), svg)
    for i, a in enumerate(snap.get("activity", [])[:8], 1):
        svg = _activity_row_svg(a, accent)
        fname = f"act-{i:02d}-{_hash(svg)}.svg"
        act_files.append((fname, a))
        keep.add(fname)
        changed |= _write_if_changed(os.path.join(CARDS_DIR, fname), svg)
    for f in os.listdir(CARDS_DIR):
        if f.endswith(".svg") and f not in keep:
            os.remove(os.path.join(CARDS_DIR, f))
            changed = True
    return repo_files, act_files, changed

# --------------------------------------------------------------- JSON / CSS outputs


def write_github_snapshot(snap: dict) -> bool:
    return _write_if_changed(GITHUB_JSON_PATH, json.dumps(snap, ensure_ascii=False, indent=2) + "\n")


def write_festival_json(key: str, today: dt.date) -> bool:
    t = THEMES[key]
    next_name, next_days = next_festival(today, key)
    data = {"key": key, "name": t["name"], "tagline": t["tagline"],
            "detail": t["detail"], "date_label": festival_date_label(key, today),
            "accent": t["accent"], "gradient": t["gradient"], "effect": effect_of(key)}
    if next_name and next_days is not None:
        data["next"] = {"name": next_name, "in_days": next_days}
    return _write_if_changed(FESTIVAL_JSON_PATH, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def write_theme_css(key: str) -> bool:
    new = ("/* Auto-generated by scripts/update_profile.py — do not edit */\n"
           f":root {{ --accent: {THEMES[key]['accent']}; }}\n")
    return _write_if_changed(THEME_CSS_PATH, new)

# --------------------------------------------------------------- README sections


def _header_img(fname: str, alt: str) -> str:
    return (f'<p align="center">\n'
            f'  <img width="420" src="assets/headers/{fname}" alt="{alt}" />\n'
            f'</p>')


def build_festival_section(key: str, today: dt.date, motif_file: str) -> str:
    t = THEMES[key]
    effect = effect_of(key)
    banner = (f"https://capsule-render.vercel.app/api?type=waving&height=190"
              f"&color={t['gradient']}&section=header&text=TEARLESSVVOID"
              f"&fontSize=52&fontColor=e8e8f0&fontAlignY=36&animation=fadeIn")
    accent = t["accent"].lstrip("#")
    date_label = festival_date_label(key, today)
    next_name, next_days = next_festival(today, key)
    badges = [
        f'<a href="{SITE_URL}"><img src="{_badge("FESTIVAL", t["name"], accent)}" alt="FESTIVAL" /></a>',
        f'<img src="{_badge("DATE", date_label, "30363d")}" alt="DATE" />',
    ]
    if next_name and next_days is not None:
        badges.append(f'<img src="{_badge("NEXT", f"{next_name} · {next_days}d", "30363d")}" alt="NEXT" />')
    badge_row = '<p align="center">\n  ' + "\n  ".join(badges) + "\n</p>"
    motif = (f'<p align="center">\n'
             f'  <img width="560" src="assets/festival/{motif_file}" alt="" />\n'
             f'</p>')
    return (f'<p align="center">\n  <img width="100%" src="{banner}" alt="TEARLESSVVOID" />\n</p>\n\n'
            f'{badge_row}\n\n{motif}\n\n'
            f'> **{t["name"]}** — {t["tagline"]}. {t["detail"]}')


def build_portal_section(key: str, headers: dict) -> str:
    accent = THEMES[key]["accent"].lstrip("#")
    return (f'{_header_img(headers["portal"], "STELLAR PORTAL")}\n\n'
            f'<p align="center">\n'
            f'  <a href="{SITE_URL}"><img src="{_badge("STELLAR PORTAL", "tearlessvvoid.github.io/TEARLESSVVOID", accent, logo="githubpages")}" alt="STELLAR PORTAL" /></a>\n'
            f'</p>')


def build_repos_section(headers: dict, repo_files: list) -> str:
    header = _header_img(headers["repos"], "RECENTLY UPDATED")
    if not repo_files:
        return header + ('\n\n<p align="center"><sub>Repository list is temporarily '
                         'unavailable — retrying automatically.</sub></p>')
    cards = [f'<a href="{r["html_url"]}"><img width="410" src="assets/cards/{fname}" '
             f'alt="{_esc(r["name"])}" /></a>' for fname, r in repo_files]
    lines = ["  " + "&nbsp; ".join(cards[i:i + 2]) for i in range(0, len(cards), 2)]
    return header + '\n\n<p align="center">\n' + "<br>\n".join(lines) + "\n</p>"


def build_activity_section(headers: dict, act_files: list) -> str:
    header = _header_img(headers["activity"], "RECENT ACTIVITY")
    if not act_files:
        return header + ('\n\n<p align="center"><sub>No public activity recently — '
                         'check back soon.</sub></p>')
    rows = []
    for fname, a in act_files:
        alt = _esc(f'{a["date"]} {a["verb"]} {a["repo"]}')
        rows.append(f'  <a href="{a["repo_url"]}"><img width="100%" src="assets/cards/{fname}" alt="{alt}" /></a>')
    return header + '\n\n<p align="center">\n' + "<br>\n".join(rows) + "\n</p>"

# --------------------------------------------------------------- Main


def replace_section(text: str, name: str, content: str) -> str:
    pattern = re.compile(rf"(?s)(<!-- {name}:START -->\n).*?(<!-- {name}:END -->)")
    return pattern.sub(lambda m: m.group(1) + content + "\n" + m.group(2), text, count=1)


def main():
    key = detect_festival(TODAY)
    theme = THEMES[key]
    snap, live = build_snapshot()

    changed = False
    changed |= write_github_snapshot(snap)
    changed |= write_festival_json(key, TODAY)
    changed |= write_theme_css(key)
    headers, h_changed = write_headers(key)
    changed |= h_changed
    motif_files, m_changed = write_motifs()
    changed |= m_changed
    repo_files, act_files, c_changed = write_cards(key, snap)
    changed |= c_changed

    with open(README_PATH, encoding="utf-8") as f:
        readme = f.read()
    new_readme = replace_section(readme, "FESTIVAL", build_festival_section(key, TODAY, motif_files[effect_of(key)]))
    new_readme = replace_section(new_readme, "PORTAL", build_portal_section(key, headers))
    new_readme = replace_section(new_readme, "REPOS", build_repos_section(headers, repo_files))
    new_readme = replace_section(new_readme, "ACTIVITY", build_activity_section(headers, act_files))
    if new_readme != readme:
        with open(README_PATH, "w", encoding="utf-8", newline="\n") as f:
            f.write(new_readme)
        changed = True
    print(f"Theme: {key} ({theme['name']}) | live data: {live} | changed: {changed}")


if __name__ == "__main__":
    main()