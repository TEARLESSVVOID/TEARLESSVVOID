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


ICONS = {
    'balloon': '<g fill="none"><path fill="#3f5fff" d="m13.935 19.007l-.002.002l-.002.003l-.008.009a2 2 0 0 0-.094.117a6 6 0 0 0-.23.325a8.4 8.4 0 0 0-.661 1.236C12.463 21.785 12 23.387 12 25.5c0 1.01-.228 1.666-.525 2.1c-.296.432-.704.708-1.176.885c-.83.312-1.736.289-2.412.272q-.21-.006-.387-.007a.75.75 0 0 0 0 1.5q.105 0 .269.006c.645.02 1.917.061 3.057-.366c.694-.26 1.38-.703 1.887-1.443c.505-.738.787-1.708.787-2.947c0-1.887.412-3.285.812-4.2a7 7 0 0 1 .542-1.014A4 4 0 0 1 15.06 20l.007-.008l-.001.001l.001-.001a.75.75 0 0 0-1.132-.984"/><path fill="#3f5fff" d="m15.545 19.09l-1.737-.744a.81.81 0 0 0-.68 1.468l1.69.845a.865.865 0 1 0 .727-1.569"/><path fill="#f8312f" d="M27 11a9 9 0 1 1-18 0a9 9 0 0 1 18 0"/><path fill="#ca0b4a" d="m15.208 21.648l-3.055-1.358a.787.787 0 1 1 .639-1.438l3.055 1.358a.787.787 0 0 1-.639 1.438"/><path fill="#ff8687" d="M24.162 6.838c.898.897 1.105 2.145.463 2.787s-1.89.434-2.787-.463c-.897-.898-1.104-2.146-.463-2.787c.642-.642 1.89-.435 2.787.463"/></g>',
    'bell': '<g fill="none"><path fill="#ff822d" d="M12.5 27.5c.448 1.442 1.838 2.5 3.5 2.5c1.663 0 3.052-1.058 3.5-2.5z"/><path fill="#ffb02e" d="M16 6.55c-.69 0-1.25-.56-1.25-1.25V3.25a1.25 1.25 0 0 1 2.5 0V5.3c0 .69-.56 1.25-1.25 1.25"/><path fill="#f9c23c" d="M27.6 22.843c-.96-.773-1.54-1.927-1.78-3.15l-1.73-8.9C23.32 6.85 19.94 4.01 16 4c-3.94.01-7.32 2.85-8.09 6.793l-1.73 8.9c-.24 1.223-.82 2.377-1.78 3.15a3.78 3.78 0 0 0-1.4 2.95v1.234c0 .542.43.973.95.973h24.1c.53 0 .95-.431.95-.973v-1.234c0-1.204-.55-2.258-1.4-2.95"/></g>',
    'bubbles': '<g fill="none"><path fill="#e0aef8" d="M21.5 18a7.5 7.5 0 1 0 0-15a7.5 7.5 0 0 0 0 15m-10.75-3.625a4.125 4.125 0 1 1-8.25 0a4.125 4.125 0 0 1 8.25 0M19.599 24.5a5.099 5.099 0 1 1-10.198 0a5.099 5.099 0 0 1 10.198 0"/><path fill="#c4bbf9" d="M29 10.5a7.5 7.5 0 0 1-5.718 7.287a6.5 6.5 0 1 0-9.07-9.07A7.5 7.5 0 0 1 29 10.5m-9.5 14a4.99 4.99 0 0 1-1.823 3.86a5.5 5.5 0 0 0-7.038-7.038A5 5 0 0 1 19.5 24.5"/><path fill="#aeddff" d="M29.5 10.5a8 8 0 0 1-5.337 7.546a7.5 7.5 0 1 0-10.21-10.21A8 8 0 0 1 29.5 10.5m-9.703 13.716a4.76 4.76 0 0 1-1.077 3.021a5.5 5.5 0 0 0-6.34-7.123a4.9 4.9 0 0 1 2.55-.713c2.688 0 4.867 2.156 4.867 4.815"/><path fill="#fcd53f" d="M29.5 8c.296.784.435 2.124.485 3a8.46 8.46 0 0 1-1.995 4.99c-1.481 1.254-3.397 2.51-5.49 2.51c-.177 0-.353-.142-.527-.284c-.16-.128-.317-.256-.473-.274a8.5 8.5 0 0 0 7.04-11.206c.46.264.724.637.96 1.264m-18.507 6.75c-.005-.924-.34-1.887-.747-2.244A4.5 4.5 0 0 1 6.5 18.473c.077.008.146.05.214.09c.077.046.154.093.244.093c1.115 0 2.107-.37 2.964-1.234c.792-.798 1.078-1.548 1.071-2.672m8.154 7.306q.072.114.14.215c.186.283.342.521.458.883c.145.454.227 1.1.25 1.596a5.48 5.48 0 0 1-1.364 3.381c-.969.852-2.291 1.563-3.683 1.563c-.088 0-.16-.054-.234-.109c-.068-.05-.136-.1-.215-.108a5.5 5.5 0 0 0 4.648-7.421"/><path fill="#ff6dc6" d="M29.986 11q.015-.248.014-.5a8.48 8.48 0 0 0-2.709-6.222A8.46 8.46 0 0 0 22.5 2.8c-.751 0-1.48.097-2.173.28Q20.902 3 21.5 3a8.5 8.5 0 0 1 8.486 8M11 14.5q0 .126-.007.25a4.5 4.5 0 0 0-4.243-4.243a.3.3 0 0 0 .117-.045a.3.3 0 0 1 .125-.044c1.67.089 2.144.488 2.93 1.16A4.48 4.48 0 0 1 11 14.5m8.994 10.25a5.48 5.48 0 0 0-1.363-3.881c-.954-.9-2.093-1.491-3.508-1.55c-.042 0-.116.047-.19.094a.6.6 0 0 1-.18.093a5.5 5.5 0 0 1 5.241 5.244M15 29.5a5.48 5.48 0 0 0 3.631-1.369A5.5 5.5 0 0 1 14.5 30a5.48 5.48 0 0 1-3.753-1.48C9.5 26.87 9.267 25.81 9.5 24a5.5 5.5 0 0 0 5.5 5.5m-8-11a4.48 4.48 0 0 0 2.922-1.078A4.49 4.49 0 0 1 6.5 19a4.5 4.5 0 0 1-3.316-1.458c-.581-.983-.82-1.894-.82-3.067c.022-.076.034-.135.044-.189A.9.9 0 0 1 2.5 14A4.5 4.5 0 0 0 7 18.5m9.01-1.51A8.47 8.47 0 0 0 21.5 19a8.48 8.48 0 0 0 6.49-3.01a8.501 8.501 0 0 1-13.931-5.49c-.02.156-.147.314-.275.473c-.142.174-.284.35-.284.527c0 2.093 1.256 4.009 2.51 5.49"/><path fill="#ebcaff" d="M24.969 10.969a3.5 3.5 0 0 0 .963-.274a3.501 3.501 0 0 0-4.664-4.54a3.5 3.5 0 0 0-.237.876a3.5 3.5 0 0 1 2.944.994a3.5 3.5 0 0 1 .994 2.944M8.823 14.823a2 2 0 0 1-.374.126q.05-.216.051-.449a2 2 0 0 0-2.45-1.95c.048-.222.127-.373.127-.373a2 2 0 0 1 2.646 2.646m7.237 10.171c.28-.07.53-.185.75-.332c.17-.963-.327-1.845-1.063-2.348s-1.948-.714-2.694-.21a2.4 2.4 0 0 0-.038.78a2.687 2.687 0 0 1 3.045 2.11"/><path fill="#efd5ff" d="M26.125 5.875a3.5 3.5 0 0 0-4.488-.389q-.25.356-.402.75a3.5 3.5 0 0 1 4.53 4.529c.26-.101.513-.235.748-.401a3.5 3.5 0 0 0-.388-4.489M9.142 14.642q-.15.105-.319.181a2 2 0 0 0-2.646-2.646c.065-.13.12-.228.181-.32c.324-.225.71-.446 1.135-.446c.507 0 1.119.136 1.472.447c.415.366.647 1.017.647 1.614c0 .425-.244.846-.47 1.17m7.6 10.065c.27-.166.505-.382.692-.636c.536-.726-.063-2.159-.692-2.744c-.809-.753-2.45-.843-3.263-.172c-.213.29-.365.628-.435.996a2.686 2.686 0 0 1 3.698 2.556"/><path fill="#fff" d="M26.975 9.975a3.5 3.5 0 0 1-.55.45a3.501 3.501 0 0 0-4.85-4.85q.194-.292.45-.55a3.5 3.5 0 1 1 4.95 4.95M9.142 14.642a2 2 0 1 0-2.784-2.784a2 2 0 0 1 2.784 2.784m8.221 9.52a2.457 2.457 0 1 0-3.918-2.96a2.687 2.687 0 0 1 3.918 2.96"/><path fill="#26c9fc" d="M22.5 3c2.093 0 4.009.756 5.49 2.01a8.5 8.5 0 1 0-11.98 11.98A8.5 8.5 0 0 1 22.5 3M9.922 11.578a4.5 4.5 0 0 0-6.344 6.344a4.5 4.5 0 1 1 6.344-6.344m8.709 9.291a5.5 5.5 0 0 0-7.762 7.762a5.5 5.5 0 1 1 7.762-7.762"/></g>',
    'candle': '<g fill="none"><path fill="#ffdea7" d="M19.629 30h-7.913c-.78 0-1.412-.631-1.412-1.412V15.47c0-.78.632-1.412 1.412-1.412h7.913c.78 0 1.412.632 1.412 1.412v13.118c0 .78-.632 1.412-1.412 1.412"/><path fill="#9b9b9b" d="M16.479 9.732h-1.613v2.372h1.613z"/><path fill="#ffce7c" d="M20.54 11.45h-9.735c-.997 0-1.805.808-1.805 1.804v4.643c0 .79.634 1.433 1.42 1.448c.812.015 1.476-.674 1.476-1.486v-2.345c0-.252.204-.455.456-.455h2.94c.192 0 .348.155.348.348v.764c0 .812.665 1.501 1.476 1.486a1.447 1.447 0 0 0 1.42-1.448v-.695a.456.456 0 1 1 .912 0v4.638c0 .812.664 1.502 1.476 1.486a1.447 1.447 0 0 0 1.42-1.448v-6.935c0-.997-.807-1.806-1.803-1.806"/><path fill="#ffb02e" d="m18.258 5.571l-1.85-3.15a.854.854 0 0 0-1.472 0l-1.855 3.16q-.036.058-.07.12L13 5.716a3.04 3.04 0 0 0-.373 1.585a3.066 3.066 0 0 0 3.004 2.927a3.047 3.047 0 0 0 2.627-4.658"/><path fill="#fcd53f" d="M15.673 9.036a1.663 1.663 0 1 0 0-3.326a1.663 1.663 0 0 0 0 3.326"/></g>',
    'cherry-blossom': '<g fill="none"><path fill="#ff6dc6" d="M26.23 19.766c2.47-.8 3.96-3.19 3.76-5.68a.53.53 0 0 0-.43-.47s-.89-.19-1.09-.23c-.1-.02-.14-.15-.08-.22c.13-.14.75-.84.75-.84c.16-.17.19-.44.07-.64c-1.29-2.13-3.9-3.19-6.38-2.38c-.71.23-1.33.65-1.87 1.18c.34-.68.54-1.39.54-2.14c0-2.6-1.81-4.76-4.24-5.33a.56.56 0 0 0-.59.26s-.46.79-.56.97c-.05.09-.19.08-.23.01c-.1-.17-.56-.98-.56-.98c-.12-.2-.36-.32-.58-.26c-2.42.56-4.24 2.72-4.24 5.32c0 .75.21 1.46.54 2.14c-.54-.53-1.15-.94-1.86-1.17c-2.48-.81-5.09.25-6.38 2.38c-.12.2-.09.46.07.64c0 0 .61.68.75.83c.07.07.02.21-.07.23l-1.1.23c-.23.05-.41.24-.43.47a5.48 5.48 0 0 0 3.76 5.68c.72.23 1.46.26 2.22.14c-.68.35-1.28.81-1.72 1.42c-1.53 2.1-1.33 4.91.3 6.8c.15.18.41.23.63.13c0 0 .83-.37 1.02-.46c.09-.04.2.04.19.13l-.12 1.12c-.02.23.1.47.32.56c2.3.96 5.03.28 6.56-1.82c.44-.61.69-1.3.82-2.05c.13.75.38 1.45.82 2.05c1.53 2.1 4.26 2.78 6.56 1.82c.22-.09.34-.32.32-.56c0 0-.1-.91-.12-1.11c-.01-.1.1-.18.19-.14l1.03.46c.21.1.48.05.63-.13c1.63-1.89 1.83-4.7.3-6.8c-.44-.61-1.04-1.06-1.72-1.42c.76.12 1.5.09 2.22-.14"/><path fill="#fff" d="M16.51 13.252a1 1 0 1 0-1 0v1.284a2.47 2.47 0 0 0-1.648 1.198l-1.224-.397a1 1 0 1 0-.309.951l1.225.397q-.014.134-.014.27c0 .64.243 1.224.643 1.663l-.758 1.043a1 1 0 1 0 .809.588l.757-1.043a2.46 2.46 0 0 0 2.033.002l.752 1.04a1 1 0 1 0 .81-.587l-.753-1.04a2.46 2.46 0 0 0 .632-1.937l1.215-.395a1 1 0 1 0-.31-.951l-1.214.394a2.47 2.47 0 0 0-1.646-1.196z"/></g>',
    'christmas-tree': '<g fill="none"><path fill="#6d4534" d="M19.157 29.988h-6.311c-.536 0-.943-.47-.826-.96l.515-2.13l3.374-1.059l3.56 1.059l.513 2.13c.108.49-.289.96-.825.96"/><path fill="#44911b" d="m14.86 7.19l-2.68 4.792c-.5.89.12 2.018 1.12 2.018h.608C11.747 14 10 15.592 10 17.56c0 .8.71 1.439 1.579 1.439h.144C9.116 19 7 21.227 7 23.97C7 25.65 8.294 27 9.878 27h12.244C23.716 27 25 25.639 25 23.97c.01-2.743-2.106-4.97-4.723-4.97h.144C21.3 19 22 18.352 22 17.56c0-1.959-1.747-3.56-3.908-3.56h.558c1 0 1.62-1.118 1.12-2.018L17.09 7.19c-.49-.89-1.73-.89-2.23 0"/><path fill="#f8312f" d="M18.982 18.306a1.29 1.29 0 1 0 0-2.58a1.29 1.29 0 0 0 0 2.58m-8.005 7.081a1.29 1.29 0 1 0 0-2.58a1.29 1.29 0 0 0 0 2.58m12.313-1.359a1.29 1.29 0 1 1-2.58 0a1.29 1.29 0 0 1 2.58 0"/><path fill="#fcd53f" d="M18.289 12.016a1.29 1.29 0 1 1-2.58 0a1.29 1.29 0 0 1 2.58 0m-4.313 5.274a1.29 1.29 0 1 0 0-2.58a1.29 1.29 0 0 0 0 2.58M16 23.254a1.29 1.29 0 1 0 0-2.58a1.29 1.29 0 0 0 0 2.58"/><path fill="#f9c23c" d="m17.005 3.09l.695.106a.43.43 0 0 1 .242.735l-.503.493a.43.43 0 0 0-.125.377l.116.695a.434.434 0 0 1-.628.455l-.619-.329a.43.43 0 0 0-.406 0l-.619.329a.434.434 0 0 1-.628-.455l.116-.695a.43.43 0 0 0-.126-.377l-.502-.493a.43.43 0 0 1 .242-.735l.696-.097a.44.44 0 0 0 .328-.232l.31-.628a.432.432 0 0 1 .773 0l.309.628a.48.48 0 0 0 .329.223"/></g>',
    'confetti-ball': '<g fill="none"><g clip-path="url(#SVGkRCCwb7V)"><path fill="#f9c23c" d="M3.95 20.36c-2.6-2.6-2.6-6.81 0-9.41s6.81-2.6 9.41 0l1.22 1.22l-9.41 9.41zm24.15 0c2.6-2.6 2.6-6.81 0-9.41c-2.59-2.6-6.81-2.6-9.41 0l-1.22 1.22l9.41 9.41z"/><path fill="#6d4534" d="M11.7 18.7c-2.6 2.6-5.54 3.87-6.57 2.85c-1.02-1.03.25-3.97 2.85-6.57s5.55-3.86 6.57-2.84s-.25 3.96-2.85 6.56m8.66 0c2.6 2.6 5.53 3.88 6.56 2.85s-.25-3.96-2.85-6.56s-5.54-3.87-6.56-2.85s.25 3.96 2.85 6.56"/><path fill="#f9c23c" d="M12.229 21.471a.71.71 0 1 1-1.42 0a.71.71 0 0 1 1.42 0M8.51 28.17a.71.71 0 1 0 0-1.42a.71.71 0 0 0 0 1.42M23 29a1 1 0 1 0 0-2a1 1 0 0 0 0 2"/><path fill="#00a6ed" d="M22.89 14.74a.716.716 0 0 1 .41.94c-.43 1.11-1.69 2.6-1.87 2.8q-.578.707-1.335 1.217a6 6 0 0 1-.765 1.693c-.22.33-.67.43-1 .21a.726.726 0 0 1-.21-1q.084-.128.158-.261a2.05 2.05 0 0 1-1.198-.469a1.9 1.9 0 0 1-.38-2.62c.62-.85 1.81-1.04 2.66-.42l.02.02a2.04 2.04 0 0 1 .745.932q.105-.112.205-.232q.001-.007.005-.01t.005-.01c.35-.4 1.33-1.62 1.62-2.38a.72.72 0 0 1 .93-.41m-4.07 4.038c.058-.474-.104-.642-.28-.768l-.02-.02a.458.458 0 0 0-.73.44c.02.12.08.23.18.3q.03.022.056.047c.17.12.383.194.794.001M16.005 30c.555 0 1.005-.448 1.005-1s-.45-1-1.005-1S15 28.448 15 29s.45 1 1.005 1M4.42 26.48a7.93 7.93 0 0 0 2.76-5.46c.11-1.46-.18-2.88-.81-4.15c.34-.48.75-.95 1.19-1.42c1.02 1.7 1.5 3.68 1.35 5.7a9.67 9.67 0 0 1-3.36 6.64c-.16.14-.36.21-.56.21c-.25 0-.49-.1-.66-.3a.87.87 0 0 1 .09-1.22"/><path fill="#f70a8d" d="M15.22 22.16c-.06.53.22 1.04.7 1.27c.43.21.61.72.4 1.14c-.14.32-.45.5-.78.5c-.12 0-.25-.02-.37-.08a2.96 2.96 0 0 1-1.68-3.04l.24-1.93c.05-.36-.06-.71-.31-.98s-.57-.4-.95-.4l-.54.01c-1.09.04-2.13-.56-2.67-1.53l-1.21-2.2c.44-.44.89-.82 1.33-1.17l1.39 2.53c.23.41.65.67 1.12.64l.55-.01c.84-.02 1.69.33 2.27.97s.85 1.49.75 2.35zm10.97 5.3c-.23 0-.46-.1-.63-.28c-2.67-2.88-2.53-7.37.28-10.09c.38.55.69 1.08.92 1.58c-1.84 2.08-1.86 5.26.07 7.34c.32.35.3.89-.05 1.22c-.17.15-.38.23-.59.23m-15.97 2.42c.13.1.29.15.45.15c.24 0 .47-.11.63-.32c1.33-1.84 1.61-4.18.73-6.27a.77.77 0 0 0-1.01-.41a.78.78 0 0 0-.41 1.01a4.87 4.87 0 0 1-.56 4.76c-.25.35-.17.83.17 1.08m9.29-4.491a.85.85 0 1 0 0-1.7a.85.85 0 0 0 0 1.7"/></g><defs><clipPath id="SVGkRCCwb7V"><path fill="#fff" d="M0 0h32v32H0z"/></clipPath></defs></g>',
    'fallen-leaf': '<g fill="none"><path fill="#f8312f" d="M27.91 8.01c-7.13 0-12.91 5.78-12.97 12.66l.06 8.57c0 .43.37.77.79.74C23.71 29.57 30 23.03 30 15.01v-7z"/><path fill="#ca0b4a" d="M19.06 24.92a.753.753 0 0 1-.61-1.19l9.42-13.21c.42-.59.64-1.29.64-2.01l-.01-3.75a.749.749 0 1 1 1.5 0l.02 3.75c0 1.04-.32 2.04-.92 2.89l-9.42 13.21c-.15.2-.38.31-.62.31"/><path fill="#e19747" d="M14.52 2.01c-4.56.04-8.39 3.89-8.39 8.61V12h4.63c5.31 0 9.65-4.24 9.92-9.47a.495.495 0 0 0-.49-.53zM6.24 17.02c3.13.02 5.76 2.67 5.76 5.91v1.08H8.82c-3.65 0-6.63-3.04-6.82-6.64c-.01-.19.14-.36.34-.36z"/><path fill="#d3883e" d="M17.23 4.47c.06.09.09.19.09.29c0 .16-.07.31-.21.41L8.37 11.4c-.56.4-1.22.61-1.91.61H4.5c-.28 0-.5-.23-.5-.5s.22-.49.5-.49h1.96c.48 0 .94-.15 1.33-.43l8.75-6.24c.22-.16.53-.1.69.12m-5.37 18.54h.63c.26 0 .49.2.51.46c.01.29-.21.53-.5.53h-.64c-.69 0-1.35-.21-1.91-.61l-4.26-3.04a.495.495 0 0 1-.11-.69c.01 0 .01-.01.01-.01c.16-.22.46-.27.68-.11l4.26 3.04c.39.28.85.43 1.33.43"/></g>',
    'fire': '<g fill="none"><path fill="#ff6723" d="M26 19.34c0 6.1-5.05 11.005-11.15 10.641c-6.269-.374-10.56-6.403-9.752-12.705c.489-3.833 2.286-7.12 4.242-9.67c.34-.445.689 3.136 1.038 2.742c.35-.405 3.594-6.019 4.722-7.991a.694.694 0 0 1 1.028-.213C18.394 3.854 26 10.277 26 19.34"/><path fill="#ffb02e" d="M23 21.851c0 4.042-3.519 7.291-7.799 7.144c-4.62-.156-7.788-4.384-7.11-8.739C9.07 14.012 15.48 10 15.48 10S23 14.707 23 21.851"/></g>',
    'full-moon': '<g fill="none"><path fill="#fcd53f" d="M30 16c0 7.732-6.268 14-14 14S2 23.732 2 16S8.268 2 16 2s14 6.268 14 14"/><path fill="#f9c23c" d="M15.5 7a1.5 1.5 0 1 0 0-3a1.5 1.5 0 0 0 0 3m-6 9a3.5 3.5 0 1 0 0-7a3.5 3.5 0 0 0 0 7M25 11.5a2.5 2.5 0 1 1-5 0a2.5 2.5 0 0 1 5 0M16.5 24a2.5 2.5 0 1 0 0-5a2.5 2.5 0 0 0 0 5m-6.311 4.74a14.05 14.05 0 0 1-5.439-4.405a3.5 3.5 0 1 1 5.439 4.406m14.693-1.918a14.04 14.04 0 0 0 4.073-5.507a3.5 3.5 0 0 0-4.074 5.507"/></g>',
    'glowing-star': '<g fill="#fcd53f"><path d="m28.979 17.003l-3.108.214c-.834.06-1.178 1.079-.542 1.608l2.388 1.955c.521.428 1.314.204 1.523-.428l.709-2.127c.219-.632-.292-1.273-.97-1.222M21.75 2.691l-.72 2.9c-.2.78.66 1.41 1.34.98l2.54-1.58c.55-.34.58-1.14.05-1.52l-1.78-1.29a.912.912 0 0 0-1.43.51M6.43 4.995l2.53 1.58c.68.43 1.54-.19 1.35-.98l-.72-2.9a.92.92 0 0 0-1.43-.52l-1.78 1.29c-.53.4-.5 1.19.05 1.53M4.185 20.713l2.29-1.92c.62-.52.29-1.53-.51-1.58l-2.98-.21a.92.92 0 0 0-.94 1.2l.68 2.09c.2.62.97.84 1.46.42m13.61 7.292l-1.12-2.77c-.3-.75-1.36-.75-1.66 0l-1.12 2.77c-.24.6.2 1.26.85 1.26h2.2a.92.92 0 0 0 .85-1.26"/><path d="m17.565 3.324l1.726 3.72c.326.694.967 1.18 1.717 1.29l4.056.624c1.835.278 2.575 2.53 1.293 3.859L23.268 16a2.28 2.28 0 0 0-.612 1.964l.71 4.374c.307 1.885-1.687 3.293-3.354 2.37l-3.405-1.894a2.25 2.25 0 0 0-2.21 0l-3.404 1.895c-1.668.922-3.661-.486-3.355-2.37l.71-4.375A2.28 2.28 0 0 0 7.736 16l-3.088-3.184c-1.293-1.34-.543-3.581 1.293-3.859l4.055-.625a2.3 2.3 0 0 0 1.717-1.29l1.727-3.719c.819-1.765 3.306-1.765 4.124 0"/></g>',
    'heart-with-ribbon': '<g fill="none"><path fill="#f92f60" d="M15.097 29.441c.534.3 1.178.284 1.709-.021c3.389-1.947 9.222-6.382 11.519-12.134C31.712 9.76 23.758 3.754 18.26 8.074c-.563.443-1.269.949-1.764 1.43c-.24.232-.66.256-.907.032c-.653-.59-1.653-1.336-2.299-1.773c-4.686-3.17-13.214 1.009-9.576 9.93c1.327 3.986 7.629 9.636 11.382 11.748"/><path fill="#ffb02e" d="m4.656 25.038l.88-.352a.5.5 0 0 1 .65.278l.366.915a.5.5 0 0 0 .923.011l1.623-3.786L8 20.994V19l-1.226 1.886l-2.057 1.936l-.702 1.544a.5.5 0 0 0 .641.672m10.688 0l-.88-.352a.5.5 0 0 0-.65.278l-.366.915a.5.5 0 0 1-.924.011l-1.627-3.797l.482-1.703L12 19l.917 1.873l2.375 1.968l.694 1.525a.5.5 0 0 1-.641.672"/><path fill="#ff822d" d="M4.688 22.885L6 20l2-1l2 1l-.923 2.154zm6.235-.731L10 20l2-1l2 1l1.311 2.885z"/><path fill="#ff6723" d="M4.027 21.75C5.803 21.75 7.58 20 7.58 20s-1.777-1.75-3.553-1.75c-.982 0-1.777.784-1.777 1.75s.795 1.75 1.777 1.75m11.946 0c-1.776 0-3.553-1.75-3.553-1.75s1.777-1.75 3.553-1.75c.982 0 1.777.784 1.777 1.75s-.795 1.75-1.777 1.75"/><path fill="#ffb02e" d="M29.029 15H18v5h8.938c.54-.866 1.01-1.773 1.387-2.714A9.3 9.3 0 0 0 29.029 15m-21.101.179c.04-.098.059-.202.078-.306l.012-.064A1 1 0 0 1 9 14h2a1 1 0 0 1 .994.873c.019.104.038.208.078.306L13 17.5l-.928 2.321c-.04.098-.059.202-.078.306l-.012.065A1 1 0 0 1 11 21H9a1 1 0 0 1-.982-.808l-.012-.065a1.6 1.6 0 0 0-.078-.306L7 17.5z"/><path fill="#fcd53f" d="M4 13c2 0 4 2 4 2v5s-.136.136-.371.336C6.959 20.906 5.479 22 4 22a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2m3.252 7a9 9 0 0 0-.78-.584C5.749 18.933 4.85 18.5 4 18.5a1.5 1.5 0 0 0 0 3c.85 0 1.748-.433 2.473-.916c.311-.208.578-.416.779-.584M16 13c-2 0-4 2-4 2v5s.136.136.371.336c.67.57 2.15 1.664 3.629 1.664a2 2 0 0 0 2-2v-5a2 2 0 0 0-2-2m-3.252 7c.201-.168.468-.376.78-.584c.724-.483 1.622-.916 2.472-.916a1.5 1.5 0 0 1 0 3c-.85 0-1.748-.433-2.473-.916a9 9 0 0 1-.779-.584"/></g>',
    'leaf-fluttering-in-wind': '<g fill="none"><path fill="#d3d3d3" d="M4.45 6.52a.47.47 0 0 1-.35-.15c-.2-.2-.2-.51 0-.71C6.47 3.3 9.61 2 12.96 2c1.23 0 2.46.18 3.63.54a.5.5 0 0 1 .33.62c-.08.27-.36.42-.62.33A11.8 11.8 0 0 0 12.96 3C9.88 3 6.98 4.2 4.81 6.38c-.1.1-.23.14-.36.14"/><path fill="#d3d3d3" d="M2.5 16.48c-.28 0-.5-.22-.5-.5C2 9.94 6.92 5.02 12.96 5.02c.28 0 .5.22.5.5s-.22.5-.5.5C7.47 6.02 3 10.49 3 15.98c0 .28-.22.5-.5.5m19.81 0c0 .28.22.5.5.5c1.49 0 2.92-.45 4.13-1.31A7.2 7.2 0 0 0 30 9.78c0-.27-.22-.5-.5-.5s-.5.22-.5.5c0 2.02-.99 3.91-2.63 5.08a6.2 6.2 0 0 1-3.56 1.12c-.28 0-.5.22-.5.5"/><path fill="#00d26a" d="M28 6.43V4.48l-.69.52h-5.35c-4.17 0-7.55 3.53-7.55 7.7v.43c0 .47.38.85.85.85h5.19A7.55 7.55 0 0 0 28 6.43M5 18.88v-2.87L6 17h7.89c6.15 0 11.14 4.99 11.14 11.14v.63c0 .69-.56 1.25-1.25 1.25h-7.64C9.99 30.02 5 25.03 5 18.88"/><path fill="#008463" d="M18.67 11.35a.514.514 0 0 1-.69-.21a.5.5 0 0 1 .2-.69l8.08-4.41c.44-.25.72-.71.72-1.22V2.53c0-.28.23-.51.51-.51s.51.23.51.51v2.3c0 .88-.48 1.68-1.25 2.11zm.08 14.77q.18.09.36.09c.26 0 .52-.14.65-.39c.2-.37.06-.82-.3-1.02l-11.9-6.5a2.05 2.05 0 0 1-1.06-1.79v-3.38c0-.41-.34-.75-.75-.75s-.75.34-.75.75v3.38c0 1.3.71 2.49 1.85 3.11z"/></g>',
    'maple-leaf': '<g fill="none"><path fill="#f8312f" d="m29.716 17.803l-2.32-.44a.212.212 0 0 1-.14-.31l2.16-3.47a.208.208 0 0 0-.19-.32l-4.07.37c-.14.01-.26-.12-.22-.26l.64-2.24a.208.208 0 0 0-.31-.23l-4.35 2.75c-.15.09-.34-.03-.32-.2l1.28-9.33c.02-.17-.16-.3-.31-.2l-3.29 2c-.1.06-.24.02-.29-.08l-1.86-3.73a.208.208 0 0 0-.37 0l-1.86 3.73c-.05.11-.19.15-.29.09l-3.4-2.01c-.15-.09-.34.04-.31.21l1.63 9.32c.03.17-.16.3-.31.21l-4.61-2.77c-.16-.1-.36.05-.31.23l.65 2.26c.04.14-.07.28-.22.26l-4.07-.37c-.17-.02-.28.17-.19.32l2.16 3.47a.2.2 0 0 1-.14.31l-2.32.44c-.18.03-.23.27-.07.38l6.54 4.29c.17.11.21.33.1.5l-1.93 2.75c-.09.13.04.31.19.25l8.38-3.06c.36-.13.76-.13 1.12 0l8.38 3.06c.15.06.29-.12.19-.25l-1.93-2.75a.36.36 0 0 1 .1-.5l6.54-4.29c.17-.12.12-.36-.06-.39"/><path fill="#ca0b4a" d="M15.946 11.273a1 1 0 0 1 1 1v8.12l5.443-2.8a1 1 0 0 1 .915 1.779l-6.358 3.27v6.33a1 1 0 1 1-2 0v-6.33l-6.357-3.27a1 1 0 0 1 .915-1.779l5.442 2.8v-8.12a1 1 0 0 1 1-1"/></g>',
    'moon-cake': '<g fill="none"><path fill="#6d4534" d="M27.608 18.168c0-1.07.44-2.17.17-3.16c-.27-1.02-1.21-1.76-1.73-2.65c-.52-.9-.7-2.09-1.43-2.82s-1.91-.91-2.82-1.43c-.89-.52-1.63-1.45-2.65-1.73c-.98-.26-2.09.17-3.15.17c-1.07 0-2.17-.44-3.16-.17c-1.02.27-1.76 1.21-2.65 1.73c-.9.52-2.09.7-2.82 1.43s-.91 1.91-1.43 2.82c-.52.89-1.45 1.63-1.73 2.65c-.26.98.17 2.09.17 3.16s-.44 2.17-.17 3.16c.27 1.02 1.21 1.76 1.73 2.65c.52.9.7 2.09 1.43 2.82s1.91.91 2.82 1.43c.89.52 1.63 1.45 2.65 1.73c.98.26 2.09-.17 3.16-.17s2.17.44 3.16.17c1.02-.27 1.76-1.21 2.65-1.73c.9-.52 2.09-.7 2.82-1.43s.91-1.91 1.43-2.82c.52-.89 1.45-1.63 1.73-2.65c.25-.99-.18-2.1-.18-3.16"/><path fill="#f3ad61" d="M27.728 13.998c0-1.08.44-2.2.17-3.19c-.27-1.03-1.22-1.78-1.74-2.68c-.53-.91-.71-2.11-1.45-2.85s-1.94-.92-2.85-1.45c-.9-.52-1.65-1.47-2.68-1.74c-.99-.27-2.11.17-3.18.17c-1.08 0-2.2-.44-3.19-.17c-1.03.27-1.78 1.22-2.68 1.74c-.92.53-2.11.71-2.85 1.45s-.92 1.93-1.45 2.85c-.52.9-1.47 1.65-1.74 2.67c-.27 1 .17 2.12.17 3.2s-.44 2.2-.17 3.19c.27 1.03 1.22 1.78 1.74 2.68c.53.91.71 2.11 1.45 2.85s1.94.92 2.85 1.45c.9.52 1.65 1.47 2.68 1.74c.99.27 2.11-.17 3.19-.17s2.2.44 3.19.17c1.03-.27 1.78-1.22 2.68-1.74c.91-.53 2.11-.71 2.85-1.45s.92-1.94 1.45-2.85c.52-.9 1.47-1.65 1.74-2.68c.26-1-.18-2.12-.18-3.19"/><path fill="#ffdea7" d="M24.978 14.838h-2.41v-1.69h2.41c.27 0 .49-.22.49-.49c0-4.61-3.75-8.37-8.37-8.37h-2.23c-4.61 0-8.37 3.75-8.37 8.37c0 .27.22.49.49.49h2.41v1.69h-2.39a.49.49 0 0 0-.49.49c0 4.61 3.75 8.37 8.37 8.37h2.23c4.61 0 8.37-3.75 8.37-8.37a.51.51 0 0 0-.51-.49m-10.1-9.56h2.23c3.9 0 7.11 3.05 7.36 6.89h-6.87v-4.4c1.26.13 2.42.74 3.24 1.69h-1.74a.49.49 0 0 0 0 .98h2.69c.18 0 .34-.09.43-.25c.09-.15.09-.34 0-.49a5.92 5.92 0 0 0-5.12-2.95a.49.49 0 0 0-.49.49v1.47h-1.24v-1.47a.49.49 0 0 0-.49-.49c-2.1 0-4.06 1.13-5.12 2.95c-.09.15-.09.34 0 .49s.25.25.43.25h2.69c.27 0 .49-.22.49-.49s-.21-.5-.48-.5h-1.74c.82-.95 1.98-1.56 3.24-1.69v4.4h-6.87c.26-3.84 3.46-6.88 7.36-6.88m-4.48 7.87h4.48c.27 0 .49-.22.49-.49v-2.96h1.24v2.95c0 .27.22.49.49.49h4.48v1.69h-4.48a.49.49 0 0 0-.49.49v2.95h-1.24v-2.95a.49.49 0 0 0-.49-.49h-4.48zm6.71 9.57h-2.23c-3.9 0-7.11-3.05-7.36-6.89h6.87v4.4a4.96 4.96 0 0 1-3.24-1.69h1.74a.49.49 0 0 0 0-.98h-2.7c-.18 0-.34.09-.43.25c-.09.15-.09.34 0 .49a5.92 5.92 0 0 0 5.12 2.95c.27 0 .49-.22.49-.49v-1.47h1.24v1.47c0 .27.22.49.49.49c2.1 0 4.06-1.13 5.12-2.95c.09-.15.09-.34 0-.49a.5.5 0 0 0-.43-.25h-2.69a.49.49 0 0 0 0 .98h1.74c-.82.95-1.98 1.56-3.24 1.69v-4.4h6.87c-.26 3.84-3.46 6.89-7.36 6.89"/></g>',
    'red-paper-lantern': '<g fill="none"><path fill="#635994" d="M12 28.5a1.5 1.5 0 0 0 1.5 1.5h5a1.5 1.5 0 0 0 1.5-1.5V27h-8z"/><path fill="#ff822d" d="M11.873 5A9 9 0 0 0 7 13v6a9 9 0 0 0 4.873 8h8.254A9 9 0 0 0 25 19v-6a9 9 0 0 0-4.873-8z"/><path fill="#ca0b4a" d="M22.708 7H9.292A9 9 0 0 0 8 8.873V9h16v-.127A9 9 0 0 0 22.708 7m2.069 4H7.223A9 9 0 0 0 7 13h18c0-.687-.077-1.357-.223-2M25 15H7v2h18zm0 4H7c0 .687.077 1.357.223 2h17.554A9 9 0 0 0 25 19m-1 4.127V23H8v.127A9 9 0 0 0 9.292 25h13.416A9 9 0 0 0 24 23.127"/><path fill="#635994" d="M12 3.5A1.5 1.5 0 0 1 13.5 2h5A1.5 1.5 0 0 1 20 3.5V5h-8z"/></g>',
    'rose': '<g fill="none"><path fill="#86d72f" d="M15 30h3.867c3.276 0 5.963-2.545 6.133-5.68a.297.297 0 0 0-.3-.32l-3.506.01A5.27 5.27 0 0 0 17 26.169V22l1.34-.65c.27-.13.27-.52 0-.65L17 20.03v-1.8h-2v6.73l-1.35.67c-.27.13-.27.52 0 .65l1.35.67z"/><path fill="#ca0b4a" d="M14.79 12.13h.86c.04 0 .08-.01.12-.02c.07.03.14.06.22.06h.87c2.13 0 3.86-1.73 3.86-3.86V2.54c0-.28-.22-.5-.5-.5h-.87c-1.57 0-2.91.94-3.52 2.28A3.82 3.82 0 0 0 12.31 2h-.86c-.29 0-.52.23-.52.51v5.76c0 2.13 1.73 3.86 3.86 3.86"/><path fill="#f8312f" d="M11 4.5s3 0 5 3c2-3 5-3 5-3h1.113c.682 0 1.108.646.805 1.258C22.484 6.63 22 7.712 22 9c0 .944.223 1.554.458 2.198c.263.72.542 1.482.542 2.802c0 2.5-1 5-7 5s-7-2.5-7-5c0-1.03.25-1.765.5-2.5s.5-1.47.5-2.5c0-1.201-.36-2.222-.757-3.063c-.318-.672.132-1.437.875-1.437z"/></g>',
    'shooting-star': '<g fill="none"><path fill="#533566" d="M26.33 30H5.67C3.64 30 2 28.36 2 26.33V5.67C2 3.64 3.64 2 5.67 2h13.646l5.651 2.038l3.044 2.17L30 13.63v12.7c0 2.03-1.64 3.67-3.67 3.67"/><path fill="#e1d8ec" d="M8.99 5.5a.5.5 0 1 1-1 0a.5.5 0 0 1 1 0M5.49 11a.5.5 0 1 0 0-1a.5.5 0 0 0 0 1m19.5 11.5a.5.5 0 1 1-1 0a.5.5 0 0 1 1 0m-1 4a.5.5 0 1 1-1 0a.5.5 0 0 1 1 0M4.49 25a.5.5 0 1 0 0-1a.5.5 0 0 0 0 1m23.5 1.5a.5.5 0 1 1-1 0a.5.5 0 0 1 1 0"/><path fill="#a38439" d="M30 5.67C30 3.64 28.36 2 26.33 2h-7.04L9.25 11.6L19.64 24L30 13.64z"/><path fill="#fcd53f" d="m11.03 11.82l2.08 1.87c.39.35.92.48 1.43.35l2.72-.69c1.23-.31 2.3.89 1.84 2.08l-1.09 2.82c-.18.46-.13.98.14 1.4l1.61 2.55c.7 1.1-.19 2.52-1.48 2.38l-2.65-.28a1.56 1.56 0 0 0-1.39.59l-1.64 2.1c-.8 1.03-2.43.68-2.74-.59l-.72-2.93a1.58 1.58 0 0 0-.91-1.07l-2.79-1.17c-1.17-.49-1.3-2.1-.22-2.77l2.39-1.48c.44-.27.72-.75.74-1.27l.1-2.79c.03-1.32 1.59-1.98 2.58-1.1"/></g>',
    'snowflake': '<path fill="#00a6ed" d="m23.564 18.9l5.112-1.36c.553-.15 1.137.15 1.288.71c.15.56-.182 1.12-.735 1.27l-3.11.83l2.224 1.27c.483.28.655.89.373 1.37s-.896.65-1.379.37l-2.224-1.27l.836 3.09c.15.56-.171 1.12-.735 1.27a1.04 1.04 0 0 1-1.278-.73l-1.368-5.08l-2.315-1.33a5.07 5.07 0 0 1-2.747 1.59v2.63l3.744 3.72c.402.4.402 1.06 0 1.46c-.403.4-1.067.4-1.47 0l-2.274-2.26V29a1.006 1.006 0 0 1-2.012 0v-2.54l-2.274 2.26c-.403.4-1.067.4-1.47 0a1.034 1.034 0 0 1 0-1.46l3.744-3.72v-2.63c-1.097-.22-2.033-.8-2.747-1.59l-2.305 1.32l-1.368 5.08c-.151.55-.725.88-1.278.73a1.04 1.04 0 0 1-.735-1.27l.836-3.09l-2.224 1.28A1.02 1.02 0 0 1 4.294 23a.976.976 0 0 1 .363-1.35l2.223-1.28l-3.109-.83a1.04 1.04 0 0 1-.735-1.27c.151-.55.725-.88 1.278-.73l5.112 1.36l2.315-1.33a4.8 4.8 0 0 1-.282-1.57c0-.55.11-1.08.282-1.55l-2.315-1.33l-5.112 1.36a1.04 1.04 0 0 1-1.278-.73c-.15-.56.182-1.12.735-1.27l3.11-.83l-2.224-1.28A1.004 1.004 0 0 1 4.294 9c.272-.48.896-.64 1.369-.37l2.234 1.28l-.836-3.09c-.15-.55.182-1.11.735-1.26s1.117.18 1.268.73l1.368 5.08l2.305 1.32a5.07 5.07 0 0 1 2.747-1.59V8.47L11.74 4.75a1.034 1.034 0 0 1 0-1.46a1.05 1.05 0 0 1 1.469 0l2.274 2.26V3a1.006 1.006 0 0 1 2.012 0v2.55l2.274-2.26a1.05 1.05 0 0 1 1.47 0c.402.4.402 1.06 0 1.46l-3.744 3.72v2.63a5.05 5.05 0 0 1 2.737 1.58l2.314-1.33l1.369-5.08c.151-.55.724-.88 1.278-.73c.553.15.886.72.735 1.27l-.836 3.09l2.224-1.27a1.02 1.02 0 0 1 1.379.37a1 1 0 0 1-.363 1.36l-2.223 1.27l3.109.83c.553.15.885.72.734 1.27c-.15.55-.724.88-1.277.73l-5.112-1.36l-2.314 1.33c.17.49.281 1.02.281 1.57s-.11 1.07-.281 1.57zM19.509 16c0-1.657-1.352-3-3.019-3a3.01 3.01 0 0 0-3.019 3c0 1.657 1.352 3 3.019 3a3.01 3.01 0 0 0 3.019-3"/>',
    'sparkler': '<g fill="none"><path fill="#533566" d="M26.29 2H5.68C3.65 2 2 3.65 2 5.68v20.61c0 2.03 1.65 3.68 3.68 3.68h20.61c2.03 0 3.68-1.65 3.68-3.68V5.68c0-2.03-1.64-3.68-3.68-3.68"/><path fill="#d3d3d3" d="M13.43 17.817L2.74 28.507c.34.46.79.83 1.3 1.09l10.59-10.59z"/><path fill="#fcd53f" d="M16.435 5.287a.445.445 0 0 0-.89 0v3.38a.445.445 0 1 0 .89 0zM12 7.5a.5.5 0 1 1-1 0a.5.5 0 0 1 1 0m8 18a.5.5 0 1 1-1 0a.5.5 0 0 1 1 0M6.5 13a.5.5 0 1 0 0-1a.5.5 0 0 0 0 1M26 20.5a.5.5 0 1 1-1 0a.5.5 0 0 1 1 0M6.5 21a.5.5 0 1 0 0-1a.5.5 0 0 0 0 1m19.53-8.5a.5.5 0 1 1-1 0a.5.5 0 0 1 1 0M12.48 26a.5.5 0 1 0 0-1a.5.5 0 0 0 0 1M21 7.5a.5.5 0 1 1-1 0a.5.5 0 0 1 1 0m3.245.762a.446.446 0 0 1 0 .63l-2.39 2.39a.446.446 0 0 1-.63-.63l2.39-2.39a.446.446 0 0 1 .63 0m-8.255 15.67c.246 0 .445.2.445.445v3.38a.445.445 0 0 1-.89 0v-3.38c0-.246.2-.445.445-.445M8.355 8.262a.445.445 0 1 0-.63.63l2.39 2.39a.446.446 0 0 0 .63-.63zm12.87 13.5a.446.446 0 0 1 .63 0l2.39 2.39a.446.446 0 0 1-.63.63l-2.39-2.39a.446.446 0 0 1 0-.63M4.75 16.072a.445.445 0 0 0 0 .89h3.38a.445.445 0 1 0 0-.89zm18.645.445c0-.246.2-.445.445-.445h3.38a.445.445 0 0 1 0 .89h-3.38a.445.445 0 0 1-.445-.445"/><path fill="#fcd53f" d="m22.98 13.267l-4.25.91c-.24.06-.45-.16-.4-.4l.91-4.25c.08-.37-.41-.58-.62-.26l-2.36 3.65c-.13.21-.44.21-.57 0l-2.36-3.65c-.21-.31-.7-.11-.62.26l.91 4.25c.06.24-.16.45-.4.4l-4.25-.91c-.37-.08-.58.41-.26.62l3.65 2.36c.21.13.21.44 0 .57l-3.65 2.36c-.31.21-.11.7.26.62l4.25-.91c.24-.06.45.16.4.4l-.91 4.25c-.08.37.41.58.62.26l2.36-3.65c.13-.21.44-.21.57 0l2.36 3.65c.21.31.7.11.62-.26l-.91-4.25c-.06-.24.16-.45.4-.4l4.25.91c.37.08.58-.41.26-.62l-3.65-2.36a.337.337 0 0 1 0-.57l3.65-2.36c.31-.21.11-.7-.26-.62"/></g>',
    'sparkles': '<path fill="#f9c23c" d="M10.52 7.052a1.17 1.17 0 0 1-.639-.636L8.93 4.257c-.178-.343-.69-.343-.858 0l-.952 2.16a1.28 1.28 0 0 1-.638.635l-1.214.524a.462.462 0 0 0 0 .838l1.214.524c.293.121.523.353.638.636l.952 2.169c.178.343.69.343.858 0l.952-2.17c.126-.282.356-.504.638-.635l1.214-.524a.462.462 0 0 0 0-.838zm15.054 6.503a3.73 3.73 0 0 1-1.922-1.977L20.79 4.81a1.432 1.432 0 0 0-2.58 0l-2.863 6.768a3.8 3.8 0 0 1-1.921 1.977l-3.622 1.64c-1.072.53-1.072 2.08 0 2.61l3.622 1.64a3.74 3.74 0 0 1 1.922 1.977l2.862 6.768a1.432 1.432 0 0 0 2.58 0l2.863-6.768a3.8 3.8 0 0 1 1.921-1.977l3.622-1.64c1.072-.53 1.072-2.08 0-2.61zM8.281 20.33c.16.392.454.696.822.872l1.55.725a.646.646 0 0 1 0 1.146l-1.55.725c-.368.176-.661.49-.822.872l-1.228 2.977a.61.61 0 0 1-1.106 0L4.72 24.67a1.66 1.66 0 0 0-.822-.872l-1.55-.725a.646.646 0 0 1 0-1.146l1.55-.725c.368-.176.661-.49.822-.872l1.228-2.977a.61.61 0 0 1 1.106 0z"/>',
    'teddy-bear': '<g fill="none"><path fill="#d3883e" d="M11.5 7.07a2.5 2.5 0 1 0 0-5a2.5 2.5 0 0 0 0 5m9 0a2.5 2.5 0 1 0 0-5a2.5 2.5 0 0 0 0 5m-2.937 8.491a3 3 0 0 1 4.123-.998l6.83 4.166a3 3 0 0 1-3.126 5.122l-6.829-4.167a3 3 0 0 1-.998-4.123M3.598 18.68a3 3 0 0 0 3 5.195l6.928-4a3 3 0 0 0-3-5.196z"/><path fill="#e19747" d="M24 10.152c0 4.418-3.582 5.918-8 5.918s-8-1.5-8-5.918s4.5-7.582 8-7.582s8 3.164 8 7.582"/><path fill="#ff822d" d="M24 10.152c0 4.418-3.582 5.918-8 5.918s-8-1.5-8-5.918s4.5-7.582 8-7.582s8 3.164 8 7.582"/><path fill="#e19747" d="M21.23 15.017c1.697-.902 2.77-2.446 2.77-4.865c0-4.418-4.5-7.582-8-7.582s-8 3.164-8 7.582c0 2.419 1.073 3.963 2.77 4.865a8 8 0 1 0 10.461 0"/><path fill="#d3883e" d="M7.54 22.52a3.5 3.5 0 0 1 4.898.718l.896 1.203a3.5 3.5 0 0 1-5.616 4.18l-.895-1.203a3.5 3.5 0 0 1 .717-4.897m16.931 0a3.5 3.5 0 0 0-4.897.718l-.896 1.203a3.5 3.5 0 0 0 5.615 4.18l.896-1.203a3.5 3.5 0 0 0-.718-4.897"/><path fill="#ffdea7" d="M21.856 5.212a1.5 1.5 0 0 0-2.38-1.738a9.2 9.2 0 0 1 2.38 1.738m-9.332-1.738a1.5 1.5 0 0 0-2.38 1.738a9.2 9.2 0 0 1 2.38-1.738M19.5 11.5c0 1.38-1.567 3-3.5 3s-3.5-1.62-3.5-3S14.067 9 16 9s3.5 1.12 3.5 2.5M21 22.07v.042a3.5 3.5 0 0 0-1.426 1.126l-.896 1.203a3.5 3.5 0 0 0-.69 2.219c-.61.264-1.282.41-1.988.41c-.702 0-1.37-.144-1.976-.405a3.5 3.5 0 0 0-.69-2.224l-.896-1.203A3.5 3.5 0 0 0 11 22.107v-.037a5 5 0 0 1 10 0m-9.736 2.08a2 2 0 0 0-3.209 2.39l.896 1.203a2 2 0 1 0 3.209-2.389zm12.282-.41a2 2 0 0 0-2.798.41l-.896 1.204a2 2 0 0 0 3.209 2.389l.895-1.204a2 2 0 0 0-.41-2.798"/><path fill="#000" d="M14 8.5a.5.5 0 1 1-1 0a.5.5 0 0 1 1 0m5 0a.5.5 0 1 1-1 0a.5.5 0 0 1 1 0m-3.958 1.799A.5.5 0 0 1 15.5 10h1a.5.5 0 0 1 .458.299c.053.121-.01.254-.104.347l-.5.5a.5.5 0 0 1-.708 0l-.5-.5c-.093-.093-.157-.226-.104-.347"/></g>',
    'wrapped-gift': '<g fill="none"><path fill="#fcd53f" d="M24.888 30H7.112A2.093 2.093 0 0 1 5 27.914V15l10.877-3.06L27 15v12.914C27 29.06 26.06 30 24.888 30"/><path fill="#f8312f" d="M27 5.847c0-3.384-4.045-5.106-6.466-2.763L16 7.479l-4.533-4.395C9.045.73 5 2.463 5 5.847C5 7.04 5.957 8 7.142 8L16 10.17L24.858 8A2.157 2.157 0 0 0 27 5.847"/><path fill="#ffb02e" d="M27.662 8H4.337C3.6 8 3 8.6 3 9.342v4.316C3 14.4 3.6 15 4.338 15h23.324C28.4 15 29 14.4 29 13.658V9.342C29 8.6 28.4 8 27.662 8"/><path fill="#ca0b4a" d="M16.005 3C14.345 3 13 4.37 13 6.06V30h6V6.06C19.01 4.37 17.666 3 16.005 3"/></g>',
}

