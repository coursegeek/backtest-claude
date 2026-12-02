"use strict";

// The figure traces carry the full, continuous, aligned weekly paths.
function updateSignalPeriod(report, range) {
  const traces = report.figures.signalNav.data;
  const dates = traces[0].x;
  const first = dates.findIndex(d=>millis(d)>=millis(range[0]));
  const last = dates.findLastIndex(d=>millis(d)<=millis(range[1]));
  const body = el("signalPeriodRows");
  body.replaceChildren();
  const selectedStats = new Map();
  if (first < 0 || last < first) {
    el("signalPeriodCaption").textContent="Brak obserwacji tygodniowych w wybranym zakresie.";
    drawPeriodHeat(report.attribution,selectedStats);
    return;
  }
  el("signalPeriodCaption").textContent=dates[first]+" — "+dates[last]+" · liczba tygodni: "+(last-first+1);
  let baseGrowth, baseDrawdown;
  for (const [i, key] of Object.keys(report.attribution.initial_nav).entries()) {
    const nav=traces[i].y, start=first?nav[first-1]:report.attribution.initial_nav[key];
    let peak=start, dd=0;
    for(let j=first;j<=last;j++) {
      peak=Math.max(peak,nav[j]);
      dd=Math.max(dd,1-nav[j]/peak);
    }
    const growth=nav[last]/start;
    if(i===0) {baseGrowth=growth;baseDrawdown=dd;}
    selectedStats.set(key,{return_pct:100*(growth-1),max_drawdown_pct:100*dd,
      return_difference_pp:100*(growth-baseGrowth),drawdown_reduction_pp:100*(baseDrawdown-dd)});
    const tr=body.insertRow();
    tr.insertCell().textContent=key;
    for(const n of [start,nav[last],100*(growth-1),100*dd,100*(growth-baseGrowth),
                    100*(growth/baseGrowth-1),100*(baseDrawdown-dd)]) tr.insertCell().textContent=format.format(n);
  }
  drawPeriodHeat(report.attribution,selectedStats);
}
function setupSignalAttribution(report) {
  const panel=el("signal-effectiveness");
  if(location.hash==="#signal-effectiveness") {
    panel.open=true;
    requestAnimationFrame(()=>panel.scrollIntoView());
  }
  for(const [text,start,end] of [["COVID 2020","2020-02-01","2020-07-31"],
    ["Bessa 2022","2022-01-01","2022-12-31"],["Odbicie 2023","2023-01-01","2023-12-31"]]) {
    if(end<report.range[0] || start>report.lastPortfolioWeek) continue;
    const button=document.createElement("button");
    button.textContent=text;button.setAttribute("aria-pressed","false");
    button.onclick=()=>setRange([start,end],button);
    el("signalPeriods").append(button);
  }
  const scatter=el("signalTradeoff"), keys=Object.keys(report.attribution.initial_nav);
  const model=report.attribution;
  function drawTradeoff() {
    if(!scatter.clientWidth || !panel.open)return;
    const metrics=model.metrics;
    const data=[{type:"scatter",mode:"markers+text",text:keys,textposition:"top center",
      x:keys.map(k=>100*metrics[k].after_tax_max_drawdown),y:keys.map(k=>100*metrics[k].after_tax_cagr),
      marker:{size:11,color:keys.map((k,i)=>colorfulTheme()?variantColor(k,keys):report.figures.signalNav.data[i].line.color)},
      hovertemplate:"%{text}<br>Obsunięcie: %{x:.3f}%<br>CAGR netto: %{y:.3f}%<extra></extra>"}];
    Plotly.react(scatter,data,reportPlotLayout({margin:{l:65,r:24,t:26,b:56},separators:", ",
      xaxis:{title:{text:"Maks. obsunięcie netto (%)"}},yaxis:{title:{text:"CAGR netto (%)"}},dragmode:false}),
      {displayModeBar:false});
  }
  new ResizeObserver(drawTradeoff).observe(scatter);
  panel.addEventListener("toggle",drawTradeoff);
  let customPeriodView=false;
  function applyTheme() {
    el("signalMethods").open=!colorfulTheme();
    if(!customPeriodView)el("periodView").value=colorfulTheme()?"heat":"plain";
    updateSignalPeriod(report,sharedRange);
    drawAttributionMeasures(model);
    drawTradeoff();
  }
  for(const id of ["impactMetric","variantAxis","variantMetric"])el(id).onchange=()=>drawAttributionMeasures(model);
  for(const id of ["heatMetric","heatPrecision"])el(id).onchange=()=>updateSignalPeriod(report,sharedRange);
  el("periodView").onchange=()=>{customPeriodView=true;updateSignalPeriod(report,sharedRange);};
  document.addEventListener("research-theme",applyTheme);
  applyTheme();
}

function financialNumber(value,unit,signed=false) {
  return (value>0 && signed?"+":"")+value.toLocaleString("pl-PL",{minimumFractionDigits:2,
    maximumFractionDigits:unit==="PLN"?2:5})+(unit?" "+unit:"");
}

