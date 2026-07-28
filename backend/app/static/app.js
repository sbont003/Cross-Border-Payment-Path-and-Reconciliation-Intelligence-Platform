const state = {
  token: localStorage.getItem("ppi_token"),
  user: null,
  view: "dashboard",
  paymentId: null,
  caseId: null,
  error: "",
  data: { stats: null, payments: [], cases: [], payment: null, case: null },
};

const money = (v, ccy = "USD") =>
  new Intl.NumberFormat("en-US", { style: "currency", currency: ccy, maximumFractionDigits: 0 }).format(Number(v) || 0);

const esc = (s) =>
  String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");

async function api(path, options = {}) {
  const headers = new Headers(options.headers || {});
  if (state.token) headers.set("Authorization", `Bearer ${state.token}`);
  if (options.body && !(options.body instanceof URLSearchParams) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const res = await fetch(path, { ...options, headers });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const data = await res.json();
      detail = data.detail || JSON.stringify(data);
    } catch (_) {}
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return res.status === 204 ? null : res.json();
}

async function login(email, password) {
  const body = new URLSearchParams({ username: email, password });
  const data = await api("/api/v1/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body,
  });
  state.token = data.access_token;
  localStorage.setItem("ppi_token", state.token);
  state.user = await api("/api/v1/auth/me");
}

function logout() {
  state.token = null;
  state.user = null;
  localStorage.removeItem("ppi_token");
  render();
}

function badge(v) {
  return `<span class="badge ${v || ""}">${esc(v || "—")}</span>`;
}

function shell(content) {
  return `
  <div class="app-shell">
    <aside class="sidebar">
      <div>
        <div class="brand-kicker">Cross-Border Platform</div>
        <h1>Payment Path Intelligence</h1>
      </div>
      <nav class="nav">
        <button data-nav="dashboard" class="${state.view === "dashboard" ? "active" : ""}">Dashboard</button>
        <button data-nav="payments" class="${state.view.startsWith("payment") ? "active" : ""}">Payments</button>
        <button data-nav="cases" class="${state.view.startsWith("case") ? "active" : ""}">Investigations</button>
      </nav>
      <div class="sidebar-foot">
        <div>${esc(state.user?.full_name)}</div>
        <div class="muted" style="color:#9ec4cc;margin-top:4px">${esc(state.user?.role)}</div>
        <button class="btn secondary" id="logout-btn" style="margin-top:12px;width:100%">Sign out</button>
      </div>
    </aside>
    <main class="main">
      ${state.error ? `<div class="error">${esc(state.error)}</div>` : ""}
      ${content}
    </main>
  </div>`;
}

async function load() {
  state.error = "";
  if (!state.token) return;
  try {
    if (!state.user) state.user = await api("/api/v1/auth/me");
    if (state.view === "dashboard") state.data.stats = await api("/api/v1/dashboard/stats");
    if (state.view === "payments") state.data.payments = await api("/api/v1/payments");
    if (state.view === "payment") state.data.payment = await api(`/api/v1/payments/${state.paymentId}`);
    if (state.view === "cases") state.data.cases = await api("/api/v1/cases");
    if (state.view === "case") state.data.case = await api(`/api/v1/cases/${state.caseId}`);
  } catch (e) {
    if (String(e.message).toLowerCase().includes("credentials")) return logout();
    state.error = e.message;
  }
}

function renderLogin() {
  document.getElementById("app").innerHTML = `
  <div class="login-page"><form class="login-card" id="login-form">
    <div class="brand-kicker" style="color:var(--teal)">Payment Path Intelligence</div>
    <h1>Sign in</h1>
    <p class="muted">Track cross-border journeys, delays, fees, FX leakage and dual investigation reports.</p>
    <div id="login-error" class="error" style="display:none"></div>
    <div class="field"><label>Email</label><input id="email" value="ops@pay.local" /></div>
    <div class="field"><label>Password</label><input id="password" type="password" value="ops123" /></div>
    <button class="btn" style="width:100%">Continue</button>
    <p class="muted" style="margin-top:14px;font-size:.82rem">ops@pay.local / ops123 · eng@pay.local / eng123 · compliance@pay.local / comp123</p>
  </form></div>`;
  document.getElementById("login-form").onsubmit = async (e) => {
    e.preventDefault();
    try {
      await login(email.value, password.value);
      state.view = "dashboard";
      await render();
    } catch (err) {
      const el = document.getElementById("login-error");
      el.style.display = "block";
      el.textContent = err.message;
    }
  };
}

