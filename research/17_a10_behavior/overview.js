"use strict";

const el = id => document.getElementById(id);
const rows = JSON.parse(el("inventory").textContent);
const byId = new Map(rows.map(r => [r.id, r]));
const selected = new Set(rows.filter(r => r.curated).map(r => r.id));
let basis = initialBasis();
let customGroups = loadGroups();
const manualAxes = savedAxes(readSetting("axes"));
const deselectedMembers = new Set();
let inspectedId = null;
const assets = ["stocks", "gold", "btc"];
const fmt = new Intl.NumberFormat("pl-PL", {maximumFractionDigits:2});
const missing = "—";
const num = n => !Number.isFinite(n) ? missing : fmt.format(n);
const pct = n => !Number.isFinite(n) ? missing : num(100*n) + "%";
const modes = {active:"Aktywna", passive:"Pasywna"};
const allocationModes = {fixed:"Stała", dynamic:"Zmienna", "walk-forward":"Walk-forward"};
const levels = {full:"Pełne dane", partial:"Ścieżka tygodniowa", summary:"Tylko metryki"};
const curatedOrder = ["G", "A05", "A10", "H", "C15", "C20", "C-WF 5Y DD25", "E20"];
const title = r => r.curated || r.name + (r.grid_index ? " · #" + r.grid_index : "");
const weight = (r,a) => r.dynamic ? (r.weights[a].length > 1 ? "Zmienna · " : "") + r.weights[a].map(pct).join(" / ") : pct(r.allocation[a]);
const cohortLabel = r => [r.period, r.scenario, num(r.capital) + " " + (r.currency || ""), r.tax,
    r.costs.map(num).join("/") + " pb", "grupa "+r.cohort.slice(0,5)].map(v => v || missing).join(" · ");
