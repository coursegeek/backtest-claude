"use strict";

const comparisonAxes = [
  ["drawdown","Obsunięcie · oś X (%)"],["cagr","CAGR · oś Y (%)"],["sharpe","Sharpe · oś Y"],
  ["calmar","Calmar · oś Y"],["wealth","Majątek · oś Y (PLN)"]
];
function fittedRange(values, fromZero) {
  let lo=Infinity, hi=-Infinity;
  for (const v of values) if (Number.isFinite(v)) {lo=Math.min(lo,v); hi=Math.max(hi,v);}
  if (lo>hi) return [0,1];
  if (fromZero) {lo=Math.min(lo,0); hi=Math.max(hi,0);}
  if (lo===0 && hi===0 && fromZero) return [0,1];
  const pad=lo===hi ? Math.abs(lo)*.05 || .05 :
    Math.max(hi*.08-lo*.08,Math.max(Math.abs(lo),Math.abs(hi))*Number.EPSILON,Number.MIN_VALUE);
  return [fromZero && lo===0 ? 0 : Math.max(-Number.MAX_VALUE,lo-pad),
          fromZero && hi===0 ? 0 : Math.min(Number.MAX_VALUE,hi+pad)];
}
const percentAxis = key => key==="drawdown" || key==="cagr";
function validBounds(pair,key) {
  if(!Array.isArray(pair) || pair.length!==2 || !pair.every(Number.isFinite)) return false;
  const divisor=percentAxis(key)?100:1;
  return pair[0]/divisor < pair[1]/divisor;
}
function savedAxes(saved) {
  const limits={net:{},pre:{}};
  for(const basis of ["net","pre"]) for(const [key] of comparisonAxes) {
    const pair=saved?.[basis]?.[key];
    if(validBounds(pair,key)) limits[basis][key]=pair;
  }
  return limits;
}
function setupAxes() {
  for(const [key,label] of comparisonAxes) {
    const field=document.createElement("fieldset"), legend=document.createElement("legend");
    legend.textContent=label;field.append(legend);
    for(const [suffix,caption] of [["Min","Minimum"],["Max","Maksimum"]]) {
      const row=document.createElement("label"), input=document.createElement("input");
      input.id=key+suffix; input.inputMode="decimal"; input.placeholder="Auto";
      input.oninput=()=>input.setCustomValidity("");
      row.append(caption,input);field.append(row);
    }
    el("manualFields").append(field);
  }
  el("manualForm").onsubmit=e=>{
    e.preventDefault();
    el("manualError").textContent="";
    const pairs={};
    for(const [key] of comparisonAxes) {
      const inputs=["Min","Max"].map(s=>el(key+s));
      const raw=inputs.map(i=>i.value.trim());
      if(raw.every(s=>s==="")) continue;
      const pair=raw.map(s=>/^[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:e[+-]?\d+)?$/i.test(s)?Number(s.replace(",",".")):NaN);
      if(!validBounds(pair,key)) {
        el("manualError").textContent="Podaj obie skończone granice. Minimum musi być mniejsze od maksimum.";
        inputs[1].setCustomValidity(el("manualError").textContent);
        inputs[1].reportValidity();
        // The next submission validates the whole pair, including edits to the minimum.
        inputs[1].setCustomValidity("");return;
      }
      pairs[key]=pair;
    }
    manualAxes[basis]=pairs;writeSetting("axes",manualAxes);renderComparison();
  };
  el("scaleMode").onchange=()=>{
    writeSetting("scale",el("scaleMode").value);showAxisForm();renderComparison();
  };
  el("resetAxes").onclick=()=>{
    manualAxes[basis]={};writeSetting("axes",manualAxes);
    el("scaleMode").value="auto";el("scaleMode").onchange();
  };
  showAxisForm();
}
function showAxisForm() {
  el("manualError").textContent="";
  el("manualForm").hidden=el("scaleMode").value!=="manual";
  for(const [key] of comparisonAxes) {
    const pair=manualAxes[basis][key] || [];
    el(key+"Min").value=pair[0]??"";el(key+"Max").value=pair[1]??"";
  }
}
function chartRange(key,values) {
  const pair=manualAxes[basis][key], mode=el("scaleMode").value;
  return mode==="manual" && pair ? pair.map(n=>percentAxis(key)?n/100:n) : fittedRange(values,mode==="zero");
}
function percentTicks(range) {
  const span=range[1]-range[0];
  const digits=Math.max(0,Math.min(15,Math.ceil(-Math.log10(span*100/5))));
  return "."+digits+"%";
}
function chartRules(rules) {
  const lines=Object.entries(rules.profiles).map(([a,profiles])=>{
    if(profiles.length!==1) return ruleAssets[a]+" · ustawienia zmienne lub brak danych";
    const p=profiles[0];
    return ruleAssets[a]+" · SMA "+ruleNum(p.ma)+" · OFF "+rulePct(p.threshold_off)+" / ON "+rulePct(p.threshold_on)
      +"<br>Potw. "+ruleNum(p.confirm_off)+"/"+ruleNum(p.confirm_on)+" · opóźn. "+ruleNum(p.delay)+" tyg. · ułamek "+rulePct(p.sell_fraction);
  });
  return "<br>"+[...lines,"Rebalancing · "+policyText(rules)].join("<br>");
}
function drawComparisons(records,keepView=false) {
  const spec=metricBases[basis], mode=el("scaleMode").value, clipped=[], unavailable=[];
  const palette=["#407bb9","#18816a","#9860a0","#c17a27","#278298","#9b5b69","#606ca3"];
  const colors=new Map(records.map((r,i)=>[r.id,r.mode==="passive"?variantPalette.P:palette[i%palette.length]]));
  const prec=v=>v.toLocaleString("pl-PL",{maximumSignificantDigits:15});
  for(const [id,key,label] of [["scatter","cagr","CAGR"],["sharpe","sharpe","Sharpe"],
      ["calmar","calmar","Calmar"],["wealth","wealth",spec.wealthLabel]]) {
    const scatter=id==="scatter", plot=el(id);
    const usable=records.filter(r=>Number.isFinite(r.metrics[spec[key]]) && (!scatter || Number.isFinite(r.metrics[spec.drawdown])));
    const labels=usable.map(title), ids=usable.map(r=>r.id), y=usable.map(r=>r.metrics[spec[key]]);
    const x=scatter?usable.map(r=>r.metrics[spec.drawdown]):ids;
    const yr=chartRange(key,y), xr=scatter?chartRange("drawdown",x):null;
    const outside=y.filter((v,i)=>v<yr[0] || v>yr[1] || (scatter && (x[i]<xr[0] || x[i]>xr[1]))).length;
    if(outside) clipped.push(label+": "+outside+" / "+usable.length);
    if(usable.length!==records.length) unavailable.push(label+": "+(records.length-usable.length));
    const caption=key==="wealth"?label+" (PLN)":label+" "+spec.label;
    const xLabel="Maks. obsunięcie "+spec.label;
    el(id+"Title").textContent=scatter?caption+" a maksymalne obsunięcie":caption;
    const bar=!scatter && mode==="zero";
    const trace={type:bar?"bar":"scatter",customdata:ids,text:labels,x,y,
      marker:{color:usable.map(r=>colorfulTheme()?colors.get(r.id):(r.mode==="passive"?"#a94e22":"#007669")),line:{width:1,color:"white"}},
      hovertext:y.map((v,i)=>(scatter?xLabel+": "+prec(x[i]*100)+"%<br>"+caption+": "+prec(v*100)+"%":caption+": "+prec(v))+chartRules(usable[i].rules)),
      hovertemplate:"%{text}<br>%{hovertext}<extra></extra>"};
    if(!bar) {trace.mode="markers"; trace.marker.size=12;}
    const axisTitle=text=>({text,font:{size:12}});
    const layout={margin:{t:16,r:16,b:68,l:72},showlegend:false,font:{family:"Arial, sans-serif",color:"#213e42"},
      separators:", ",dragmode:"zoom", xaxis:scatter?{title:axisTitle(xLabel),range:xr,tickformat:percentTicks(xr),automargin:true}:
        {type:"category",tickmode:"array",tickvals:ids,ticktext:labels.map(n=>n.length>17?n.slice(0,16)+"…":n),automargin:true},
      yaxis:{title:axisTitle(caption),range:yr,tickformat:scatter?percentTicks(yr):undefined,automargin:true,gridcolor:"#e1e9e3"},
      annotations:usable.length?[]:[{text:"Brak wybranych wyników z tą miarą",xref:"paper",yref:"paper",x:.5,y:.5,showarrow:false}]};
    if(keepView && plot._fullLayout) {
      for(const axis of ["xaxis","yaxis"]) layout[axis].range=plot._fullLayout[axis].range.slice();
      trace.visible=plot.data[0].visible;
    }
    Plotly.react(plot,[trace],reportPlotLayout(layout),{responsive:true,displayModeBar:false,displaylogo:false});
    if(!plot.dataset.linked){plot.on("plotly_click",e=>inspect(e.points[0].customdata));plot.dataset.linked="1";}
  }
  el("manualWarning").textContent=clipped.length?"Poza ręcznymi granicami: "+clipped.join(" · "):"";
  el("missingMetrics").textContent=unavailable.length?"Brak pełnych metryk ("+spec.label+"): "+unavailable.join(" · "):"";
}
