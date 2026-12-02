"""Offline UI regressions for groups, chart bounds, preferences and metric basis."""
import json
import os
from pathlib import Path
import shutil
import sys

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
from build_explorer import build

CHROMIUM = os.environ.get("DASHBOARD_CHROMIUM")
BUNDLE = HERE / "outputs/explorer"
pytestmark = pytest.mark.skipif(not CHROMIUM,reason="Set DASHBOARD_CHROMIUM for offline browser tests")


def check_page(page, errors):
    page.set_default_timeout(7000)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type=="error" else None)
    page.on("request", lambda r: errors.append(r.url) if r.url.startswith(("http:","https:","ws:","wss:")) else None)
    page.on("dialog", lambda dialog: dialog.accept())


def save_dialog(page, name=None):
    if name is not None:
        page.locator("#groupName").fill(name)
    page.locator("#groupForm button[type=submit]").click()


def row_check(page, record):
    return page.locator(f'#results tr[data-id="{record}"] input')


def stored_groups(page):
    return page.evaluate("JSON.parse(localStorage.getItem(settingsPrefix+'groups')).groups")


def import_file(page, payload):
    page.locator("#importFile").set_input_files({
        "name":"groups.json","mimeType":"application/json","buffer":payload.encode()})


def test_groups_persistent_profile_and_rebuild(tmp_path):
    from playwright.sync_api import sync_playwright, expect
    dataset, bundle, profile = tmp_path/"research", tmp_path/"explorer", tmp_path/"profile"
    inventory=json.loads((BUNDLE/"inventory.json").read_text())
    main={r["curated"]:r for r in inventory if r["curated"]}
    for r in (main["A10"],main["A05"],main["G"],next(r for r in inventory if r["id"]==main["A10"]["benchmark"])):
        shutil.copytree(HERE.parent/r["source"],dataset/r["source"])
    build(dataset,bundle)
    ids=[main[k]["id"] for k in ("A10","A05","G")]
    errors=[]
    with sync_playwright() as pw:
        def open_profile():
            context=pw.chromium.launch_persistent_context(profile,executable_path=CHROMIUM,offline=True,
                viewport={"width":1366,"height":900},ignore_default_args=["--disable-dev-shm-usage"])
            page=context.pages[0];check_page(page,errors);page.goto((bundle/"index.html").as_uri())
            return context,page
        context,page=open_profile()
        page.locator("#clearSelection").click()
        page.locator("#selectVisible").click()
        page.locator("#search").fill("FIXED_A_defensive_BTC10")
        page.locator("#saveGroup").click()
        expect(page.locator("#groupPreview")).to_contain_text("poza bieżącym widokiem: 2")
        save_dialog(page," ")
        expect(page.locator("#groupError")).to_contain_text("niepusta")
        save_dialog(page,"Moje")
        page.locator("#clear").click()
        assert page.locator("#results input:checked").count()==3
        assert page.locator("#cohort option").count()==2
        for opt in page.locator("#cohort option").evaluate_all("os=>os.map(o=>o.value)"):
            page.locator("#cohort").select_option(opt)
            assert page.locator("#scatter").evaluate("(p,key)=>p.data[0].customdata.every(id=>byId.get(id).cohort===key)",opt)
        row_check(page,ids[0]).uncheck()
        assert set(stored_groups(page)[0]["members"])==set(ids)
        page.locator("#groupTools summary").click()
        page.locator("#renameGroup").click();save_dialog(page,"Główne strategie")
        expect(page.locator("#groupError")).to_contain_text("unikalna")
        save_dialog(page,"Badanie")
        assert not row_check(page,ids[0]).is_checked()
        page.locator("#duplicateGroup").click();save_dialog(page,"badanie")
        expect(page.locator("#groupError")).to_contain_text("unikalna")
        save_dialog(page,"Kopia")
        original,copy=stored_groups(page)
        assert original["members"]==copy["members"] and original["id"]!=copy["id"]
        page.locator("#editGroup").click()
        page.locator('#memberList input[value="'+ids[2]+'"]').uncheck()
        save_dialog(page)
        assert len(stored_groups(page)[1]["members"])==2
        page.locator("#scope").select_option("all")
        page.locator("#clearSelection").click();row_check(page,ids[2]).check()
        page.locator("#addMembers").click()
        page.locator("#groupTarget").select_option(copy["id"]);save_dialog(page)
        assert set(stored_groups(page)[1]["members"])==set(ids)
        page.locator("#removeMembers").click()
        assert ids[2] not in stored_groups(page)[1]["members"]
        page.locator("#newGroup").click();save_dialog(page,"Pusta")
        assert stored_groups(page)[2]["members"]==[]
        page.locator("#deleteGroup").click()
        assert len(stored_groups(page))==2

        with page.expect_download() as downloading:
            page.locator("#exportGroups").click()
        exported=json.loads(Path(downloading.value.path()).read_text())
        assert exported=={"version":1,"groups":stored_groups(page)}
        page.locator("#deleteGroup").click()
        import_file(page,json.dumps(exported))
        expect(page.locator("#groupStatus")).to_have_text("Zaimportowano grupy: 2.")
        assert stored_groups(page)==exported["groups"]
        for invalid in ["{",json.dumps({"version":2,"groups":[]}),
                        json.dumps({"version":1,"groups":[original,original]}),
                        json.dumps({"version":1,"groups":[dict(copy,members=[ids[0],ids[0]])]}),
                        json.dumps({"version":1,"groups":[dict(copy,members=[None])]}),
                        json.dumps({"version":1,"groups":[dict(copy,id="curated")]}),
                        json.dumps({"version":1,"groups":[original,dict(copy,name="  BADANIE  ")]})]:
            page.locator("#groupStatus").evaluate("e=>e.textContent=''")
            import_file(page,invalid);expect(page.locator("#groupStatus")).to_contain_text("Import odrzucony")
            assert stored_groups(page)==exported["groups"]
        # Importing unresolved members retains the IDs verbatim. HTML in a name remains text.
        absent="f"*24
        incoming=dict(copy,name="<img src=x onerror=alert(1)>",members=[*copy["members"],absent])
        import_file(page,json.dumps({"version":1,"groups":[original,incoming]}))
        expect(page.locator("#missingMembers")).to_contain_text(absent)
        assert page.locator("#missingMembers img").count()==0
        page.locator("#scope").select_option(original["id"])
        page.locator("#basis").select_option("pre")
        page.locator("#scaleMode").select_option("manual")
        page.locator("#wealthMin").fill("100");page.locator("#wealthMax").fill("200")
        page.get_by_role("button",name="Zastosuj granice").click()
        page.reload()
        expect(page.locator("#scope")).to_have_value(original["id"])
        context.close()
        # Regenerate at exactly the same file URL, with one saved run now absent.
        (dataset/main["A05"]["source"]).rename(tmp_path/"withheld")
        build(dataset,bundle)
        context,page=open_profile()
        assert page.locator("#scope").input_value()==original["id"]
        assert page.locator("#basis").input_value()=="pre" and page.locator("#scaleMode").input_value()=="manual"
        assert page.locator("#wealthMin").input_value()=="100"
        assert page.locator("#results input:checked").count()==2
        expect(page.locator("#missingMembers")).to_contain_text(ids[1])
        assert set(stored_groups(page)[0]["members"])==set(ids)
        assert errors==[]
        context.close()