# Each motif is a curated row of (icon name, pixel size, x offset, y offset) around the center.
MOTIF_COMPOSITIONS = {
    "snow": [("wrapped-gift", 52, -196, 6), ("snowflake", 58, -122, -6), ("christmas-tree", 94, 0, 0),
             ("bell", 50, 112, -2), ("snowflake", 40, 190, 8)],
    "lantern": [("sparkles", 44, -188, -4), ("red-paper-lantern", 70, -108, 0), ("red-paper-lantern", 98, 0, -6),
                ("red-paper-lantern", 70, 108, 0), ("sparkles", 44, 188, -4)],
    "petal": [("cherry-blossom", 52, -184, -2), ("rose", 60, -106, 0), ("heart-with-ribbon", 84, 0, 0),
              ("cherry-blossom", 70, 100, -6), ("cherry-blossom", 42, 186, 6)],
    "leaf": [("leaf-fluttering-in-wind", 56, -182, 0), ("fallen-leaf", 62, -102, -2), ("maple-leaf", 88, 0, -4),
             ("fallen-leaf", 62, 102, -2), ("leaf-fluttering-in-wind", 56, 182, 0)],
    "firework": [("confetti-ball", 54, -178, 2), ("sparkler", 68, -96, -2), ("sparkler", 88, 0, -4),
                 ("sparkler", 68, 96, -2), ("confetti-ball", 54, 178, 2)],
    "moon": [("sparkles", 42, -166, -6), ("moon-cake", 62, -98, 4), ("full-moon", 96, 0, -6),
             ("moon-cake", 62, 98, 4), ("sparkles", 42, 166, -6)],
    "ember": [("sparkles", 42, -168, -4), ("candle", 56, -94, 4), ("fire", 94, 0, -4),
              ("candle", 56, 94, 4), ("sparkles", 42, 168, -4)],
    "bubble": [("balloon", 64, -160, -4), ("confetti-ball", 48, -92, 4), ("bubbles", 88, 0, -2),
               ("teddy-bear", 62, 100, 2), ("balloon", 50, 174, -6)],
    "star": [("sparkles", 46, -170, -6), ("shooting-star", 64, -92, -4), ("glowing-star", 88, 0, -2),
             ("sparkles", 46, 170, -6)],
}
MOTIF_W, MOTIF_H = 640, 128


