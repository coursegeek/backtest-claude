"use strict";

const el = id => document.getElementById(id);
const report = JSON.parse(el("analysis").textContent);
const plots = Object.keys(report.figures).map(el);
const panels = [...document.querySelectorAll("details.panel")];
const scaledPlots = new Set(["nav", "drawdown", "relative", "signalNav", "signalDrawdown", "signalRelative", "signalShapley", "stocks", "btc", "gold"]);
const enabled = new Map(Object.entries(report.categories).map(([key, cat]) => [key, cat.visible]));
const format = new Intl.NumberFormat("pl-PL", {minimumFractionDigits: 2, maximumFractionDigits: 2});
const names = {stocks:"Akcje", gold:"Złoto", btc:"BTC", sell:"Sprzedaż", buy:"Kupno", weekly:"Tygodniowa", terminal:"Końcowa"};
const day = 86400000;
let sharedRange = report.range.slice();
let selectedTrade = "";
const dateLabel = time => new Date(time).toISOString().slice(0, 10);
function millis(value) {
  // Plotly emits zone-free UTC dates, sometimes with a fractional day after zoom.
  if (typeof value === "number") return value;
  const iso = String(value).replace(" ", "T");
  return Date.parse(iso.includes("T") && !iso.endsWith("Z") ? iso + "Z" : iso);
}

function extent(data, range, logarithmic) {
  let low = Infinity, high = -Infinity;
  for (const trace of data) {
    if (trace.visible === false || trace.visible === "legendonly" || (trace.yaxis && trace.yaxis !== "y")) continue;
    for (let i = 0; i < trace.x.length; i++) {
      const value = trace.y[i];
      if (!Number.isFinite(value) || (logarithmic && value <= 0)) continue;
      const time = millis(trace.x[i]);
      if (time < range[0] || time > range[1]) continue;
      const y = logarithmic ? Math.log10(value) : value;
      low = Math.min(low, y);
      high = Math.max(high, y);
    }
  }
  if (low > high) return null;
  const pad = (high - low) * .065 || (logarithmic ? .025 : Math.abs(low) * .025 || .005);
  return [low - pad, high + pad];
}

function setRange(range, preset = null) {
  if (!(millis(range[0]) < millis(range[1]))) return;
  sharedRange = range.slice();
  if (report.attribution) updateSignalPeriod(report, range);
  el("chartFrom").value = dateLabel(millis(range[0]));
  el("chartTo").value = dateLabel(millis(range[1]));
  el("year").value = preset === el("year") ? range[0].slice(0, 4) : "";
  for (const button of document.querySelectorAll("button[aria-pressed]")) {
    button.setAttribute("aria-pressed", String(button === preset));
  }
  setCursor(null);
  refresh();
}

// The cursor is an HTML overlay. Moving it never mutates Plotly shapes or redraws traces.
let cursorDate = null, cursorFrame = 0;
const cursorLines = new Map();
function setCursor(date) {
  const next = el("cursorEnabled").checked ? date : null;
  if (cursorDate === next) return;
  cursorDate = next;
  if (!cursorFrame) cursorFrame = requestAnimationFrame(paintCursor);
}
function paintCursor() {
  cursorFrame = 0;
  for (const [plot, line] of cursorLines) {
    const layout = plot._fullLayout;
    const axis = layout.xaxis;
    const x = cursorDate && axis.d2p(cursorDate);
    line.hidden = !cursorDate || !plot.closest("details").open || x < 0 || x > axis._length;
    if (line.hidden) continue;
    line.style.left = (axis._offset + x) + "px";
    line.style.top = layout._size.t + "px";
    line.style.height = layout._size.h + "px";
    line.classList.toggle("at-right", x > axis._length - 75);
    line.firstChild.textContent = cursorDate;
  }
}
function attachCursor(plot) {
  const line = document.createElement("div");
  line.className = "shared-cursor";
  line.setAttribute("aria-hidden", "true");
  line.hidden = true;
  line.append(document.createElement("span"));
  plot.append(line);
  cursorLines.set(plot, line);
  let hoverDate = null;
  plot.on("plotly_hover", event => {
    hoverDate = dateLabel(millis(event.points[0].x));
    setCursor(hoverDate);
  });
  plot.on("plotly_unhover", () => { hoverDate = null; });
  plot.addEventListener("pointermove", event => {
    if (!el("cursorEnabled").checked || event.buttons) return;
    const axis = plot._fullLayout.xaxis, size = plot._fullLayout._size;
    const box = plot.getBoundingClientRect();
    const x = event.clientX - box.left - axis._offset, y = event.clientY - box.top - size.t;
    if (x < 0 || x > axis._length || y < 0 || y > size.h) {
      hoverDate = null;
      setCursor(null);
    } else {
      setCursor(hoverDate || dateLabel(Math.round(axis.p2l(x) / day) * day));
    }
  });
  for (const type of ["pointerleave", "pointerdown", "pointercancel"]) {
    plot.addEventListener(type, () => { hoverDate = null; setCursor(null); });
  }
}

