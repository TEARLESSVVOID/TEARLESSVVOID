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
import base64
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
MOTIF_SRC_DIR = os.path.join(ROOT, "assets", "motifs")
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
    # The events feed is not guaranteed newest-first: sort by time and drop the
    # profile repo itself so its auto-update pushes never flood the activity list.
    events = sorted((e for e in events_raw if e.get("repo", {}).get("name") != f"{OWNER}/{OWNER}"),
                    key=lambda e: e.get("created_at", ""), reverse=True)
    activity = [a for a in (_norm_activity(e) for e in events) if a][:10]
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



# Real photographs (see assets/motifs) wrapped in a rounded, accent-bordered SVG banner.
MOTIF_W, MOTIF_H = 640, 200

MOTIF_CREDITS = {
    "snow": "Christmas Lights by Joanna Kosinska (CC0) — stocksnap.io/photo/christmas-lights-QAO7TLCIYC",
    "lantern": "Red Chinese lanterns (CC0) — rawpixel.com/image/5917251",
    "petal": "Cherry blossom branches by Atsuo Watanabe (CC0) — wordpress.org/photos/photo/55169e61fd",
    "leaf": "Falling Autumn by Altered Reality (CC0) — stocksnap.io/photo/falling-autumn-4Y9AWZZSIB",
    "firework": "Fireworks Lights by Aaron Burden (CC0) — stocksnap.io/photo/fireworks-lights-FJKMZCB8FG",
    "moon": "Full moon over the sea (CC0) via Openverse",
    "ember": "Campfire at dusk — Unsplash photo-1475483768296-6163e08872a1",
    "bubble": "Colorful balloons — Unsplash photo-1530103862676-de8c9debad1d",
    "star": "Milky Way over snowy peaks — Unsplash photo-1519681393784-d120267933ba",
}


def _motif_svg(effect: str, accent: str) -> str:
    with open(os.path.join(MOTIF_SRC_DIR, f"{effect}.jpg"), "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    credit = MOTIF_CREDITS.get(effect, "CC0 / Unsplash")
    return (
        f"<!-- Photograph: {credit} -->"
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{MOTIF_W}" height="{MOTIF_H}" viewBox="0 0 {MOTIF_W} {MOTIF_H}">'
        "<defs>"
        f'<clipPath id="clip"><rect width="{MOTIF_W}" height="{MOTIF_H}" rx="18"/></clipPath>'
        '<linearGradient id="fade" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0.45" stop-color="#05040c" stop-opacity="0"/>'
        '<stop offset="1" stop-color="#05040c" stop-opacity="0.5"/></linearGradient>'
        '<radialGradient id="vig" cx="0.5" cy="0.42" r="0.78">'
        '<stop offset="0.55" stop-color="#000000" stop-opacity="0"/>'
        '<stop offset="1" stop-color="#000000" stop-opacity="0.38"/></radialGradient>'
        "</defs>"
        '<g clip-path="url(#clip)">'
        f'<image x="0" y="0" width="{MOTIF_W}" height="{MOTIF_H}" '
        f'href="data:image/jpeg;base64,{b64}" '
        'preserveAspectRatio="xMidYMid slice"/>'
        f'<rect width="{MOTIF_W}" height="{MOTIF_H}" fill="url(#vig)"/>'
        f'<rect width="{MOTIF_W}" height="{MOTIF_H}" fill="url(#fade)"/>'
        f'<rect x="0.9" y="0.9" width="{MOTIF_W - 1.8}" height="{MOTIF_H - 1.8}" rx="17.1" '
        f'fill="none" stroke="{accent}" stroke-opacity="0.6" stroke-width="1.8"/>'
        "</g></svg>\n"
    )


def write_motifs(key: str) -> tuple[dict, bool]:
    """Write the current festival's photo banner with a content-hashed filename (cache-proof)."""
    os.makedirs(MOTIF_DIR, exist_ok=True)
    effect = effect_of(key)
    svg = _motif_svg(effect, THEMES[key]["accent"])
    fname = f"{effect}-{_hash(svg)}.svg"
    names = {effect: fname}
    changed = _write_if_changed(os.path.join(MOTIF_DIR, fname), svg)
    for f in os.listdir(MOTIF_DIR):
        if f != fname:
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
    motif_files, m_changed = write_motifs(key)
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