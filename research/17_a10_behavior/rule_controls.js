"use strict";

const signalFields = [
  ["ma","SMA (tyg.)",ruleNum],["threshold_off","Próg OFF",rulePct],["threshold_on","Próg ON",rulePct],
  ["confirm_off","Potw. OFF",ruleNum],["confirm_on","Potw. ON",ruleNum],
  ["delay","Opóźnienie (tyg.)",ruleNum],["sell_fraction","Ułamek sprzedaży",rulePct]
];
function setupSignalFilters() {
  const box=el("signalFilters");
  for(const [key,label,format] of signalFields) {
    const field=ruleElement("label",label), select=ruleElement("select");
    select.id="filter_"+key;
    const values=new Set(rows.flatMap(r=>Object.values(r.rules.profiles).flat().map(p=>p[key])).filter(Number.isFinite));
    options(select,[...values].sort((a,b)=>a-b).map(v=>[String(v),format(v)]),"Dowolny");
    select.onchange=renderTable;field.append(select);box.append(field);
  }
  el("signalAsset").onchange=renderTable;
}
function signalPredicate() {
  const asset=el("signalAsset").value;
  const constraints=signalFields.map(([key])=>[key,el("filter_"+key).value]).filter(([,v])=>v!=="");
  if(!asset && !constraints.length) return ()=>true;
  return r=>Object.entries(r.rules.profiles).some(([a,profiles])=>(!asset || a===asset) &&
    profiles.some(p=>constraints.every(([key,v])=>p[key]===Number(v))));
}

let previewAnchor=null, hideTimer;
function closePreview() {
  clearTimeout(hideTimer);
  if(previewAnchor) previewAnchor.removeAttribute("aria-describedby");
  previewAnchor=null;el("rulePreview").hidden=true;
}
function showPreview(anchor,r) {
  closePreview();
  const box=el("rulePreview"), rules=r.rules;
  box.replaceChildren(ruleElement("strong",title(r)),ruleElement("p",allocationText(rules)));
  if(Object.values(rules.profiles).flat().some(p=>p.ma!=null))
    box.append(ruleElement("p","OFF poniżej dolnego progu SMA, ON powyżej górnego."));
  for(const line of ruleLines(rules)) box.append(ruleElement("p",line));
  box.append(ruleElement("p","Rebalancing · "+policyText(rules)));
  if(rules.scan) box.append(ruleElement("p",scanText(rules)+" · #"+rules.scan.index));
  box.hidden=false;previewAnchor=anchor;anchor.setAttribute("aria-describedby",box.id);
  positionPreview();
}
function positionPreview() {
  if(!previewAnchor) return;
  const box=el("rulePreview"), gap=8, rect=previewAnchor.getBoundingClientRect();
  const table=previewAnchor.closest(".tablebox").getBoundingClientRect();
  if(rect.bottom<=Math.max(0,table.top) || rect.top>=Math.min(innerHeight,table.bottom) ||
     rect.right<=Math.max(0,table.left) || rect.left>=Math.min(innerWidth,table.right)) {
    closePreview();return;
  }
  const below=innerHeight-rect.bottom-gap*2, above=rect.top-gap*2;
  const bottom=below>=box.scrollHeight || below>=above;
  box.style.maxHeight=Math.max(32,bottom?below:above)+"px";
  box.style.left=Math.max(gap,Math.min(rect.left,innerWidth-box.offsetWidth-gap))+"px";
  box.style.top=(bottom?rect.bottom+gap:Math.max(gap,rect.top-box.offsetHeight-gap))+"px";
}
function setupPreview() {
  const body=el("results"), box=el("rulePreview");
  const anchorOf=e=>e.target.closest("[data-preview]");
  const show=anchor=>showPreview(anchor,byId.get(anchor.closest("tr").dataset.id));
  const later=()=>{clearTimeout(hideTimer);hideTimer=setTimeout(closePreview,180);};
  body.addEventListener("pointerover",e=>{const a=anchorOf(e);if(a && e.pointerType!=="touch") show(a);});
  body.addEventListener("focusin",e=>{const a=anchorOf(e);if(a) show(a);});
  body.addEventListener("pointerout",e=>{if(anchorOf(e) && document.activeElement!==anchorOf(e) && e.pointerType!=="touch") later();});
  body.addEventListener("focusout",e=>{if(anchorOf(e)) closePreview();});
  body.addEventListener("click",e=>{const a=anchorOf(e);if(a?.classList.contains("preview-button")) show(a);});
  box.onpointerenter=()=>clearTimeout(hideTimer);box.onpointerleave=later;
  document.addEventListener("keydown",e=>{if(e.key==="Escape") closePreview();});
  document.addEventListener("pointerdown",e=>{if(!anchorOf(e) && !box.contains(e.target)) closePreview();});
  document.addEventListener("scroll",e=>{if(e.target!==box) positionPreview();},true);
  window.addEventListener("resize",closePreview);
}