@pytest.mark.parametrize("width",[1366,390])
def test_comparison_axes_and_basis(width):
    from playwright.sync_api import sync_playwright, expect
    errors=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=CHROMIUM,ignore_default_args=["--disable-dev-shm-usage"])
        page=browser.new_page(viewport={"width":width,"height":900},offline=True)
        check_page(page,errors);page.goto((BUNDLE/"index.html").as_uri())
        assert page.locator("#basis").input_value()=="net" and page.locator("#scaleMode").input_value()=="auto"
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
        page.locator("#saveGroup").click()
        assert page.locator("#groupDialog").evaluate("e=>e.getBoundingClientRect().right<=innerWidth")
        page.locator("#cancelGroup").click()
        def chart(id):
            return page.locator("#"+id).evaluate("""p=>({type:p.data[0].type, ids:p.data[0].customdata,
                y:p.data[0].y,x:p.data[0].x,xr:p.layout.xaxis.range,yr:p.layout.yaxis.range})""")
        for key in ("scatter","sharpe","calmar","wealth"):
            data=chart(key)
            assert data["type"]=="scatter" and 0<data["yr"][0]<min(data["y"])<=max(data["y"])<data["yr"][1]
            if key=="scatter": assert data["xr"][0]<min(data["x"])<=max(data["x"])<data["xr"][1]
        a10=page.evaluate("rows.find(r=>r.curated==='A10').id")
        for basis,field in [("pre","cagr"),("net","after_tax_cagr")]:
            page.locator("#basis").select_option(basis)
            data=chart("scatter")
            v=data["y"][data["ids"].index(a10)]
            assert v==pytest.approx(.1407445 if basis=="net" else .1615817,abs=.000001)
            page.get_by_role("button",name="CAGR "+("netto" if basis=="net" else "przed podatkiem"),exact=True).click()
            groups=page.locator("#results tr[data-id]").evaluate_all("""(trs,key)=>{
              const m={}; for(const tr of trs){const r=byId.get(tr.dataset.id);(m[r.cohort]??=[]).push(r.metrics[key]);} return Object.values(m);
            }""",field)
            assert all(g==sorted(g,reverse=basis=="net") for g in groups)
        page.locator("#clearSelection").click()
        assert chart("wealth")["yr"]==[0,1]
        row_check(page,a10).check()
        data=chart("wealth"); assert data["yr"][0]<data["y"][0]<data["yr"][1]
        page.locator("#scaleMode").select_option("zero")
        assert chart("wealth")["type"]=="bar" and chart("wealth")["yr"][0]==0
        page.locator("#scaleMode").select_option("manual")
        for key,lo,hi in [("cagr","13","15"),("drawdown","5","10"),("wealth","3500000","3900000")]:
            page.locator("#"+key+"Min").fill(lo);page.locator("#"+key+"Max").fill(hi)
        page.get_by_role("button",name="Zastosuj granice").click()
        assert chart("scatter")["yr"]==[.13,.15] and chart("scatter")["xr"]==[.05,.1]
        expect(page.locator("#manualWarning")).to_contain_text("1 / 1")
        assert chart("wealth")["type"]=="scatter" and chart("wealth")["ids"]==[a10]
        page.locator("#wealthMin").fill("4000000")
        page.get_by_role("button",name="Zastosuj granice").click()
        expect(page.locator("#manualError")).to_contain_text("Minimum")
        assert chart("wealth")["yr"]==[3500000,3900000]
        page.locator("#resetAxes").click()
        expect(page.locator("#manualWarning")).to_be_empty()
        # Exercise the chart pipeline with data that the current cohort doesn't happen to contain.
        page.evaluate("""() => {const r=byId.get([...selected][0]);
          drawComparisons([r,{...r,id:'fixture',metrics:{...r.metrics,after_tax_sharpe:-2,after_tax_calmar:null,
            after_tax_cagr:NaN,after_tax_terminal_wealth:Infinity}}]);}""")
        assert chart("sharpe")["yr"][0]<-2 and len(chart("calmar")["y"])==1
        assert len(chart("scatter")["x"])==1 and len(chart("wealth")["y"])==1
        assert "Calmar" in page.locator("#missingMetrics").inner_text()
        for values in [[-2,-2],[1,1+1e-14],[-1e300,1e300]]:
            lo,hi=page.evaluate("v=>fittedRange(v,false)",values)
            assert lo<min(values)<=max(values)<hi
        page.locator("#basis").select_option("pre")
        page.locator("#wealth .scatterlayer .point").first.click(force=True)
        page.locator("html[data-ready=true]").wait_for()
        page.locator("#comparison summary").click()
        assert page.locator("#basis").input_value()=="pre"
        page.locator("#relative .main-svg").first.wait_for()
        original=page.locator("#relative").evaluate("p=>p.data[0].y")
        page.locator("#basis").select_option("net")
        expect(page.locator("#benchmarkValues")).to_contain_text("14,07445")
        expect(page.locator("#benchmarkValues")).to_contain_text("13,65117")
        assert page.locator("#relative").evaluate("p=>p.data[0].y")==original
        page.get_by_role("link",name="Powrót do wszystkich strategii").click()
        assert page.locator("#basis").input_value()=="net"
        page.locator("#scope").select_option("all")
        page.locator("#experiment").select_option("05_gold_signals")
        page.locator("#results .name button").first.click()
        expect(page.locator("#metadata")).to_contain_text("CAGR netto")
        page.locator("#basis").select_option("pre")
        expect(page.locator("#metadata")).to_contain_text("CAGR przed podatkiem")
        assert errors==[]
        browser.close()


