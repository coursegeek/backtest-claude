"""File-based end-to-end navigation through the generated research bundle."""
import json
import os
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
BUNDLE = HERE / "outputs/explorer"
CHROMIUM = os.environ.get("DASHBOARD_CHROMIUM")

pytestmark = pytest.mark.skipif(not CHROMIUM, reason="Set DASHBOARD_CHROMIUM for offline browser tests")


@pytest.mark.parametrize("width", [1366,390])
def test_local_strategy_explorer(width):
    from playwright.sync_api import sync_playwright

    rows = json.loads((BUNDLE / "inventory.json").read_text())
    main = {r["curated"]:r for r in rows if r["curated"]}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=CHROMIUM,ignore_default_args=["--disable-dev-shm-usage"])
        page = browser.new_page(viewport={"width":width,"height":900},offline=True,reduced_motion="reduce")
        page.set_default_timeout(10000)
        errors, external = [], []
        page.on("pageerror", lambda e:errors.append(str(e)))
        page.on("console", lambda m:errors.append(m.text) if m.type=="error" else None)
        page.on("request", lambda r:external.append(r.url) if not r.url.startswith("file:") else None)
        page.goto((BUNDLE / "index.html").as_uri())
        page.locator("#theme").select_option("classic")
        table = page.locator("#results tr[data-id]")
        assert table.count() == 8
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
        # A real scatter point opens the corresponding saved run.
        plot = page.locator("#scatter")
        index = plot.evaluate("(p,id)=>p.data[0].customdata.indexOf(id)",main["A10"]["id"])
        assert index >= 0
        plot.locator(".scatterlayer .point").nth(index).click(force=True)
        page.locator("html[data-ready=true]").wait_for()
        assert main["A10"]["id"] in page.url
        page.locator("#comparison summary").click()
        page.locator("#relative .main-svg").first.wait_for()
        assert page.locator("#relative").evaluate("p=>p.data[0].x.length") == 448
        for cid in ("nav","drawdown"):
            traces = page.locator("#"+cid).evaluate("p=>p.data.filter(t=>t.mode==='lines').map(t=>[t.line.color,t.line.dash])")
            assert traces == [["#007669","solid"],["#a94e22","solid"]]
        page.locator("#year").select_option("2023")
        page.locator("#navScale").select_option("log")
        page.locator("#cursorEnabled").uncheck()
        for label in ["A05","G","H","C15","C20","C-WF 5Y DD25","E20","A10"]:
            page.locator("#strategy").select_option(main[label]["strategy"])
            page.locator("html[data-ready=true]").wait_for()
            assert main[label]["id"] in page.url
            assert page.locator("#chartFrom").input_value()=="2023-01-01"
            assert page.locator("#chartTo").input_value()=="2023-12-31"
            assert page.locator("#navScale").input_value()=="log" and not page.locator("#cursorEnabled").is_checked()
            if label=="A05":
                page.locator("#strategyStats summary").click()
                assert "Majątek po rozliczeniu netto" in page.locator("#benchmarkValues").inner_text()
                assert page.locator("#benchmarkValues thead th").count()==2
            if label in ("G","H"):
                assert page.locator("#btcPanel").count()==0 and page.locator("#body tr").count()>0
            if label=="C-WF 5Y DD25":
                assert "zmienne wagi" in page.locator("header").inner_text()
                assert "Brak zgodnego" in page.locator("#wynik").inner_text()
        page.locator("#scenario").select_option("BTC90")
        page.locator("html[data-ready=true]").wait_for()
        assert "BTC90" in page.locator("h1").inner_text()
        assert page.locator("#chartFrom").input_value()=="2023-01-01"
        page.locator("#scenario").select_option("Historyczny BTC")
        page.locator("html[data-ready=true]").wait_for()
        period = next(s for s in page.locator("#period option").all_text_contents() if s.endswith("2017-12-29"))
        page.locator("#period").select_option(period)
        page.locator("html[data-ready=true]").wait_for()
        assert page.locator("#chartTo").input_value()=="2017-12-29"
        assert not page.locator("#rejestr").count() and page.locator("#composition").count()==1
        page.get_by_role("link", name="Powrót do wszystkich strategii").click()
        page.locator("#scope").select_option("all")
        assert table.count()==len(rows)
        page.locator("#basis").select_option("pre")
        page.get_by_role("button",name="CAGR przed podatkiem",exact=True).click()
        grouped = page.locator("#results").evaluate("""body => {
          const values=new Map(JSON.parse(document.querySelector('#inventory').textContent).map(r=>[r.id,r]));
          const groups={};
          for(const row of body.querySelectorAll('tr[data-id]')){
            const r=values.get(row.dataset.id); (groups[r.cohort] ??= []).push(r.metrics.cagr);
          }
          return Object.values(groups);
        }""")
        assert all(g==sorted(g,key=lambda x:(x is None,x)) for g in grouped)
        page.locator("#experiment").select_option("05_gold_signals")
        page.locator("#gold").select_option("100%")
        page.locator("#mode").select_option("Aktywna")
        assert table.count()>1 and table.locator(".name a").count()==0
        table.first.locator(".name button").click()
        assert page.locator("#evidence").is_visible()
        assert "Wiersz tabeli optymalizacji" in page.locator("#reason").inner_text()
        assert "grid_results.csv" in page.locator("#metadata").inner_text()
        table.first.locator("input").check()
        assert page.locator("#wealth").evaluate("p=>p.data[0].y.length")==1
        page.locator("#scaleMode").select_option("zero")
        page.locator("#wealth .barlayer .point path").first.click(force=True)
        assert page.locator("#evidence").is_visible()
        page.locator("#clear").click()
        page.locator("#allocation").select_option("Walk-forward")
        assert table.count()==20
        page.locator("#clearSelection").click()
        assert page.locator("#wealth").evaluate("p=>p.data[0].y.length")==0
        assert errors==[] and external==[]
        browser.close()
