"use strict";

const el = id => document.getElementById(id);
const rows = JSON.parse(el("inventory").textContent);
const byId = new Map(rows.map(r => [r.id, r]));
const selected = new Set(rows.filter(r => r.curated).map(r => r.id));
const assets = ["stocks", "gold", "btc"];
const fmt = new Intl.NumberFormat("pl-PL", {maximumFractionDigits:2});
const missing = "—";
const num = n => n == null ? missing : fmt.format(n);
const pct = n => n == null ? missing : num(100*n) + "%";
const modes = {active:"Aktywna", passive:"Pasywna"};
const allocationModes = {fixed:"Stała", dynamic:"Zmienna", "walk-forward":"Walk-forward"};
const levels = {full:"Pełne dane", partial:"Ścieżka tygodniowa", summary:"Tylko metryki"};
const curatedOrder = ["G", "A05", "A10", "H", "C15", "C20", "C-WF 5Y DD25", "E20"];
const title = r => r.curated || r.name + (r.grid_index ? " · #" + r.grid_index : "");
const band = r => ({band:"Pasmo", "signal-only":"Tylko sygnały"}[r.rebalance[0]] || r.rebalance[0] || missing)
    + (r.rebalance[1] == null ? "" : " " + num(r.rebalance[1]) + " p.p.");
const weight = (r,a) => r.dynamic ? (r.weights[a].length > 1 ? "Zmienna · " : "") + r.weights[a].map(pct).join(" / ") : pct(r.allocation[a]);
const cohortLabel = r => [r.period, r.scenario, num(r.capital) + " " + (r.currency || ""), r.tax,
    r.costs.map(num).join("/") + " pb", "grupa "+r.cohort.slice(0,5)].map(v => v || missing).join(" · ");
