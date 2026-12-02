"use strict";

function setupNavigation(report, currentRange) {
  const select = id => document.getElementById(id);
  const runs = window.strategyPages;
  const current = runs.find(r => r.id === select("switcher").dataset.run);
  const sameStrategy = runs.filter(r => r.strategy === current.strategy);
  function options(id, pairs, selected) {
    const field = select(id);
    for (const [value, title] of new Map(pairs)) field.add(new Option(title, value));
    field.value = selected;
    field.disabled = field.options.length < 2;
  }
  options("strategy", runs.map(r => [r.strategy, r.label]), current.strategy);
  options("scenario", sameStrategy.map(r => [r.scenario, r.scenario]), current.scenario);
  const sameScenario = sameStrategy.filter(r => r.scenario === current.scenario);
  options("period", sameScenario.map(r => [r.period, r.period]), current.period);
  options("variant", sameScenario.filter(r => r.period === current.period).map(r => [r.id, r.source]), current.id);
  const prefs = ["navScale", "btcScale", "autoY", "cursorEnabled"];
  function switchTo(choices) {
    const next = choices.find(r => r.scenario === current.scenario && r.period === current.period)
      || choices.find(r => r.period === current.period) || choices[0];
    const query = new URLSearchParams({basis:dashboardBasis,theme:themeSelector.value});
    const range = currentRange();
    if (range.some((v,i) => v !== report.range[i])) {
      query.set("from", range[0]); query.set("to", range[1]);
    }
    for (const key of prefs) {
      const field = select(key);
      if (field) query.set(key, field.type === "checkbox" ? Number(field.checked) : field.value);
    }
    for (const box of document.querySelectorAll("#categories input")) query.set(box.value, Number(box.checked));
    location.assign(next.id + ".html?" + query);
  }
  select("strategy").onchange = e => switchTo(runs.filter(r => r.strategy === e.target.value));
  select("scenario").onchange = e => switchTo(sameStrategy.filter(r => r.scenario === e.target.value));
  select("period").onchange = e => switchTo(sameScenario.filter(r => r.period === e.target.value));
  select("variant").onchange = e => switchTo(runs.filter(r => r.id === e.target.value));
  const query = new URLSearchParams(location.search);
  for (const key of prefs) {
    const field = select(key), value = query.get(key);
    if (!field || value === null) continue;
    if (field.type === "checkbox") field.checked = value === "1";
    else if (["log", "linear"].includes(value)) field.value = value;
  }
  for (const box of document.querySelectorAll("#categories input")) {
    if (query.has(box.value)) {
      box.checked = query.get(box.value) === "1";
      box.dispatchEvent(new Event("change"));
    }
  }
  const range = [query.get("from"), query.get("to")];
  if (range.every(Boolean) && millis(range[0]) >= millis(report.range[0]) &&
      millis(range[1]) <= millis(report.range[1]) && millis(range[0]) < millis(range[1])) return range;
  return null;
}

async function unpackDashboard() {
  const payload = document.getElementById("analysis");
  const bytes = Uint8Array.from(atob(payload.textContent), char => char.charCodeAt(0));
  const data = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
  payload.textContent = await new Response(data).text();
  const script = document.createElement("script");
  script.src = "../assets/dashboard.js";
  document.body.append(script);
}
unpackDashboard().catch(error => {
  const message = document.getElementById("renderError");
  message.hidden = false;
  message.textContent = "Nie udało się otworzyć danych wykresów. " + error.message;
  console.error(error);
});
