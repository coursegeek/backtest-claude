"""Optional offline interaction regression. Set DASHBOARD_CHROMIUM to a Chromium executable."""
import csv
import math
import os
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
CHROMIUM = os.environ.get("DASHBOARD_CHROMIUM")
pytestmark = pytest.mark.skipif(not CHROMIUM, reason="Set DASHBOARD_CHROMIUM to run the offline browser checks")


def settled(page):
    page.locator("html[data-ready=true]").wait_for()


def ranges(page):
    settled(page)
    return page.locator("details[open] .chart").evaluate_all(
        "ps => ps.map(p => p._fullLayout.xaxis.range)")


def check_range(page, start, end):
    assert all(r == [start, end] for r in ranges(page))
    assert page.locator("#chartFrom").input_value() == start
    assert page.locator("#chartTo").input_value() == end


def axis(page, chart):
    return page.locator("#" + chart).evaluate("p => p._fullLayout.yaxis.range")


def plot_point(page, chart, trace_name, date):
    plot = page.locator("#" + chart)
    plot.scroll_into_view_if_needed()
    return plot.evaluate("""(p, [name, date]) => {
        const t = p.data.find(t => t.name === name), layout = p._fullLayout;
        const x = layout.xaxis, y = layout[t.yaxis === 'y2' ? 'yaxis2' : 'yaxis'];
        const rect = p.getBoundingClientRect();
        return [rect.left + x._offset + x.d2p(date), rect.top + y._offset + y.d2p(t.y[t.x.indexOf(date)])];
    }""", [trace_name, date])


