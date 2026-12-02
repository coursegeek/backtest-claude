"use strict";

const ruleAssets = {stocks:"Akcje", gold:"Złoto", btc:"BTC", rf:"RF bazowe"};
const ruleMissing = "brak danych";
const ruleNumber = new Intl.NumberFormat("pl-PL", {maximumSignificantDigits:12});
const ruleNum = value => value == null ? ruleMissing : ruleNumber.format(value);
const rulePct = value => value == null ? ruleMissing : ruleNum(value*100)+"%";
const ruleModes = {band:"Pasmo", "signal-only":"Tylko sygnały", weekly:"Co tydzień", monthly:"Co miesiąc",
  quarterly:"Co kwartał", annually:"Co rok", yearly:"Co rok"};
const ruleAction = {sell_fraction_current:"Sprzedaż części bieżącej pozycji",
  target_fraction_of_sleeve:"Obniżenie pozycji do docelowej części segmentu"};
const ruleTarget = {rf_reserve_by_asset:"Rezerwa RF tego aktywa"};
const ruleScan = {"threshold-scan":"Skan progu", "delay-scan":"Skan opóźnienia",
  "rebalance-scan":"Skan pasma rebalancingu", weights:"Optymalizacja wag"};
const ruleAllocation = {fixed:"Stałe cele", dynamic:"Cele zmienne", "walk-forward":"Walk-forward"};
function choices(values, format) {
  const unique = [...new Set(values)];
  if (!unique.length) return ruleMissing;
  const formatted = unique.map(v=>v==null?ruleMissing:format(v));
  return unique.length===1 ? formatted[0] : "zmienne ("+formatted.join(" / ")+")";
}
function allocationText(rules) {
  const parts=Object.entries(rules.weights).filter(([,v])=>!v.length || v.some(w=>w>0))
    .map(([a,v])=>ruleAssets[a]+" "+choices(v,rulePct));
  return (ruleAllocation[rules.allocation_mode] || "Alokacja nieustalona")+" · "+(parts.join(", ") || ruleMissing);
}
function policyText(rules) {
  return choices(rules.rebalance.map(([mode,band])=>mode==="band"?"Pasmo "+ruleNum(band)+" p.p.":ruleModes[mode] || mode),String);
}
function compactProfile(p,short) {
  if(short && p.sell_fraction===0 && p.risk_off_action==="sell_fraction_current") return "bez sprzedaży sygnałowej";
  const threshold=p.threshold_off===p.threshold_on && p.threshold_off!=null ? "±"+rulePct(p.threshold_off) :
    "OFF "+rulePct(p.threshold_off)+" / ON "+rulePct(p.threshold_on);
  const confirm=p.confirm_off===p.confirm_on && p.confirm_off!=null ? ruleNum(p.confirm_off) :
    "OFF "+ruleNum(p.confirm_off)+" / ON "+ruleNum(p.confirm_on);
  const action=p.risk_off_action==="sell_fraction_current"?"sprzedaż":p.risk_off_action==="target_fraction_of_sleeve"?"redukcja celu":"parametr sprzedaży";
  return "SMA "+ruleNum(p.ma)+" · "+threshold+" · potw. "+confirm+" · opóźn. "+ruleNum(p.delay)+" tyg. · "+action+" "+rulePct(p.sell_fraction);
}
function assetSummary(rules,asset,short) {
  const profiles=rules.profiles[asset] || [];
  if(profiles.length>1) return short ? "ustawienia zmienne · liczba wariantów: "+profiles.length :
    ["ma","threshold_off","threshold_on","confirm_off","confirm_on","delay","sell_fraction"].map((k,i)=>
      ["SMA","próg OFF","próg ON","potw. OFF","potw. ON","opóźn. (tyg.)","ułamek"][i]+" "+
      choices(profiles.map(p=>p[k]),["threshold_off","threshold_on","sell_fraction"].includes(k)?rulePct:ruleNum)).join(" · ");
  return profiles.length?compactProfile(profiles[0],short):ruleMissing;
}
function scanText(rules) {
  const s=rules.scan;
  if(!s) return "";
  const parts=[ruleScan[s.kind] || s.kind || ruleMissing];
  if(s.kind==="weights") parts.push(allocationText(rules));
  else {
    let val=s.value;
    if(val!=null && Number.isFinite(Number(val))) {
      val=s.kind==="threshold-scan"?rulePct(Number(val)):ruleNum(Number(val))+
        (s.kind==="delay-scan"?" tyg.":s.kind==="rebalance-scan"?" p.p.":"");
    }
    parts.push(val ?? ruleMissing);
  }
  return parts.join(" · ");
}
function ruleLines(rules,short=false) {
  return Object.keys(rules.profiles).map(a=>ruleAssets[a]+" · "+assetSummary(rules,a,short));
}
function ruleElement(tag,text) {
  const node=document.createElement(tag);
  if(text!=null) node.textContent=text;
  return node;
}
function renderRules(container,rules) {
  container.replaceChildren(ruleElement("p",allocationText(rules)));
  container.append(allocationGraphic(rules));
  const add=text=>container.append(ruleElement("p",text));
  if(rules.scan) {
    add(scanText(rules)+" · parametr: "+(rules.scan.parameter ?? ruleMissing)+
      " · indeks źródłowy #"+(rules.scan.index ?? ruleMissing)+" (kolejność zapisu, bez oceny wyniku).");
  }
  const funded=Object.keys(rules.profiles);
  if(funded.length) {
    const table=ruleElement("table"), head=table.createTHead().insertRow();
    for(const text of ["Parametr", ...funded.map(a=>ruleAssets[a])]) head.append(ruleElement("th",text));
    const body=table.createTBody();
    for(const [field,label,format] of [
      ["ma","Średnia SMA (tygodnie)",ruleNum],["threshold_off","Dolny próg OFF (poniżej SMA)",rulePct],
      ["threshold_on","Górny próg ON (powyżej SMA)",rulePct],["confirm_off","Potwierdzenie OFF (obserwacje)",ruleNum],
      ["confirm_on","Potwierdzenie ON (obserwacje)",ruleNum],["delay","Planowane opóźnienie (tygodnie)",ruleNum],
      ["risk_off_action","Działanie w RISK OFF",v=>ruleAction[v] || v],["sell_fraction","Część sprzedaży / redukcji celu",rulePct],
      ["risk_off_target","Miejsce przechowania wpływów",v=>ruleTarget[v] || v]]) {
      const row=body.insertRow(), labelCell=ruleElement("th",label);
      labelCell.scope="row";row.append(labelCell);
      for(const a of funded) row.insertCell().textContent=choices(rules.profiles[a].map(p=>p[field]),format);
    }
    const box=ruleElement("div");box.className="rules-table";box.append(table);container.append(box);
    if(rules.rebalance.length>1 || funded.some(a=>rules.profiles[a].length>1)) {
      const byWindow=ruleElement("details");byWindow.append(ruleElement("summary","Reguły w kolejnych oknach"));
      for(const window of rules.periods) {
        const [mode,band]=rules.rebalance[window.policy];
        byWindow.append(ruleElement("strong",(window.start || ruleMissing)+" — "+(window.end || ruleMissing)));
        for(const [a,i] of Object.entries(window.profiles))
          byWindow.append(ruleElement("p",ruleAssets[a]+" · "+compactProfile(rules.profiles[a][i],false)));
        byWindow.append(ruleElement("p","Rebalancing · "+policyText({rebalance:[[mode,band]]})));
      }
      container.append(byWindow);
    }
  } else add("Brak udokumentowanych parametrów dla finansowanych aktywów.");
  const profiles=Object.values(rules.profiles).flat();
  if(profiles.some(p=>p.ma!=null)) {
    add("W stanie RISK ON warunek wyjścia jest spełniony, gdy cena jest ściśle niższa niż SMA × (1 − próg OFF). W stanie RISK OFF warunek powrotu wymaga ceny ściśle wyższej niż SMA × (1 + próg ON). W paśmie, także na jego granicach, stan się utrzymuje. SMA obejmuje bieżącą obserwację.");
    add("Potwierdzenie wymaga wskazanej liczby kolejnych tygodni po tej samej stronie pasma. Przerwa w tygodniach lub niespełnienie warunku zeruje licznik. Po potwierdzeniu w tygodniu T planowany termin to początek tygodnia T + opóźnienie. Faktyczne wykonanie można ustalić z zapisu transakcji.");
    if(funded.includes("btc")) add("Dla BTC piątek identyfikuje tydzień. Kurs zamknięcia jest dostępny w niedzielę tego tygodnia.");
  }
  if(profiles.some(p=>p.risk_off_action==="sell_fraction_current"))
    add("Przy sprzedaży części pozycji ułamek dotyczy wartości posiadanego aktywa w chwili wykonania.");
  if(profiles.some(p=>p.risk_off_action==="target_fraction_of_sleeve"))
    add("Przy redukcji do celu sprzedawana jest tylko nadwyżka ponad (1 − ułamek redukcji) × wartość segmentu wraz z rezerwą.");
  if(profiles.some(p=>p.sell_fraction===0 && Object.hasOwn(ruleAction,p.risk_off_action)))
    add("Przy ułamku 0% sygnał może zostać obliczony i potwierdzony bez sprzedaży sygnałowej.");
  if(profiles.some(p=>p.risk_off_target==="rf_reserve_by_asset"))
    add("Gdy wpływy trafiają do rezerwy RF aktywa, wykonanie powrotu do RISK ON przeznacza dostępną rezerwę tego aktywa na jego odkupienie z uwzględnieniem kosztów.");
  add("Rebalancing · "+policyText(rules)+". Waga strategiczna segmentu obejmuje pozycję rynkową i przypisaną jej rezerwę RF.");
  const modes=rules.rebalance.map(([mode])=>mode);
  if(modes.includes("band")) add("Osiągnięcie pasma odchylenia od celu na koniec tygodnia uruchamia korektę w kolejnym dostępnym tygodniu. W RISK OFF korekta zachowuje bieżącą proporcję pozycji i rezerwy w niepustym segmencie.");
  if(modes.includes("signal-only")) add("W trybie „Tylko sygnały” wagi mogą dryfować. Portfel nie przywraca celów według kalendarza ani pasma.");
  if(modes.some(mode=>["weekly","monthly","quarterly","annually","yearly"].includes(mode)))
    add("Korekta kalendarzowa przywraca cele w pierwszym zachowanym tygodniu nowego okresu.");
  const initial={reconstruct_history:"odtworzenie z historii, z RISK ON przy braku potwierdzenia",RISK_ON:"odtworzenie dostępnej historii, dopuszczalna krótka historia z RISK ON przy braku potwierdzenia"};
  add("Stan początkowy · "+(initial[rules.initial] || rules.initial || ruleMissing)+". Częstotliwość · "+
    (rules.frequency==="weekly"?"tygodniowa":rules.frequency || ruleMissing)+". Prowizja · "+ruleNum(rules.costs[0])+
    " pb. Poślizg · "+ruleNum(rules.costs[1])+" pb.");
  const opt=rules.optimization;
  if(opt) {
    if(rules.allocation_mode==="walk-forward") add("Okna walk-forward (lata) · trening "+ruleNum(opt.train_years)+
      ", test "+ruleNum(opt.test_years)+", krok "+ruleNum(opt.step_years)+". Wagi pochodzą z zapisów tygodniowych. Parametry sygnałowe dotyczą wybranych wariantów w finansowanych oknach. Na granicy okien możliwa jest korekta do nowych celów.");
    add("Cel optymalizacji · "+({after_tax_cagr:"CAGR netto"}[opt.objective] || opt.objective || ruleMissing)+
      ". Limit obsunięcia w treningu · "+(opt.limit==null && opt.limit_recorded?"bez limitu":rulePct(opt.limit))+".");
  }
  if(rules.scan) add("Źródło parametrów · wiersz grid_results.csv i udokumentowane ustawienia punktu siatki.");
  else if(rules.allocation_mode==="walk-forward") add("Źródło parametrów · wybrane wiersze treningowe według okna i indeksu, decyzje okienne oraz zapisana konfiguracja.");
  else add("Źródło parametrów · wiersz summary.csv oraz zapisana konfiguracja.");
  add("Nazwa źródłowa · "+rules.name);
}
const savedRules=document.getElementById("ruleData");
if(savedRules) {
  const rules=JSON.parse(savedRules.textContent);
  document.getElementById("headerAllocation").append(allocationGraphic(rules,true));
  renderRules(document.getElementById("ruleDetails"),rules);
  for(const node of document.querySelectorAll("[data-signal-caption]"))
    node.textContent=assetSummary(rules,node.dataset.signalCaption,false);
}
