"use strict";

const builtInScopes = [["curated","Główne strategie"],["all","Wszystkie wyniki"]];
const canonicalName = name => name.trim().normalize("NFC").toLocaleLowerCase("pl");
function validateGroups(data) {
  if (data?.version !== 1 || !Array.isArray(data.groups)) throw Error("Nieobsługiwana wersja lub struktura pliku grup.");
  const ids = new Set(), names = new Set(builtInScopes.map(([,label]) => canonicalName(label)));
  return data.groups.map(g => {
    if (!g || typeof g.id !== "string" || !/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/.test(g.id) || ids.has(g.id))
      throw Error("Nieprawidłowy lub powtórzony identyfikator grupy.");
    if (typeof g.name !== "string" || !g.name.trim() || names.has(canonicalName(g.name)))
      throw Error("Nazwa grupy musi być niepusta i unikalna.");
    if (!Array.isArray(g.members) || !g.members.every(id => typeof id === "string" && /^[0-9a-f]{24}$/.test(id)) ||
        new Set(g.members).size !== g.members.length) throw Error("Nieprawidłowe lub powtórzone identyfikatory wyników.");
    ids.add(g.id); names.add(canonicalName(g.name));
    return {id:g.id, name:g.name.trim(), members:g.members.slice()};
  });
}
function loadGroups() {
  const saved = readSetting("groups");
  if (saved === null) return [];
  try { return validateGroups(saved); }
  catch (error) { storageNotice("Nie można wczytać grup. " + error.message); return []; }
}