const updating = new Set();
const chartState = new Map();
function sync(plot, event) {
  if (updating.has(plot)) return;
  if (event["xaxis.autorange"]) return setRange(report.range, el("resetRange"));
  const range = event["xaxis.range"] || (event["xaxis.range[0]"] && [event["xaxis.range[0]"], event["xaxis.range[1]"]]);
  if (range) setRange(range);
}
function chartOptions(plot) {
  const narrow = plot.clientWidth < 570;
  const days = (millis(sharedRange[1]) - millis(sharedRange[0])) / day;
  const legend = report.figures[plot.id].data;
  let legendRows=1, used=0;
  if(plot.id.startsWith("signal")) {
    for(const trace of legend){
      const width=52+7*trace.name.length;
      if(used && used+width>plot.clientWidth-100){legendRows++;used=0;}
      used+=width;
    }
  }
  const extra = plot.id.startsWith("signal") ? 24*(legendRows-1) : narrow ? ({nav:70, drawdown:28, composition:145, stocks:64, gold:64, btc:64}[plot.id] || 12) : 0;
  return {height: chartState.get(plot).height + extra, "margin.b": 62 + extra,
          "margin.l": narrow ? 55 : 76, "margin.r": narrow ? 12 : 26,
          "xaxis.tickformat": days < 100 ? "%d.%m" : days < 1100 ? "%Y-%m" : "%Y",
          "xaxis.nticks": narrow ? 4 : 7};
}
async function draw(plot) {
  const state = chartState.get(plot), fig = report.figures[plot.id];
  if (!state.created) {
    const styled=themedTimeSeries(plot.id,fig,report.attribution);
    styled.layout.xaxis.range = sharedRange.slice();
    state.theme=themeSelector.value;
    await Plotly.newPlot(plot, styled.data, styled.layout, {
      responsive:false, displayModeBar:false, showLink:false, displaylogo:false, doubleClick:false,
      showTips:!plot.closest("#signal-effectiveness")
    });
    attachCursor(plot);
    plot.on("plotly_relayout", event => sync(plot, event));
    plot.on("plotly_restyle", () => { if (!updating.has(plot)) refresh(); });
    plot.on("plotly_doubleclick", () => setRange(report.range, el("resetRange")));
    state.created = true;
  }
  if (state.theme !== themeSelector.value) {
    const styled=themedTimeSeries(plot.id,fig,report.attribution);
    for(const [i,t] of styled.data.entries())t.visible=plot.data[i].visible;
    for(const axis of ["xaxis","yaxis"]) {
      styled.layout[axis].range=plot._fullLayout[axis].range.slice();
      styled.layout[axis].type=plot._fullLayout[axis].type;
      styled.layout[axis].autorange=false;
    }
    state.theme=themeSelector.value;
    updating.add(plot);
    try { await Plotly.react(plot,styled.data,styled.layout); } finally { updating.delete(plot); }
  }
  // Update only changed properties. Internal relayout/restyle events never trigger another pass.
  const layout = plot._fullLayout;
  const update = {};
  if (layout.width !== plot.clientWidth) update.width = plot.clientWidth;
  for (const [key, value] of Object.entries(chartOptions(plot))) {
    const current = key.split(".").reduce((o, k) => o[k], layout);
    if (value !== current) update[key] = value;
  }
  if (layout.xaxis.range.some((v, i) => millis(v) !== millis(sharedRange[i]))) update["xaxis.range"] = sharedRange.slice();
  const indices = [], visibility = [];
  plot.data.forEach((trace, i) => {
    if (trace.meta && enabled.has(trace.meta.reason) && trace.visible !== enabled.get(trace.meta.reason)) {
      indices.push(i);
      visibility.push(enabled.get(trace.meta.reason));
    }
  });
  updating.add(plot);
  try {
    if (indices.length) await Plotly.restyle(plot, {visible:visibility}, indices);
    if (scaledPlots.has(plot.id)) {
      const select = el(plot.id + "Scale");
      const type = select ? select.value : "linear";
      if (layout.yaxis.type !== type) update["yaxis.type"] = type;
      const full = [-Infinity, Infinity];
      const range = el("autoY").checked ? sharedRange.map(millis) : full;
      const bounds = extent(plot.data, range, type === "log") || extent(plot.data, full, type === "log");
      if (bounds && (update["yaxis.type"] || bounds.some((v, i) => v !== layout.yaxis.range[i]))) {
        update["yaxis.range"] = bounds;
      } else if (!bounds && update["yaxis.type"]) {
        update["yaxis.autorange"] = true;
      }
    }
    if (Object.keys(update).length) await Plotly.relayout(plot, update);
  } finally {
    updating.delete(plot);
  }
}
let drawing = false, pending = false;
function refresh() {
  document.documentElement.dataset.ready = "false";
  pending = true;
  if (!drawing) {
    drawing = true;
    requestAnimationFrame(renderViews);
  }
}
async function renderViews() {
  try {
    do {
      pending = false;
      for (const plot of plots) {
        if (plot.getClientRects().length && !plot.closest("details:not([open])")) await draw(plot);
      }
    } while (pending);
    document.documentElement.dataset.ready = "true";
  } catch (error) {
    el("renderError").hidden = false;
    el("renderError").textContent = "Błąd wyświetlania wykresu: " + error.message;
    console.error(error);
  } finally {
    drawing = false;
  }
}