def test_storage_unavailable_and_invalid_preferences():
    from playwright.sync_api import sync_playwright, expect
    errors=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=CHROMIUM,ignore_default_args=["--disable-dev-shm-usage"])
        for blocked in (True,False):
            page=browser.new_page(offline=True);check_page(page,errors)
            if blocked:
                page.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw new Error('disabled')}})")
            else:
                page.add_init_script("""const prefix='backtest.strategy-explorer.v1:'+location.pathname+':';
                    for (const [k,v] of Object.entries({scale:'bad',basis:'__proto__',scope:'missing',axes:{net:{cagr:[3,2]}}}))
                        localStorage.setItem(prefix+k,JSON.stringify(v));""")
            page.goto((BUNDLE/"index.html").as_uri())
            assert page.locator("#basis").input_value()=="net" and page.locator("#scope").input_value()=="curated"
            assert page.locator("#scaleMode").input_value()=="auto"
            if blocked:
                expect(page.locator("#storageNote")).to_contain_text("niedostępny")
                page.locator("#saveGroup").click();save_dialog(page,"Tylko w karcie")
                assert page.locator("#scope option:checked").inner_text()=="Tylko w karcie"
                with page.expect_download():page.locator("#groupTools summary").click();page.locator("#exportGroups").click()
            page.close()
        assert errors==[]
        browser.close()
