/* TEARLESSVVOID · Void Wanderer — starfield, festival themes, GitHub activity */
const OWNER = "TEARLESSVVOID";

/* Always return to the top on refresh: disable scroll restoration and jump immediately */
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

/* ---------------- Starfield ---------------- */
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

/* ---------------- Festival ambient particles (one effect per festival) ---------------- */
const fxCanvas = $("fx");
const fxCtx = fxCanvas.getContext("2d");
let fxKind = null, fxRaf = 0, fxParts = [], fxBursts = [], fxT = 0, fxNextBurst = 20;

const fxRand = (a, b) => a + Math.random() * (b - a);
const pick = (arr) => arr[Math.floor(Math.random() * arr.length)];

function fxResize() {
  fxCanvas.width = innerWidth;
  fxCanvas.height = innerHeight;
}
addEventListener("resize", fxResize);
fxResize();

function fxSpawn() {
  const w = fxCanvas.width, h = fxCanvas.height;
  switch (fxKind) {
    case "snow":
      fxParts.push({ x: fxRand(0, w), y: -12, r: fxRand(0.9, 2.8), vx: fxRand(-0.25, 0.25),
        vy: fxRand(0.35, 1.1), sway: fxRand(0, 6.28), amp: fxRand(0.3, 1.1),
        a: fxRand(0.45, 0.95), color: Math.random() > 0.4 ? "#ffffff" : "#dbeafe" });
      break;
    case "lantern":
      fxParts.push({ x: fxRand(0, w), y: h + 12, r: fxRand(1.2, 3.2), vx: fxRand(-0.12, 0.12),
        vy: -fxRand(0.25, 0.75), sway: fxRand(0, 6.28), amp: fxRand(0.2, 0.7),
        a: fxRand(0.6, 1), color: pick(["#ffb703", "#ff6b35", "#ffd166"]) });
      break;
    case "petal":
      fxParts.push({ x: fxRand(-30, w), y: fxRand(-40, h * 0.3), rx: fxRand(3.5, 7), ry: fxRand(1.8, 3.2),
        vx: fxRand(0.3, 0.9), vy: fxRand(0.35, 0.85), rot: fxRand(0, 6.28), vr: fxRand(-0.03, 0.03),
        a: fxRand(0.5, 0.9), color: pick(["#ff8fab", "#ffc2d1", "#ffd6e0", "#ff70a6"]) });
      break;
    case "leaf":
      fxParts.push({ x: fxRand(-30, w * 1.1), y: -30, rx: fxRand(4, 7.5), ry: fxRand(2, 3.4),
        vx: fxRand(-0.5, 0.5), vy: fxRand(0.3, 0.8), rot: fxRand(0, 6.28), vr: fxRand(-0.04, 0.04),
        a: fxRand(0.5, 0.9), color: pick(["#e9c46a", "#f4a261", "#74a57f", "#d4a373"]) });
      break;
    case "ember":
      fxParts.push({ x: fxRand(0, w), y: h + 10, r: fxRand(0.9, 2.4), vx: fxRand(-0.2, 0.2),
        vy: -fxRand(0.35, 1.1), sway: fxRand(0, 6.28), amp: fxRand(0.2, 0.6),
        a: fxRand(0.6, 1), flicker: fxRand(0.04, 0.1),
        color: pick(["#ff7518", "#ffb703", "#ffd166", "#e63946"]) });
      break;
    case "bubble":
      fxParts.push({ x: fxRand(0, w), y: h + 14, r: fxRand(3, 9), vx: fxRand(-0.1, 0.1),
        vy: -fxRand(0.2, 0.55), sway: fxRand(0, 6.28), amp: fxRand(0.2, 0.8),
        a: fxRand(0.35, 0.7), color: pick(["#ffd166", "#ff8fab", "#80d0ff", "#c77dff", "#74c69d"]) });
      break;
    case "moon":
      fxParts.push({ x: fxRand(0, w), y: -8, r: fxRand(0.8, 2), vx: fxRand(-0.15, 0.15),
        vy: fxRand(0.2, 0.55), sway: fxRand(0, 6.28), amp: fxRand(0.2, 0.6),
        a: fxRand(0.4, 0.9), color: "#ffe8a3" });
      break;
    default: // star
      fxParts.push({ x: fxRand(0, w), y: fxRand(0, h), r: fxRand(1.5, 3.6), vx: fxRand(-0.12, 0.12),
        vy: fxRand(-0.18, 0.08), phase: fxRand(0, 6.28), speed: fxRand(0.012, 0.03),
        a: 0.8, color: Math.random() > 0.5 ? "#b9a8ff" : "#ffffff" });
  }
}

