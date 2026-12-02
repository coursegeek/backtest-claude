"""Exercise the validated panel, exports and date synchronization through file://."""
import csv
import json
import os
from pathlib import Path

import pytest

HERE=Path(__file__).resolve().parents[1]
BUNDLE=HERE/"outputs/explorer"
CHROMIUM=os.environ.get("DASHBOARD_CHROMIUM")
pytestmark=pytest.mark.skipif(not CHROMIUM,reason="Set DASHBOARD_CHROMIUM for offline browser tests")


@pytest.mark.parametrize("width",[1366,390])
def test_offline_attribution(width,tmp_path):
    from playwright.sync_api import sync_playwright,expect
    data=BUNDLE/"attribution/a10"
    summary=json.loads((data/"attribution_summary.json").read_text())
    with (data/"attribution_annual.csv").open() as f:
        annual=next(r for r in csv.DictReader(f) if r["year"]=="2023" and r["variant"]=="SB")
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=CHROMIUM,ignore_default_args=["--disable-dev-shm-usage"])
        page=browser.new_page(viewport={"width":width,"height":900},offline=True,reduced_motion="reduce")
        errors=[];external=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.on("console",lambda m: errors.append(m.text) if m.type=="error" else None)
        page.on("request",lambda r:external.append(r.url) if not r.url.startswith("file:") else None)
        page.goto((HERE/"outputs/dashboard.html").as_uri())
        page.get_by_role("link",name="Skuteczność sygnałów · otwórz w eksploratorze").click()
        expect(page.locator("#signal-effectiveness")).to_have_attribute("open","")
        page.goto((BUNDLE/"index.html").as_uri())
        page.get_by_role("link",name="Skuteczność sygnałów · A10").click()
        panel=page.locator("#signal-effectiveness")
        expect(panel).to_have_attribute("open","")
        page.locator("html[data-ready=true]").wait_for()
        assert panel.locator("#signalTradeoff .point").count()==4
        charts=["signalNav","signalDrawdown","signalRelative","signalShapley"]
        for cid in charts:
            assert page.locator("#"+cid).evaluate("p=>p.data.every(t=>t.x.length===448 && t.y.length===448)")
        p=page.locator("#signalNav")
        full=p.evaluate("p=>p.layout.yaxis.range")
        panel.get_by_role("button",name="Odbicie 2023").click()
        page.locator("html[data-ready=true]").wait_for()
        for cid in [*charts,"nav"]:
            assert page.locator("#"+cid).evaluate("p=>p.layout.xaxis.range")==["2023-01-01","2023-12-31"]
        assert p.evaluate("p=>p.layout.yaxis.range")!=full
        cells=panel.locator("#signalPeriodRows tr").last.locator("td").all_inner_texts()
        actual=[float(v.replace("\xa0","").replace(" ","").replace(",", ".")) for v in cells[1:]]
        assert actual==pytest.approx([float(annual[k]) for k in ("beginning_nav","ending_nav","return_pct",
               "max_drawdown_pct","return_difference_pp","relative_period_pct","drawdown_reduction_pp")],abs=.006)
        for label in ["COVID 2020","Bessa 2022"]:
            panel.get_by_role("button",name=label).click()
            expect(panel.locator("#signalPeriodRows tr")).to_have_count(4)
        p.evaluate("p=>Plotly.relayout(p,{'xaxis.range':['2020-04-04','2020-04-09']})")
        expect(page.locator("#signalPeriodCaption")).to_contain_text("Brak obserwacji")
        page.locator("#resetRange").click()
        expect(page.locator("#signalPeriodCaption")).to_contain_text("448")
        page.locator("html[data-ready=true]").wait_for()
        assert p.evaluate("p=>p.layout.yaxis.range")==full
        plot=page.locator("#signalShapley")
        plot.scroll_into_view_if_needed()
        plot.evaluate("p=>Plotly.Fx.hover(p,[{curveNumber:0,pointNumber:447}])")
        expect(plot.locator(".hoverlayer")).to_contain_text("PLN")
        expect(plot.locator(".hoverlayer")).to_contain_text("2026-07-31")
        plot.locator(".legend .traces").first.click()
        plot.locator(".legend .traces[style*='0.5']").wait_for()
        assert plot.evaluate("p=>p.data[0].visible")=="legendonly"
        page.screenshot(path=str(tmp_path/f"attribution-chart-{width}.png"))
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
        panel.scroll_into_view_if_needed()
        panel.locator("summary").first.scroll_into_view_if_needed()
        page.screenshot(path=str(tmp_path/f"attribution-{width}.png"))
        export=panel.get_by_role("link",name="Tygodnie (CSV)")
        with page.expect_download() as downloading: export.click()
        with Path(downloading.value.path()).open() as f: assert sum(1 for _ in csv.DictReader(f))==448
        for key,source in summary["sources"].items():
            page.goto((BUNDLE/"index.html").as_uri())
            page.get_by_role("link",name="Skuteczność sygnałów · A10").click()
            panel.get_by_role("link",name=key+" · ",exact=False).first.click()
            page.locator("html[data-ready=true]").wait_for()
            assert source["id"] in page.url
            assert page.locator("#signal-effectiveness").count()==int(key=="SB")
        assert not errors and not external
        browser.close()
