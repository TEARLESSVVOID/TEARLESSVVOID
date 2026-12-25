#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
个人主页自动维护脚本（由 GitHub Actions 每天调用，本地也可直接运行）：
  1. 按当天日期（含农历）切换节日主题，SVG 化渲染 README 节日区块（徽章 + 详细祝福）
  2. 抓取最近更新的仓库与公开动态，写入 README
  3. 生成与主题同色的 SVG 区块标题（assets/headers/*.svg）
  4. 写出 docs/festival.json，供 GitHub Pages 主页同步节日主题与倒计时
"""
import datetime as dt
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
HEADERS_DIR = os.path.join(ROOT, "assets", "headers")
MOTIF_DIR = os.path.join(ROOT, "assets", "festival")

TZ_BJ = dt.timezone(dt.timedelta(hours=8))
TODAY = dt.datetime.now(TZ_BJ).date()

# --------------------------------------------------------------- 节日主题库
# gradient 供 capsule-render 横幅使用；accent 供主页与 SVG 标题取色；
# detail 为节日详细祝福语；date_label 由日期判定函数生成。
THEMES = {
    "default":   {"name": "虚无漫游", "emoji": "🌌", "tagline": "于虚无之中，用 AI 构建星图",
                  "detail": "寻常日子里，星图依然缓缓展开——把每个想法交给 AI，看它在虚空中亮起。",
                  "accent": "#8b7cf6", "gradient": "0:0f0c29,50:302b63,100:24243e"},
    "chunjie":   {"name": "春节", "emoji": "🧨", "tagline": "新岁启封，万事胜意",
                  "detail": "一元复始，万象更新。愿新的一年，每个想法都能落地生花。",
                  "accent": "#e63946", "gradient": "0:c1121f,100:f8b500"},
    "chuxi":     {"name": "除夕", "emoji": "🏮", "tagline": "辞旧迎新，灯火可亲",
                  "detail": "岁末最后一夜，灯火最暖。愿阖家团圆，旧愿皆已偿，新年胜旧年。",
                  "accent": "#f4a261", "gradient": "0:9d0208,100:d62828"},
    "yuanxiao":  {"name": "元宵", "emoji": "🍡", "tagline": "火树银花，月圆人圆",
                  "detail": "正月十五闹元宵，灯月交辉。愿此后诸事圆满，步步生光。",
                  "accent": "#ff8c42", "gradient": "0:ff6b35,100:f7c548"},
    "qingren":   {"name": "情人节", "emoji": "💝", "tagline": "代码与浪漫皆不可辜负",
                  "detail": "爱与被爱都是幸运。今天，把浪漫也分给代码一半。",
                  "accent": "#ff70a6", "gradient": "0:ff70a6,100:ffaf7b"},
    "qingming":  {"name": "清明", "emoji": "🌿", "tagline": "风清景明，慎终追远",
                  "detail": "天清气明，万物生辉。愿所念之人，安好如初。",
                  "accent": "#74a57f", "gradient": "0:134e5e,100:71b280"},
    "laodong":   {"name": "劳动节", "emoji": "🛠️", "tagline": "劳动最光荣，摸鱼最快乐",
                  "detail": "所有了不起的作品，都始于一次次不起眼的劳动。今天也请理直气壮地休息。",
                  "accent": "#f77f00", "gradient": "0:f77f00,100:fcbf49"},
    "ertong":    {"name": "儿童节", "emoji": "🎈", "tagline": "永远好奇，永远年轻",
                  "detail": "童心未泯是件值得骄傲的事。愿我们永远好奇，永远热泪盈眶。",
                  "accent": "#ff6b9d", "gradient": "0:ff9a9e,100:fad0c4"},
    "duanwu":    {"name": "端午", "emoji": "🐲", "tagline": "粽叶飘香，龙舟竞渡",
                  "detail": "粽香艾绿，仲夏端阳。愿百毒不侵，诸事顺遂。",
                  "accent": "#2a9d8f", "gradient": "0:1d976c,100:93f9b9"},
    "qixi":      {"name": "七夕", "emoji": "🌠", "tagline": "银河为证，星语心愿",
                  "detail": "迢迢牵牛星，皎皎河汉女。愿天下有情人终成眷属。",
                  "accent": "#c77dff", "gradient": "0:654ea3,100:eaafc8"},
    "zhongqiu":  {"name": "中秋", "emoji": "🥮", "tagline": "皓月当空，千里共婵娟",
                  "detail": "海上生明月，天涯共此时。愿人月两团圆。",
                  "accent": "#ffd166", "gradient": "0:141e30,100:243b55"},
    "chongyang": {"name": "重阳", "emoji": "🍂", "tagline": "登高望远，秋色正好",
                  "detail": "遍插茱萸，登高怀远。愿岁岁年年，长长久久。",
                  "accent": "#e9c46a", "gradient": "0:b79891,100:94716b"},
    "guoqing":   {"name": "国庆节", "emoji": "🇨🇳", "tagline": "山河远阔，国泰民安",
                  "detail": "与国同庆，与月同辉。愿山河无恙，家国梦圆。",
                  "accent": "#e63946", "gradient": "0:d31027,100:ea384d"},
    "wansheng":  {"name": "万圣夜", "emoji": "🎃", "tagline": "不给糖，就捣蛋",
                  "detail": "南瓜灯已经点亮，今晚允许一切古怪又可爱的存在出没。",
                  "accent": "#ff7518", "gradient": "0:2b0f3a,100:ff7518"},
    "shengdan":  {"name": "圣诞", "emoji": "🎄", "tagline": "Merry Christmas · 平安喜乐",
                  "detail": "铃儿响叮当，长袜里藏着惊喜。愿平安与快乐与你同在。",
                  "accent": "#c1121f", "gradient": "0:c1121f,100:2a9d8f"},
    "kuannian":  {"name": "跨年夜", "emoji": "✨", "tagline": "旧岁将尽，万象更新",
                  "detail": "今夜零点的钟声，是旧年的谢幕，也是新年的序章。",
                  "accent": "#ffd166", "gradient": "0:fc466b,100:3f5efb"},
    "yuandan":   {"name": "元旦", "emoji": "🎉", "tagline": "一元复始，旭日初升",
                  "detail": "旧页翻过，新篇开启。愿今年所有的努力，都是明年的惊喜。",
                  "accent": "#4cc9f0", "gradient": "0:0093e9,100:80d0c7"},
}

# 每个节日对应的动态氛围效果（README 装饰图案 + 网站粒子动画共用同一套分类）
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

# --------------------------------------------------------------- 节日判定

LUNAR_KEYS = {"chuxi", "chunjie", "yuanxiao", "duanwu", "qixi", "zhongqiu", "chongyang"}
LUNAR_MONTHS_CN = ["正月", "二月", "三月", "四月", "五月", "六月",
                   "七月", "八月", "九月", "十月", "冬月", "腊月"]
LUNAR_DAYS_CN = ["初一", "初二", "初三", "初四", "初五", "初六", "初七", "初八", "初九", "初十",
                 "十一", "十二", "十三", "十四", "十五", "十六", "十七", "十八", "十九", "二十",
                 "廿一", "廿二", "廿三", "廿四", "廿五", "廿六", "廿七", "廿八", "廿九", "三十"]


def qingming_date(year: int) -> dt.date:
    """寿星通用公式计算 21 世纪清明节气日期。"""
    y = year % 100
    day = int(y * 0.2422 + 4.81) - y // 4
    return dt.date(year, 4, day)


def lunar_ymd(d: dt.date) -> tuple[int, int]:
    ld = LunarDate.from_solar_date(d.year, d.month, d.day)
    return ld.month, ld.day


def is_chuxi(d: dt.date) -> bool:
    """除夕 = 农历正月初一的前一天。"""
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
        return "12月24日至26日"
    if key in LUNAR_KEYS:
        lm, lday = lunar_ymd(d)
        return f"农历{LUNAR_MONTHS_CN[lm - 1]}{LUNAR_DAYS_CN[lday - 1]}"
    return f"{d.month}月{d.day}日"


def next_festival(d: dt.date, current_key: str) -> tuple[str | None, int | None]:
    """向后查找下一个节日（跳过当前主题），返回 (名称, 距今天数)。"""
    for i in range(1, 400):
        nd = d + dt.timedelta(days=i)
        key = detect_festival(nd)
        if key != "default" and key != current_key:
            return THEMES[key]["name"], i
    return None, None

# --------------------------------------------------------------- GitHub API


def api(url: str):
    headers = {"User-Agent": f"{OWNER}-profile-bot",
               "Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))

# --------------------------------------------------------------- SVG 工具


def _badge(label: str, value: str, color: str, logo: str = "") -> str:
    """shields.io 徽章（SVG）URL，color 为不带 # 的十六进制色值。"""
    extra = f"&logo={logo}&logoColor=white" if logo else ""
    return (f"https://img.shields.io/badge/{quote(label, safe='')}-"
            f"{quote(value, safe='')}-{color}"
            f"?style=for-the-badge&labelColor=0d1117{extra}")


def _header_svg(text: str, accent: str) -> str:
    """生成区块标题 SVG（英文大写字母 + 主题色渐变）。"""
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


def write_headers(key: str) -> bool:
    """按主题色生成 README 区块标题 SVG，内容无变化时不写入。"""
    t = THEMES[key]
    os.makedirs(HEADERS_DIR, exist_ok=True)
    changed = False
    for slug, text in (("portal", "STELLAR PORTAL"), ("repos", "RECENTLY UPDATED"),
                       ("activity", "RECENT ACTIVITY")):
        svg = _header_svg(text, t["accent"])
        path = os.path.join(HEADERS_DIR, f"{slug}.svg")
        old = None
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                old = f.read()
        if svg != old:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(svg)
            changed = True
    return changed


def _star_path(x: float, y: float, r: float) -> str:
    k = r * 0.28
    return (f"M{x} {y-r}L{x+k} {y-k}L{x+r} {y}L{x+k} {y+k}"
            f"L{x} {y+r}L{x-k} {y+k}L{x-r} {y}L{x-k} {y-k}Z")


def _motif_svg(effect: str) -> str:
    """节日专属氛围装饰条（640x84），不同节日不同图案，带轻微闪烁动画。"""
    W, H = 640, 84
    parts = []
    if effect == "snow":
        for x, y, r in ((58, 26, 8), (150, 58, 5), (252, 22, 9), (352, 62, 6),
                        (462, 26, 10), (556, 56, 6), (612, 20, 5), (104, 72, 4), (410, 74, 5)):
            lines = "".join(
                f'<line x1="{-r}" y1="0" x2="{r}" y2="0" transform="translate({x} {y}) rotate({a})"/>'
                for a in (0, 60, 120))
            parts.append(f'<g class="f" stroke="#e8f4ff" stroke-width="1.5" stroke-linecap="round" opacity="0.8">{lines}</g>')
        for x, y, r in ((200, 40, 2), (300, 34, 1.6), (500, 44, 2.2), (70, 54, 1.5)):
            parts.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#dbeafe" opacity="0.7"/>')
    elif effect == "lantern":
        for x, y, s, c in ((90, 30, 1.15, "#e63946"), (260, 22, 0.9, "#f4a261"),
                           (430, 32, 1.25, "#e63946"), (585, 24, 0.95, "#f4a261")):
            parts.append(
                f'<g class="f" transform="translate({x} {y}) scale({s})">'
                f'<line x1="0" y1="-26" x2="0" y2="-10" stroke="#f7c548" stroke-width="1.5"/>'
                f'<rect x="-12" y="-10" width="24" height="28" rx="12" fill="{c}" opacity="0.92"/>'
                f'<rect x="-7" y="-13" width="14" height="4" rx="2" fill="#f7c548"/>'
                f'<rect x="-7" y="18" width="14" height="4" rx="2" fill="#f7c548"/>'
                f'<line x1="0" y1="22" x2="0" y2="34" stroke="#f7c548" stroke-width="1.5"/>'
                f'<ellipse cx="0" cy="4" rx="5" ry="8" fill="#ffd166" opacity="0.35"/></g>')
        for x, y, r in ((175, 48, 2), (345, 56, 2.4), (510, 50, 1.8)):
            parts.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#f7c548" opacity="0.75"/>')
    elif effect == "petal":
        for x, y, r, c in ((80, 34, 20, "#ff8fab"), (190, 58, -25, "#ffc2d1"),
                           (300, 26, 35, "#ff8fab"), (420, 56, -15, "#ffd6e0"),
                           (530, 30, 28, "#ff8fab"), (600, 62, -30, "#ffc2d1")):
            parts.append(f'<g class="f" transform="translate({x} {y}) rotate({r})">'
                         f'<ellipse cx="0" cy="0" rx="7" ry="3.2" fill="{c}" opacity="0.9"/>'
                         f'<path d="M-7 0 Q0 4 7 0" stroke="#ffffff" stroke-opacity="0.35" fill="none"/></g>')
        for x, y, r in ((140, 22, 1.6), (360, 44, 1.4), (480, 66, 1.6)):
            parts.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#ffd6e0" opacity="0.8"/>')
    elif effect == "leaf":
        for x, y, r, c in ((80, 36, 18, "#e9c46a"), (200, 56, -24, "#f4a261"),
                           (320, 28, 30, "#74a57f"), (440, 58, -18, "#e9c46a"),
                           (550, 32, 24, "#74a57f"), (612, 62, -28, "#f4a261")):
            parts.append(f'<g class="f" transform="translate({x} {y}) rotate({r})">'
                         f'<path d="M0 -6 C 8 -2 8 2 0 6 C -8 2 -8 -2 0 -6 Z" fill="{c}" opacity="0.88"/></g>')
        for x, y, r in ((150, 20, 1.8), (380, 48, 1.6), (500, 66, 1.8)):
            parts.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#f7d08a" opacity="0.75"/>')
    elif effect == "firework":
        for cx, cy, rad, c in ((120, 44, 28, "#ffd166"), (320, 34, 34, "#ff6b6b"),
                               (500, 48, 26, "#80d0ff")):
            rays = "".join(
                f'<line x1="0" y1="0" x2="{rad}" y2="0" transform="rotate({a})"/>'
                for a in range(0, 360, 30))
            dots = "".join(
                f'<circle cx="{rad}" cy="0" r="2" transform="rotate({a})"/>'
                for a in range(15, 360, 60))
            parts.append(f'<g class="f" transform="translate({cx} {cy})" stroke="{c}" '
                         f'stroke-width="1.8" stroke-linecap="round" opacity="0.88">{rays}</g>')
            parts.append(f'<g transform="translate({cx} {cy})" fill="#ffffff" opacity="0.7">{dots}</g>')
    elif effect == "moon":
        parts.append('<circle cx="554" cy="42" r="46" fill="#ffe8a3" opacity="0.12"/>')
        parts.append('<g class="f"><circle cx="554" cy="42" r="26" fill="#ffe8a3" opacity="0.92"/>'
                     '<circle cx="545" cy="36" r="5" fill="#e6c97a" opacity="0.5"/>'
                     '<circle cx="562" cy="48" r="7" fill="#e6c97a" opacity="0.4"/></g>')
        for x, y in ((120, 40), (240, 24), (350, 54), (450, 28), (70, 62)):
            parts.append(f'<path class="f" d="{_star_path(x, y, 4 if x % 100 < 50 else 3)}" fill="#ffd166" opacity="0.85"/>')
        parts.append('<ellipse cx="180" cy="66" rx="60" ry="8" fill="#ffffff" opacity="0.06"/>')
        parts.append('<ellipse cx="420" cy="70" rx="80" ry="9" fill="#ffffff" opacity="0.05"/>')
    elif effect == "ember":
        for x, y, r, c in ((70, 48, 5, "#ffb703"), (160, 28, 3.5, "#ff7518"),
                           (260, 58, 4.5, "#ffd166"), (350, 36, 3, "#ff7518"),
                           (460, 54, 5, "#ffb703"), (550, 30, 4, "#ffd166"), (612, 58, 3, "#ff7518")):
            parts.append(f'<path class="f" d="{_star_path(x, y, r)}" fill="{c}" opacity="0.9"/>')
        for x, y, r in ((115, 66, 2), (210, 44, 1.6), (305, 22, 1.8), (410, 70, 2), (505, 46, 1.6)):
            parts.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#ff7518" opacity="0.7"/>')
    elif effect == "bubble":
        for x, y, r, c in ((90, 44, 14, "#ffd166"), (200, 30, 9, "#ff8fab"),
                           (310, 52, 17, "#80d0ff"), (430, 32, 11, "#c77dff"),
                           (545, 50, 15, "#74c69d")):
            parts.append(f'<g class="f"><circle cx="{x}" cy="{y}" r="{r}" fill="{c}" fill-opacity="0.18" '
                         f'stroke="{c}" stroke-opacity="0.65"/>'
                         f'<circle cx="{x-r*0.35}" cy="{y-r*0.35}" r="{r*0.22}" fill="#ffffff" opacity="0.55"/></g>')
    else:  # star
        pts = [(70, 40), (180, 26), (300, 52), (420, 28), (540, 46), (610, 60)]
        poly = " ".join(f"{x},{y}" for x, y in pts)
        parts.append(f'<polyline points="{poly}" fill="none" stroke="#8b7cf6" stroke-opacity="0.55" stroke-width="1.2"/>')
        for i, (x, y) in enumerate(pts):
            parts.append(f'<path class="f" d="{_star_path(x, y, 5 if i % 2 == 0 else 3.5)}" fill="#b9a8ff" opacity="0.9"/>')
            parts.append(f'<circle cx="{x}" cy="{y}" r="1.6" fill="#ffffff" opacity="0.8"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
            '<style>.f{animation:tw 2.8s ease-in-out infinite alternate}'
            '@keyframes tw{from{opacity:.55}to{opacity:1}}</style>'
            + "".join(parts) + '</svg>\n')


def write_motifs() -> bool:
    """生成全部节日氛围装饰 SVG（内容稳定，仅缺失或变化时写入）。"""
    os.makedirs(MOTIF_DIR, exist_ok=True)
    changed = False
    for effect in MOTIF_EFFECTS:
        svg = _motif_svg(effect)
        path = os.path.join(MOTIF_DIR, f"{effect}.svg")
        old = None
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                old = f.read()
        if svg != old:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(svg)
            changed = True
    return changed


def _header_img(slug: str, alt: str) -> str:
    return (f'<p align="center">\n'
            f'  <img width="420" src="assets/headers/{slug}.svg" alt="{alt}" />\n'
            f'</p>')

# --------------------------------------------------------------- README 区块


def build_festival_section(key: str, today: dt.date) -> str:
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
    badge_row = "<p align=\"center\">\n  " + "\n  ".join(badges) + "\n</p>"
    motif = (f'<p align="center">\n'
             f'  <img width="560" src="assets/festival/{effect}.svg" alt="" />\n'
             f'</p>')

    return (f'<p align="center">\n'
            f'  <img width="100%" src="{banner}" alt="TEARLESSVVOID" />\n'
            f'</p>\n\n'
            f'{badge_row}\n\n'
            f'{motif}\n\n'
            f'> **{t["name"]}** — {t["tagline"]}。{t["detail"]}')


def build_portal_section(key: str) -> str:
    accent = THEMES[key]["accent"].lstrip("#")
    return (f'<p align="center">\n'
            f'  <img width="420" src="assets/headers/portal.svg" alt="STELLAR PORTAL" />\n'
            f'</p>\n\n'
            f'<p align="center">\n'
            f'  <a href="{SITE_URL}"><img src="{_badge("STELLAR PORTAL", "tearlessvvoid.github.io/TEARLESSVVOID", accent, logo="githubpages")}" alt="STELLAR PORTAL" /></a>\n'
            f'  <img src="https://komarev.com/ghpvc/?username={OWNER}&color={accent}&style=for-the-badge&label=VISITORS" alt="VISITORS" />\n'
            f'</p>')


def _pushed_label(value: str) -> str:
    try:
        when = (dt.datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
                .replace(tzinfo=dt.timezone.utc).astimezone(TZ_BJ))
        return f"{when:%m-%d}"
    except Exception:
        return "—"


def build_repos_section() -> str:
    header = _header_img("repos", "RECENTLY UPDATED") + "\n\n"
    try:
        repos = api(f"https://api.github.com/users/{OWNER}/repos?sort=pushed&per_page=50")
    except Exception:
        return header + "_Repository list is temporarily unavailable — retrying automatically._"
    repos = [r for r in repos if r["name"] != OWNER][:6]
    if not repos:
        return header + "_No public repositories yet._"

    rows = ["| REPOSITORY | ABOUT | UPDATED |", "| :-- | :-- | :--: |"]
    for r in repos:
        name = r["name"]
        desc = (r.get("description") or "—").replace("|", "／").replace("\n", " ").strip()
        if len(desc) > 56:
            desc = desc[:53] + "…"
        meta = []
        if r.get("language"):
            meta.append(f"`{r['language']}`")
        if r.get("stargazers_count"):
            meta.append(f"★ {r['stargazers_count']}")
        if meta:
            about = f"{desc} · " + " · ".join(meta) if desc != "—" else " · ".join(meta)
        else:
            about = desc
        rows.append(f"| [**{name}**](https://github.com/{OWNER}/{name}) | {about} | `{_pushed_label(r.get('pushed_at', ''))}` |")
    return header + "\n".join(rows)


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
        return f"created {ref_type or 'branch'} `{payload.get('ref') or ''}` in"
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


def build_activity_section() -> str:
    header = _header_img("activity", "RECENT ACTIVITY") + "\n\n"
    try:
        events = api(f"https://api.github.com/users/{OWNER}/events/public?per_page=40")
    except Exception:
        return header + "_Activity feed is temporarily unavailable — retrying automatically._"
    rows = ["| WHEN | ACTIVITY | REPO |", "| :--: | :-- | :-- |"]
    for e in events:
        text = _event_text(e)
        if not text:
            continue
        repo_full = e["repo"]["name"]
        repo_name = repo_full.split("/")[-1]
        when = (dt.datetime.strptime(e["created_at"], "%Y-%m-%dT%H:%M:%SZ")
                .replace(tzinfo=dt.timezone.utc).astimezone(TZ_BJ))
        rows.append(f"| `{when:%m-%d}` | {text} | [{repo_name}](https://github.com/{repo_full}) |")
        if len(rows) == 10:
            break
    if len(rows) == 2:
        return header + "_No public activity recently._"
    return header + "\n".join(rows)

# --------------------------------------------------------------- festival.json


def write_festival_json(key: str, today: dt.date) -> bool:
    t = THEMES[key]
    next_name, next_days = next_festival(today, key)
    data = {"key": key, "name": t["name"], "tagline": t["tagline"],
            "detail": t["detail"], "date_label": festival_date_label(key, today),
            "accent": t["accent"], "gradient": t["gradient"], "effect": effect_of(key)}
    if next_name and next_days is not None:
        data["next"] = {"name": next_name, "in_days": next_days}
    os.makedirs(os.path.dirname(FESTIVAL_JSON_PATH), exist_ok=True)
    new = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    old = None
    if os.path.exists(FESTIVAL_JSON_PATH):
        with open(FESTIVAL_JSON_PATH, encoding="utf-8") as f:
            old = f.read()
    if new != old:
        with open(FESTIVAL_JSON_PATH, "w", encoding="utf-8", newline="\n") as f:
            f.write(new)
        return True
    return False

def write_theme_css(key: str) -> bool:
    """把当日主题色提前写进 CSS，页面首帧即为节日色，避免刷新时闪回默认色。"""
    accent = THEMES[key]["accent"]
    new = ("/* 由 scripts/update_profile.py 自动生成，请勿手改 */\n"
           f":root {{ --accent: {accent}; }}\n")
    old = None
    if os.path.exists(THEME_CSS_PATH):
        with open(THEME_CSS_PATH, encoding="utf-8") as f:
            old = f.read()
    if new != old:
        with open(THEME_CSS_PATH, "w", encoding="utf-8", newline="\n") as f:
            f.write(new)
        return True
    return False

# --------------------------------------------------------------- 主流程


def replace_section(text: str, name: str, content: str) -> str:
    pattern = re.compile(rf"(?s)(<!-- {name}:START -->\n).*?(<!-- {name}:END -->)")
    return pattern.sub(lambda m: m.group(1) + content + "\n" + m.group(2),
                       text, count=1)


def main():
    key = detect_festival(TODAY)
    theme = THEMES[key]
    with open(README_PATH, encoding="utf-8") as f:
        readme = f.read()

    changed = write_festival_json(key, TODAY)
    changed |= write_theme_css(key)
    changed |= write_headers(key)
    changed |= write_motifs()
    new_readme = replace_section(readme, "FESTIVAL", build_festival_section(key, TODAY))
    new_readme = replace_section(new_readme, "PORTAL", build_portal_section(key))
    new_readme = replace_section(new_readme, "REPOS", build_repos_section())
    new_readme = replace_section(new_readme, "ACTIVITY", build_activity_section())
    if new_readme != readme:
        with open(README_PATH, "w", encoding="utf-8", newline="\n") as f:
            f.write(new_readme)
        changed = True

    print(f"今日主题: {key} ({theme['name']}) | 内容变更: {'有' if changed else '无'}")


if __name__ == "__main__":
    main()