function fxDrawStar(x, y, r, color, alpha) {
  const k = r * 0.28;
  fxCtx.globalAlpha = alpha;
  fxCtx.fillStyle = color;
  fxCtx.beginPath();
  fxCtx.moveTo(x, y - r); fxCtx.lineTo(x + k, y - k); fxCtx.lineTo(x + r, y);
  fxCtx.lineTo(x + k, y + k); fxCtx.lineTo(x, y + r); fxCtx.lineTo(x - k, y + k);
  fxCtx.lineTo(x - r, y); fxCtx.lineTo(x - k, y - k);
  fxCtx.closePath(); fxCtx.fill();
}

function fxStep() {
  const w = fxCanvas.width, h = fxCanvas.height;
  fxCtx.clearRect(0, 0, w, h);
  fxT += 1;

  if (fxKind === "moon") {
    const mx = w - 110, my = 96;
    const g = fxCtx.createRadialGradient(mx, my, 10, mx, my, 130);
    g.addColorStop(0, "rgba(255,232,163,0.30)");
    g.addColorStop(1, "rgba(255,232,163,0)");
    fxCtx.globalAlpha = 1;
    fxCtx.fillStyle = g;
    fxCtx.beginPath(); fxCtx.arc(mx, my, 130, 0, Math.PI * 2); fxCtx.fill();
    fxCtx.fillStyle = "rgba(255,232,163,0.9)";
    fxCtx.beginPath(); fxCtx.arc(mx, my, 34, 0, Math.PI * 2); fxCtx.fill();
    fxCtx.fillStyle = "rgba(230,201,122,0.45)";
    fxCtx.beginPath(); fxCtx.arc(mx - 10, my - 8, 6, 0, Math.PI * 2); fxCtx.fill();
    fxCtx.beginPath(); fxCtx.arc(mx + 8, my + 8, 9, 0, Math.PI * 2); fxCtx.fill();
  }

  if (fxKind === "firework") {
    fxNextBurst -= 1;
    if (fxNextBurst <= 0) {
      const colors = ["#ffd166", "#ff6b6b", "#80d0ff", "#ffffff", "#c77dff", "#74c69d"];
      const cx = fxRand(w * 0.12, w * 0.88), cy = fxRand(h * 0.12, h * 0.5);
      const c1 = pick(colors), c2 = pick(colors);
      const ps = [];
      for (let i = 0; i < 42; i++) {
        const ang = (Math.PI * 2 * i) / 42 + fxRand(-0.05, 0.05);
        const sp = fxRand(1.4, 4.2);
        ps.push({ x: cx, y: cy, vx: Math.cos(ang) * sp, vy: Math.sin(ang) * sp,
          a: 1, color: i % 2 ? c1 : c2, r: fxRand(1.5, 2.6) });
      }
      fxBursts.push({ parts: ps, age: 0 });
      fxNextBurst = Math.floor(fxRand(50, 100));
    }
    for (const b of fxBursts) {
      b.age += 1;
      for (const p of b.parts) {
        p.x += p.vx; p.y += p.vy; p.vx *= 0.975; p.vy = p.vy * 0.975 + 0.045;
        p.a = Math.max(0, 1 - b.age / 90);
        fxCtx.globalAlpha = p.a;
        fxCtx.fillStyle = p.color;
        fxCtx.beginPath(); fxCtx.arc(p.x, p.y, p.r, 0, Math.PI * 2); fxCtx.fill();
      }
    }
    fxBursts = fxBursts.filter((b) => b.age < 90);
    fxCtx.globalAlpha = 1;
    fxRaf = requestAnimationFrame(fxStep);
    return;
  }

  const rate = { snow: 0.5, lantern: 0.2, petal: 0.26, leaf: 0.26, ember: 0.32,
    bubble: 0.15, moon: 0.18, star: 0.1 }[fxKind] || 0;
  if (rate && fxParts.length < 110 && Math.random() < rate) fxSpawn();

  const keep = [];
  for (const p of fxParts) {
    if (fxKind === "snow") {
      p.x += p.vx + Math.sin(fxT * 0.012 + p.sway) * p.amp * 0.35;
      p.y += p.vy;
      fxCtx.globalAlpha = p.a;
      fxCtx.fillStyle = p.color;
      fxCtx.beginPath(); fxCtx.arc(p.x, p.y, p.r, 0, Math.PI * 2); fxCtx.fill();
      if (p.y < h + 12) keep.push(p);
    } else if (fxKind === "lantern" || fxKind === "moon") {
      p.x += p.vx + Math.sin(fxT * 0.01 + p.sway) * p.amp * 0.25;
      p.y += p.vy;
      fxCtx.save();
      fxCtx.globalAlpha = p.a;
      fxCtx.shadowColor = p.color;
      fxCtx.shadowBlur = 12;
      fxCtx.fillStyle = p.color;
      fxCtx.beginPath(); fxCtx.arc(p.x, p.y, p.r, 0, Math.PI * 2); fxCtx.fill();
      fxCtx.restore();
      if (p.y > -14) keep.push(p);
    } else if (fxKind === "ember") {
      p.x += p.vx + Math.sin(fxT * 0.018 + p.sway) * p.amp * 0.3;
      p.y += p.vy;
      const flick = 0.75 + 0.25 * Math.sin(fxT * p.flicker * 10);
      fxCtx.save();
      fxCtx.globalAlpha = p.a * flick;
      fxCtx.shadowColor = p.color;
      fxCtx.shadowBlur = 8;
      fxCtx.fillStyle = p.color;
      fxCtx.beginPath(); fxCtx.arc(p.x, p.y, p.r, 0, Math.PI * 2); fxCtx.fill();
      fxCtx.restore();
      if (p.y > -10) keep.push(p);
    } else if (fxKind === "bubble") {
      p.x += p.vx + Math.sin(fxT * 0.012 + p.sway) * p.amp * 0.4;
      p.y += p.vy;
      fxCtx.globalAlpha = p.a * 0.22;
      fxCtx.fillStyle = p.color;
      fxCtx.beginPath(); fxCtx.arc(p.x, p.y, p.r, 0, Math.PI * 2); fxCtx.fill();
      fxCtx.globalAlpha = p.a;
      fxCtx.strokeStyle = p.color;
      fxCtx.lineWidth = 1;
      fxCtx.beginPath(); fxCtx.arc(p.x, p.y, p.r, 0, Math.PI * 2); fxCtx.stroke();
      if (p.y > -16) keep.push(p);
    } else if (fxKind === "petal" || fxKind === "leaf") {
      p.x += p.vx + Math.sin(fxT * 0.01 + p.rot) * 0.25;
      p.y += p.vy;
      p.rot += p.vr;
      fxCtx.save();
      fxCtx.translate(p.x, p.y);
      fxCtx.rotate(p.rot);
      fxCtx.globalAlpha = p.a;
      fxCtx.fillStyle = p.color;
      fxCtx.beginPath(); fxCtx.ellipse(0, 0, p.rx, p.ry, 0, 0, Math.PI * 2); fxCtx.fill();
      fxCtx.restore();
      if (p.y < h + 24 && p.x > -50 && p.x < w + 50) keep.push(p);
    } else { // star
      p.x += p.vx; p.y += p.vy;
      const tw = 0.35 + 0.65 * Math.abs(Math.sin(fxT * p.speed + p.phase));
      fxDrawStar(p.x, p.y, p.r, p.color, p.a * tw);
      keep.push(p);
    }
  }
  fxParts = keep;
  fxCtx.globalAlpha = 1;
  fxRaf = requestAnimationFrame(fxStep);
}

