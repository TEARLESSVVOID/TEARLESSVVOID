/* TEARLESSVVOID · 虚无漫游 —— 星空背景 + 节日主题 + GitHub 动态渲染 */
const OWNER = "TEARLESSVVOID";

/* 刷新后始终回到页面顶部：关闭浏览器滚动位置恢复 + 立即置顶 */
if ("scrollRestoration" in history) history.scrollRestoration = "manual";
const jumpTop = () => {
  document.documentElement.style.scrollBehavior = "auto";
  window.scrollTo(0, 0);
  document.documentElement.style.scrollBehavior = "";
};
jumpTop();
addEventListener("pageshow", jumpTop);
addEventListener("DOMContentLoaded", jumpTop);
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const SPARK_PATH = "M12 2l2.2 7.8L22 12l-7.8 2.2L12 22l-2.2-7.8L2 12l7.8-2.2z";
const sparkSvg = (cls) =>
  `<svg class="${cls}" viewBox="0 0 24 24" aria-hidden="true"><path d="${SPARK_PATH}"/></svg>`;

/* ---------------- 星空 ---------------- */
(function starfield() {
  const canvas = $("stars");
  const ctx = canvas.getContext("2d");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let stars = [];

  function resize() {
    canvas.width = innerWidth;
    canvas.height = innerHeight;
    stars = Array.from({ length: Math.min(150, innerWidth / 8) }, () => ({
      x: Math.random() * canvas.width,
      y: Math.random() * canvas.height,
      r: Math.random() * 1.3 + 0.3,
      p: Math.random() * Math.PI * 2,
      s: Math.random() * 0.015 + 0.004,
    }));
  }

  function draw(t) {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    for (const st of stars) {
      const a = reduced ? 0.5 : 0.35 + 0.35 * Math.sin(st.p + t * st.s);
      ctx.globalAlpha = Math.max(0.08, a);
      ctx.fillStyle = "#cfcfe8";
      ctx.beginPath();
      ctx.arc(st.x, st.y, st.r, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.globalAlpha = 1;
    if (!reduced) requestAnimationFrame(draw);
  }

  addEventListener("resize", resize);
  resize();
  requestAnimationFrame(draw);
})();

/* ---------------- 节日主题 ---------------- */
const DEFAULT_THEME = {
  key: "default", name: "虚无漫游", accent: "#8b7cf6",
  tagline: "于虚无之中，用 AI 构建星图",
  detail: "寻常日子里，星图依然缓缓展开——把每个想法交给 AI，看它在虚空中亮起。",
};
/* 拉取 festival.json 失败时的公历节日兜底（农历兜底由 Actions 生成的 JSON 负责） */
const SOLAR_FALLBACK = {
  "1-1": { name: "元旦", tagline: "一元复始，旭日初升", detail: "旧页翻过，新篇开启。愿今年所有的努力，都是明年的惊喜。", accent: "#4cc9f0" },
  "2-14": { name: "情人节", tagline: "代码与浪漫皆不可辜负", detail: "爱与被爱都是幸运。今天，把浪漫也分给代码一半。", accent: "#ff70a6" },
  "5-1": { name: "劳动节", tagline: "劳动最光荣，摸鱼最快乐", detail: "所有了不起的作品，都始于一次次不起眼的劳动。今天也请理直气壮地休息。", accent: "#f77f00" },
  "6-1": { name: "儿童节", tagline: "永远好奇，永远年轻", detail: "童心未泯是件值得骄傲的事。愿我们永远好奇，永远热泪盈眶。", accent: "#ff6b9d" },
  "10-1": { name: "国庆节", tagline: "山河远阔，国泰民安", detail: "与国同庆，与月同辉。愿山河无恙，家国梦圆。", accent: "#e63946" },
  "10-31": { name: "万圣夜", tagline: "不给糖，就捣蛋", detail: "南瓜灯已经点亮，今晚允许一切古怪又可爱的存在出没。", accent: "#ff7518" },
  "12-24": { name: "圣诞", tagline: "Merry Christmas · 平安喜乐", detail: "铃儿响叮当，长袜里藏着惊喜。愿平安与快乐与你同在。", accent: "#c1121f" },
  "12-25": { name: "圣诞", tagline: "Merry Christmas · 平安喜乐", detail: "铃儿响叮当，长袜里藏着惊喜。愿平安与快乐与你同在。", accent: "#c1121f" },
  "12-26": { name: "圣诞", tagline: "Merry Christmas · 平安喜乐", detail: "铃儿响叮当，长袜里藏着惊喜。愿平安与快乐与你同在。", accent: "#c1121f" },
  "12-31": { name: "跨年夜", tagline: "旧岁将尽，万象更新", detail: "今夜零点的钟声，是旧年的谢幕，也是新年的序章。", accent: "#ffd166" },
};

function applyTheme(t) {
  document.documentElement.style.setProperty("--accent", t.accent || DEFAULT_THEME.accent);
  $("f-name").textContent = t.name;
  $("f-date").textContent = t.date_label || "";
  $("f-tagline").textContent = t.tagline || "";
  $("f-detail").textContent = t.detail || "";
  const next = $("f-next");
  if (t.next && t.next.name && t.next.in_days != null) {
    next.textContent = `距离${t.next.name}还有 ${t.next.in_days} 天`;
    next.hidden = false;
  } else {
    next.hidden = true;
  }
  $("festival-card").hidden = false;
}

function daysUntil(y, m, d, today) {
  return Math.round(
    (new Date(y, m - 1, d) - new Date(today.getFullYear(), today.getMonth(), today.getDate())) / 86400000);
}

/* 兜底模式的下一个公历节日 */
function nextSolar(today) {
  const entries = Object.entries(SOLAR_FALLBACK)
    .map(([k, v]) => { const [m, d] = k.split("-").map(Number); return { m, d, name: v.name }; })
    .sort((a, b) => a.m - b.m || a.d - b.d);
  const tm = today.getMonth() + 1, td = today.getDate();
  for (const e of entries) {
    if (e.m > tm || (e.m === tm && e.d > td)) {
      return { name: e.name, in_days: daysUntil(today.getFullYear(), e.m, e.d, today) };
    }
  }
  const first = entries[0];
  return { name: first.name, in_days: daysUntil(today.getFullYear() + 1, first.m, first.d, today) };
}

async function loadTheme() {
  try {
    const r = await fetch("festival.json", { cache: "no-store" });
    if (r.ok) { applyTheme(await r.json()); return; }
  } catch (_) { /* 本地预览或尚未生成时走兜底 */ }
  const now = new Date();
  const fallback = SOLAR_FALLBACK[`${now.getMonth() + 1}-${now.getDate()}`] || DEFAULT_THEME;
  const t = fallback === DEFAULT_THEME ? { ...DEFAULT_THEME } : { ...fallback };
  t.date_label = `${now.getMonth() + 1}月${now.getDate()}日`;
  if (fallback !== DEFAULT_THEME) t.next = nextSolar(now);
  applyTheme(t);
}

/* ---------------- 最近仓库 ---------------- */
const LANG_COLORS = {
  Lua: "#000080", Python: "#3572A5", JavaScript: "#f1e05a", TypeScript: "#3178c6",
  HTML: "#e34c26", CSS: "#563d7c", C: "#555555", "C#": "#178600", "C++": "#f34b7d",
  Java: "#b07219", Shell: "#89e051", Go: "#00ADD8", Rust: "#dea584",
};

function repoCard(x) {
  const lang = x.language
    ? `<span class="meta-item"><i class="dot" style="background:${LANG_COLORS[x.language] || "#9b9ab0"}"></i>${esc(x.language)}</span>`
    : "";
  const stars = x.stargazers_count
    ? `<span class="meta-item">★ ${x.stargazers_count}</span>` : "";
  const updated = new Date(x.pushed_at).toLocaleDateString("zh-CN",
    { month: "2-digit", day: "2-digit", timeZone: "Asia/Shanghai" });
  const desc = x.description ? esc(x.description) : "暂无描述";
  return `<a class="repo-card" href="${x.html_url}" target="_blank" rel="noopener">
    <span class="repo-name">${esc(x.name)} ↗</span>
    <span class="repo-desc">${desc}</span>
    <span class="repo-meta">${lang}${stars}<span class="meta-item">更新于 ${updated}</span></span>
  </a>`;
}

async function loadRepos() {
  const el = $("repo-grid");
  try {
    const r = await fetch(`https://api.github.com/users/${OWNER}/repos?sort=pushed&per_page=30`);
    if (!r.ok) throw new Error(r.status);
    const list = (await r.json()).filter((x) => x.name !== OWNER).slice(0, 6);
    el.innerHTML = list.length
      ? list.map(repoCard).join("")
      : '<div class="placeholder">暂无公开仓库</div>';
  } catch (_) {
    el.innerHTML = '<div class="placeholder">GitHub API 暂时不可用，稍后再来看看 ✦</div>';
  }
}

/* ---------------- 最近动态 ---------------- */
const EVENT_TEXT = {
  PushEvent: (e) => `推送了 ${e.payload?.size || 1} 个提交到`,
  CreateEvent: (e) => (e.payload?.ref_type === "repository"
    ? "创建了新仓库"
    : `创建了 ${e.payload?.ref_type || "分支"} ${e.payload?.ref || ""} 于`),
  WatchEvent: () => "点亮了 Star 于",
  ForkEvent: () => "Fork 了",
  IssuesEvent: (e) => (e.payload?.action === "opened" ? "提交了 Issue 于" : "更新了 Issue 于"),
  PullRequestEvent: (e) => (e.payload?.action === "opened" ? "打开了 PR 于" : "更新了 PR 于"),
  IssueCommentEvent: () => "评论于",
  ReleaseEvent: () => "发布了新版本于",
  PublicEvent: () => "将仓库开源：",
};

function activityItem(e) {
  const date = new Date(e.created_at).toLocaleDateString("zh-CN",
    { month: "2-digit", day: "2-digit", timeZone: "Asia/Shanghai" });
  return `<li><span class="act-date">${date}</span>${sparkSvg("act-ico")}${EVENT_TEXT[e.type](e)}
    <a href="https://github.com/${e.repo.name}" target="_blank" rel="noopener">${esc(e.repo.name.split("/")[1])}</a></li>`;
}

async function loadActivity() {
  const el = $("activity-list");
  try {
    const r = await fetch(`https://api.github.com/users/${OWNER}/events/public?per_page=40`);
    if (!r.ok) throw new Error(r.status);
    const list = (await r.json()).filter((e) => EVENT_TEXT[e.type]).slice(0, 8);
    el.innerHTML = list.length
      ? list.map(activityItem).join("")
      : '<li class="placeholder">最近没有公开动态</li>';
  } catch (_) {
    el.innerHTML = '<li class="placeholder">GitHub API 暂时不可用，稍后再来看看 ✦</li>';
  }
}

loadTheme();
loadRepos();
loadActivity();