function refreshGroupMenus(scope, target) {
  const choices = customGroups.map(g => [g.id,g.name]);
  options(el("scope"),[...builtInScopes,...choices]);
  el("scope").value = [...el("scope").options].some(o=>o.value===scope) ? scope : "curated";
  for (const id of ["manageGroup","groupTarget"]) {
    options(el(id),choices);
    if (customGroups.some(g=>g.id===target)) el(id).value=target;
  }
  for (const id of ["manageGroup","editGroup","renameGroup","duplicateGroup","deleteGroup","addMembers","removeMembers"])
    el(id).disabled = !choices.length;
  const unresolved=customGroups.flatMap(g=>{
    const absent=g.members.filter(id=>!byId.has(id));
    return absent.length ? [g.name+" ("+absent.length+"): "+absent.join(", ")] : [];
  });
  el("missingMembers").textContent=unresolved.length?"Brakujące wyniki w zapisanych grupach: "+unresolved.join(" · "):"";
}
function selectionSummary() {
  const visible = visibleRows.filter(r=>selected.has(r.id)).length;
  return "Zaznaczone wyniki: "+selected.size+" · widoczne: "+visible+" · poza bieżącym widokiem: "+(selected.size-visible);
}
function setupGroupControls() {
  let action, editing, members;
  const managed = () => customGroups.find(g=>g.id===el("manageGroup").value);
  function openEditor(next) {
    action=next; editing=managed();
    const names={new:"Utwórz pustą grupę",save:"Zapisz zaznaczone jako grupę",add:"Dodaj zaznaczone do grupy",
      edit:"Edytuj skład grupy",rename:"Zmień nazwę grupy",duplicate:"Duplikuj grupę"};
    members=new Set(["edit","rename","duplicate"].includes(action) ? editing.members : action==="new"?[]:selected);
    el("groupTitle").textContent=names[action];
    el("groupPreview").textContent=["save","add"].includes(action)?selectionSummary():editing && ["edit","duplicate","rename"].includes(action)?editing.name:"";
    el("groupName").value=action==="rename"?editing.name:action==="duplicate"?editing.name+" (kopia)":"";
    el("nameField").hidden=["add","edit"].includes(action);
    el("targetField").hidden=action!=="add";
    el("memberEditor").hidden=action!=="edit";
    el("groupTarget").value=el("manageGroup").value;
    el("groupError").textContent=""; el("memberSearch").value="";
    if(action==="edit") renderMembers();
    el("groupDialog").showModal();
  }
  function renderMembers() {
    const query=el("memberSearch").value.trim().toLocaleLowerCase("pl");
    const list=document.createDocumentFragment();
    for(const id of new Set([...members,...byId.keys()])) {
      const row=byId.get(id);
      const text=row ? title(row)+" · "+row.scenario+" · "+row.period+" · "+row.source+" · "+id : "Brakujący wynik · "+id;
      if(!text.toLocaleLowerCase("pl").includes(query)) continue;
      const label=document.createElement("label"), box=document.createElement("input");
      box.type="checkbox"; box.value=id; box.checked=members.has(id);
      box.onchange=()=>{if(box.checked) members.add(id);else members.delete(id);};
      label.append(box,text); list.append(label);
    }
    el("memberList").replaceChildren(list);
  }
  function commit(groups,scope,target,message) {
    const previous=el("scope").value;
    customGroups=validateGroups({version:1,groups});
    writeSetting("groups",{version:1,groups:customGroups});
    refreshGroupMenus(scope,target);
    applyScope(previous!==el("scope").value);
    el("groupStatus").textContent=message;
  }
  for(const [id,kind] of [["newGroup","new"],["saveGroup","save"],["addMembers","add"],["editGroup","edit"],
                           ["renameGroup","rename"],["duplicateGroup","duplicate"]]) el(id).onclick=()=>openEditor(kind);
  el("memberSearch").oninput=renderMembers;
  el("cancelGroup").onclick=()=>el("groupDialog").close();
  el("groupForm").onsubmit=e=>{
    e.preventDefault();
    let group,scope=el("scope").value;
    try {
      if(["new","save","duplicate"].includes(action)) {
        group={id:crypto.randomUUID(),name:el("groupName").value,members:[...members]};
        scope=group.id;
      } else if(action==="add") {
        const target=customGroups.find(g=>g.id===el("groupTarget").value);
        group={...target,members:[...new Set([...target.members,...members])]};
      } else {
        group={...editing,members:[...members],name:action==="rename"?el("groupName").value:editing.name};
      }
      const updated=customGroups.some(g=>g.id===group.id) ? customGroups.map(g=>g.id===group.id?group:g) : [...customGroups,group];
      commit(updated,scope,group.id,"Zapisano grupę „"+group.name.trim()+"”. Liczba wyników: "+group.members.length+".");
      el("groupDialog").close();
    } catch(error) {el("groupError").textContent=error.message;}
  };
  el("deleteGroup").onclick=()=>{
    const g=managed();
    if(confirm("Usunąć grupę „"+g.name+"”?")) commit(customGroups.filter(v=>v.id!==g.id),el("scope").value,null,"Usunięto grupę „"+g.name+"”.");
  };
  el("removeMembers").onclick=()=>{
    const g=managed(), keep=g.members.filter(id=>!selected.has(id));
    commit(customGroups.map(v=>v.id===g.id?{...g,members:keep}:v),el("scope").value,g.id,
      "Usunięto z grupy „"+g.name+"” wyników: "+(g.members.length-keep.length)+".");
  };
  el("exportGroups").onclick=()=>{
    const blob=new Blob([JSON.stringify({version:1,groups:customGroups},null,2)],{type:"application/json"});
    const link=document.createElement("a"); link.href=URL.createObjectURL(blob); link.download="grupy-strategii.json";
    link.click(); setTimeout(()=>URL.revokeObjectURL(link.href),1000);
  };
  el("importGroups").onclick=()=>el("importFile").click();
  el("importFile").onchange=async e=>{
    const file=e.target.files[0]; if(!file) return;
    try {
      const groups=validateGroups(JSON.parse(await file.text()));
      if(!customGroups.length || confirm("Zastąpić zapisane grupy ("+customGroups.length+") grupami z pliku ("+groups.length+")?"))
        commit(groups,el("scope").value,null,"Zaimportowano grupy: "+groups.length+".");
    } catch(error) {
      el("groupStatus").textContent="Import odrzucony. "+(error instanceof SyntaxError?"Niepoprawny plik JSON.":error.message);
    } finally {el("importFile").value="";}
  };
}