function startFx(effect) {
  fxKind = effect || "star";
  fxParts = [];
  fxBursts = [];
  fxT = 0;
  fxNextBurst = 20;
  fxResize();
  if (fxRaf) cancelAnimationFrame(fxRaf);
  fxRaf = requestAnimationFrame(fxStep);
}

/* ---------------- Festival theme ---------------- */
const DEFAULT_THEME = {
  key: "default", name: "Void Wanderer", accent: "#8b7cf6", effect: "star",
  tagline: "Building star maps out of the void with AI",
  detail: "On ordinary days the star map keeps unfolding — hand each idea to AI and watch it light up in the dark.",
};
/* Festival -> ambient effect (same set as the README motif SVGs) */
const EFFECT_BY_KEY = {
  default: "star", chunjie: "lantern", chuxi: "lantern", yuanxiao: "lantern",
  qingren: "petal", qixi: "petal", qingming: "leaf", duanwu: "leaf", chongyang: "leaf",
  laodong: "ember", wansheng: "ember", kuannian: "firework", yuandan: "firework",
  guoqing: "firework", zhongqiu: "moon", ertong: "bubble", shengdan: "snow",
};
const MONTHS_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/* Solar-calendar fallback when festival.json cannot be fetched (lunar dates come from the JSON built by Actions) */
const SOLAR_FALLBACK = {
  "1-1":   { key: "yuandan", name: "New Year's Day", tagline: "First dawn, first page", detail: "The old page turns, a new chapter opens. May this year's effort become next year's surprise.", accent: "#4cc9f0", effect: "firework" },
  "2-14":  { key: "qingren", name: "Valentine's Day", tagline: "Code and romance both deserve devotion", detail: "To love and be loved is a kind of luck. Share a little romance with your code today.", accent: "#ff70a6", effect: "petal" },
  "5-1":   { key: "laodong", name: "Labor Day", tagline: "Hard work shines, rest feels best", detail: "Every great piece of work begins with unglamorous effort. Take a well-earned rest today.", accent: "#f77f00", effect: "ember" },
  "6-1":   { key: "ertong", name: "Children's Day", tagline: "Stay curious, stay young", detail: "Keeping a child's heart is something to be proud of. May we always stay curious.", accent: "#ff6b9d", effect: "bubble" },
  "10-1":  { key: "guoqing", name: "National Day", tagline: "Vast land, peaceful nation", detail: "Celebrating with the nation, shining with the moon. May all be well.", accent: "#e63946", effect: "firework" },
  "10-31": { key: "wansheng", name: "Halloween", tagline: "Trick or treat", detail: "The jack-o'-lanterns are lit — tonight everything odd and adorable is allowed out.", accent: "#ff7518", effect: "ember" },
  "12-24": { key: "shengdan", name: "Christmas", tagline: "Merry Christmas · peace and joy", detail: "Jingle bells and surprises in stockings. May peace and joy be with you.", accent: "#c1121f", effect: "snow" },
  "12-25": { key: "shengdan", name: "Christmas", tagline: "Merry Christmas · peace and joy", detail: "Jingle bells and surprises in stockings. May peace and joy be with you.", accent: "#c1121f", effect: "snow" },
  "12-26": { key: "shengdan", name: "Christmas", tagline: "Merry Christmas · peace and joy", detail: "Jingle bells and surprises in stockings. May peace and joy be with you.", accent: "#c1121f", effect: "snow" },
  "12-31": { key: "kuannian", name: "New Year's Eve", tagline: "The old year closes, all things renew", detail: "Tonight's midnight bell is the finale of one year and the prelude of the next.", accent: "#ffd166", effect: "firework" },
};

