"use strict";

// The figure traces carry the full, continuous, aligned weekly paths.
function updateSignalPeriod(report, range) {
  const traces = report.figures.signalNav.data;
  const dates = traces[0].x;
  const first = dates.findIndex(d=>millis(d)>=millis(range[0]));
  const last = dates.findLastIndex(d=>millis(d)<=millis(range[1]));
  const body = el("signalPeriodRows");
  body.replaceChildren();
  if (first < 0 || last < first) {
    el("signalPeriodCaption").textContent="Brak obserwacji tygodniowych w wybranym zakresie.";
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
    const tr=body.insertRow();
    tr.insertCell().textContent=key;
    for(const n of [start,nav[last],100*(growth-1),100*dd,100*(growth-baseGrowth),
                    100*(growth/baseGrowth-1),100*(baseDrawdown-dd)]) tr.insertCell().textContent=format.format(n);
  }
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
  let drawn=false;
  const resize=new ResizeObserver(()=>{
    if(!scatter.clientWidth) return;
    if(drawn) {Plotly.Plots.resize(scatter);return;}
    drawn=true;
    const metrics=report.attribution.metrics;
    Plotly.newPlot(scatter,[{type:"scatter",mode:"markers+text",text:keys,textposition:"top center",
      x:keys.map(k=>100*metrics[k].after_tax_max_drawdown),y:keys.map(k=>100*metrics[k].after_tax_cagr),
      marker:{size:11,color:report.figures.signalNav.data.map(t=>t.line.color)},
      hovertemplate:"%{text}<br>Obsunięcie: %{x:.3f}%<br>CAGR netto: %{y:.3f}%<extra></extra>"}],
      {margin:{l:65,r:24,t:18,b:56},separators:", ",xaxis:{title:{text:"Maks. obsunięcie netto (%)"}},
       yaxis:{title:{text:"CAGR netto (%)"}},dragmode:false},{displayModeBar:false});
  });
  resize.observe(scatter);
}
