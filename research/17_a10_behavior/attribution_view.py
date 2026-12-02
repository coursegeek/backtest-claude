"""Polish explorer panel for an already validated attribution set."""
from html import escape

from attribution import SYMBOL
from behavior_charts import figure, line, pl_number

COLORS = {"P":"#71767c","S":"#2164a1","B":"#bf580b","SB":"#16734e","G":"#946f00","SG":"#72488c","GB":"#087681","SGB":"#404163"}
ASSET_NAMES = {"stocks":"Akcje","btc":"BTC","gold":"Złoto"}
METRICS = (
    ("after_tax_cagr","CAGR netto (%)",100), ("after_tax_max_drawdown","Maks. obsunięcie netto (%)",100),
    ("after_tax_sharpe","Sharpe netto",1), ("after_tax_calmar","Calmar netto",1),
    ("final_weekly_nav","Ostatni tygodniowy NAV (PLN)",1), ("after_tax_terminal_wealth","Majątek po rozliczeniu (PLN)",1),
    ("weekly_transactions","Transakcje tygodniowe",1), ("turnover_annualized","Obrót roczny (%)",100),
    ("commissions","Prowizje operacyjne (PLN)",1), ("slippage","Poślizg operacyjny (PLN)",1),
    ("operational_cost","Łączny koszt operacyjny (PLN)",1))
DELTAS = (("cagr_difference_pp","Zmiana CAGR netto (p.p.)"),("drawdown_reduction_pp","Redukcja obsunięcia (p.p.)"),
          ("drawdown_reduction_pct","Redukcja względem obsunięcia P (%)"),("final_nav_difference","Zmiana NAV (PLN)"),
          ("final_nav_difference_pct","Zmiana NAV (%)"),("terminal_wealth_difference","Zmiana majątku po rozliczeniu (PLN)"),
          ("terminal_wealth_difference_pct","Zmiana majątku po rozliczeniu (%)"),("additional_turnover_pp","Zmiana obrotu rocznego (p.p.)"),
          ("additional_operational_cost","Dodatkowe koszty operacyjne (PLN)"))
PERIOD_COLUMNS = ["NAV na początek (PLN)", "NAV na koniec (PLN)", "Zwrot (%)", "Maks. obsunięcie (%)",
                  "Różnica zwrotów (p.p.)", "Przewaga względna (%)", "Redukcja obsunięcia (p.p.)"]


def table(head, rows, body_id=""):
    header = "".join(f'<th scope="col">{escape(h)}</th>' for h in head)
    content = "".join("<tr>"+"".join(f"<td>{escape(str(v))}</td>" for v in row)+"</tr>" for row in rows)
    identifier = f' id="{body_id}"' if body_id else ""
    return f'<div class="tablebox"><table><thead><tr>{header}</tr></thead><tbody{identifier}>{content}</tbody></table></div>'