function applyTheme(t) {
  document.documentElement.style.setProperty("--accent", t.accent || DEFAULT_THEME.accent);
  startFx(t.effect || EFFECT_BY_KEY[t.key] || "star");
  $("f-name").textContent = t.name;
  $("f-date").textContent = t.date_label || "";
  $("f-tagline").textContent = t.tagline || "";
  $("f-detail").textContent = t.detail || "";
  const next = $("f-next");
  if (t.next && t.next.name && t.next.in_days != null) {
    const n = t.next.in_days;
    next.textContent = `Next: ${t.next.name} in ${n} day${n === 1 ? "" : "s"}`;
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

/* Next solar festival in fallback mode */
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
  } catch (_) { /* local preview or not generated yet: use fallback */ }
  const now = new Date();
  const fallback = SOLAR_FALLBACK[`${now.getMonth() + 1}-${now.getDate()}`] || DEFAULT_THEME;
  const t = fallback === DEFAULT_THEME ? { ...DEFAULT_THEME } : { ...fallback };
  t.date_label = `${MONTHS_EN[now.getMonth()]} ${now.getDate()}`;
  if (fallback !== DEFAULT_THEME) t.next = nextSolar(now);
  applyTheme(t);
}

/* ---------------- Recently updated repositories ---------------- */
const LANG_COLORS = {
  Lua: "#000080", Python: "#3572A5", JavaScript: "#f1e05a", TypeScript: "#3178c6",
  HTML: "#e34c26", CSS: "#563d7c", C: "#555555", "C#": "#178600", "C++": "#f34b7d",
  Java: "#b07219", Shell: "#89e051", Go: "#00ADD8", Rust: "#dea584",
};