function renderDashboard() {
  const s = state.data.stats || {};
  return shell(`
    <div class="topbar"><div><h2>Operations dashboard</h2>
    <p>Payment location, delay attribution, and value leakage across the corridor.</p></div></div>
    <div class="stats">
      <div class="stat"><div class="label">Total payments</div><div class="value">${s.total_payments ?? "—"}</div></div>
      <div class="stat"><div class="label">Delayed</div><div class="value">${s.delayed ?? "—"}</div></div>
      <div class="stat"><div class="label">Open cases</div><div class="value">${s.open_cases ?? "—"}</div></div>
      <div class="stat"><div class="label">Value leakage</div><div class="value">${s.total_value_leakage != null ? money(s.total_value_leakage) : "—"}</div></div>
    </div>
    <div class="panel"><h3 style="margin-top:0">Priority mix</h3>
      <div class="mono">${esc(JSON.stringify(s.cases_by_priority || {}, null, 2))}</div>
      <p class="muted">Avg delay: ${s.avg_delay_hours ?? 0} hours</p>
    </div>`);
}

function renderPayments() {
  const rows = state.data.payments || [];
  return shell(`
    <div class="topbar"><div><h2>Payment journeys</h2><p>End-to-end path from sender to beneficiary.</p></div></div>
    <div class="panel"><table class="table"><thead><tr>
      <th>Transaction</th><th>Corridor</th><th>Amount</th><th>Location</th><th>Status</th>
    </tr></thead><tbody>
      ${rows
        .map(
          (p) => `<tr data-payment="${p.id}" style="cursor:pointer">
        <td class="mono">${esc(p.transaction_id)}</td>
        <td>${esc(p.sender_country)} → ${esc(p.beneficiary_country)}</td>
        <td>${money(p.original_amount, p.source_currency)}</td>
        <td>${esc(p.current_location)}</td>
        <td>${badge(p.status)}</td></tr>`
        )
        .join("")}
    </tbody></table></div>`);
}

function renderPayment() {
  const p = state.data.payment;
  if (!p) return shell(`<div class="muted">Loading…</div>`);
  return shell(`
    <div class="topbar"><div><h2>${esc(p.transaction_id)}</h2>
      <p><a href="#" id="back-payments">← Payments</a> · UETR <span class="mono">${esc(p.uetr)}</span></p></div>
      <button class="btn teal" id="investigate-btn">Open investigation</button></div>
    <div class="stats">
      <div class="stat"><div class="label">Original</div><div class="value">${money(p.original_amount, p.source_currency)}</div></div>
      <div class="stat"><div class="label">Expected</div><div class="value">${money(p.expected_beneficiary_amount, p.target_currency)}</div></div>
      <div class="stat"><div class="label">Received</div><div class="value">${p.received_beneficiary_amount != null ? money(p.received_beneficiary_amount, p.target_currency) : "—"}</div></div>
      <div class="stat"><div class="label">Status</div><div class="value">${badge(p.status)}</div></div>
    </div>
    <div class="panel"><h3 style="margin-top:0">Payment journey map</h3>
      <div class="journey">
        ${(p.hops || [])
          .map(
            (h) => `<div class="hop ${h.status}">
          <div class="dot"></div>
          <div>
            <strong>${esc(h.stage)} · ${esc(h.institution)}</strong>
            <div class="muted">${esc(h.message || h.delay_reason || "")}</div>
            <div class="mono muted">fee ${h.fee_amount || 0} · delay ${h.delay_hours || 0}h · ${esc(h.iso_status_code || "")}</div>
          </div>
          <div>${badge(h.status)}</div>
        </div>`
          )
          .join("")}
      </div>
    </div>`);
}

