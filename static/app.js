const $ = (id) => document.getElementById(id);
const money = (value, places = 1) => `€${Number(value).toFixed(places)}m`;
const fixed = (value) => Number(value).toFixed(2);
const pct = (value) => `${(100 * value).toFixed(1)}%`;
const esc = (value) => String(value).replace(/[&<>"']/g, (character) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
})[character]);
const routes = { valuation: "Valuation desk", players: "Player database", compare: "Compare", model: "Model lab" };
const fields = {
  age: "Age", page_views: "Wikipedia views", fpl_value: "FPL price",
  fpl_sel: "FPL ownership", fpl_points: "FPL points", role: "Position group",
  club_tier: "Club tier", arrival: "Signing status",
};
const numeric = ["age", "page_views", "fpl_value", "fpl_sel", "fpl_points"];
const customProfile = {
  age: 26, page_views: 460, fpl_value: 5.5, fpl_sel: 1, fpl_points: 51,
  role: "Midfielder", club_tier: "Other club", arrival: "Existing squad",
};
const state = {
  roster: [], model: null, selected: null, page: 0, shortlist: readShortlist(),
  estimateRequest: 0, profileRequest: 0, compareRequest: 0,
};
const pageSize = 12;

function readShortlist() {
  try {
    const saved = JSON.parse(localStorage.getItem("touchline.shortlist.v1") || "[]");
    return Array.isArray(saved) ? [...new Set(saved.filter(Number.isInteger))].slice(0, 3) : [];
  } catch {
    return [];
  }
}

async function api(path, payload) {
  const response = await fetch(`/api/v1${path}`, payload ? {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload),
  } : undefined);
  if (!response.ok) {
    let detail;
    try { detail = (await response.json()).detail; } catch { /* use fallback */ }
    if (Array.isArray(detail)) {
      const first = detail[0];
      throw new Error(`${fields[first.loc.at(-1)] || first.loc.at(-1)}: ${first.msg}`);
    }
    throw new Error(typeof detail === "string" ? detail : `Request failed (${response.status}).`);
  }
  return response.json();
}

function showMessage(id, text = "") {
  $(id).textContent = text;
  $(id).hidden = !text;
}