function repoCard(x) {
  const lang = x.language
    ? `<span class="meta-item"><i class="dot" style="background:${LANG_COLORS[x.language] || "#9b9ab0"}"></i>${esc(x.language)}</span>`
    : "";
  const starCount = x.stars ?? x.stargazers_count ?? 0;
  const stars = starCount ? `<span class="meta-item">★ ${starCount}</span>` : "";
  const updated = fmtDateTime(x.pushed_at);
  const desc = x.description ? esc(x.description) : "No description";
  return `<a class="repo-card" href="${x.html_url}" target="_blank" rel="noopener">
    <span class="repo-name">${esc(x.name)} ↗</span>
    <span class="repo-desc">${desc}</span>
    <span class="repo-meta">${lang}${stars}<span class="meta-item">Updated ${updated}</span></span>
  </a>`;
}

let hasSnapshot = false;

function renderRepos(list) {
  const el = $("repo-grid");
  const stars = list.reduce((sum, x) => sum + (x.stars ?? x.stargazers_count ?? 0), 0);
  const starsEl = $("stat-stars");
  if (starsEl) starsEl.textContent = stars;
  const shown = list.slice(0, 6);
  el.innerHTML = shown.length
    ? shown.map(repoCard).join("")
    : '<div class="placeholder">No public repositories yet</div>';
}

async function loadRepos() {
  const el = $("repo-grid");
  try {
    const r = await fetch(`https://api.github.com/users/${OWNER}/repos?sort=pushed&per_page=100`);
    if (!r.ok) throw new Error(r.status);
    const all = (await r.json()).filter((x) => x.name !== OWNER);
    renderRepos(all);
    hasSnapshot = true;
  } catch (_) {
    if (!hasSnapshot) {
      el.innerHTML = '<div class="placeholder">GitHub API is unreachable right now — check back soon ✦</div>';
    }
  }
}

/* ---------------- PROFILE stats ---------------- */
function renderProfile(p) {
  $("stat-repos").textContent = p.public_repos ?? "—";
  $("stat-followers").textContent = p.followers ?? "—";
  $("stat-since").textContent = p.since ?? "—";
}

async function loadProfile() {
  try {
    const r = await fetch(`https://api.github.com/users/${OWNER}`);
    if (!r.ok) throw new Error(r.status);
    const u = await r.json();
    renderProfile({
      public_repos: u.public_repos,
      followers: u.followers,
      since: u.created_at ? new Date(u.created_at).getFullYear() : "—",
    });
  } catch (_) {
    /* keep placeholder dash (or the snapshot already rendered) */
  }
}

