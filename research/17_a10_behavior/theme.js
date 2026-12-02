"use strict";

// Page-specific storage on file:// can be isolated. Also pass the current view in local HTML links.
const themeSelector = document.getElementById("theme");
const validThemes = ["classic","colorful"];
const linkedTheme = new URLSearchParams(location.search).get("theme");
const initialTheme = validThemes.includes(linkedTheme) ? linkedTheme : readSetting("theme");
themeSelector.value = initialTheme === "classic" ? "classic" : "colorful";
document.documentElement.dataset.theme = themeSelector.value;
if (validThemes.includes(linkedTheme)) writeSetting("theme",linkedTheme);
const colorfulTheme = () => document.documentElement.dataset.theme === "colorful";
function themeLink(path) {
  const url = new URL(path,location.href);
  url.searchParams.set("theme",themeSelector.value);
  return url.href;
}
themeSelector.onchange = () => {
  document.documentElement.dataset.theme = themeSelector.value;
  writeSetting("theme",themeSelector.value);
  try { history.replaceState(null,"",themeLink(location.href)); } catch { /* local history may be restricted */ }
  document.dispatchEvent(new Event("research-theme"));
};
function carryTheme(event) {
  const anchor = event.target.closest("a[href]");
  if (anchor && !anchor.hasAttribute("download") && !anchor.getAttribute("href").startsWith("#") &&
      new URL(anchor.href).pathname.endsWith(".html")) anchor.href = themeLink(anchor.href);
}
document.addEventListener("click",carryTheme,true);
document.addEventListener("auxclick",carryTheme,true);
document.addEventListener("contextmenu",carryTheme,true);

const assetPalette = {stocks:"#407bb9",gold:"#d1a43b",btc:"#eb8b32",rf:"#7e8999"};
const assetLabels = {stocks:"Akcje",gold:"Złoto",btc:"BTC",rf:"RF bazowe"};
const benefitColor = "#157454", adverseColor = "#aa3946";
const variantPalette = {P:"#687583",S:assetPalette.stocks,G:assetPalette.gold,B:assetPalette.btc,
  SG:"#865baa",SB:"#197b91",GB:"#9e597c"};
function variantColor(key,keys) {
  // A single enabled asset keeps its asset color. A combined full portfolio is green.
  return key===keys.at(-1) && keys.length>2 ? benefitColor : variantPalette[key];
}
function allocationGraphic(rules, caption=false) {
  const box=document.createElement("div");
  box.className="allocation-graphic colorful-only";
  if(rules.allocation_mode!=="fixed") {
    box.textContent=rules.allocation_mode==="dynamic" || rules.allocation_mode==="walk-forward"
      ? (rules.allocation_mode==="walk-forward"?"Walk-forward · zmienne wagi strategiczne":"Zmienne wagi strategiczne") : "Brak udokumentowanych wag";
    return box;
  }
  const weights=Object.keys(assetPalette).map(a=>[a,rules.weights[a]?.[0]]);
  if(weights.some(([,v])=>!Number.isFinite(v))) {box.textContent="Niepełne dane o wagach";return box;}
  return drawAllocation(box,weights.map(([a,v])=>[assetLabels[a],v,assetPalette[a]]),"Cele strategiczne",caption);
}
function drawAllocation(box,weights,heading,caption) {
  const track=document.createElement("div");track.className="allocation-track";
  const labels=[];
  for(const [label,v,color] of weights) if(v>0) {
    const part=document.createElement("span");
    part.style.width=(100*v)+"%";part.style.backgroundColor=color;
    labels.push(label+" "+(100*v).toLocaleString("pl",{maximumFractionDigits:2})+"%");
    track.append(part);
  }
  const text=heading+" · "+labels.join(" / ");
  track.setAttribute("role","img");track.setAttribute("aria-label",text);track.title=text;
  box.append(track);
  if(caption){const label=document.createElement("small");label.textContent=text;box.append(label);}
  return box;
}

const exposureColors={"Akcje":assetPalette.stocks,"Złoto":assetPalette.gold,"BTC":assetPalette.btc,
  "RF":assetPalette.rf,"RF bazowy":assetPalette.rf,"Rezerwa RF akcji":"#9eaabc",
  "Rezerwa RF złota":"#bdc6d1","Rezerwa RF BTC":"#dae0e6"};
function closingAllocation(report) {
  const data=report.figures.composition.data.filter(t=>t.stackgroup==="market");
  const box=document.createElement("div");box.className="allocation-graphic colorful-only";
  return drawAllocation(box,data.map(t=>[t.name,t.y.at(-1),exposureColors[t.name]]),
    "Pozycje i rezerwy · "+report.lastPortfolioWeek,true);
}

function reportPlotLayout(layout) {
  const result=structuredClone(layout);
  if (!colorfulTheme()) return result;
  result.paper_bgcolor="#ffffff";result.plot_bgcolor="#ffffff";
  result.font={...result.font,family:"system-ui, sans-serif",color:"#26384d",size:12};
  result.hoverlabel={...result.hoverlabel,bgcolor:"#172e48",bordercolor:"#172e48",font:{color:"white",size:12}};
  result.legend={...result.legend,font:{size:12,color:"#28394d"}};
  for(const axis of ["xaxis","yaxis"]) result[axis]={...result[axis],gridcolor:"#dce4ec",linecolor:"#bcc9d6",tickcolor:"#9faec0"};
  for(const shape of result.shapes || []){
    if(shape.fillcolor==="#e6f4ee")shape.fillcolor="#e7f3ed";
    if(shape.fillcolor==="#fbe8e2")shape.fillcolor="#fae8e4";
  }
  return result;
}
function themedTimeSeries(id,figure,attribution) {
  const layout=reportPlotLayout(figure.layout);
  const keys=Object.keys(attribution?.metrics || {});
  const data=figure.data.map((source,i)=>{
    const trace={...source};
    if(source.line)trace.line={...source.line};
    if(source.marker)trace.marker={...source.marker};
    if(!colorfulTheme())return trace;
    let color;
    if(["nav","drawdown","relative"].includes(id) && !trace.meta?.reason)
      color=trace.name.startsWith("Pasywny")?variantPalette.P:"#246b9e";
    if(assetPalette[id]) color=trace.name==="Cena sygnałowa"?assetPalette[id]:
      trace.name.startsWith("SMA")?"#30445d":trace.name.includes("próg")?"#72567b":undefined;
    if(id==="composition") color=exposureColors[trace.name.replace("Cel · ","")];
    if(["signalNav","signalRelative","signalDrawdown"].includes(id))color=variantColor(keys[i],keys);
    if(id==="signalShapley")color=exposureColors[trace.name] || benefitColor;
    if(color){
      if(trace.line)trace.line.color=color;
      if(trace.marker)trace.marker.color=color;
      if(trace.fillcolor)trace.fillcolor=color;
    }
    return trace;
  });
  return {data,layout};
}