@pytest.mark.parametrize("width", [1366, 390])
def test_offline_dashboard(width):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=CHROMIUM, ignore_default_args=["--disable-dev-shm-usage"])
        context = browser.new_context(viewport={"width": width, "height": 900}, offline=True,
                                      timezone_id="America/New_York", reduced_motion="reduce")
        page = context.new_page()
        errors, requests = [], []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
        page.on("request", lambda req: requests.append(req.url))
        url = (HERE / "outputs/dashboard.html").as_uri()
        page.goto(url)
        check_range(page, "2017-12-29", "2026-08-02")
        full_y = axis(page, "nav")
        assert page.locator("details.panel[open]").count() == 6
        assert page.locator("#body tr").count() == 32
        assert page.locator("#categories input:checked").count() == 3
        assert page.locator("#historyButtons button").count() == 6

        for n in (1, 3, 5):
            page.locator(f'[data-years="{n}"]').click()
            check_range(page, f"{2026-n}-07-31", "2026-07-31")
        page.locator("#year").select_option("2020")
        check_range(page, "2020-01-01", "2020-12-31")
        page.locator("#history summary").click()
        page.get_by_role("button", name="Rebalancing 2024", exact=True).click()
        check_range(page, "2024-01-01", "2024-04-30")
        assert axis(page, "nav")[1] - axis(page, "nav")[0] < full_y[1] - full_y[0]
        assert axis(page, "composition") == [0, 1]
        assert axis(page, "timeline") == [-.5, 2.5]
        for chart, scale in (("nav", "log"), ("btc", "linear")):
            page.locator("#" + chart + "Scale").select_option(scale)
            check_range(page, "2024-01-01", "2024-04-30")
            assert page.locator("#" + chart).evaluate("p => p._fullLayout.yaxis.type") == scale
        for chart in ["nav", "drawdown", "stocks", "btc"]:
            # Independently collect displayed primary-axis ordinates and validate the padded envelope.
            data = page.locator("#" + chart).evaluate("""p => p.data
                .filter(t => t.visible !== false && t.visible !== 'legendonly' && t.yaxis !== 'y2')
                .flatMap(t => t.y.filter((v,i) => v != null && t.x[i] >= '2024-01-01' && t.x[i] <= '2024-04-30'))""")
            if chart == "nav":
                data = [math.log10(v) for v in data]
            low, high = min(data), max(data)
            bounds = axis(page, chart)
            assert 0 < low - bounds[0] < (high - low)*.15
            assert 0 < bounds[1] - high < (high - low)*.15
        page.locator("#navScale").select_option("linear")
        # With one visible drawdown series, hiding the benchmark must change the fitted range.
        both_dd = axis(page, "drawdown")
        page.locator("#drawdown .legend .traces").filter(has_text="Pasywny").click()
        page.locator("#drawdown .legend .traces[style*='0.5']").wait_for()
        settled(page)
        assert axis(page, "drawdown") != both_dd
        page.locator("#drawdown .legend .traces").filter(has_text="Pasywny").click()
        page.locator("#autoY").uncheck()
        settled(page)
        assert axis(page, "nav") == pytest.approx(full_y)
        page.locator("#autoY").check()

        page.locator("#collapseAll").click()
        assert page.locator("details.panel[open]").count() == 0
        page.get_by_role("button", name="Whipsaw", exact=True).click()
        page.locator("#expandAll").click()
        check_range(page, "2023-10-01", "2023-12-31")
        assert page.locator("details[open] .chart").count() == 8
        assert page.locator(".chart").evaluate_all("ps => ps.every(p => Math.abs(p.clientWidth-p._fullLayout.width)<2)")
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
        # Legend entries must fit inside the chart and clear its horizontal tick labels.
        for plot in page.locator(".chart").all():
            assert plot.evaluate("""p => {
                const box = p.getBoundingClientRect();
                const labels = [...p.querySelectorAll('.legendtext')].map(e => e.getBoundingClientRect());
                const ticks = [...p.querySelectorAll('.xtick text')].map(e => e.getBoundingClientRect());
                return labels.every(r => r.left >= box.left-1 && r.right <= box.right+1 &&
                    r.bottom <= box.bottom+1 && ticks.every(t => t.bottom <= r.top+1));
            }"""), plot.get_attribute("id")

        page.locator('#categories input[value="signal_exit"]').uncheck()
        page.locator('#categories input[value="sell_to_pay"]').check()
        page.locator('#categories input[value="terminal_liquidation"]').check()
        settled(page)
        assert page.locator(".chart").evaluate_all("""ps => ps.every(p => p.data.every(t => {
            const r = t.meta?.reason;
            if (r === 'signal_exit') return t.visible === false;
            if (r === 'sell_to_pay' || r === 'terminal_liquidation') return t.visible === true;
            return true;
        }))""")
        assert page.locator("#nav").evaluate("p => p._fullData.filter(t => t.marker?.symbol==='star' && t.visible).length") == 2
        assert page.locator("#body tr").count() == 32

        page.get_by_role("button", name="Rebalancing 2024", exact=True).click()
        check_range(page, "2024-01-01", "2024-04-30")
        page.mouse.move(*plot_point(page, "nav", "Korekta wag", "2024-02-23"))
        hover = page.locator("#nav .hoverlayer .hovertext", has_text="T0018")
        hover.wait_for()
        assert all(event in hover.text_content() for event in ("T0018", "T0019", "T0020"))
        page.get_by_role("button", name="Whipsaw", exact=True).click()
        check_range(page, "2023-10-01", "2023-12-31")

        # A real hover at a BTC price point must carry Sunday, including to a Friday-only chart.
        shapes = page.locator("#btc").evaluate("p => JSON.stringify([p.layout.shapes,p.layout.annotations])")
        x, y = plot_point(page, "btc", "Cena sygnałowa", "2023-11-12")
        page.mouse.move(x, y)
        page.locator("#nav .shared-cursor:not([hidden]) span", has_text="2023-11-12").wait_for()
        assert page.locator(".shared-cursor:not([hidden])").count() == 8
        assert page.locator(".chart").evaluate_all("""ps => ps.every(p => {
            const x = p._fullLayout.xaxis, mark = p.querySelector('.shared-cursor');
            return Math.abs(parseFloat(mark.style.left) - x._offset - x.d2p('2023-11-12')) < 1;
        })""")
        assert page.locator("#btc").evaluate("p => JSON.stringify([p.layout.shapes,p.layout.annotations])") == shapes
        page.locator("#cursorEnabled").uncheck()
        page.mouse.move(*plot_point(page, "btc", "Cena sygnałowa", "2023-11-12"))
        assert not page.locator(".shared-cursor:visible").count()

        # Drag from inside the price plot. Plotly returns subday endpoints for this gesture.
        plot = page.locator("#btc")
        plot.scroll_into_view_if_needed()
        x, y, w = plot.evaluate("""p => {const a=p._fullLayout.xaxis, r=p.getBoundingClientRect();
            return [r.left+a._offset+.15*a._length, r.top+p._fullLayout.yaxis._offset+48, a._length];}""")
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x + .52*w, y+5, steps=7)
        page.mouse.up()
        windows = ranges(page)
        assert all(r == windows[0] for r in windows)
        assert "2023-10-01" < windows[0][0] < windows[0][1] < "2023-12-31"

        # Table filters and sums use source trades even when chart symbols are switched off.
        page.locator("#kind").select_option("technical")
        assert page.locator("#body tr").count() == 8
        page.locator("#reason").select_option("sell_to_pay")
        page.locator("#asset").select_option("gold")
        page.locator("#side").select_option("sell")
        page.locator("#from").fill("2024-01-01")
        page.locator("#to").fill("2024-01-31")
        assert page.locator("#body tr").count() == 1
        with (HERE / "outputs/transaction_events.csv").open() as stream:
            row = next(r for r in csv.DictReader(stream) if r["event_id"] == "T0016")
        totals = page.locator("#totals span").all_text_contents()
        for text, key in zip(totals, ("gross_traded_value","transaction_cost","slippage")):
            assert float(text.split(": ")[1].removesuffix(" PLN").replace("\xa0","").replace(",",".")) == round(float(row[key]), 2)
        assert row["reason"] in page.locator("#body").inner_text() and row["description"] in page.locator("#body").inner_text()
        page.locator("#body button").click()
        check_range(page, "2023-12-08", "2024-02-02")
        assert page.locator("#body tr.selected button[aria-current=true]").count() == 1
        page.locator("#clearFilters").click()
        page.locator("#kind").select_option("strategy")
        assert page.locator("#body tr").count() == 24
        # One NAV observation, followed by a window with no observations.
        page.locator("#chartFrom").fill("2017-12-28")
        page.locator("#chartTo").fill("2017-12-30")
        page.locator("#applyRange").click()
        check_range(page, "2017-12-28", "2017-12-30")
        assert axis(page, "nav")[0] < 1_000_000 < axis(page, "nav")[1]
        page.locator("#chartFrom").fill("2030-01-01")
        page.locator("#chartTo").fill("2030-01-31")
        page.locator("#applyRange").click()
        check_range(page, "2030-01-01", "2030-01-31")
        assert axis(page, "nav") == pytest.approx(full_y)
        page.locator("#resetRange").click()
        check_range(page, "2017-12-29", "2026-08-02")
        assert axis(page, "nav") == pytest.approx(full_y)
        assert errors == [] and requests == [url]
        browser.close()