def _inline_icon(name: str, uid: str) -> str:
    body = ICONS[name]
    for i in set(re.findall(r'id="([^"]+)"', body)):
        body = body.replace(i, f"{i}_{uid}")
    return body


def _motif_svg(effect: str) -> str:
    parts = []
    for i, (name, size, dx, dy) in enumerate(MOTIF_COMPOSITIONS.get(effect, MOTIF_COMPOSITIONS["star"])):
        s = size / 32
        x = MOTIF_W / 2 + dx - size / 2
        y = MOTIF_H / 2 + dy - size / 2
        parts.append(
            f'<g transform="translate({x:.1f} {y:.1f}) scale({s:.4f})">'
            f'<g class="fl" style="animation-delay:{-0.7 * i:.1f}s">'
            f'{_inline_icon(name, f"{effect}{i}")}</g></g>')
    return ('<!-- Illustrations: Microsoft Fluent Emoji (MIT License) via Iconify -->'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{MOTIF_W}" height="{MOTIF_H}" '
            f'viewBox="0 0 {MOTIF_W} {MOTIF_H}">'
            '<style>.fl{animation:fl 5s ease-in-out infinite alternate}'
            '@keyframes fl{from{transform:translateY(2px)}to{transform:translateY(-3px)}}</style>'
            + "".join(parts) + '</svg>\n')


def write_motifs() -> tuple[dict, bool]:
    """Write festival illustration strips with content-hashed filenames (cache-proof)."""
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