function setupPeriods() {
  const years = new Set();
  for (const fig of Object.values(report.figures)) {
    for (const trace of fig.data) for (const date of trace.x) if (date) years.add(date.slice(0, 4));
  }
  for (const year of [...years].sort()) el("year").add(new Option(year, year));
  el("year").onchange = () => {
    const year = el("year").value;
    if (year) setRange([year + "-01-01", year + "-12-31"], el("year"));
  };
  const full = el("resetRange");
  full.setAttribute("aria-pressed", "true");
  full.onclick = () => setRange(report.range, full);
  for (const button of document.querySelectorAll("[data-years]")) {
    button.setAttribute("aria-pressed", "false");
    button.onclick = () => {
      const end = new Date(report.lastPortfolioWeek), start = new Date(end);
      start.setUTCFullYear(end.getUTCFullYear() - Number(button.dataset.years));
      if (start.getUTCMonth() !== end.getUTCMonth()) start.setUTCDate(0);
      setRange([dateLabel(Math.max(+start, millis(report.range[0]))), report.lastPortfolioWeek], button);
    };
  }
  el("applyRange").onclick = () => {
    const a = el("chartFrom"), b = el("chartTo");
    b.setCustomValidity(!a.value || !b.value || a.value >= b.value ? "Wybierz datę końcową późniejszą od początkowej." : "");
    if (b.reportValidity()) setRange([a.value, b.value]);
  };
  if (!report.isA10) return;
  el("history").hidden = false;
  for (const [title, start, end] of [
    ["COVID","2020-02-01","2020-07-31"], ["Bessa 2022","2022-01-01","2023-04-30"],
    ["Whipsaw","2023-10-01","2023-12-31"], ["Rebalancing 2024","2024-01-01","2024-04-30"],
    ["Korekta 2025","2025-02-01","2025-06-30"], ["Rebalancing 2026","2026-02-01","2026-05-31"]
  ]) {
    const button = document.createElement("button");
    button.textContent = title;
    button.setAttribute("aria-pressed", "false");
    button.onclick = () => setRange([start, end], button);
    el("historyButtons").append(button);
  }
}
function setupControls() {
  for (const [reason, cat] of Object.entries(report.categories)) {
    const label = document.createElement("label"), box = document.createElement("input");
    const symbol = document.createElement("b"), count = document.createElement("small");
    box.type = "checkbox"; box.value = reason; box.checked = cat.visible;
    symbol.style.color = cat.color; symbol.textContent = cat.glyph; symbol.setAttribute("aria-hidden", "true");
    count.textContent = "(" + cat.count + ")";
    label.append(box, symbol, cat.title, count);
    el("categories").append(label);
    box.onchange = () => { enabled.set(reason, box.checked); refresh(); };
  }
  for (const id of ["autoY", "navScale", "btcScale"]) if (el(id)) el(id).onchange = refresh;
  el("cursorEnabled").onchange = () => setCursor(null);
  for (const panel of panels) panel.ontoggle = () => { setCursor(null); refresh(); };
  if (el("comparison")) el("comparison").ontoggle = refresh;
  for (const link of document.querySelectorAll("nav a")) {
    if (!document.querySelector(link.hash)) { link.remove(); continue; }
    link.onclick = () => { const panel = document.querySelector(link.hash); if (panel.matches("details")) panel.open = true; };
  }
  for (const [id, open] of [["expandAll", true], ["collapseAll", false]]) {
    el(id).onclick = () => {
      for (const panel of panels) panel.open = open;
      refresh();
    };
  }
  const observer = new ResizeObserver(entries => {
    if (entries.some(e => e.contentRect.width > 0 && e.contentRect.width !== e.target._fullLayout?.width)) {
      setCursor(null);
      refresh();
    }
  });
  for (const plot of plots) {
    chartState.set(plot, {created:false, height:report.figures[plot.id].layout.height});
    observer.observe(plot);
  }
}

