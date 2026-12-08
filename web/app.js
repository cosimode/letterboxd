import { T, GENRES_IT, WORDS } from "./i18n.js";

const FILES = ["pipeline_meta", "overview", "films", "people", "countries", "decades", "genres", "rating_distribution", "rating_vs_public"];
// esito del primo tentativo (ricerca per titolo), misurato una volta: e' storia, non cambia
const FUZZY = { pct: 0.977, errors: 38 };
const PAGE = 60;

const $ = (s) => document.querySelector(s);
const state = { lang: "it", role: "director", filter: "all", sort: "rating", query: "", shown: PAGE };
let D = {};

// ---------- utilita'
const t = (k, vars = {}) => (T[state.lang][k] ?? k).replace(/\{(\w+)\}/g, (_, v) => vars[v] ?? "");
// useGrouping "always": in italiano Intl scrive "1532", ma in tipografia si usa "1.532"
const nf = (n, d = 0) => new Intl.NumberFormat(state.lang, { minimumFractionDigits: d, maximumFractionDigits: d, useGrouping: "always" }).format(n);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const stars = (r) => (r == null ? "" : "★".repeat(Math.floor(r)) + (r % 1 ? "½" : ""));
const words = () => WORDS[state.lang];
const pctf = (x) => nf(x * 100) + "%";
const genre = (g) => (state.lang === "it" ? GENRES_IT[g] ?? g : g);
const country = (code, fallback) => {
  try { return new Intl.DisplayNames([state.lang], { type: "region" }).of(code) || fallback; } catch { return fallback; }
};
const poster = (url, alt = "") => `<img src="${esc(url ?? "")}" alt="${esc(alt)}" loading="lazy" onerror="this.style.visibility='hidden'">`;
const svg = (w, h, inner) => `<svg viewBox="0 0 ${w} ${h}" role="img">${inner}</svg>`;

function pearson(xs, ys) {
  const n = xs.length, mx = xs.reduce((a, b) => a + b) / n, my = ys.reduce((a, b) => a + b) / n;
  let sxy = 0, sxx = 0, syy = 0;
  for (let i = 0; i < n; i++) { const dx = xs[i] - mx, dy = ys[i] - my; sxy += dx * dy; sxx += dx * dx; syy += dy * dy; }
  return sxy / Math.sqrt(sxx * syy);
}

// tooltip condiviso
const tip = $("#tip");
function showTip(html, ev) {
  tip.innerHTML = html; tip.hidden = false;
  const x = Math.min(ev.clientX + 14, innerWidth - tip.offsetWidth - 8);
  tip.style.left = x + "px"; tip.style.top = ev.clientY + 14 + "px";
}
const hideTip = () => (tip.hidden = true);

// scatter: posizioni dei punti in coordinate SVG, per trovare il piu' vicino al dito
let scatterPts = [];
function nearestDot(ev) {
  const svgEl = ev.target.closest?.("#chart-scatter svg");
  if (!svgEl || !scatterPts.length) return null;
  const p = new DOMPoint(ev.clientX, ev.clientY).matrixTransform(svgEl.getScreenCTM().inverse());
  const radius = ev.pointerType === "mouse" ? 10 : 26;   // sul touch tolleranza piu' ampia
  let best = null, bd = radius;
  for (const s of scatterPts) { const d = Math.hypot(s.x - p.x, s.y - p.y); if (d < bd) { bd = d; best = s; } }
  return best;
}
function clearActiveDot() { document.querySelector(".dot.active")?.classList.remove("active"); }
function scatterTip(s, ev) {
  clearActiveDot();
  document.querySelector(`.dot[data-i="${s.i}"]`)?.classList.add("active");
  const d = D.rating_vs_public[s.i];
  showTip(`${esc(d.film_name)} <small>${d.film_year} · ${t("s2_tip", { mine: stars(d.rating), public: nf(d.tmdb_vote_avg, 1) })}</small>`, ev);
}