function renderCases() {
  const rows = state.data.cases || [];
  return shell(`
    <div class="topbar"><div><h2>Investigation cases</h2><p>Delay and value-leakage attribution queue.</p></div></div>
    <div class="panel"><table class="table"><thead><tr>
      <th>Priority</th><th>Title</th><th>Leakage</th><th>Delay</th><th>Location</th>
    </tr></thead><tbody>
      ${rows
        .map(
          (c) => `<tr data-case="${c.id}" style="cursor:pointer">
        <td>${badge(c.priority)}</td>
        <td>${esc(c.title)}</td>
        <td>${money(c.value_difference)}</td>
        <td>${c.delay_duration_hours}h</td>
        <td>${esc(c.delay_location || "—")}</td></tr>`
        )
        .join("")}
    </tbody></table></div>`);
}

function renderCase() {
  const c = state.data.case;
  if (!c) return shell(`<div class="muted">Loading…</div>`);
  const leak = c.leakage_report || {};
  return shell(`
    <div class="topbar"><div><h2>${esc(c.title)}</h2>
      <p><a href="#" id="back-cases">← Cases</a></p></div></div>
    <div class="panel" style="margin-bottom:1rem">
      <h3 style="margin-top:0">Value leakage & delay attribution</h3>
      <p>${esc(c.summary)}</p>
      <div class="leakage-lines">
        <div><span>Original payment</span><span>${money(leak.original_payment || 0, leak.currency || "USD")}</span></div>
        ${(leak.fee_lines || []).map((f) => `<div><span>${esc(f.label)}</span><span>- ${money(f.fee_amount, f.fee_currency)}</span></div>`).join("")}
        <div><span>Foreign-exchange difference</span><span>- ${money(leak.foreign_exchange_difference || 0)}</span></div>
        <div><strong>Total value difference</strong><strong>${money(leak.total_value_difference || c.value_difference)}</strong></div>
        <div><span>Main delay</span><span>${esc(leak.main_delay || "—")} @ ${esc(leak.delay_location || "—")} (${leak.delay_duration_hours || 0}h)</span></div>
      </div>
    </div>
    <div class="split">
      <div class="panel"><h3 style="margin-top:0">Technical report</h3><div class="report">${esc(JSON.stringify(c.technical_report || {}, null, 2))}</div></div>
      <div class="panel"><h3 style="margin-top:0">Business impact report</h3><div class="report">${esc(JSON.stringify(c.business_report || {}, null, 2))}</div></div>
    </div>`);
}

function bind() {
  document.querySelectorAll("[data-nav]").forEach((b) =>
    b.addEventListener("click", async () => {
      state.view = b.getAttribute("data-nav");
      await render();
    })
  );
  document.getElementById("logout-btn")?.addEventListener("click", logout);
  document.querySelectorAll("[data-payment]").forEach((el) =>
    el.addEventListener("click", async () => {
      state.paymentId = el.getAttribute("data-payment");
      state.view = "payment";
      await render();
    })
  );
  document.querySelectorAll("[data-case]").forEach((el) =>
    el.addEventListener("click", async () => {
      state.caseId = el.getAttribute("data-case");
      state.view = "case";
      await render();
    })
  );
  document.getElementById("back-payments")?.addEventListener("click", async (e) => {
    e.preventDefault();
    state.view = "payments";
    await render();
  });
  document.getElementById("back-cases")?.addEventListener("click", async (e) => {
    e.preventDefault();
    state.view = "cases";
    await render();
  });
  document.getElementById("investigate-btn")?.addEventListener("click", async () => {
    try {
      const c = await api(`/api/v1/payments/${state.paymentId}/investigate`, { method: "POST" });
      state.caseId = c.id;
      state.view = "case";
      await render();
    } catch (e) {
      state.error = e.message;
      await render();
    }
  });
}

async function render() {
  if (!state.token) return renderLogin();
  await load();
  const root = document.getElementById("app");
  if (state.view === "dashboard") root.innerHTML = renderDashboard();
  else if (state.view === "payments") root.innerHTML = renderPayments();
  else if (state.view === "payment") root.innerHTML = renderPayment();
  else if (state.view === "cases") root.innerHTML = renderCases();
  else if (state.view === "case") root.innerHTML = renderCase();
  bind();
}

render();