const titles = [
  ["week_key","Data"], ["asset","Aktywo"], ["side","Strona"], ["description","Opis"], ["reason","Powód źródłowy"], ["phase","Faza"],
  ["gross_traded_value","Wartość brutto"], ["transaction_cost","Prowizja"], ["slippage","Poślizg"], ["confirm_week","Tydz. potwierdzenia"],
  ["signal_available_at","Dostępność sygnału"], ["execution_week","Tydz. wykonania"], ["asset_value_before","Pozycja przed"],
  ["asset_value_after","Pozycja po"], ["reserve_before","Rezerwa przed"], ["reserve_after","Rezerwa po"], ["realized_gain","Zrealizowany zysk"]
];
const amounts = new Set(["gross_traded_value","transaction_cost","slippage","asset_value_before","asset_value_after","reserve_before","reserve_after","realized_gain"]);
function focusTrade(trade) {
  selectedTrade = trade.event_id;
  renderTable();
  const base = millis(trade.execution_week);
  el("wynik").open = true;
  setRange([dateLabel(base - 28*day), dateLabel(base + 28*day)]);
  el("wynik").scrollIntoView();
}
function renderTable() {
  const kind = el("kind").value;
  const rows = report.events.filter(t =>
    (!el("from").value || t.execution_week >= el("from").value) && (!el("to").value || t.execution_week <= el("to").value) &&
    ["asset","side","reason"].every(key => !el(key).value || t[key] === el(key).value) &&
    (!kind || (kind === "strategy" ? ["strategy_signal","strategy_rebalance"] : ["payment","settlement"]).includes(t.classification)));
  el("count").textContent = "Widoczne transakcje: " + rows.length + " / " + report.events.length;
  el("totals").replaceChildren();
  for (const [key, title] of [["gross_traded_value","Obrót"], ["transaction_cost","Prowizje"], ["slippage","Poślizg"]]) {
    const span = document.createElement("span");
    span.textContent = title + ": " + format.format(rows.reduce((sum,t) => sum + Number(t[key]), 0)) + " PLN";
    el("totals").append(span);
  }
  el("body").replaceChildren();
  for (const trade of rows) {
    const row = el("body").insertRow();
    row.classList.toggle("selected", trade.event_id === selectedTrade);
    for (const [key] of titles) {
      const cell = row.insertCell(), value = trade[key];
      if (key === "week_key") {
        const button = document.createElement("button");
        button.textContent = value;
        button.title = "Pokaż okres na wykresach · " + trade.event_id;
        if (trade.event_id === selectedTrade) button.setAttribute("aria-current","true");
        button.onclick = () => focusTrade(trade);
        cell.append(button);
      } else if (value == null || value === "") cell.textContent = "—";
      else if (amounts.has(key)) cell.textContent = format.format(Number(value));
      else cell.textContent = ["asset","side","phase"].includes(key) ? names[value] || value : value;
    }
  }
}
function setupTable() {
  const header = el("head").insertRow();
  for (const [,title] of titles) { const th = document.createElement("th"); th.textContent = title; header.append(th); }
  for (const key of ["asset","side","reason"]) {
    el(key).add(new Option("Wszystkie", ""));
    for (const value of [...new Set(report.events.map(t => t[key]))].sort()) {
      const description = report.events.find(t => t.reason === value)?.description;
      el(key).add(new Option(key === "reason" ? description + " · " + value : names[value] || value, value));
    }
  }
  const filters = ["from","to","asset","side","reason","kind"];
  for (const key of filters) el(key).oninput = renderTable;
  el("clearFilters").onclick = () => { for (const key of filters) el(key).value = ""; renderTable(); };
  renderTable();
}

document.addEventListener("research-theme",refresh);
el("headerExposure").append(closingAllocation(report));
let dashboardBasis = initialBasis();
function updateDashboardBasis() {
  if (el("basis")) {
    el("basis").value = dashboardBasis;
    showPerformance(el("benchmarkValues"), JSON.parse(el("benchmarkStats").textContent), dashboardBasis, Boolean(el("comparison")));
  }
  const back = document.querySelector("#switcher a");
  if (back) back.href = basisLink("../index.html", dashboardBasis);
}
updateDashboardBasis();
if (el("basis")) el("basis").onchange = () => {
  dashboardBasis = el("basis").value;
  rememberBasis(dashboardBasis);
  updateDashboardBasis();
};
if (el("rejestr")) setupTable();
setupPeriods();
setupControls();
if (report.attribution) setupSignalAttribution(report);
const initialRange = el("switcher") ? setupNavigation(report, () => sharedRange) : null;
setRange(initialRange || report.range, initialRange ? null : el("resetRange"));