function navigate() {
  const hash = location.hash.slice(1);
  const route = Object.hasOwn(routes, hash) ? hash : "valuation";
  for (const view of Object.keys(routes)) $(view).hidden = view !== route;
  for (const link of document.querySelectorAll("[data-route]")) {
    if (link.dataset.route === route) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  $("page-title").textContent = routes[route];
  document.title = `Touchline | ${routes[route]}`;
  if (route === "compare") renderCompare();
  if (route === "model" && state.model) renderModel();
  window.scrollTo(0, 0);
}

function setInputs(profile) {
  for (const field of Object.keys(fields)) $("estimate-form").elements[field].value = profile[field];
}

function currentInputs() {
  return Object.fromEntries(Object.keys(fields).map((field) => {
    const value = $("estimate-form").elements[field].value;
    return [field, numeric.includes(field) ? Number(value) : value];
  }));
}

async function loadProfile(id) {
  const stamp = ++state.profileRequest;
  ++state.estimateRequest;
  $("run").disabled = $("reset").disabled = true;
  showMessage("form-error");
  showMessage("stale-warning");
  showMessage("range-warning");
  $("driver-bars").replaceChildren();
  $("peer-grid").innerHTML = "<p>Loading comparable players…</p>";
  $("estimate-display").innerHTML = "<strong>—</strong><p>Loading the estimate…</p>";
  try {
    const player = id ? await api(`/players/${id}`) : null;
    if (stamp !== state.profileRequest) return;
    state.selected = player;
    $("load-player").value = id ? String(id) : "";
    setInputs(player?.profile ?? customProfile);
    $("profile-info").textContent = player
      ? `${player.club} · ${player.position} · Archive value ${money(player.market_value)}`
      : "Enter your own profile using the historical feature definitions.";
    $("reset").disabled = false;
    await runEstimate();
  } catch (error) {
    if (stamp !== state.profileRequest) return;
    showMessage("form-error", `Could not load that profile. ${error.message}`);
    $("estimate-display").innerHTML = "<strong>—</strong><p>Select another player to try again.</p>";
    $("peer-grid").replaceChildren();
  }
}

function interval(data) {
  return `${Math.round(data.target_coverage * 100)}% target interval · ${money(data.lower)}–${money(data.upper)}`;
}

function signMoney(value) {
  if (Math.abs(value) < 0.005) return "€0.00m";
  return `${value >= 0 ? "+" : "−"}${money(Math.abs(value), 2)}`;
}

function bar(label, value, max, display, negative = false, positive = false) {
  const modifier = negative ? "negative" : positive ? "positive" : "";
  const bound = Math.max(max, .01);
  return `<div class="driver"><span>${esc(label)}</span><progress max="${bound}" value="${Math.abs(value)}"
    class="${modifier}" aria-label="${esc(label)} magnitude"></progress><span class="${modifier}">${esc(display)}</span></div>`;
}

async function runEstimate() {
  const stamp = ++state.estimateRequest;
  const inputs = currentInputs();
  const original = state.selected?.profile;
  const historical = original && Object.keys(fields).every((key) => inputs[key] === original[key]);
  $("run").disabled = true;
  $("run").textContent = "Running…";
  showMessage("form-error");
  try {
    const result = await api("/estimate", { ...inputs, player_id: state.selected?.id ?? null });
    if (stamp !== state.estimateRequest) return;
    $("result-mode").textContent = historical ? "Historical profile" : "What-if scenario";
    $("estimate-display").innerHTML = `<strong>${money(result.estimate)}</strong><p>${interval(result)}</p>`;
    const outside = result.outside_training_range;
    showMessage("range-warning", outside.length
      ? `Outside training range: ${outside.join(", ")}. Treat the estimate and interval with caution.` : "");
    const edited = Object.keys(fields).some((key) => inputs[key] !== currentInputs()[key]);
    showMessage("stale-warning", edited ? "Inputs have changed. Run valuation to update the result." : "");
    $("drivers-reference").textContent =
      `Relative to a typical training profile (${money(result.baseline, 2)}). These are model contributions.`;
    const max = Math.max(...result.contributions.map(({ amount }) => Math.abs(amount)));
    $("driver-bars").innerHTML = result.contributions.map(({ label, amount }) =>
      bar(label, amount, max, signMoney(amount), amount < 0, amount > 0)).join("");
    $("peer-grid").innerHTML = result.peers.length ? result.peers.map((peer) => `
      <button type="button" class="peer-item" data-load="${peer.id}"><strong>${esc(peer.name)}</strong>
      <span>${esc(peer.club)} · ${esc(peer.position)}</span><span class="peer-value">Archive ${money(peer.market_value)}</span></button>`
    ).join("") : "<p>No comparable players in this position group.</p>";
  } catch (error) {
    if (stamp === state.estimateRequest) showMessage("form-error", error.message);
  } finally {
    if (stamp === state.estimateRequest) {
      $("run").disabled = false;
      $("run").innerHTML = 'Run valuation <span aria-hidden="true">→</span>';
    }
  }
}

function openPlayer(id) {
  location.hash = "valuation";
  loadProfile(id);
  window.scrollTo(0, 0);
}

function syncShortlist() {
  $("nav-count").textContent = state.shortlist.length || "";
  try { localStorage.setItem("touchline.shortlist.v1", JSON.stringify(state.shortlist)); } catch { /* memory fallback */ }
}

function toggleShortlist(id) {
  if (state.shortlist.includes(id)) state.shortlist = state.shortlist.filter((entry) => entry !== id);
  else if (state.shortlist.length < 3) state.shortlist.push(id);
  syncShortlist();
  renderRoster();
  if (!$("compare").hidden) renderCompare();
}

function renderRoster() {
  const q = $("search").value.trim().toLowerCase();
  const role = $("role-filter").value;
  const matches = state.roster.filter((player) => (!role || role === player.role) &&
    (player.name.toLowerCase().includes(q) || player.club.toLowerCase().includes(q)));
  if ($("sort").value === "value") matches.sort((a, b) => b.market_value - a.market_value);
  const pages = Math.max(1, Math.ceil(matches.length / pageSize));
  state.page = Math.min(state.page, pages - 1);
  const start = state.page * pageSize;
  const group = matches.slice(start, start + pageSize);
  $("player-count").textContent = `${matches.length} profiles · ${state.shortlist.length}/3 shortlisted`;
  $("player-rows").innerHTML = group.length ? group.map((player) => {
    const selected = state.shortlist.includes(player.id);
    return `<tr><td><button class="text-button" type="button" data-load="${player.id}">${esc(player.name)}</button></td>
      <td>${esc(player.club)}</td><td>${esc(player.role)}</td><td>${player.age}</td><td>${money(player.market_value)}</td>
      <td><button type="button" class="small-button" aria-pressed="${selected}" data-shortlist="${player.id}"
        aria-label="${selected ? "Remove" : "Shortlist"} ${esc(player.name)}"
        ${!selected && state.shortlist.length === 3 ? "disabled" : ""}>${selected ? "Shortlisted" : "+ Compare"}</button></td></tr>`;
  }).join("") : '<tr><td colspan="6">No profiles match this search.</td></tr>';
  $("pagination").innerHTML = `<button class="small-button" type="button" data-page="-1" ${state.page === 0 ? "disabled" : ""}>Previous</button>
    <span>Page ${state.page + 1} of ${pages}</span>
    <button class="small-button" type="button" data-page="1" ${state.page + 1 >= pages ? "disabled" : ""}>Next</button>`;
}

async function renderCompare() {
  const stamp = ++state.compareRequest;
  const box = $("compare-content");
  if (!state.shortlist.length) {
    box.innerHTML = '<h2>Your shortlist is empty</h2><p>Open the <a href="#players">player database</a> and select + Compare beside a player.</p>';
    return;
  }
  box.textContent = "Loading shortlisted profiles…";
  const results = await Promise.allSettled(state.shortlist.map(async (id) => {
    const player = await api(`/players/${id}`);
    const value = await api("/estimate", { ...player.profile, player_id: id });
    return { player, value };
  }));
  if (stamp !== state.compareRequest) return;
  box.innerHTML = `<div class="compare-grid">${results.map((result, index) => {
    if (result.status === "rejected") return `<article class="compare-item"><p>Could not load this profile.</p>
      <button class="small-button" type="button" data-shortlist="${state.shortlist[index]}">Remove</button></article>`;
    const { player, value } = result.value;
    return `<article class="compare-item"><div><h2>${esc(player.name)}</h2>
      <button class="small-button" type="button" data-shortlist="${player.id}" aria-label="Remove ${esc(player.name)}">Remove</button></div>
      <p class="muted">${esc(player.club)} · ${esc(player.role)}</p>
      <dl><dt>Model estimate</dt><dd class="estimate-value">${money(value.estimate)}</dd>
        <dt>Archive value</dt><dd>${money(player.market_value)}</dd>
        <dt>${Math.round(value.target_coverage * 100)}% target interval</dt><dd>${money(value.lower)}–${money(value.upper)}</dd>
        <dt>FPL points</dt><dd>${player.profile.fpl_points}</dd></dl>
      <button class="text-button" type="button" data-load="${player.id}">Open valuation →</button></article>`;
  }).join("")}</div>`;
}

function drawPlot(id, { points, lower, upper, xMax, xLabel, yLabel, scatter }) {
  const canvas = $(id);
  const ctx = canvas.getContext("2d");
  const w = canvas.width;
  const h = canvas.height;
  const pad = { left: 84, top: 20, right: 21, bottom: 76 };
  const plotWidth = w - pad.left - pad.right;
  const plotHeight = h - pad.top - pad.bottom;
  const x = (value) => pad.left + plotWidth * value / xMax;
  const y = (value) => h - pad.bottom - plotHeight * (value - lower) / (upper - lower);
  ctx.clearRect(0, 0, w, h);
  ctx.font = "20px system-ui";
  ctx.fillStyle = "#445849";
  ctx.strokeStyle = "#dce7df";
  ctx.lineWidth = 2;
  ctx.textAlign = "right";
  for (let i = 0; i <= 4; i++) {
    const value = lower + (upper - lower) * i / 4;
    ctx.beginPath(); ctx.moveTo(x(0), y(value)); ctx.lineTo(x(xMax), y(value)); ctx.stroke();
    ctx.fillText(value.toFixed(Number.isInteger(value) ? 0 : 1), x(0) - 8, y(value) + 6);
  }
  ctx.textAlign = "center";
  for (let i = 0; i <= 5; i++) {
    const value = xMax * i / 5;
    ctx.fillText(value.toFixed(0), x(value), y(lower) + 25);
  }
  ctx.fillText(xLabel, (x(0) + x(xMax)) / 2, h - 14);
  ctx.save();
  ctx.translate(22, h / 2 - 20);
  ctx.rotate(-Math.PI / 2);
  ctx.fillText(yLabel, 0, 0);
  ctx.restore();
  if (scatter) {
    ctx.strokeStyle = "#799084";
    ctx.setLineDash([6, 5]);
    ctx.beginPath(); ctx.moveTo(x(0), y(0)); ctx.lineTo(x(xMax), y(upper)); ctx.stroke();
    ctx.setLineDash([]);
    ctx.fillStyle = "rgba(13,112,82,0.64)";
    for (const [a, b] of points) {
      ctx.beginPath(); ctx.arc(x(a), y(b), 4.8, 0, 2 * Math.PI); ctx.fill();
    }
  } else {
    ctx.beginPath();
    points.forEach(([a, b], i) => i === 0 ? ctx.moveTo(x(a), y(b)) : ctx.lineTo(x(a), y(b)));
    ctx.strokeStyle = "#127759";
    ctx.lineWidth = 4;
    ctx.stroke();
  }
}

function renderModel() {
  const m = state.model;
  const t = m.test;
  const weights = Object.entries(m.ga.weights).sort((a, b) => b[1] - a[1]);
  $("model-content").innerHTML = `
    <section class="stats" aria-label="Holdout metrics">
      <article><span class="stat-label">Mean absolute error</span><strong>${money(t.mae, 2)}</strong><span>Median baseline ${money(m.test_baseline.mae, 2)}</span></article>
      <article><span class="stat-label">Root mean squared error</span><strong>${money(t.rmse, 2)}</strong><span>Untouched holdout</span></article>
      <article><span class="stat-label">R²</span><strong>${t.r2.toFixed(3)}</strong><span>${m.split.test} test profiles</span></article>
      <article><span class="stat-label">Observed interval coverage</span><strong>${pct(t.coverage)}</strong><span>${t.covered}/${m.split.test} · ${Math.round(100 * t.target_coverage)}% target</span></article>
    </section>
    <div class="lab-grid">
      <section class="card lab-card"><h2>Cross-validation leaderboard</h2>
        <p>Ranked by mean MAE across ${m.folds} development folds. Serving model: ${esc(m.champion)}.</p>
        <div class="table-wrap"><table><thead><tr><th>Model</th><th>CV MAE</th><th>Fold SD</th></tr></thead><tbody>${
          m.scores.map((item) => `<tr><td>${esc(item.name)}</td><td>${money(item.cv_mae, 2)}</td>
          <td>${item.cv_std === null ? "—" : money(item.cv_std, 2)}</td></tr>`).join("")
        }</tbody></table></div></section>
      <section class="card lab-card"><h2>Actual vs. estimated</h2>
        <p>Each dot is one held-out player. The dashed line marks a perfect estimate.</p>
        <canvas class="chart" id="scatter" width="720" height="430" role="img" aria-label="Scatter plot of actual and predicted holdout values"></canvas>
        <div class="table-wrap"><table><thead><tr><th>Position</th><th>Rows</th><th>MAE</th></tr></thead><tbody>${
          m.by_role.map((entry) => `<tr><td>${esc(entry.role)}</td><td>${entry.n}</td><td>${money(entry.mae, 2)}</td></tr>`).join("")
        }</tbody></table></div></section>
      <section class="card lab-card"><h2>Genetic kNN feature weights</h2>
        <p>Mean weight is 1.00. Larger weights contribute more to the squared distance used for comparable players.</p>
        <div class="weights">${weights.map(([key, value]) => bar(fields[key], value, weights[0][1], fixed(value))).join("")}</div>
      </section>
      <section class="card lab-card"><h2>Genetic search</h2>
        <p>The search preserved two elites and injected ${m.ga.immigrants} random immigrants into a population of ${m.ga.population} each generation.</p>
        <canvas class="chart" id="evolution" width="720" height="360" role="img" aria-label="Best cross-validation error by genetic search generation"></canvas>
        <p>Test MAE was ${money(m.test_knn.mae, 2)} for ordinary kNN and ${money(m.test_ga_knn.mae, 2)} with learned weights.</p>
      </section>
    </div>
    <section class="card lab-card"><h2>Exploratory data analysis</h2>
      <p>Seaborn plots show distributions and rank correlations using the ${m.split.train} development profiles.</p>
      <a href="/static/eda.webp"><img class="eda" src="/static/eda.webp" loading="lazy" alt="Market value distribution, boxplots by role, Wikipedia traffic versus market value, and Spearman correlations"></a>
    </section>
    <p class="footnote">Split: ${m.split.train} development · ${m.split.calibration} calibration · ${m.split.test} test. Interval coverage assumes exchangeable profiles from the same data distribution. FPL pricing is contemporaneous with the target.</p>`;
  const hi = Math.max(10, Math.ceil(Math.max(...m.test_points.flatMap(({ actual, estimate }) => [actual, estimate])) / 10) * 10);
  drawPlot("scatter", {
    points: m.test_points.map(({ actual, estimate }) => [actual, estimate]),
    lower: 0, upper: hi, xMax: hi, xLabel: "Archive value (€m)", yLabel: "Estimate (€m)", scatter: true,
  });
  const history = m.ga.trace.map(({ generation, best_mae }) => [generation, best_mae]);
  const scores = history.map((point) => point[1]);
  drawPlot("evolution", {
    points: history, lower: Math.floor(Math.min(...scores) * 5) / 5,
    upper: Math.floor(Math.max(...scores) * 5 + 1) / 5,
    xMax: m.ga.generations, xLabel: "Generation", yLabel: "Best CV MAE (€m)", scatter: false,
  });
}

$("load-player").addEventListener("change", (event) => loadProfile(Number(event.target.value)));
$("estimate-form").addEventListener("submit", (event) => { event.preventDefault(); runEstimate(); });
$("estimate-form").addEventListener("input", () => {
  showMessage("stale-warning", "Inputs have changed. Run valuation to update the result.");
});
$("reset").addEventListener("click", () => loadProfile(state.selected?.id));
for (const id of ["search", "role-filter", "sort"]) {
  $(id).addEventListener(id === "search" ? "input" : "change", () => { state.page = 0; renderRoster(); });
}
document.addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (!button) return;
  if (button.dataset.load) openPlayer(Number(button.dataset.load));
  if (button.dataset.shortlist) toggleShortlist(Number(button.dataset.shortlist));
  if (button.dataset.page) { state.page += Number(button.dataset.page); renderRoster(); }
});
window.addEventListener("hashchange", navigate);