def attribution_panel(analysis):
    summary, weekly, annual = analysis
    components = summary["components"]
    groups = summary["coalitions"]
    variants = list(groups)
    full = variants[-1]
    names = {k: " + ".join(ASSET_NAMES[a] for a in group) or "Pasywny" for k,group in groups.items()}
    names[full] = "Wszystkie sygnały" if len(components) > 1 else names[full]
    x = [w["week_key"] for w in weekly]
    figures = {}
    sections = []
    for plot_id, heading, unit, field in (
        ("signalNav","Tygodniowy NAV wariantów","PLN","nav"),
        ("signalDrawdown","Obsunięcie od dotychczasowego szczytu NAV","%","drawdown_pct"),
        ("signalRelative","Przewaga NAV względem pasywnego","%","relative_nav_pct"),
        ("signalShapley","Skumulowany wkład w różnicę NAV","PLN","shapley")):
        fig = figure(unit,350)
        if field=="shapley":
            series = [(ASSET_NAMES[a], "shapley_"+a, COLORS[SYMBOL[a]]) for a in components]
            series.append((f"Łącznie ({full} − P)","shapley_total","#283238"))
        else:
            series = [(names[k], k+"_"+field, COLORS[k]) for k in variants]
        for label, column, color in series:
            line(fig,x,[w[column] for w in weekly],label,color,label+" · %{x|%Y-%m-%d}<br>%{y:,.2f} "+unit)
        figures[plot_id] = fig
        sections.append(f'<h3>{heading}</h3><div class="chart" id="{plot_id}"></div>')

    metrics, delta = summary["metrics"], summary["versus_passive"]
    metric_rows = [[label, *[pl_number(metrics[k][field]*factor,0 if field=="weekly_transactions" else 2) for k in variants]]
                   for field,label,factor in METRICS]
    cards = []
    for k in [full, *variants[1:-1]]:
        d = delta[k]
        cards.append(f'<article><h3>{names[k]} · {k}</h3><p>Redukcja obsunięcia <b>{pl_number(d["drawdown_reduction_pp"])} p.p.</b>'
                     f'<br>Zmiana CAGR <b>{pl_number(d["cagr_difference_pp"])} p.p.</b><br>Zmiana majątku po podatku '
                     f'<b>{pl_number(d["terminal_wealth_difference"])} PLN</b><br>Dodatkowy obrót roczny '
                     f'{pl_number(d["additional_turnover_pp"])} p.p.<br>Dodatkowe koszty {pl_number(d["additional_operational_cost"])} PLN</p></article>')
    deltas = [[label,*[pl_number(delta[k][field]) for k in variants[1:]]] for field,label in DELTAS]
    shapley_rows = []
    labels = dict(after_tax_cagr="CAGR netto (p.p.)",after_tax_max_drawdown="Ochrona przed obsunięciem (p.p.)",
                  after_tax_sharpe="Sharpe netto",after_tax_calmar="Calmar netto",
                  after_tax_terminal_wealth="Majątek po rozliczeniu (PLN)",final_weekly_nav="Ostatni tygodniowy NAV (PLN)")
    interactions = [k for k in summary["shapley"]["final_weekly_nav"] if k.startswith("interaction")]
    for field,label in labels.items():
        values = summary["shapley"][field]
        shapley_rows.append([label,*[pl_number(values[k],4 if "PLN" not in label else 2) for k in [*components,"total",*interactions]]])
    annual_rows = [[str(r["year"])+(" · niepełny" if r["partial"] else ""),r["variant"],
                    *[pl_number(r[k]) for k in ("beginning_nav","ending_nav","return_pct","max_drawdown_pct",
                                                "return_difference_pp","relative_period_pct","drawdown_reduction_pp")]] for r in annual]
    links = " · ".join(f'<a href="{source["id"]}.html">{k} · {names[k]}</a>' for k,source in summary["sources"].items())
    base = "../attribution/"+summary["set_id"]+"/attribution_"
    exports = " · ".join(f'<a download href="{base}{file}">{name}</a>' for file,name in
                         (("summary.json","Podsumowanie i źródła (JSON)"),("weekly.csv","Tygodnie (CSV)"),("annual.csv","Lata (CSV)")))
    inactive = ", ".join(ASSET_NAMES[a] for a in summary["inactive_assets"])
    inactive_note = ("Sprzedaż sygnałowa wyłączona (0%): " + inactive + ".") if inactive else ""
    unfunded = ", ".join(ASSET_NAMES[a] for a in summary["unfunded_assets"])
    unfunded_note = "Aktywa bez alokacji: " + unfunded + "." if unfunded else ""
    interaction_note = ""
    if len(components) >= 2:
        interaction_note = "Każdą interakcję dzieli się równo między uczestniczące sygnały."
    if len(components) == 3:
        interaction_note += (" Interakcje par mierzymy przy wyłączonym trzecim sygnale. Interakcję trójstronną "
                             "obliczamy po odjęciu od pełnej różnicy efektów pojedynczych i wszystkich par.")
    html = f'''<details class="panel" id="signal-effectiveness"><summary>Skuteczność sygnałów</summary>
<p>{escape(summary["label"])} · {summary["observations"]} tygodni · {summary["first_week"]} — {summary["last_week"]}.
Porównanie wykorzystuje raportowane metryki netto. Wyniki opisują symulację historyczną. Przyszłe wyniki mogą się różnić.</p>
<p>Portfele źródłowe · {links}</p>
<h3>Wpływ względem portfela pasywnego</h3><div class="cards">{"".join(cards)}</div>
{table(["Cały okres",*[k+" · "+names[k] for k in variants]],metric_rows)}
<p>NAV przedstawia stan po operacjach tygodnia, przed rozliczeniem końcowym. Majątek po podatku uwzględnia końcowe rozliczenie.
Prowizje i poślizg operacyjny obejmują transakcje w fazie tygodniowej.</p>
<details><summary>Różnice względem P</summary>{table(["Miara",*variants[1:]],deltas)}</details>
<h3>Rentowność a ryzyko</h3><div id="signalTradeoff" style="height:310px"></div>
<h3>Atrybucja Shapleya</h3>
<p>Wkład Shapleya to średni przyrost po dodaniu sygnału we wszystkich kolejnościach włączania.
{interaction_note}
Dodatnia wartość ochrony oznacza mniejsze obsunięcie. Wkłady zależą od alokacji, podatków, kosztów i rebalancingu.</p>
{table(["Miara",*[ASSET_NAMES[a] for a in components],f"Suma ({full} − P)",*["Interakcja " + (k.split("_")[-1] if "_" in k else full) for k in interactions]],shapley_rows)}
<p>{inactive_note} {unfunded_note}</p>
<h3>Okresy historyczne</h3><p>Zakres dat i powiększenie wykresów sterują poniższą tabelą.
Zwrot i lokalne obsunięcie rozpoczynają się od NAV otwarcia pierwszego wybranego tygodnia.
Przewaga względna porównuje mnożniki wzrostu od początku wycinka. Stan pozycji i podatków pozostaje ciągły.</p>
<div class="toolbar" id="signalPeriods"></div><p id="signalPeriodCaption" aria-live="polite"></p>
{table(["Wariant",*PERIOD_COLUMNS],[],"signalPeriodRows")}
<details><summary>Podsumowania lat kalendarzowych</summary>{table(["Rok","Wariant",*PERIOD_COLUMNS],annual_rows)}</details>
<p>Obsunięcia na wykresie korzystają ze szczytu od początku symulacji. Wkłady tygodniowe pokazują różnicę NAV narosłą do danej daty.</p>
{"".join(sections)}<p>Eksport danych · {exports}</p></details>'''
    return figures, html
