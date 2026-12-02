"use strict";

// Scope storage to this bundle's index (or to the standalone file).
const settingsLocation = new URL(document.getElementById("switcher") ? "../index.html" : document.body.hasAttribute("data-explorer-index") ? "index.html" : location.pathname, location.href);
const settingsPrefix = "backtest.strategy-explorer.v1:" + settingsLocation.pathname + ":";
function storageNotice(message) {
  const node = document.getElementById("storageNote");
  if (node) node.textContent = message;
}
function readSetting(key) {
  try {
    return JSON.parse(localStorage.getItem(settingsPrefix + key));
  } catch {
    storageNotice("Nie można odczytać lokalnego zapisu. Użyj eksportu JSON, aby zachować grupy.");
    return null;
  }
}
function writeSetting(key, value) {
  try {
    localStorage.setItem(settingsPrefix + key, JSON.stringify(value));
  } catch {
    storageNotice("Zapis lokalny jest niedostępny. Zmiany działają w tej karcie. Wyeksportuj grupy do JSON.");
  }
}

const metricBases = {
  net:{label:"netto", cagr:"after_tax_cagr", drawdown:"after_tax_max_drawdown", sharpe:"after_tax_sharpe",
       calmar:"after_tax_calmar", wealth:"after_tax_terminal_wealth", wealthLabel:"Majątek po rozliczeniu netto"},
  pre:{label:"przed podatkiem", cagr:"cagr", drawdown:"max_drawdown", sharpe:"sharpe",
       calmar:"calmar", wealth:"final_wealth_pre_tax", wealthLabel:"Majątek końcowy przed podatkiem"}
};
function initialBasis() {
  const query = new URLSearchParams(location.search).get("basis");
  if (["net","pre"].includes(query)) {
    writeSetting("basis",query);
    return query;
  }
  return readSetting("basis") === "pre" ? "pre" : "net";
}
function rememberBasis(basis) {
  writeSetting("basis", basis);
  const url = new URL(location.href);
  if (url.searchParams.has("basis")) {
    url.searchParams.set("basis", basis);
    try { history.replaceState(null, "", url); } catch { /* file URL history support varies */ }
  }
}
function basisLink(path, basis) {
  return themeLink(path + "?basis=" + basis);
}
function showPerformance(container, stats, basis, paired=true) {
  const spec = metricBases[basis];
  const format = (v, unit) => Number.isFinite(v) ?
    v.toLocaleString("pl-PL",{maximumFractionDigits:unit === "PLN" ? 2 : 5}) : "—";
  const table = document.createElement("table"), head = table.createTHead().insertRow();
  const headings=paired ? ["Miara","Aktywny","Pasywny","Aktywny − pasywny"] : ["Miara","Portfel"];
  for (const text of headings) {
    const th=document.createElement("th"); th.textContent=text; head.append(th);
  }
  const body=table.createTBody();
  for (const [key,label,unit] of [[spec.cagr,"CAGR "+spec.label,"%"],[spec.drawdown,"Maks. obsunięcie "+spec.label,"%"],
       [spec.sharpe,"Sharpe "+spec.label,""],[spec.calmar,"Calmar "+spec.label,""],
       [spec.wealth,spec.wealthLabel,"PLN"],["pre_terminal_nav","Ostatni raportowany tygodniowy NAV","PLN"]]) {
    const row=body.insertRow(), th=document.createElement("th");
    th.textContent=label; row.append(th);
    const values=paired ? stats[key] : [stats[key][0]];
    values.forEach((value,i)=>{
      const cell=row.insertCell();
      if(i===2 && Number.isFinite(value) && value!==0)cell.dataset.tone=(key===spec.drawdown?value<0:value>0)?"good":"bad";
      cell.textContent=format(value,unit)+" "+(unit==="%" && i===2 ? "p.p." : unit);
    });
  }
  container.replaceChildren(table);
  if (!paired) return;
  const note=document.createElement("p"), prefix=basis==="net"?"after_tax_":"";
  note.textContent="Redukcja obsunięcia "+spec.label+": "+format(stats[prefix+"reduction_pp"])+" p.p. · "+
    format(stats[prefix+"reduction_pct"])+"% względem portfela pasywnego.";
  container.append(note);
}