async function initialize() {
  syncShortlist();
  navigate();
  const [roster, model] = await Promise.allSettled([api("/players?limit=500"), api("/model")]);
  if (model.status === "fulfilled") {
    state.model = model.value;
    $("stat-players").textContent = state.model.rows;
    $("stat-clubs").textContent = state.model.clubs;
    $("stat-mae").textContent = money(state.model.test.mae, 2);
    $("stat-test").textContent = `${state.model.split.test} held-out profiles`;
    $("stat-model").textContent = state.model.champion;
    if (!$("model").hidden) renderModel();
  }
  if (roster.status === "fulfilled") {
    state.roster = roster.value.items;
    state.shortlist = state.shortlist.filter((id) => state.roster.some((player) => player.id === id));
    syncShortlist();
    $("load-player").replaceChildren(new Option("Custom scenario", ""));
    for (const player of state.roster) $("load-player").add(new Option(`${player.name} · ${player.club}`, player.id));
    $("load-player").disabled = false;
    renderRoster();
    await loadProfile(state.roster.find((player) => player.name === "Harry Kane")?.id ?? state.roster[0]?.id);
  }
  if (roster.status === "rejected" || model.status === "rejected") {
    showMessage("site-error", "Some data could not load. Refresh the page to retry.");
  }
}
initialize();