// ---------- sezioni
function renderStatic() {
  document.documentElement.lang = state.lang;
  document.querySelectorAll("[data-i18n]").forEach((el) => (el.textContent = t(el.dataset.i18n)));
  document.querySelectorAll(".lang button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.lang === state.lang));
  $("#search").placeholder = t("search_ph");
}

function renderHero() {
  const o = D.overview[0];
  $("#hero-count").textContent = nf(o.films_watched);
  const m = D.pipeline_meta[0];
  const yrs = Math.floor((new Date(m.updated_at) - new Date(m.first_logged)) / (365.25 * 864e5));
  const yw = words().years[Math.min(Math.max(yrs, 0), 10)] ?? `${yrs}`;
  document.querySelector('[data-i18n="hero_sub"]').textContent = t("hero_sub", { years: yw, hours: nf(o.hours_of_film) });
  const items = [
    [nf(o.films_rated), "st_rated"], [nf(o.films_liked), "st_liked"], [nf(o.series_watched), "st_series"],
    [nf(o.countries), "st_countries"], [nf(o.directors), "st_directors"], [nf(o.avg_rating, 1) + "★", "st_avg"],
  ];
  const five = D.films.filter((f) => f.rating === 5).sort((a, b) => b.film_year - a.film_year);
  $("#five-label").textContent = t("five_label", { n: five.length });
  $("#five-strip").innerHTML = five.slice(0, 12).map((f) =>
    `<li data-tip="${esc(`${esc(f.film_name)}<small>${f.film_year}${f.directors ? " · " + esc(f.directors) : ""}</small>`)}">${poster(f.poster_url, f.film_name)}</li>`).join("");
  $("#stats").innerHTML = items.map(([v, k]) => `<div><dd>${v}</dd><dt>${t(k)}</dt></div>`).join("");
}

function renderRatings() {
  const dist = D.rating_distribution, tot = dist.reduce((a, r) => a + r.films, 0);
  const mode = dist.reduce((a, r) => (r.films > a.films ? r : a));
  const mid = dist.filter((r) => r.rating >= 3 && r.rating <= 4).reduce((a, r) => a + r.films, 0);
  document.querySelector('[data-i18n="s1_lede"]').textContent = t("s1_lede", { mode: words().stars[mode.rating], pct: pctf(mid / tot) });
  const rows = D.rating_distribution, W = 900, H = 230, pad = 34, max = Math.max(...rows.map((r) => r.films));
  const bw = (W - pad) / rows.length;
  const avg = D.overview[0].avg_rating;
  const bars = rows.map((r, i) => {
    const h = ((H - 64) * r.films) / max, x = pad / 2 + i * bw, y = H - 40 - h;
    return `<g class="b" data-tip="${esc(`${stars(r.rating)}<small>${nf(r.films)} ${t("s1_films")}</small>`)}">
      <rect class="bar ${r.rating === Math.round(avg * 2) / 2 ? "hl" : ""}" x="${x + 6}" y="${y}" width="${bw - 12}" height="${h}"/>
      <text x="${x + bw / 2}" y="${y - 8}" text-anchor="middle">${nf(r.films)}</text>
      <text x="${x + bw / 2}" y="${H - 16}" text-anchor="middle">${stars(r.rating)}</text></g>`;
  }).join("");
  $("#chart-ratings").innerHTML = svg(W, H, `<line class="axis" x1="0" x2="${W}" y1="${H - 40}" y2="${H - 40}" stroke="var(--ink)"/>${bars}`);
}

function renderScatter() {
  const rows = D.rating_vs_public;
  const W = 760, H = 560, L = 56, R = 16, Tp = 16, B = 48;
  const x0 = 5, x1 = 9, sx = (v) => L + ((v - x0) / (x1 - x0)) * (W - L - R);
  const sy = (v) => H - B - (v / 5.25) * (H - B - Tp);
  // jitter deterministico: i voti sono a mezze stelle, senza jitter i punti si sovrappongono
  const jit = (s) => { let h = 0; for (const c of s) h = (h * 31 + c.charCodeAt(0)) | 0; return ((h % 1000) / 1000) * 0.32 - 0.16; };

  let grid = "";
  for (let v = 5; v <= 9; v++) grid += `<line x1="${sx(v)}" x2="${sx(v)}" y1="${Tp}" y2="${H - B}"/><text x="${sx(v)}" y="${H - B + 20}" text-anchor="middle">${v}</text>`;
  for (let s = 1; s <= 5; s++) grid += `<line x1="${L}" x2="${W - R}" y1="${sy(s)}" y2="${sy(s)}"/><text x="${L - 10}" y="${sy(s) + 4}" text-anchor="end">${s}★</text>`;

  scatterPts = rows.map((r, i) => ({ i, x: sx(r.tmdb_vote_avg), y: sy(r.rating + jit(r.film_key)) }));
  const dots = scatterPts.map((p) =>
    `<circle class="dot" r="3.6" cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" data-i="${p.i}"/>`).join("");
  const diag = `<line class="diag" x1="${sx(x0)}" y1="${sy(x0 / 2)}" x2="${sx(x1)}" y2="${sy(x1 / 2)}"/>`;
  const zones = `<text class="zone" x="${sx(5.1)}" y="${sy(4.8)}">${state.lang === "it" ? "più generoso" : "kinder"}</text>
    <text class="zone" x="${sx(8.9)}" y="${sy(0.6)}" text-anchor="end">${state.lang === "it" ? "più severo" : "harsher"}</text>`;
  const axes = `<text x="${(L + W - R) / 2}" y="${H - 6}" text-anchor="middle">${t("s2_x")} →</text>
    <text transform="translate(14 ${(Tp + H - B) / 2}) rotate(-90)" text-anchor="middle">${t("s2_y")} →</text>`;
  $("#chart-scatter").innerHTML = svg(W, H, `<g class="grid">${grid}</g>${diag}${zones}${dots}${axes}`);

  const mine = rows.reduce((a, r) => a + r.rating_10, 0) / rows.length;
  const pub = rows.reduce((a, r) => a + r.tmdb_vote_avg, 0) / rows.length;
  const r = pearson(rows.map((d) => d.rating_10), rows.map((d) => d.tmdb_vote_avg));
  const head = Math.abs(mine - pub) < 0.3 ? "s2_agree" : mine > pub ? "s2_kinder" : "s2_harsher";
  const q = r < 0.6 ? "q_low" : r < 0.75 ? "q_mid" : "q_high";
  $("#s2-lede").textContent = t(head, { mine: nf(mine, 1), public: nf(pub, 1) }) + " " + t("s2_corr", { q: t(q), r: nf(r, 2) });

  const item = (d) => `<li>${poster(d.poster_url, d.film_name)}<span class="t">${esc(d.film_name)}<small>${d.film_year} · ${stars(d.rating)} · TMDB ${nf(d.tmdb_vote_avg, 1)}</small></span>
    <span class="d">${d.diff_vs_public > 0 ? "+" : ""}${nf(d.diff_vs_public, 1)}</span></li>`;
  const sorted = [...rows].sort((a, b) => b.diff_vs_public - a.diff_vs_public);
  $("#list-generous").innerHTML = sorted.slice(0, 4).map(item).join("");
  $("#list-harsh").innerHTML = sorted.slice(-4).reverse().map(item).join("");
}

function renderPeople() {
  document.querySelectorAll(".tabs button").forEach((b) => b.setAttribute("aria-selected", b.dataset.role === state.role));
  const rows = D.people.filter((p) => p.role === state.role).slice(0, 20);
  $("#people").innerHTML = rows.map((p, i) => `<li>
      <span class="rank">${i + 1}</span>${poster(p.best_poster, p.best_film)}
      <span class="name">${esc(p.person_name)}<small>${t("s3_best")}: <i>${esc(p.best_film)}</i></small></span>
      <span class="n">${p.films}<small>${t("s3_avg")} ${nf(p.avg_rating, 2)}</small></span></li>`).join("");
}

function renderDecades() {
  const rows = D.decades, W = 900, H = 340, B = 40, max = Math.max(...rows.map((r) => r.films));
  const bw = W / rows.length;
  const g = rows.map((r, i) => {
    const h = ((H - B - 64) * r.films) / max, x = i * bw, y = H - B - h;
    // su schermi stretti etichette corte, altrimenti si sovrappongono
    const narrow = matchMedia("(max-width: 600px)").matches;
    const label = r.decade === "pre1950" ? (narrow ? "<’50" : t("s4_pre")) : (narrow ? "’" + String(r.decade).slice(2) : r.decade);
    return `<g data-tip="${esc(`${label}<small>${nf(r.films)} ${t("s1_films")} · ${t("s4_avg")} ${r.avg_rating ? nf(r.avg_rating, 2) : "–"}</small>`)}">
      <rect class="bar" x="${x + 10}" y="${y}" width="${bw - 20}" height="${Math.max(h, 1.5)}"/>
      <text x="${x + bw / 2}" y="${y - 10}" text-anchor="middle">${nf(r.films)}</text>
      ${r.avg_rating ? `<text class="avg" x="${x + bw / 2}" y="${y - 32}" text-anchor="middle">${nf(r.avg_rating, 1)}</text>` : ""}
      <text x="${x + bw / 2}" y="${H - 14}" text-anchor="middle">${label}</text></g>`;
  }).join("");
  $("#chart-decades").innerHTML = svg(W, H, `<line x1="0" x2="${W}" y1="${H - B}" y2="${H - B}" stroke="var(--ink)"/>${g}`);
}

function barList(el, rows, label, top) {
  const max = Math.max(...rows.map((r) => r.films));
  const shown = rows.slice(0, top);
  el.innerHTML = shown.map((r) => `<li><span>${esc(label(r))}</span>
      <span class="track"><span class="fill" style="width:${(100 * r.films) / max}%"></span></span>
      <span class="v">${nf(r.films)}</span><span class="r">${r.avg_rating ? nf(r.avg_rating, 1) + "★" : ""}</span></li>`).join("")
    + (rows.length > top ? `<li class="more-row">${t("s5_more", { n: rows.length - top })}</li>` : "");
}

const MIN_COUNTRY = 20, MIN_GENRE = 15;   // sotto queste soglie una media non dice molto
function renderWorld() {
  const cs = D.countries.filter((c) => c.films >= MIN_COUNTRY && c.avg_rating != null);   // gia' ordinati per numero di film
  const worst = cs.reduce((a, c) => (c.avg_rating < a.avg_rating ? c : a));
  const rank = D.countries.indexOf(worst);
  document.querySelector('[data-i18n="s5_lede"]').textContent = t("s5_lede", {
    country: country(worst.country_code, worst.country_name), ord: words().ordCap[rank] ?? `${rank + 1}°`, min: MIN_COUNTRY });
  const gs = D.genres.filter((g) => g.films >= MIN_GENRE && g.avg_rating != null).sort((a, b) => b.avg_rating - a.avg_rating);
  // minuscolo dentro la frase, ma le sigle restano maiuscole ("film TV", "TV movie")
  const low = (g) => genre(g.genre_name).split(" ").map((w) => (w === w.toUpperCase() ? w : w.toLowerCase())).join(" ");
  document.querySelector('[data-i18n="s6_lede"]').textContent = t("s6_lede", {
    top: low(gs[0]) + words().and + low(gs[1]), low: low(gs[gs.length - 1]) });
  const us = D.countries.find((c) => c.country_code === "US");
  const pct = us ? us.films / D.overview[0].films_watched : 0;
  $("#us-stat").innerHTML = us ? `<b>${nf(pct * 100)}%</b><span>${t("s5_us")}</span>` : "";
  barList($("#countries"), D.countries.filter((c) => c.country_code !== "US"), (r) => country(r.country_code, r.country_name), 15);
  barList($("#genres"), D.genres, (r) => genre(r.genre_name), 19);
}

function archiveRows() {
  const q = state.query.trim().toLowerCase();
  let rows = D.films.filter((f) =>
    (state.filter === "all" || (state.filter === "liked" && f.is_liked) || (state.filter === "series" && f.is_series)) &&
    (!q || [f.film_name, f.directors, f.top_cast].some((s) => s && s.toLowerCase().includes(q))));
  const by = {
    rating: (a, b) => (b.rating ?? -1) - (a.rating ?? -1) || b.film_year - a.film_year,
    year: (a, b) => b.film_year - a.film_year || a.film_name.localeCompare(b.film_name),
    title: (a, b) => a.film_name.localeCompare(b.film_name, state.lang),
    divisive: (a, b) => Math.abs(b.diff_vs_public ?? 0) - Math.abs(a.diff_vs_public ?? 0),
  };
  return rows.sort(by[state.sort]);
}

function renderArchive() {
  document.querySelectorAll(".chips button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.filter === state.filter));
  const rows = archiveRows();
  $("#archive-count").textContent = t("count", { n: nf(rows.length) });
  $("#grid").innerHTML = rows.slice(0, state.shown).map((f) => `<li>
      <div class="poster">${poster(f.poster_url, f.film_name)}
        <span class="rating">${f.rating ? stars(f.rating) : t("unrated")}</span>${f.is_liked ? '<span class="heart">♥</span>' : ""}</div>
      ${esc(f.film_name)}<small>${f.film_year ?? ""}${f.directors ? " · " + esc(f.directors) : ""}</small></li>`).join("");
  $("#more").hidden = rows.length <= state.shown;
}

function renderColophon() {
  $("#pipeline").innerHTML = ["p1", "p2", "p3", "p4", "p5", "p6"]
    .map((k) => `<li><b>${T[state.lang][k][0]}</b><span>${T[state.lang][k][1]}</span></li>`).join("");
  const m = D.pipeline_meta[0];
  $("#facts").innerHTML = `
    <div><div class="num">${nf(m.titles_tracked)}</div><div class="lbl">${t("fact_titles")}</div></div>
    <div><div class="num">${nf(m.pct_exact_key * 100, 1)}%</div><div class="lbl">${t("fact_key")}</div></div>
    <div><div class="num">${m.tests_passed ?? "–"}</div><div class="lbl">${t("fact_tests")}</div></div>
    <p>${t("fact_fuzzy", { pct: nf(FUZZY.pct * 100, 1) + "%", n: FUZZY.errors })}</p>`;
  const when = new Date(m.updated_at);
  $("#updated").textContent = t("updated", { date: when.toLocaleDateString(state.lang, { day: "numeric", month: "long", year: "numeric" }) });
}

function renderAll() {
  renderStatic(); renderHero(); renderRatings(); renderScatter(); renderPeople();
  renderDecades(); renderWorld(); renderArchive(); renderColophon();
}

// ---------- eventi
function bind() {
  document.querySelectorAll(".lang button").forEach((b) => b.addEventListener("click", () => {
    state.lang = b.dataset.lang;
    try { localStorage.setItem("lang", state.lang); } catch {}
    renderAll();
  }));
  document.querySelectorAll(".tabs button").forEach((b) => b.addEventListener("click", () => { state.role = b.dataset.role; renderPeople(); }));
  document.querySelectorAll(".chips button").forEach((b) => b.addEventListener("click", () => { state.filter = b.dataset.filter; state.shown = PAGE; renderArchive(); }));
  $("#sort").addEventListener("change", (e) => { state.sort = e.target.value; state.shown = PAGE; renderArchive(); });
  $("#search").addEventListener("input", (e) => { state.query = e.target.value; state.shown = PAGE; renderArchive(); });
  $("#more").addEventListener("click", () => { state.shown += PAGE; renderArchive(); });

  // tooltip: punti dello scatter e barre con data-tip
  // tooltip. Mouse: al passaggio. Touch: al tocco (non durante lo scroll), si chiude scorrendo o toccando altrove.
  const tipFor = (ev) => {
    const near = nearestDot(ev);
    if (near) return scatterTip(near, ev);
    clearActiveDot();
    const g = ev.target.closest?.("[data-tip]");
    g ? showTip(g.dataset.tip, ev) : hideTip();
  };
  document.addEventListener("pointermove", (ev) => ev.pointerType === "mouse" && tipFor(ev));
  let down = null;
  document.addEventListener("pointerdown", (ev) => (down = ev.pointerType !== "mouse" ? { x: ev.clientX, y: ev.clientY } : null));
  document.addEventListener("pointerup", (ev) => {
    if (!down) return;
    const moved = Math.hypot(ev.clientX - down.x, ev.clientY - down.y) > 10;  // era uno scroll, non un tocco
    down = null;
    moved ? hideTip() : tipFor(ev);
  });
  document.addEventListener("scroll", () => { hideTip(); clearActiveDot(); }, { capture: true, passive: true });

  matchMedia("(max-width: 600px)").addEventListener("change", renderDecades);

  // capitoli che entrano allo scroll
  const io = new IntersectionObserver((es) => es.forEach((e) => e.isIntersecting && e.target.classList.add("in")), { threshold: 0.08 });
  document.querySelectorAll(".chapter").forEach((s) => { s.classList.add("reveal"); io.observe(s); });
}

async function main() {
  try { state.lang = localStorage.getItem("lang") || (navigator.language.startsWith("it") ? "it" : "en"); } catch {}
  const data = await Promise.all(FILES.map((f) => fetch(`data/mart_${f}.json`).then((r) => r.json())));
  FILES.forEach((f, i) => (D[f] = data[i]));
  bind();
  renderAll();
}

main();
