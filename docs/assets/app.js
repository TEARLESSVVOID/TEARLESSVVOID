/* TEARLESSVVOID · 虚无漫游 —— 星空背景 + 节日主题 + GitHub 动态渲染 */
const OWNER = "TEARLESSVVOID";
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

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
  key: "default", name: "虚无漫游", emoji: "🌌",
  tagline: "于虚无之中，用 AI 构建星图", accent: "#8b7cf6",
};
/* 拉取 festival.json 失败时的公历节日兜底（农历兜底由 Actions 生成的 JSON 负责） */
const SOLAR_FALLBACK = {
  "1-1": { name: "元旦", emoji: "🎉", tagline: "一元复始，旭日初升", accent: "#4cc9f0" },
  "2-14": { name: "情人节", emoji: "💝", tagline: "代码与浪漫皆不可辜负", accent: "#ff70a6" },
  "5-1": { name: "劳动节", emoji: "🛠️", tagline: "劳动最光荣，摸鱼最快乐", accent: "#f77f00" },
  "6-1": { name: "儿童节", emoji: "🎈", tagline: "永远好奇，永远年轻", accent: "#ff6b9d" },
  "10-1": { name: "国庆节", emoji: "🇨🇳", tagline: "山河远阔，国泰民安", accent: "#e63946" },
  "10-31": { name: "万圣夜", emoji: "🎃", tagline: "不给糖，就捣蛋", accent: "#ff7518" },
  "12-24": { name: "圣诞", emoji: "🎄", tagline: "Merry Christmas · 平安喜乐", accent: "#c1121f" },
  "12-25": { name: "圣诞", emoji: "🎄", tagline: "Merry Christmas · 平安喜乐", accent: "#c1121f" },
  "12-26": { name: "圣诞", emoji: "🎄", tagline: "Merry Christmas · 平安喜乐", accent: "#c1121f" },
  "12-31": { name: "跨年夜", emoji: "✨", tagline: "旧岁将尽，万象更新", accent: "#ffd166" },
};

function applyTheme(t) {
  document.documentElement.style.setProperty("--accent", t.accent);
  $("f-emoji").textContent = t.emoji;
  $("f-name").textContent = t.name;
  $("f-tagline").textContent = t.tagline;
  $("festival-ribbon").hidden = false;
}

async function loadTheme() {
  try {
    const r = await fetch("festival.json", { cache: "no-store" });
    if (r.ok) { applyTheme(await r.json()); return; }
  } catch (_) { /* 本地预览或尚未生成时走兜底 */ }
  const now = new Date();
  applyTheme(SOLAR_FALLBACK[`${now.getMonth() + 1}-${now.getDate()}`] || DEFAULT_THEME);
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
  PushEvent: { emoji: "⬆️", text: (e) => `推送了 ${e.payload?.size || 1} 个提交到` },
  CreateEvent: {
    emoji: "📦",
    text: (e) => (e.payload?.ref_type === "repository"
      ? "创建了新仓库"
      : `创建了 ${e.payload?.ref_type || "分支"} ${e.payload?.ref || ""} 于`),
  },
  WatchEvent: { emoji: "⭐", text: () => "Star 了" },
  ForkEvent: { emoji: "🍴", text: () => "Fork 了" },
  IssuesEvent: { emoji: "🐛", text: (e) => (e.payload?.action === "opened" ? "提交了 Issue 于" : "更新了 Issue 于") },
  PullRequestEvent: { emoji: "🔀", text: (e) => (e.payload?.action === "opened" ? "打开了 PR 于" : "更新了 PR 于") },
  IssueCommentEvent: { emoji: "💬", text: () => "评论于" },
  ReleaseEvent: { emoji: "🚀", text: () => "发布了新版本于" },
  PublicEvent: { emoji: "🌟", text: () => "将仓库开源：" },
};

function activityItem(e) {
  const meta = EVENT_TEXT[e.type];
  const date = new Date(e.created_at).toLocaleDateString("zh-CN",
    { month: "2-digit", day: "2-digit", timeZone: "Asia/Shanghai" });
  return `<li><span class="act-date">${date}</span><span class="act-emoji">${meta.emoji}</span>${meta.text(e)}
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
