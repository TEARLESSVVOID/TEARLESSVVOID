#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
个人主页自动维护脚本（由 GitHub Actions 每天调用，本地也可直接运行）：
  1. 按当天日期（含农历）切换节日主题：横幅渐变色 + 问候语
  2. 抓取最近更新的仓库，写入 README 的 REPOS 区块
  3. 抓取最近的公开活动，写入 README 的 ACTIVITY 区块
  4. 生成 docs/festival.json，供 GitHub Pages 主页同步节日主题
"""
import datetime as dt
import json
import os
import re
import urllib.request

from lunardate import LunarDate

OWNER = "TEARLESSVVOID"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
README_PATH = os.path.join(ROOT, "README.md")
FESTIVAL_JSON_PATH = os.path.join(ROOT, "docs", "festival.json")

TZ_BJ = dt.timezone(dt.timedelta(hours=8))
TODAY = dt.datetime.now(TZ_BJ).date()

# --------------------------------------------------------------- 节日主题库
# gradient 供 capsule-render 横幅使用；accent 供 Pages 主页取色
THEMES = {
    "default":   {"name": "虚无漫游", "emoji": "🌌", "tagline": "于虚无之中，用 AI 构建星图",
                  "accent": "#8b7cf6", "gradient": "0:0f0c29,50:302b63,100:24243e"},
    "chunjie":   {"name": "春节", "emoji": "🧨", "tagline": "新岁启封，万事胜意",
                  "accent": "#e63946", "gradient": "0:c1121f,100:f8b500"},
    "chuxi":     {"name": "除夕", "emoji": "🏮", "tagline": "辞旧迎新，灯火可亲",
                  "accent": "#f4a261", "gradient": "0:9d0208,100:d62828"},
    "yuanxiao":  {"name": "元宵", "emoji": "🍡", "tagline": "火树银花，月圆人圆",
                  "accent": "#ff8c42", "gradient": "0:ff6b35,100:f7c548"},
    "qingren":   {"name": "情人节", "emoji": "💝", "tagline": "代码与浪漫皆不可辜负",
                  "accent": "#ff70a6", "gradient": "0:ff70a6,100:ffaf7b"},
    "qingming":  {"name": "清明", "emoji": "🌿", "tagline": "风清景明，慎终追远",
                  "accent": "#74a57f", "gradient": "0:134e5e,100:71b280"},
    "laodong":   {"name": "劳动节", "emoji": "🛠️", "tagline": "劳动最光荣，摸鱼最快乐",
                  "accent": "#f77f00", "gradient": "0:f77f00,100:fcbf49"},
    "ertong":    {"name": "儿童节", "emoji": "🎈", "tagline": "永远好奇，永远年轻",
                  "accent": "#ff6b9d", "gradient": "0:ff9a9e,100:fad0c4"},
    "duanwu":    {"name": "端午", "emoji": "🐲", "tagline": "粽叶飘香，龙舟竞渡",
                  "accent": "#2a9d8f", "gradient": "0:1d976c,100:93f9b9"},
    "qixi":      {"name": "七夕", "emoji": "🌠", "tagline": "银河为证，星语心愿",
                  "accent": "#c77dff", "gradient": "0:654ea3,100:eaafc8"},
    "zhongqiu":  {"name": "中秋", "emoji": "🥮", "tagline": "皓月当空，千里共婵娟",
                  "accent": "#ffd166", "gradient": "0:141e30,100:243b55"},
    "chongyang": {"name": "重阳", "emoji": "🍂", "tagline": "登高望远，秋色正好",
                  "accent": "#e9c46a", "gradient": "0:b79891,100:94716b"},
    "guoqing":   {"name": "国庆节", "emoji": "🇨🇳", "tagline": "山河远阔，国泰民安",
                  "accent": "#e63946", "gradient": "0:d31027,100:ea384d"},
    "wansheng":  {"name": "万圣夜", "emoji": "🎃", "tagline": "不给糖，就捣蛋",
                  "accent": "#ff7518", "gradient": "0:2b0f3a,100:ff7518"},
    "shengdan":  {"name": "圣诞", "emoji": "🎄", "tagline": "Merry Christmas · 平安喜乐",
                  "accent": "#c1121f", "gradient": "0:c1121f,100:2a9d8f"},
    "kuannian":  {"name": "跨年夜", "emoji": "✨", "tagline": "旧岁将尽，万象更新",
                  "accent": "#ffd166", "gradient": "0:fc466b,100:3f5efb"},
    "yuandan":   {"name": "元旦", "emoji": "🎉", "tagline": "一元复始，旭日初升",
                  "accent": "#4cc9f0", "gradient": "0:0093e9,100:80d0c7"},
}

# --------------------------------------------------------------- 节日判定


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

# --------------------------------------------------------------- README 区块


def build_festival_section(key: str) -> str:
    t = THEMES[key]
    banner = (f"https://capsule-render.vercel.app/api?type=waving&height=190"
              f"&color={t['gradient']}&section=header&text=TEARLESSVVOID"
              f"&fontSize=52&fontColor=e8e8f0&fontAlignY=36&animation=fadeIn")
    return (f'<p align="center">\n'
            f'  <img width="100%" src="{banner}" alt="TEARLESSVVOID" />\n'
            f'</p>\n\n'
            f'> {t["emoji"]} **{t["name"]}** · {t["tagline"]}')


def build_repos_section() -> str:
    header = "## 🗂️ 最近更新的仓库\n\n"
    try:
        repos = api(f"https://api.github.com/users/{OWNER}/repos?sort=pushed&per_page=50")
    except Exception:
        return header + "_暂时无法获取仓库列表，稍后自动重试。_"
    repos = [r for r in repos if r["name"] != OWNER][:6]
    if not repos:
        return header + "_暂无公开仓库。_"

    def cell(r):
        name = r["name"]
        desc = (r.get("description") or "—").replace("|", "／").replace("\n", " ").strip()
        if len(desc) > 60:
            desc = desc[:57] + "…"
        return f"[**{name}**](https://github.com/{OWNER}/{name})<br>{desc}"

    cells = [cell(r) for r in repos]
    rows = []
    for i in range(0, len(cells), 2):
        pair = cells[i:i + 2]
        while len(pair) < 2:
            pair.append("")
        rows.append("| " + " | ".join(pair) + " |")
    return header + "| | |\n|---|---|\n" + "\n".join(rows)


def _event_line(e) -> tuple[str, str] | None:
    kind = e.get("type")
    payload = e.get("payload", {})
    action = payload.get("action")
    if kind == "PushEvent":
        return "⬆️", f"推送了 {payload.get('size', 1)} 个提交到"
    if kind == "CreateEvent":
        ref_type = payload.get("ref_type")
        if ref_type == "repository":
            return "📦", "创建了新仓库"
        return "🌱", f"创建了 {ref_type or '分支'} `{payload.get('ref') or ''}` 于"
    if kind == "WatchEvent":
        return "⭐", "Star 了"
    if kind == "ForkEvent":
        return "🍴", "Fork 了"
    if kind == "IssuesEvent":
        return "🐛", "提交了 Issue 于" if action == "opened" else "更新了 Issue 于"
    if kind == "PullRequestEvent":
        return "🔀", "打开了 PR 于" if action == "opened" else "更新了 PR 于"
    if kind == "IssueCommentEvent":
        return "💬", "评论于"
    if kind == "ReleaseEvent":
        return "🚀", "发布了新版本于"
    if kind == "PublicEvent":
        return "🌟", "将仓库开源："
    return None


def build_activity_section() -> str:
    header = "## ⚡ 最近动态\n\n"
    try:
        events = api(f"https://api.github.com/users/{OWNER}/events/public?per_page=40")
    except Exception:
        return header + "_暂时无法获取动态，稍后自动重试。_"
    lines = []
    for e in events:
        parsed = _event_line(e)
        if not parsed:
            continue
        emoji, text = parsed
        repo_full = e["repo"]["name"]
        repo_name = repo_full.split("/")[-1]
        when = (dt.datetime.strptime(e["created_at"], "%Y-%m-%dT%H:%M:%SZ")
                .replace(tzinfo=dt.timezone.utc).astimezone(TZ_BJ))
        lines.append(f"- `{when:%m-%d}` {emoji} {text} [{repo_name}]"
                     f"(https://github.com/{repo_full})")
        if len(lines) == 8:
            break
    if not lines:
        return header + "_最近没有公开动态。_"
    return header + "\n".join(lines)

# --------------------------------------------------------------- festival.json


def write_festival_json(key: str) -> bool:
    t = THEMES[key]
    data = {"key": key, "name": t["name"], "emoji": t["emoji"],
            "tagline": t["tagline"], "accent": t["accent"],
            "gradient": t["gradient"]}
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

    changed = write_festival_json(key)
    new_readme = replace_section(readme, "FESTIVAL", build_festival_section(key))
    new_readme = replace_section(new_readme, "REPOS", build_repos_section())
    new_readme = replace_section(new_readme, "ACTIVITY", build_activity_section())
    if new_readme != readme:
        with open(README_PATH, "w", encoding="utf-8", newline="\n") as f:
            f.write(new_readme)
        changed = True

    print(f"今日主题: {key} ({theme['name']} {theme['emoji']}) | 内容变更: {'有' if changed else '无'}")


if __name__ == "__main__":
    main()
