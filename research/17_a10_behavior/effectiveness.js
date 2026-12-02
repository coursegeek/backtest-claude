"use strict";
const catalog=JSON.parse(document.getElementById("catalog").textContent);
const byId=new Map(catalog.rows.map(r=>[r.id,r]));
const el=id=>document.getElementById(id);
const assets={stocks:"Akcje",gold:"Złoto",btc:"BTC"};
const tier={full:"Pełny audyt", partial:"Ścieżka tygodniowa", summary:"Metryki zbiorcze"};
const modes={"walk-forward":"Walk-forward",dynamic:"Zmienna",fixed:"Stała"};
const checkLabels={"weekly calendar":"kalendarz tygodniowy","resolved configuration":"konfiguracja",
  "effective settings":"parametry efektywne","market sources":"źródła rynkowe","normalized inputs":"znormalizowane wejścia",
  "signal observations and state":"obserwacje i stany sygnałów","weekly market returns":"tygodniowe stopy zwrotu"};
const filters=[["family","Rodzina"],["period","Okres historyczny"],["scenario","Scenariusz BTC"],
  ["allocation_mode","Alokacja"],["n","Liczba składników"],["status","Dostępność analizy"]];
const label=r=>(r.curated?r.curated+" · ":"")+r.name+(r.grid_index?" · #"+r.grid_index:"");
function add(parent,tag,text) {
  const node=document.createElement(tag);node.textContent=text;parent.append(node);return node;
}
function link(parent,title,url) {
  const a=add(parent,"a",title);a.href=url;return a;
}
function display(key,value) {
  return (key==="status"?catalog.statuses[value]:key==="allocation_mode"?modes[value]:value) ?? "Brak danych";
}
function inspect() {
  const r=byId.get(location.hash.slice(1)), box=el("details");
  box.hidden=!r;box.replaceChildren();
  if(!r)return;
  add(box,"h2",label(r));
  add(box,"p",[r.period,r.scenario,r.family,tier[r.detail]].filter(Boolean).join(" · "));
  add(box,"strong",catalog.statuses[r.status]);
  if(r.host)link(add(box,"p",""),"Otwórz analizę Shapleya","runs/"+r.host+".html#signal-effectiveness").className="action";
  if(r.page)link(add(box,"p",""),"Otwórz dashboard strategii",r.page);
  else link(add(box,"p",""),"Metryki i mechanizm strategii","index.html#"+r.id);
  if(r.allocation_mode==="fixed"){
    const details=Object.entries(assets).map(([a,name])=>name+" · "+(r.allocation[a]===0?"bez alokacji":
      a in r.fractions?(r.fractions[a]===0?"sprzedaż wyłączona":"sprzedaż "+(100*r.fractions[a]).toLocaleString("pl")+"% pozycji"):"ustawienia nieznane"));
    add(box,"p",details.join(" / "));
  }
  for(const w of r.warnings)add(box,"p",w);
  if(r.required.length){
    add(box,"h3","Warianty symulacji");
    const list=add(box,"ul","");
    for(const k of r.required){
      const ids=r.available[k] || [], scalars=r.scalar_candidates[k] || [];
      const li=add(list,"li",k+" · ");
      if(ids.length){
        ids.forEach((id,i)=>{if(i)li.append(" / "); link(li,label(byId.get(id)),"runs/"+id+".html");});
      } else {
        li.append("brak potwierdzonego pełnego przebiegu");
        for(const id of scalars)link(add(li,"p","Tylko metryki · "),"wynik "+label(byId.get(id)),"index.html#"+id);
      }
    }
    add(box,"p","P = bez sprzedaży sygnałowej. S = akcje, G = złoto, B = BTC. Litery wskazują włączone składniki.");
  }
  if(Object.keys(r.scalar_candidates).length){
    add(box,"h3","Porównanie metryk zbiorczych");
    const wrap=add(box,"div","");wrap.className="scroll";
    const table=add(wrap,"table",""), head=table.createTHead().insertRow();
    for(const text of ["Wariant","CAGR netto","Maks. obsunięcie netto","Majątek po rozliczeniu (PLN)"])add(head,"th",text);
    const body=table.createTBody();
    for(const [key,ids] of Object.entries(r.scalar_candidates)){
      for(const id of ids){
        const row=body.insertRow(), m=byId.get(id).metrics;
        link(row.insertCell(),key+" · "+label(byId.get(id)),byId.get(id).page || "index.html#"+id);
        for(const [field,factor] of [["after_tax_cagr",100],["after_tax_max_drawdown",100],["after_tax_terminal_wealth",1]]){
          const value=m[field];
          row.insertCell().textContent=Number.isFinite(value)?(value*factor).toLocaleString("pl",{maximumFractionDigits:2})+(factor===100?"%":""):"—";
        }
      }
    }
  }
  if(r.rejected?.length){
    const details=add(box,"details","");add(details,"summary","Sprawdzone warianty z różnicami");
    for(const x of r.rejected)add(details,"p",byId.get(x.id).name+" · "+x.fields.map(k=>checkLabels[k] || k).join(", "));
  }
  if(r.generate){
    add(box,"h3","Przygotuj konfiguracje brakujących symulacji");
    add(box,"p","Uruchom w katalogu repozytorium. Polecenie zapisze pliki YAML i wypisze polecenia do ręcznego uruchomienia.");
    const cmd=add(box,"textarea","");cmd.readOnly=true;cmd.setAttribute("aria-label","Polecenie generatora");
    cmd.value="python research/17_a10_behavior/generate_coalitions.py --record "+r.id;
    const button=add(box,"button","Kopiuj polecenie");button.onclick=async()=>{
      cmd.select();try{await navigator.clipboard.writeText(cmd.value);button.textContent="Skopiowano";}catch{cmd.focus();cmd.select();button.textContent="Zaznaczono · skopiuj z pola";}
    };
  }
  add(box,"small",r.source+"/"+r.file+" · wiersz "+r.row+" · "+r.id);
  box.focus({preventScroll:true});box.scrollIntoView({block:"start"});
}
function render() {
  const search=el("search").value.trim().toLocaleLowerCase("pl");
  const rows=catalog.rows.filter(r=>(label(r)+" "+r.id).toLocaleLowerCase("pl").includes(search)
    &&filters.every(([k])=>!el(k).value || String(r[k])===el(k).value));
  const body=el("results");body.replaceChildren();
  for(const r of rows){
    const tr=body.insertRow();tr.setAttribute("aria-current",String(location.hash==="#"+r.id));
    const td=tr.insertCell();const a=link(td,label(r),"#"+r.id);a.onclick=()=>{if(location.hash==="#"+r.id)inspect();};
    add(td,"small",[r.period,r.scenario].filter(Boolean).join(" · "));
    tr.insertCell().textContent=r.components.map(a=>assets[a]).join(", ") || "—";
    const cell=tr.insertCell(), n=Object.keys(r.available).length;
    const coverage=add(cell,"span",r.required.length?n+" / "+r.required.length:"—");
    coverage.className="coverage";coverage.dataset.status=r.status;
    if(r.required.length){
      const progress=add(coverage,"progress","");
      progress.className="colorful-only";progress.max=r.required.length;progress.value=n;
      progress.setAttribute("aria-label","Pełne przebiegi dla "+label(r));
    }
    tr.insertCell().textContent=r.missing.join(", ") || "—";
    const badge=add(tr.insertCell(),"span",catalog.statuses[r.status]);
    badge.className="status-label"; badge.dataset.status=r.status;
  }
  el("count").textContent="Liczba wyników: "+rows.length;
}
for(const [key,title] of filters){
  const field=add(add(el("filters"),"label",title),"select","");field.id=key;
  field.add(new Option("Wszystkie",""));
  for(const value of [...new Set(catalog.rows.map(r=>r[key]))].filter(v=>v!=null).sort())
    field.add(new Option(display(key,value),String(value)));
  field.onchange=render;
}
el("search").oninput=render;window.addEventListener("hashchange",()=>{render();inspect();});
el("diagnostics").textContent=catalog.diagnostics.join(" · ");
render();inspect();
const coverageHelp=document.querySelector(".column-help"), coverageTip=el("coverageTip");
function showCoverageHelp(){
  const bounds=coverageHelp.getBoundingClientRect();
  coverageTip.hidden=false;
  coverageTip.style.left=Math.max(8,Math.min(bounds.left,innerWidth-coverageTip.offsetWidth-8))+"px";
  coverageTip.style.top=Math.max(8,Math.min(bounds.bottom+5,innerHeight-coverageTip.offsetHeight-8))+"px";
}
for(const type of ["focus","pointerenter","click"])coverageHelp.addEventListener(type,showCoverageHelp);
coverageHelp.addEventListener("blur",()=>{coverageTip.hidden=true;});
coverageHelp.addEventListener("pointerleave",()=>{if(document.activeElement!==coverageHelp)coverageTip.hidden=true;});
document.addEventListener("keydown",e=>{if(e.key==="Escape")coverageTip.hidden=true;});
document.addEventListener("pointerdown",e=>{if(e.target!==coverageHelp)coverageTip.hidden=true;});
document.addEventListener("scroll",()=>{
  if(coverageTip.hidden)return;
  if(document.activeElement===coverageHelp || coverageHelp.matches(":hover")){
    const rect=coverageHelp.getBoundingClientRect();
    if(rect.top<innerHeight && rect.bottom>0){showCoverageHelp();return;}
  }
  coverageTip.hidden=true;
},true);
