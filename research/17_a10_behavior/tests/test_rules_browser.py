"""Use pointer, keyboard and touch on the actual local explorer."""
import json
import os
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
BUNDLE = HERE / "outputs/explorer"
CHROMIUM = os.environ.get("DASHBOARD_CHROMIUM")
pytestmark = pytest.mark.skipif(not CHROMIUM,reason="Set DASHBOARD_CHROMIUM for offline browser tests")


@pytest.mark.parametrize("width", [1366,390])
def test_rule_previews_filters_and_details(width,tmp_path):
    from playwright.sync_api import sync_playwright, expect
    inventory=json.loads((BUNDLE / "inventory.json").read_text())
    a10=next(r for r in inventory if r["curated"]=="A10")
    partial=next(r for r in inventory if r["detail"]=="partial")
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=CHROMIUM,ignore_default_args=["--disable-dev-shm-usage"])
        page=browser.new_page(viewport={"width":width,"height":900},has_touch=width==390,
                              offline=True,reduced_motion="reduce")
        page.set_default_timeout(8000)
        errors=[]
        page.on("pageerror",lambda e: errors.append(str(e)))
        page.on("console",lambda m: errors.append(m.text) if m.type=="error" else None)
        page.on("request",lambda r: errors.append(r.url) if not r.url.startswith("file:") else None)
        page.goto((BUNDLE/"index.html").as_uri())
        table=page.locator("#results tr[data-id]")
        row=page.locator(f'#results tr[data-id="{a10["id"]}"]')
        name=row.locator(".name a")
        popup=page.get_by_role("tooltip")
        name.scroll_into_view_if_needed()
        name.focus()
        expect(popup).to_contain_text("Akcje 60%")
        assert "sprzedaż 50%" in popup.inner_text() and "Pasmo 15 p.p." in popup.inner_text()
        assert name.get_attribute("aria-describedby")=="rulePreview"
        page.keyboard.press("Escape")
        expect(popup).to_be_hidden()
        if width==390:
            row.get_by_role("button",name="Podgląd reguł").tap()
        else:
            name.hover()
        expect(popup).to_be_visible()
        assert popup.evaluate("""e=>{const r=e.getBoundingClientRect();
            return !e.closest('.tablebox') && r.left>=0 && r.right<=innerWidth && r.top>=0 && r.bottom<=innerHeight
                && e.scrollWidth<=e.clientWidth}""")
        assert row.locator(".subtitle").first.evaluate("e=>e.scrollWidth<=e.clientWidth")
        page.screenshot(path=str(tmp_path/f"rules-preview-{width}.png"))
        page.keyboard.press("Escape")
        page.locator("#subtitles").uncheck()
        expect(row.locator(".subtitle").first).to_be_hidden()
        page.reload()
        expect(page.locator("#subtitles")).not_to_be_checked()
        page.locator("#subtitles").check()

        # Hover an actual comparison point, then follow it to the full rule sheet.
        plot=page.locator("#scatter")
        index=plot.evaluate("(e,id)=>e.data[0].customdata.indexOf(id)",a10["id"])
        point=plot.locator(".scatterlayer .point").nth(index)
        plot.scroll_into_view_if_needed()
        bounds=point.bounding_box()
        page.mouse.move(bounds["x"]+bounds["width"]/2,bounds["y"]+bounds["height"]/2)
        expect(plot.locator(".hoverlayer")).to_contain_text("CAGR netto")
        expect(plot.locator(".hoverlayer")).to_contain_text("SMA 40")
        page.screenshot(path=str(tmp_path/f"rules-chart-{width}.png"))
        point.click(force=True)
        page.locator("#mechanizm summary").click()
        details=page.locator("#ruleDetails")
        expect(details).to_contain_text("SMA × (1 − próg OFF)")
        expect(details).to_contain_text("SMA × (1 + próg ON)")
        expect(details).to_contain_text("niedzielę")
        expect(details).to_contain_text("ułamku 0%")
        assert details.locator("thead th").all_text_contents()==["Parametr","Akcje","Złoto","BTC"]
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
        assert details.locator(".rules-table").evaluate("e=>e.scrollWidth<=e.clientWidth")
        details.locator("table").scroll_into_view_if_needed()
        page.screenshot(path=str(tmp_path/f"rules-detail-{width}.png"))
        page.goto((BUNDLE/partial["page"]).as_uri())
        page.locator("#mechanizm summary").click()
        expect(details).to_contain_text(partial["name"])
        page.get_by_role("link",name="Powrót do wszystkich strategii").click()
        page.locator("#scope").select_option("all")
        page.locator("#search").fill("stocks_ma30_conf1")
        expect(table).to_have_count(3)
        assert [f"±{n}%" in line for n,line in zip([0,2,4],table.locator(".subtitle").all_text_contents())]==[True]*3
        page.get_by_text("Parametry sygnałów",exact=True).click()
        page.locator("#signalAsset").select_option("stocks")
        for key,value in dict(ma="30",threshold_off="0.04",threshold_on="0.04",confirm_off="1",confirm_on="1",
                              delay="1",sell_fraction="1").items():
            page.locator("#filter_"+key).select_option(value)
        expect(table).to_have_count(1)
        table.locator(".name button").focus()
        expect(popup).to_contain_text("±4%")
        page.keyboard.press("Enter")
        expect(details).to_contain_text("indeks źródłowy #3")
        expect(details).to_contain_text("Tylko sygnały")
        page.locator("#signalAsset").select_option("btc")
        expect(table).to_have_count(0)
        page.locator("#clear").click()
        expect(table).to_have_count(len(inventory))
        # All predicates must match a single funded asset and a single documented variant.
        page.locator("#signalAsset").select_option("stocks")
        page.locator("#filter_ma").select_option("30")
        page.locator("#filter_sell_fraction").select_option("1")
        assert page.evaluate("""() => {const matches=signalPredicate();
          const test=profiles=>matches({rules:{profiles}});
          return !test({stocks:[{ma:30,sell_fraction:0},{ma:50,sell_fraction:1}]})
            && !test({stocks:[{ma:30,sell_fraction:0}],btc:[{ma:30,sell_fraction:1}]})
            && test({stocks:[{ma:30,sell_fraction:1}]})}""")
        # A partial record cannot supply a sale mechanism, SMA conditions or RF destination.
        page.evaluate("""() => {
          const rules=structuredClone(byId.get(visibleRows[0].id).rules);
          rules.profiles={stocks:[{sell_fraction:.5}]};renderRules(el("ruleDetails"),rules);
        }""")
        text=details.text_content()
        assert "brak danych" in text and "ułamek dotyczy" not in text and "odkupienie" not in text
        assert "SMA ×" not in text
        assert errors==[]
        browser.close()