// One numerical domain per chart. Diverging comparisons share symmetric limits across both panels.
function drawMeasures(container,rows,unit,low,high,points=false,signed=false) {
  const pos=v=>100*(v-low)/(high-low);
  const chart=document.createElement("div");chart.className="measure-chart";
  for(const {label,value,color} of rows){
    const row=document.createElement("div");row.className="measure-row";
    const name=document.createElement("span");name.className="measure-name";name.textContent=label;
    const track=document.createElement("span");track.className="measure-track";
    track.style.setProperty("--origin",low<=0 && high>=0?pos(0)+"%":"-9999px");
    const mark=document.createElement("span");mark.className="measure-mark"+(points?" point":"");
    mark.style.background=color;
    mark.style.left=pos(points?value:Math.min(0,value))+"%";
    if(!points)mark.style.width=(100*Math.abs(value)/(high-low))+"%";
    track.append(mark);
    const number=document.createElement("strong");number.textContent=financialNumber(value,unit,signed);
    number.title=String(value)+" "+unit;
    row.append(name,track,number); chart.append(row);
  }
  const axis=document.createElement("small");axis.className="axis-caption";
  axis.textContent="Oś wartości: "+financialNumber(low,unit)+" … "+financialNumber(high,unit);
  container.replaceChildren(chart,axis);
}
function drawAttributionMeasures(model){
  const groups=model.coalitions,keys=Object.keys(groups);
  const metric=el("variantMetric").value, percent=["after_tax_cagr","after_tax_max_drawdown"].includes(metric);
  const unit=percent?"%":["after_tax_terminal_wealth","operational_cost"].includes(metric)?"PLN":"";
  const rows=keys.map(key=>({label:key+" · "+(groups[key].map(a=>assetLabels[a]).join(" + ") || "Pasywny"),
    value:model.metrics[key][metric]*(percent?100:1),color:variantColor(key,keys)}));
  const values=rows.map(r=>r.value), points=el("variantAxis").value==="fit";
  const min=Math.min(...values),max=Math.max(...values);
  const pad=(max-min)*.07 || Math.abs(max)*.05 || 1;
  drawMeasures(el("variantBars"),rows,unit,points?min-pad:Math.min(0,min),
    points?max+pad:(Math.max(0,max) || (min===0?1:0)),points);

  const field=el("impactMetric").value,amount=["after_tax_terminal_wealth","final_weekly_nav"].includes(field);
  const factor=field==="after_tax_max_drawdown"?-100:field==="after_tax_cagr"?100:1;
  const effectUnit=amount?"PLN":Math.abs(factor)===100?"p.p.":"";
  const isolated=[],shapley=[];
  for(const key of keys.filter(k=>groups[k].length===1)){
    const asset=groups[key][0];
    const make=value=>({label:assetLabels[asset],value,color:value<0?adverseColor:benefitColor});
    isolated.push(make(factor*(model.metrics[key][field]-model.metrics.P[field])));
    shapley.push(make(model.shapley[field][asset]));
  }
  const limit=Math.max(...[...isolated,...shapley].map(r=>Math.abs(r.value))) || 1;
  drawMeasures(el("isolatedBars"),isolated,effectUnit,-limit,limit,false,true);
  drawMeasures(el("shapleyBars"),shapley,effectUnit,-limit,limit,false,true);
}
function drawPeriodHeat(model,current){
  const enabled=el("periodView").value==="heat",box=el("periodHeat"),field=el("heatMetric").value;
  el("precisionChoice").hidden=!enabled;
  box.hidden=!enabled;el("heatChoice").hidden=!enabled;el("plainPeriods").hidden=enabled;
  if(!enabled)return;
  const keys=Object.keys(model.coalitions), periods=new Map([["Wybrany okres",current]]);
  for(const r of model.annual){
    const label=r.year+(r.partial?" · niepełny":"");
    if(!periods.has(label))periods.set(label,new Map());
    periods.get(label).set(r.variant,r);
  }
  const max=Math.max(...[...periods.values()].flatMap(group=>[...group.values()].map(r=>Math.abs(r[field])))) || 1;
  const table=document.createElement("table"),head=table.createTHead().insertRow();
  for(const label of ["Okres",...keys]){
    const th=document.createElement("th");th.textContent=label;th.scope="col";head.append(th);
  }
  const body=table.createTBody(), unit=field.endsWith("_pp")?"p.p.":"%";
  for(const [label,group] of periods){
    const row=body.insertRow(),th=document.createElement("th");th.textContent=label;th.scope="row";row.append(th);
    for(const key of keys){
      const cell=row.insertCell(),v=group.get(key)?.[field];
      if(!Number.isFinite(v)){cell.textContent="—";continue;}
      cell.textContent=financialNumber(v,unit,field!=="max_drawdown_pct");
      const exact=String(v).replace(".",",")+" "+unit;
      cell.title=exact;
      if(el("heatPrecision").checked)cell.textContent=(v>0 && field!=="max_drawdown_pct"?"+":"")+exact;
      const favorable=field==="max_drawdown_pct"?-Math.abs(v):v;
      cell.dataset.tone=favorable>0?"good":favorable<0?"bad":"neutral";
      const rgb=favorable<0?"178,60,67":"22,132,90";
      cell.style.backgroundColor="rgba("+rgb+","+(.31*Math.abs(v)/max)+")";
    }
  }
  box.replaceChildren(table);
}