const metric = (key, label, format=num) => ({label, value:r=>r.metrics[key], format});
let columns;
function metricColumns() {
  const spec = metricBases[basis];
  return [
    {label:"Strategia", value:title}, ...assets.map((a,i)=>({
      label:["Akcje","Złoto","BTC"][i], value:r=>r.weights[a].length===1?r.weights[a][0]:null, show:r=>weight(r,a)
    })),
    metric(spec.cagr,"CAGR "+spec.label,pct), metric(spec.drawdown,"Maks. obsunięcie "+spec.label,pct),
    metric(spec.sharpe,"Sharpe "+spec.label), metric(spec.calmar,"Calmar "+spec.label), metric(spec.wealth,spec.wealthLabel+" (PLN)"),
    metric("trade_count","Transakcje tyg."), metric("turnover_annualized","Obrót roczny",pct),
    {label:"Okres",value:r=>r.period}, {label:"Scenariusz",value:r=>r.scenario},
    {label:"Rebalancing",value:r=>r.rules.rebalance.length===1?r.rules.rebalance[0][1]:null,show:r=>policyText(r.rules)},
    ...assets.map((a,i)=>({label:"Sprzedaż · " + ["akcje","złoto","BTC"][i],
      value:r=>{
        const values=new Set(r.rules.profiles[a]?.map(p=>p.sell_fraction));
        return values.size===1?[...values][0]:null;
      },show:r=>r.rules.profiles[a]?choices(r.rules.profiles[a].map(p=>p.sell_fraction),rulePct):
        (r.weights[a].length?"nie dotyczy":ruleMissing)}))
  ];
}
const filterFields = {
  experiment:r=>r.experiment, family:r=>r.family, periodFilter:r=>r.period, scenario:r=>r.scenario,
  mode:r=>modes[r.mode], allocation:r=>allocationModes[r.allocation_mode],
  ...Object.fromEntries(assets.map(a=>[a,r=>r.weights[a].map(pct)]))
};
let sortIndex = null, direction = 1, visibleRows = [];
function compareValues(a,b) {
  if (a == null || b == null) return Number(a == null) - Number(b == null);
  return direction * (typeof a === "number" ? a-b : String(a).localeCompare(String(b),"pl",{numeric:true}));
}
function options(field, values, first) {
  field.replaceChildren();
  if (first) field.add(new Option(first,""));
  for (const [value,label] of values) field.add(new Option(label,value));
}
function inspect(id, scroll=true) {
  const r = byId.get(id);
  if (r.page) { location.assign(basisLink(r.page,basis)); return; }
  inspectedId = id;
  el("signalAvailability").href="effectiveness.html#"+id;
  el("evidence").hidden = false;
  el("evidenceName").textContent = title(r);
  el("reason").textContent = r.grid_index ?
    "Wiersz tabeli optymalizacji. Brak przypisanej do tego wariantu historii tygodniowej, sygnałów i transakcji." :
    "Zachowano metryki zbiorcze. Zestaw plików potrzebny do otwarcia wykresów tygodniowych jest niepełny.";
  renderRules(el("ruleDetails"),r.rules);
  el("metadata").replaceChildren();
  const data = [["Eksperyment",r.experiment],["Źródło",r.source+"/"+r.file+" · wiersz "+r.row],
    ["Identyfikator",r.id],["Scenariusz",r.scenario],["Okres",r.period],["Rodzina",r.family],
    ["Podatki",r.tax],["Koszty i poślizg (pb)",r.costs.map(num).join(" / ")],
    ["Pliki w katalogu źródłowym",r.evidence.join(", ")],
    ["Równoważne zapisy",r.equivalent_ids.map(i=>byId.get(i).source+" · "+byId.get(i).row).join(" / ") || missing],
    ...columns.slice(1).map(c=>[c.label, display(c,r)])];
  const spec=metricBases[basis], prefix=basis==="net"?"after_tax_":"";
  for (const [key,label,format] of [
    [prefix+"volatility","Zmienność "+spec.label,pct],[prefix+"sortino","Sortino "+spec.label,num],
    [prefix+"real_cagr","Realny CAGR "+spec.label,pct],["pre_terminal_nav","Ostatni raportowany tygodniowy NAV (PLN)",num],
    ["total_tax_paid","Zapłacony podatek (PLN)",num]
  ]) data.push([label,format(r.metrics[key])]);
  el("evidenceComparison").hidden=!r.comparison;
  if (r.comparison) {
    const ref=byId.get(r.benchmark);
    data.push(["Porównanie z pasywnym",title(ref)+" · "+ref.source+" · wiersz "+ref.row]);
    showPerformance(el("evidenceComparison"),r.comparison,basis);
  } else if (r.mode === "active") {
    data.push(["Portfel pasywny","Brak zgodnego wyniku porównawczego."]);
  }
  for (const [key,value] of data) {
    const dt=document.createElement("dt"), dd=document.createElement("dd");
    dt.textContent=key; dd.textContent=value ?? missing; el("metadata").append(dt,dd);
  }
  if(scroll) el("evidence").scrollIntoView();
}
function display(c,r) {
  if (c.show) return c.show(r);
  const v=c.value(r);
  return c.format ? c.format(v) : v ?? missing;
}
function renderTable() {
  closePreview();
  const matchesSignal=signalPredicate();
  const text = el("search").value.trim().toLocaleLowerCase("pl");
  const scope=el("scope").value, custom=customGroups.find(g=>g.id===scope);
  const members=new Set(custom?.members);
  visibleRows = rows.filter(r => matchesSignal(r) && (custom ? members.has(r.id) : scope === "all" || r.curated) &&
    (!text || [title(r),r.name,r.label,r.source].some(t=>t.toLocaleLowerCase("pl").includes(text))) &&
    Object.entries(filterFields).every(([key,read])=>{
      const v=el(key).value;
      return !v || [read(r)].flat().includes(v);
    }));
  if (custom) {
    for (const id of selected) if (!members.has(id)) selected.delete(id);
    for (const r of visibleRows) if (!deselectedMembers.has(r.id)) selected.add(r.id);
  }
  const groups = new Map();
  for (const r of visibleRows) {
    if (!groups.has(r.cohort)) groups.set(r.cohort,[]);
    groups.get(r.cohort).push(r);
  }
  const fragment = document.createDocumentFragment();
  for (const group of [...groups.values()].sort((a,b)=>cohortLabel(a[0]).localeCompare(cohortLabel(b[0]),"pl"))) {
    const heading=document.createElement("tr"), th=document.createElement("th");
    th.className="group"; th.colSpan=columns.length+1; th.textContent=cohortLabel(group[0]); heading.append(th); fragment.append(heading);
    group.sort((a,b)=>sortIndex == null ? (el("scope").value === "curated" ?
      curatedOrder.indexOf(a.curated)-curatedOrder.indexOf(b.curated) : title(a).localeCompare(title(b),"pl",{numeric:true})) :
      compareValues(columns[sortIndex].value(a), columns[sortIndex].value(b)));
    for (const r of group) {
      const row=document.createElement("tr"); row.dataset.id=r.id;
      const check=document.createElement("input"); check.type="checkbox"; check.checked=selected.has(r.id);
      check.setAttribute("aria-label","Porównaj "+title(r));
      check.onchange=()=>{
        if(check.checked) {selected.add(r.id); deselectedMembers.delete(r.id);}
        else {selected.delete(r.id); if(custom) deselectedMembers.add(r.id);}
        renderComparison();
      };
      row.insertCell().append(check);
      row.onclick=e=>{if (!e.target.closest("a,button,input") && e.target!==check.parentElement) inspect(r.id);};
      for (const [i,c] of columns.entries()) {
        const cell=row.insertCell();
        if (i) {cell.textContent=display(c,r);continue;}
        cell.className="strategy-cell";
        const name=ruleElement("span");name.className="name";
        const link=document.createElement(r.page?"a":"button");
        if (r.page) link.href=basisLink(r.page,basis); else link.onclick=()=>inspect(r.id);
        link.textContent=title(r);link.dataset.preview="";name.append(link);
        const preview=ruleElement("button","Podgląd");preview.className="preview-button";preview.dataset.preview="";
        preview.setAttribute("aria-label","Podgląd reguł · "+title(r));
        cell.append(name,preview,allocationGraphic(r.rules));
        const lines=ruleLines(r.rules,true);
        if(r.rules.scan && r.rules.scan.kind!=="threshold-scan" && r.rules.scan.kind!=="delay-scan") lines.push(scanText(r.rules));
        for(const text of lines) {
          const subtitle=ruleElement("small",text);subtitle.className="subtitle";cell.append(subtitle);
        }
        const note=document.createElement("small");
        note.textContent=levels[r.detail]+" · "+(allocationModes[r.allocation_mode] || missing)+(r.equivalent_ids.length?" · zapis równoważny":"");
        cell.append(note);
      }
      fragment.append(row);
    }
  }
  const cards=el("strategyCards");
  cards.replaceChildren();
  for(const r of visibleRows.filter(r=>r.curated && r.page).sort((a,b)=>curatedOrder.indexOf(a.curated)-curatedOrder.indexOf(b.curated))){
    const card=document.createElement("a");card.className="strategy-card";card.href=basisLink(r.page,basis);
    const name=ruleElement("strong",r.curated),family=ruleElement("span",r.family);
    card.append(name,family,allocationGraphic(r.rules,true));
    cards.append(card);
  }
  el("results").replaceChildren(fragment);
  el("count").textContent="Widoczne wyniki: "+visibleRows.length+" / "+rows.length;
  renderComparison();
}
function renderComparison() {
  const picked=visibleRows.filter(r=>selected.has(r.id)), select=el("cohort"), old=select.value;
  const groups=new Map(picked.map(r=>[r.cohort,cohortLabel(r)]));
  options(select,[...groups],null);
  if(groups.has(old)) select.value=old;
  else if (groups.size) {
    const ref=picked.find(r=>r.curated==="A10") || picked[0];
    select.value=ref.cohort;
  }
  const set=picked.filter(r=>r.cohort===select.value).sort((a,b)=>title(a).localeCompare(title(b),"pl",{numeric:true}));
  el("compareCount").textContent="W grupie: "+set.length+" · zaznaczone w widocznych wynikach: "+picked.length;
  el("selectionCount").textContent=selectionSummary();
  el("visibleKpi").textContent=visibleRows.length;
  el("selectedKpi").textContent=picked.length;
  el("pagesKpi").textContent=visibleRows.filter(r=>r.page).length;
  el("analysesKpi").textContent=new Set(visibleRows.map(r=>r.analysisHost).filter(Boolean)).size;
  drawComparisons(set);
}
function drawHeader() {
  columns=metricColumns();
  el("columns").replaceChildren();
  const first=document.createElement("th");first.textContent="Porównaj";el("columns").append(first);
  for(const [i,c] of columns.entries()){
    const th=document.createElement("th"),button=document.createElement("button");button.textContent=c.label;
    button.setAttribute("aria-label",c.label);
    button.onclick=()=>{
      direction=sortIndex===i?-direction:1;sortIndex=i;
      for(const h of el("columns").children) h.removeAttribute("aria-sort");
      th.setAttribute("aria-sort",direction===1?"ascending":"descending");renderTable();
    };
    th.append(button);el("columns").append(th);
  }
  if(sortIndex!==null) el("columns").children[sortIndex+1].setAttribute("aria-sort",direction===1?"ascending":"descending");
}
function applyScope(reset) {
  const scope=el("scope").value;
  if(reset) {
    deselectedMembers.clear();
    if(customGroups.some(g=>g.id===scope)) selected.clear();
  }
  if(customGroups.some(g=>g.id===scope)) el("manageGroup").value=scope;
  writeSetting("scope",scope);
  renderTable();
}
for (const [key,read] of Object.entries(filterFields)){
  const values=[...new Set(rows.flatMap(r=>read(r)).filter(v=>v!=null))].sort((a,b)=>a.localeCompare(b,"pl",{numeric:true}));
  options(el(key),values.map(v=>[v,v]),"Wszystkie");el(key).onchange=renderTable;
}
el("filterPanel").open = matchMedia("(min-width:750px)").matches;
el("scope").onchange=()=>{if(el("scope").value==="all")el("filterPanel").open=true;applyScope(true);};
el("search").oninput=renderTable;el("cohort").onchange=renderComparison;
el("clear").onclick=()=>{for(const key of [...Object.keys(filterFields),"search","signalAsset",...signalFields.map(([k])=>"filter_"+k)])el(key).value="";renderTable();};
el("selectVisible").onclick=()=>{
  for(const r of visibleRows){selected.add(r.id);deselectedMembers.delete(r.id);}
  renderTable();
};
el("clearSelection").onclick=()=>{
  selected.clear();
  const custom=customGroups.find(g=>g.id===el("scope").value);
  if(custom) for(const id of custom.members) deselectedMembers.add(id);
  renderTable();
};
el("closeEvidence").onclick=()=>{el("evidence").hidden=true;inspectedId=null;};
el("basis").value=basis;
el("basis").onchange=()=>{
  basis=el("basis").value;rememberBasis(basis);drawHeader();showAxisForm();renderTable();
  if(inspectedId) inspect(inspectedId,false);
};
const savedScale=readSetting("scale");
el("scaleMode").value=["zero","manual"].includes(savedScale)?savedScale:"auto";
refreshGroupMenus(readSetting("scope"));
setupSignalFilters();setupPreview();
el("subtitles").checked=readSetting("subtitles")!==false;
el("results").classList.toggle("hide-subtitles",!el("subtitles").checked);
el("subtitles").onchange=()=>{
  el("results").classList.toggle("hide-subtitles",!el("subtitles").checked);
  writeSetting("subtitles",el("subtitles").checked);
};
document.addEventListener("research-theme",()=>drawComparisons(visibleRows.filter(r=>selected.has(r.id) && r.cohort===el("cohort").value).sort((a,b)=>title(a).localeCompare(title(b),"pl",{numeric:true})),true));
setupGroupControls();setupAxes();drawHeader();applyScope(true);

if(byId.has(location.hash.slice(1))) inspect(location.hash.slice(1));