/* ---------------- Recent activity ---------------- */
const EVENT_TEXT = {
  PushEvent: (e) => {
    const n = e.payload?.size || 1;
    return `pushed ${n} commit${n !== 1 ? "s" : ""} to`;
  },
  CreateEvent: (e) => (e.payload?.ref_type === "repository"
    ? "created a new repository"
    : `created ${e.payload?.ref_type || "branch"} ${e.payload?.ref || ""} in`),
  WatchEvent: () => "starred",
  ForkEvent: () => "forked",
  IssuesEvent: (e) => (e.payload?.action === "opened" ? "opened an issue on" : "updated an issue on"),
  PullRequestEvent: (e) => (e.payload?.action === "opened" ? "opened a pull request on" : "updated a pull request on"),
  IssueCommentEvent: () => "commented on",
  ReleaseEvent: () => "published a release of",
  PublicEvent: () => "open-sourced",
};

/* Format an ISO timestamp as "Dec 25 19:07" (Beijing time) */
function fmtDateTime(iso) {
  const d = new Date(iso);
  if (isNaN(d)) return "—";
  const date = d.toLocaleDateString("en-US",
    { month: "short", day: "2-digit", timeZone: "Asia/Shanghai" });
  const time = d.toLocaleTimeString("en-GB",
    { hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "Asia/Shanghai" });
  return `${date} ${time}`;
}

/* Normalize "12-25", "12-25 19:07" or "Dec 25 19:07" into "Dec 25 19:07" */
function niceDate(md) {
  const s = String(md);
  if (/^[A-Za-z]/.test(s)) return s;
  const [dayPart, timePart] = s.split(" ");
  const [m, d] = dayPart.replace("/", "-").split("-").map(Number);
  if (!m || !d) return s;
  return `${MONTHS_EN[m - 1]} ${String(d).padStart(2, "0")}${timePart ? " " + timePart : ""}`;
}

function eventRow(e) {
  return {
    date: fmtDateTime(e.created_at),
    verb: EVENT_TEXT[e.type](e),
    repo: e.repo.name.split("/")[1],
    repo_url: `https://github.com/${e.repo.name}`,
  };
}

function activityRow(a) {
  return `<li><span class="act-date">${niceDate(a.date)}</span>${sparkSvg("act-ico")}${esc(a.verb)}
    <a href="${a.repo_url}" target="_blank" rel="noopener">${esc(a.repo)}</a></li>`;
}

let hasActivity = false;

function renderActivity(rows) {
  const el = $("activity-list");
  const shown = rows.slice(0, 8);
  el.innerHTML = shown.length
    ? shown.map(activityRow).join("")
    : '<li class="placeholder">No public activity yet</li>';
  hasActivity = shown.length > 0;
}

async function loadActivity() {
  const el = $("activity-list");
  try {
    const r = await fetch(`https://api.github.com/users/${OWNER}/events/public?per_page=40`);
    if (!r.ok) throw new Error(r.status);
    const rows = (await r.json()).filter((e) => EVENT_TEXT[e.type]).map(eventRow);
    renderActivity(rows);
  } catch (_) {
    if (!hasActivity) {
      el.innerHTML = '<li class="placeholder">GitHub API is unreachable right now — check back soon ✦</li>';
    }
  }
}

/* Render from the github.json snapshot built by Actions first, then refresh from the live API */
async function initData() {
  loadTheme();
  try {
    const r = await fetch("github.json", { cache: "no-store" });
    if (r.ok) {
      const snap = await r.json();
      if (snap.profile) renderProfile(snap.profile);
      if (Array.isArray(snap.repos) && snap.repos.length) { renderRepos(snap.repos); hasSnapshot = true; }
      if (Array.isArray(snap.activity) && snap.activity.length) renderActivity(snap.activity);
    }
  } catch (_) { /* no snapshot: go straight to the live API */ }
  loadProfile();
  loadRepos();
  loadActivity();
}

initData();
