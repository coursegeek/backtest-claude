"""Both offline presentations operate on the same saved observations and UI state."""
import json
import os
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
BUNDLE = HERE/"outputs/explorer"
CHROMIUM = os.environ.get("DASHBOARD_CHROMIUM")
pytestmark = pytest.mark.skipif(not CHROMIUM,reason="Set DASHBOARD_CHROMIUM for offline browser tests")


@pytest.mark.parametrize("width",[1366,390])
def test_themes_offline(width,tmp_path):
    from playwright.sync_api import sync_playwright,expect
    catalog=json.loads((BUNDLE/"attribution_availability.json").read_text())
    main={r["curated"]:r for r in catalog["rows"] if r["curated"]}
    rid=main["A10"]["id"]
    model=json.loads((BUNDLE/"attribution/a10/attribution_summary.json").read_text())
    shots=Path(os.environ.get("DASHBOARD_THEME_SCREENSHOTS",tmp_path))
    shots.mkdir(exist_ok=True,parents=True)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=CHROMIUM,ignore_default_args=["--disable-dev-shm-usage"])
        page=browser.new_page(viewport={"width":width,"height":920},offline=True,reduced_motion="reduce")
        errors=[]; external=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.on("console",lambda m: errors.append(m.text) if m.type=="error" else None)
        page.on("request",lambda r:external.append(r.url) if not r.url.startswith("file:") else None)
        page.goto((BUNDLE/"index.html").as_uri())
        theme=page.locator("#theme")
        expect(theme).to_have_value("colorful")
        expect(page.locator("#visibleKpi")).to_have_text("8")
        expect(page.locator("#pagesKpi")).to_have_text("8")
        expect(page.locator("#analysesKpi")).to_have_text("4")
        expect(page.locator("#results .allocation-track").first).to_be_visible()
        orig=page.locator("#scatter").evaluate("p=>p.data[0].customdata")
        for t in ("colorful","classic"):
            theme.select_option(t)
            assert page.evaluate("document.body.scrollWidth <= innerWidth")
            page.screenshot(path=str(shots/f"overview-{t}-{width}.png"))
        page.reload();expect(theme).to_have_value("classic")
        assert orig==page.locator("#scatter").evaluate("p=>p.data[0].customdata")
        page.get_by_role("link",name="Skuteczność sygnałów",exact=True).click()
        expect(theme).to_have_value("classic")
        expect(page.locator("progress").first).to_be_hidden()
        theme.select_option("colorful")
        help_button=page.locator(".column-help")
        help_button.focus()
        expect(page.get_by_role("tooltip")).to_be_visible()
        page.keyboard.press("Escape")
        expect(page.get_by_role("tooltip")).to_be_hidden()
        for key,complete,required,status in (("A10",4,4,"complete"),("A05",1,4,"missing")):
            row=page.locator("#results tr").filter(has=page.locator('a[href="#'+main[key]["id"]+'"]'))
            progress=row.locator("progress")
            assert progress.evaluate("p=>[p.value,p.max,p.parentElement.dataset.status]")==[complete,required,status]
        page.locator("#search").fill("FIXED_A_defensive")
        page.screenshot(path=str(shots/f"availability-colorful-{width}.png"))
        page.locator('#results a[href="#'+rid+'"]').click()
        page.get_by_role("link",name="Otwórz analizę Shapleya").click()
        page.locator("html[data-ready=true]").wait_for()
        expect(theme).to_have_value("colorful")
        panel=page.locator("#signal-effectiveness")
        expect(panel.locator(".outcomes .kpi")).to_have_count(6)
        assert panel.locator(".outcomes .kpi").first.get_attribute("data-tone")=="good"
        assert panel.locator(".outcomes .kpi").nth(4).get_attribute("data-tone")=="caution"
        for select in ["after_tax_cagr","after_tax_max_drawdown","after_tax_sharpe","after_tax_calmar","after_tax_terminal_wealth","operational_cost"]:
            page.locator("#variantMetric").select_option(select)
            expect(page.locator("#variantBars .measure-row")).to_have_count(4)
        page.locator("#variantAxis").select_option("fit")
        expect(page.locator("#variantBars .point")).to_have_count(4)
        page.locator("#impactMetric").select_option("after_tax_cagr")
        assert page.locator("#shapleyBars .measure-row strong").first.get_attribute("title")==str(model["shapley"]["after_tax_cagr"]["stocks"])+" p.p."
        assert page.locator("#shapleyBars .measure-mark").first.evaluate("n=>n.style.backgroundColor")=="rgb(170, 57, 70)"
        page.locator("#heatMetric").select_option("max_drawdown_pct")
        expect(page.locator("#periodHeat td[data-tone=good]")).to_have_count(0)
        expect(page.locator("#periodHeat")).to_contain_text("2026 · niepełny")
        panel.get_by_role("button",name="Odbicie 2023").click()
        page.locator("#heatMetric").select_option("return_difference_pp")
        assert page.locator("#periodHeat tbody tr").first.locator("td").first.inner_text()=="0,00 p.p."
        page.locator("#heatPrecision").check()
        cell=page.locator("#periodHeat tbody tr").first.locator("td").last
        assert cell.inner_text().removeprefix("+")==cell.get_attribute("title")
        page.locator("#heatPrecision").uncheck()
        page.locator("#periodHeat").evaluate("p=>p.scrollIntoView({block:'center'})")
        page.screenshot(path=str(shots/f"periods-colorful-{width}.png"))
        page.locator("#periodView").select_option("plain")
        expect(page.locator("#plainPeriods")).to_be_visible()
        page.locator("#signalNav .legend .traces").first.click()
        page.locator("#signalNav .legend .traces[style*='0.5']").wait_for()
        def plot_state():
            return page.locator("#signalNav").evaluate("p=>[p.layout.xaxis.range,p.data[0].visible,p.data[1].line.color,p.data[1].y[447]]")
        page.locator("#navScale").select_option("log")
        page.locator("html[data-ready=true]").wait_for()
        before=plot_state()
        assert before[0]==["2023-01-01","2023-12-31"] and before[1]=="legendonly"
        assert before[2]=="#407bb9"
        for t in ("classic","colorful"):
            theme.select_option(t)
            page.locator("html[data-ready=true]").wait_for()
            assert page.locator("#nav").evaluate("p=>p._fullLayout.yaxis.type")=="log"
            for chart in ("signalNav","signalShapley","signalDrawdown","signalRelative"):
                assert page.locator("#"+chart).evaluate("""p=>{
                  const box=p.getBoundingClientRect();
                  return [...p.querySelectorAll('.legendtext')].every(e=>{
                    const r=e.getBoundingClientRect();
                    return r.left>=box.left-1 && r.right<=box.right+1 && r.bottom<=box.bottom+1;
                  });
                }"""),chart
            values=plot_state()
            assert values[:2]==before[:2] and values[3]==before[3]
            assert values[2]==("#2164a1" if t=="classic" else "#407bb9")
            panel.evaluate("p=>p.scrollIntoView({block:'start'})")
            assert page.evaluate("document.body.scrollWidth <= innerWidth")
            page.screenshot(path=str(shots/f"attribution-{t}-{width}.png"))
        assert not errors and not external
        browser.close()


def test_theme_without_storage():
    from playwright.sync_api import sync_playwright,expect
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=CHROMIUM,ignore_default_args=["--disable-dev-shm-usage"])
        page=browser.new_page(offline=True)
        page.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw new Error('test')}})")
        page.goto((BUNDLE/"index.html").as_uri())
        page.locator("#theme").select_option("classic")
        page.get_by_role("link",name="Skuteczność sygnałów",exact=True).click()
        expect(page.locator("#theme")).to_have_value("classic")
        page.get_by_role("link",name="Powrót do wszystkich strategii").click()
        expect(page.locator("#theme")).to_have_value("classic")
        browser.close()