const metric = (key, label, format=num) => ({label, value:r=>r.metrics[key], format});
const columns = [
  {label:"Strategia", value:title}, ...assets.map((a,i)=>({
    label:["Akcje","Złoto","BTC"][i], value:r=>r.allocation[a], show:r=>weight(r,a)
  })),
  metric("cagr","CAGR",pct), metric("after_tax_cagr","CAGR po podatku",pct), metric("max_drawdown","Maks. obsunięcie",pct),
  metric("sharpe","Sharpe"), metric("calmar","Calmar"), metric("after_tax_terminal_wealth","Majątek po rozliczeniu"),
  metric("trade_count","Transakcje tyg."), metric("turnover_annualized","Obrót roczny",pct),
  {label:"Okres",value:r=>r.period}, {label:"Scenariusz",value:r=>r.scenario},
  {label:"Rebalancing",value:r=>r.rebalance[1],show:band},
  ...assets.map((a,i)=>({label:"Sprzedaż · " + ["akcje","złoto","BTC"][i],
    value:r=>r.signals[a].sell_fraction == null ? null : Number(r.signals[a].sell_fraction), format:pct}))
];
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
function inspect(id) {
  const r = byId.get(id);
  if (r.page) { location.assign(r.page); return; }
  el("evidence").hidden = false;
  el("evidenceName").textContent = title(r);
  el("reason").textContent = r.grid_index ?
    "Wiersz tabeli optymalizacji. Brak przypisanej do tego wariantu historii tygodniowej, sygnałów i transakcji." :
    "Zachowano metryki zbiorcze. Zestaw plików potrzebny do otwarcia wykresów tygodniowych jest niepełny.";
  el("metadata").replaceChildren();
  const data = [["Eksperyment",r.experiment],["Źródło",r.source+"/"+r.file+" · wiersz "+r.row],
    ["Identyfikator",r.id],["Scenariusz",r.scenario],["Okres",r.period],["Rodzina",r.family],
    ["Podatki",r.tax],["Koszty i poślizg (pb)",r.costs.map(num).join(" / ")],
    ["Pliki w katalogu źródłowym",r.evidence.join(", ")],
    ["Równoważne zapisy",r.equivalent_ids.map(i=>byId.get(i).source+" · "+byId.get(i).row).join(" / ") || missing],
    ...columns.slice(1).map(c=>[c.label, display(c,r)])];
  for (const [key,label,format] of [
    ["after_tax_max_drawdown","Obsunięcie po podatku",pct],["after_tax_sharpe","Sharpe po podatku",num],
    ["after_tax_calmar","Calmar po podatku",num],["volatility","Zmienność",pct],["sortino","Sortino",num],
    ["real_cagr","Realny CAGR",pct],["pre_terminal_nav","Ostatni tygodniowy NAV (PLN)",num],
    ["final_wealth_pre_tax","Majątek przed podatkiem (PLN)",num],["total_tax_paid","Zapłacony podatek (PLN)",num]
  ]) if (r.metrics[key] != null) data.push([label,format(r.metrics[key])]);
  if (r.comparison) {
    const stats=r.comparison, ref=byId.get(r.benchmark);
    data.push(["Porównanie z pasywnym",title(ref)+" · "+ref.source+" · wiersz "+ref.row]);
    for (const [key,caption,unit] of [["cagr","CAGR","%"],["max_drawdown","Maks. obsunięcie","%"],
         ["pre_terminal_nav","Ostatni tygodniowy NAV","PLN"],["after_tax_terminal_wealth","Majątek po rozliczeniu","PLN"]]) {
      const [a,b,d]=stats[key];
      data.push([caption+" · aktywny / pasywny",num(a)+" / "+num(b)+" "+unit+
        " · różnica "+num(d)+" "+(unit==="%"?"p.p.":unit)]);
    }
    data.push(["Redukcja obsunięcia",num(stats.reduction_pp)+" p.p. · "+num(stats.reduction_pct)+"%"]);
  } else if (r.mode === "active") {
    data.push(["Portfel pasywny","Brak zgodnego wyniku porównawczego."]);
  }
  for (const [key,value] of data) {
    const dt=document.createElement("dt"), dd=document.createElement("dd");
    dt.textContent=key; dd.textContent=value ?? missing; el("metadata").append(dt,dd);
  }
  el("evidence").scrollIntoView();
}
function display(c,r) {
  if (c.show) return c.show(r);
  const v=c.value(r);
  return c.format ? c.format(v) : v ?? missing;
}
function renderTable() {
  const text = el("search").value.trim().toLocaleLowerCase("pl");
  visibleRows = rows.filter(r => (el("scope").value === "all" || r.curated) &&
    (!text || [title(r),r.name,r.label,r.source].some(t=>t.toLocaleLowerCase("pl").includes(text))) &&
    Object.entries(filterFields).every(([key,read])=>{
      const v=el(key).value;
      return !v || [read(r)].flat().includes(v);
    }));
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
      check.onchange=()=>{if(check.checked) selected.add(r.id); else selected.delete(r.id); renderComparison();};
      row.insertCell().append(check);
      row.onclick=e=>{if (!e.target.closest("a,button,input") && e.target!==check.parentElement) inspect(r.id);};
      for (const [i,c] of columns.entries()) {
        const cell=row.insertCell();
        if (i) {cell.textContent=display(c,r);continue;}
        cell.className="name";
        const link=document.createElement(r.page?"a":"button");
        if (r.page) link.href=r.page; else link.onclick=()=>inspect(r.id);
        link.textContent=title(r); link.title=r.source;
        const note=document.createElement("small");
        note.textContent=levels[r.detail]+" · "+(allocationModes[r.allocation_mode] || missing)+(r.equivalent_ids.length?" · zapis równoważny":"");
        cell.append(link,note);
      }
      fragment.append(row);
    }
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
  for (const [id,key] of [["scatter","cagr"],["sharpe","sharpe"],["calmar","calmar"],["wealth","after_tax_terminal_wealth"]]) {
    const plot=el(id), scatter=id==="scatter";
    const relevant=set.filter(r=>r.metrics[key]!=null && (!scatter || r.metrics.max_drawdown!=null));
    const labels=relevant.map(title), ids=relevant.map(r=>r.id);
    // Each provenance row gets its own category even if two display names match.
    const trace={type:scatter?"scatter":"bar",mode:"markers",customdata:ids,text:labels,
      marker:{color:relevant.map(r=>r.mode==="passive"?"#a94e22":"#007669"),size:12,line:{width:1,color:"white"}},
      x:scatter?relevant.map(r=>r.metrics.max_drawdown):ids, y:relevant.map(r=>r.metrics[key]),
      hovertemplate:scatter?"%{text}<br>Obsunięcie: %{x:.2%}<br>CAGR: %{y:.2%}<extra></extra>":
        "%{text}<br>%{y:,.2f}<extra></extra>"};
    const layout={margin:{t:15,r:16,b:scatter?60:75,l:id==="wealth"?76:60},showlegend:false,
      font:{family:"Arial, sans-serif",color:"#213e42"},separators:", ",dragmode:"zoom",
      xaxis:scatter?{title:{text:"Maksymalne obsunięcie"},tickformat:".1%"}:
        {type:"category",tickmode:"array",tickvals:ids,ticktext:labels.map(n=>n.length>17?n.slice(0,16)+"…":n),automargin:true},
      yaxis:{title:scatter?{text:"CAGR"}:undefined,tickformat:scatter?".0%":undefined,gridcolor:"#e1e9e3"},
      annotations:relevant.length?[]:[{text:"Brak wybranych wyników z tą miarą",xref:"paper",yref:"paper",x:.5,y:.5,showarrow:false}]};
    Plotly.react(plot,[trace],layout,{responsive:true,displayModeBar:false,displaylogo:false});
    if(!plot.dataset.linked){plot.on("plotly_click",e=>inspect(e.points[0].customdata));plot.dataset.linked="1";}
  }
}
const first=document.createElement("th");first.textContent="Porównaj";el("columns").append(first);
for(const [i,c] of columns.entries()){
  const th=document.createElement("th"),button=document.createElement("button");button.textContent=c.label;
  button.onclick=()=>{
    direction=sortIndex===i?-direction:1;sortIndex=i;
    for(const h of el("columns").children) h.removeAttribute("aria-sort");
    th.setAttribute("aria-sort",direction===1?"ascending":"descending");renderTable();
  };
  th.append(button);el("columns").append(th);
}
for (const [key,read] of Object.entries(filterFields)){
  const values=[...new Set(rows.flatMap(r=>read(r)).filter(v=>v!=null))].sort((a,b)=>a.localeCompare(b,"pl",{numeric:true}));
  options(el(key),values.map(v=>[v,v]),"Wszystkie");el(key).onchange=renderTable;
}
el("filterPanel").open = matchMedia("(min-width:750px)").matches;
el("scope").onchange=()=>{if(el("scope").value==="all")el("filterPanel").open=true;renderTable();};el("search").oninput=renderTable;el("cohort").onchange=renderComparison;
el("clear").onclick=()=>{for(const key of [...Object.keys(filterFields),"search"])el(key).value="";renderTable();};
el("clearSelection").onclick=()=>{selected.clear();renderTable();};
el("closeEvidence").onclick=()=>{el("evidence").hidden=true;};
renderTable();
