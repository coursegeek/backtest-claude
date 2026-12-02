"""Plotly figures for the offline, linked time-series views."""
from html import escape

import pandas as pd
import plotly.graph_objects as go

from behavior_data import COMPONENTS, REASONS, SLEEVES

LABEL = {"stocks": "Akcje", "gold": "Złoto", "btc": "BTC", "rf": "RF", "rf_base": "RF bazowy",
         "rf_reserve_stocks": "Rezerwa RF akcji", "rf_reserve_gold": "Rezerwa RF złota",
         "rf_reserve_btc": "Rezerwa RF BTC", "buy": "Kupno", "sell": "Sprzedaż"}
INK, TEAL, ORANGE = "#213a50", "#007669", "#ba5931"
COLORS = dict(zip(COMPONENTS, [INK, "#bb9038", "#ce6947", "#808f98", "#53988c", "#e0c88f", "#e5aa99"]))
# Plotly and the HTML key share the same symbols, colours and initial visibility.
CATEGORIES = {
    "signal_exit": ("Sygnały sprzedaży", "triangle-down", "▼", "#b63c37", True),
    "signal_reentry": ("Sygnały kupna", "triangle-up", "▲", "#187445", True),
    "band_rebalance": ("Rebalancing", "diamond", "◆", "#76549e", True),
    "sell_to_pay": ("Płatności techniczne", "square", "■", "#65717a", False),
    "terminal_liquidation": ("Likwidacja końcowa", "x", "✖", "#23394d", False),
}


def category(reason):
    if reason == "walk_forward_rebalance":
        return ("Zmiana wag walk-forward", "diamond-open", "◇", "#76549e", True)
    return CATEGORIES.get(reason, (reason, "hexagon", "⬢", "#555555", True))


def pl_number(value, decimals=2):
    if pd.isna(value) or value == "":
        return "—"
    return f"{float(value):,.{decimals}f}".replace(",", " ").replace(".", ",")


def label(value):
    return escape(LABEL.get(value, value))


def figure(ytitle, height=350):
    fig = go.Figure()
    fig.update_layout(template="none", height=height, margin=dict(l=76, r=26, t=16, b=62),
                      colorway=[TEAL, ORANGE, INK], font=dict(family="Arial, sans-serif", color=INK, size=12),
                      separators=", ", plot_bgcolor="white", paper_bgcolor="white",
                      legend=dict(orientation="h", yref="container", y=0, x=0, font=dict(size=12)),
                      xaxis=dict(type="date", tickformat="%Y-%m", nticks=6, showgrid=False, automargin=True),
                      yaxis=dict(title=ytitle, gridcolor="#e2e8e8", zeroline=False, automargin=True, fixedrange=True),
                      hoverlabel=dict(align="left"), hovermode="closest", dragmode="zoom")
    return fig


def line(fig, x, y, name, color, hover, dash="solid", **kwargs):
    fig.add_scatter(x=list(x), y=list(y), mode="lines", name=name, line=dict(color=color, dash=dash, width=2),
                    hovertemplate=hover + "<extra></extra>", **kwargs)


def markers(fig, x, y, text, name, symbol, color, **kwargs):
    fig.add_scatter(x=list(x), y=list(y), text=list(text), mode="markers", name=name,
                    marker=dict(symbol=symbol, color=color, size=10, line=dict(width=1, color="white")),
                    hovertemplate="%{text}<extra></extra>", cliponaxis=False, **kwargs)


def trade_text(row):
    text = (f"<b>{label(row.asset)} · {label(row.side)}</b> · {escape(row.reason)} · {row.event_id}"
            f"<br>Wykonanie: {row.execution_week} · {pl_number(row.gross_traded_value)} PLN")
    if pd.notna(row.signal_available_at):
        text += (f"<br>Tydzień potwierdzenia: {row.confirm_week}<br>Dostępne: {row.signal_available_at}"
                 f"<br>Cena sygnałowa: {pl_number(row.signal_price)} · SMA: {pl_number(row.signal_sma)}"
                 f"<br>Progi: {pl_number(row.signal_lower_band)} – {pl_number(row.signal_upper_band)}")
    return text


def trade_markers(fig, reason, x, y, groups, **kwargs):
    _, symbol, _, color, visible = category(reason)
    markers(fig, x, y, ["<br>".join(trade_text(row) for row in rows) for rows in groups],
            REASONS.get(reason, ("", reason))[1], symbol, color, visible=visible, showlegend=False,
            meta={"reason": reason}, **kwargs)


def nav_trades(nav, weekly, events):
    values = weekly.set_index("week_key").nav_end
    mixed = events.groupby("execution_week").reason.nunique().gt(1)
    lanes = sorted(events.loc[events.execution_week.isin(mixed[mixed].index), "reason"].unique())
    if lanes:
        # A separate categorical strip for mixed weeks leaves both date and NAV intact.
        height = 22 * len(lanes)
        fraction = height / (245 + height)
        nav.update_layout(height=350 + height, yaxis=dict(domain=[fraction + .04, 1]),
                          yaxis2=dict(domain=[0, fraction], range=[-.5, len(lanes)-.5],
                                      tickvals=list(range(len(lanes))), ticktext=[category(r)[0] for r in lanes],
                                      fixedrange=True, showgrid=False, zeroline=False, automargin=True))
    for (reason, mixed_week), trades in events.groupby(["reason", events.execution_week.map(mixed)]):
        groups = list(trades.groupby("execution_week"))
        weeks = [week for week, _ in groups]
        y = [lanes.index(reason)] * len(weeks) if mixed_week else values.loc[weeks]
        trade_markers(nav, reason, weeks, y, [g.itertuples() for _, g in groups],
                      yaxis="y2" if mixed_week else "y")


def performance(active, benchmark, events, inception, primary_label="Aktywny"):
    nav, dd = figure("NAV · PLN"), figure("Obsunięcie", 245)
    # Include coincident executions even when the NAV line wins the closest-point hit test.
    nav.update_layout(hovermode="x")
    dd.update_yaxes(tickformat=".0%")
    series = [(active, primary_label, "#a94e22" if primary_label == "Pasywny" else TEAL)]
    if benchmark:
        series.append((benchmark, "Pasywny", "#a94e22"))
    for p, name, color in series:
        dates = p.weekly.week_key.tolist()
        values = p.weekly.nav_end.tolist()
        initial = float(p.summary["weekly_path_start_nav"])
        drawdown = (p.weekly.nav_end / p.weekly.nav_end.cummax().clip(lower=initial) - 1).tolist()
        if inception:
            dates.insert(0, p.summary["inception_date"])
            values.insert(0, initial)
            drawdown.insert(0, 0)
        line(nav, dates, values, name, color, name + " · %{x|%Y-%m-%d}<br>%{y:,.2f} PLN")
        line(dd, dates, drawdown, name, color, name + " · %{x|%Y-%m-%d}<br>%{y:.2%}")
        terminal_hover = f"{name} · {p.terminal['last_week']}<br>Po rozliczeniu: {pl_number(p.terminal['after_tax_terminal_wealth'])} PLN"
        if p is active and events is not None:
            for row in events[events.phase == "terminal"].itertuples():
                terminal_hover += "<br>" + trade_text(row)
        markers(nav, [p.terminal["last_week"]], [p.terminal["after_tax_terminal_wealth"]],
                [terminal_hover], name + " · po rozliczeniu", "star", color)
    if events is not None:
        nav_trades(nav, active.weekly, events)
    return nav, dd


def signal_panel(asset, signals, events, portfolio):
    rows = signals[signals.asset == asset].sort_values("available_at")
    trades = events[events.asset == asset]
    ma = portfolio.summary[f"signal_{asset}_ma"]
    fig = figure("Cena sygnałowa", 405)
    fig.update_layout(yaxis=dict(domain=[.22, 1], type="log" if asset == "btc" else "linear"),
                      yaxis2=dict(domain=[0, .14], range=[-.6, 1.6], tickvals=[0, 1],
                                  ticktext=["Sprzedaż", "Kupno"], fixedrange=True, showgrid=False, zeroline=False))
    info = rows[["week_key", "available_at", "price", "sma", "lower_band", "upper_band"]].values.tolist()
    template = ("Tydzień: %{customdata[0]} · dostępne: %{customdata[1]}<br>Cena sygnałowa: %{customdata[2]:,.2f}"
                "<br>SMA: %{customdata[3]:,.2f} · progi: %{customdata[4]:,.2f} – %{customdata[5]:,.2f}")
    for col, name, color, dash in [
        ("price", "Cena sygnałowa", INK, "solid"), ("sma", "SMA" + ma, TEAL, "solid"),
        ("lower_band", "Dolny próg", "#95855b", "dot"), ("upper_band", "Górny próg", "#95855b", "dash"),
    ]:
        line(fig, rows.available_at, rows[col], name, color, template, dash, customdata=info)
    # Background follows the effective weekly state, including weeks without a trade.
    changes = rows[rows.effective_state != rows.effective_state.shift()]
    ends = [*changes.week_key.iloc[1:], max(rows.week_key.iloc[-1], rows.available_at.iloc[-1])]
    for row, end in zip(changes.itertuples(), ends):
        color = {"RISK_ON": "#e6f4ee", "RISK_OFF": "#fbe8e2"}.get(row.effective_state)
        if color:
            fig.add_shape(type="rect", xref="x", yref="y domain", x0=row.week_key, x1=end, y0=0, y1=1,
                          layer="below", line_width=0, fillcolor=color)
    conf = rows[rows.confirmed_signal]
    hover = []
    for row in conf.itertuples():
        actual = trades[trades.confirm_week == row.week_key]
        hover.append(f"<b>Potwierdzenie · {escape(row.confirmed_state)}</b><br>Tydzień: {row.week_key} · dostępne: {row.available_at}"
                     f"<br>Cena sygnałowa: {pl_number(row.price)} · SMA: {pl_number(row.sma)}"
                     f"<br>Progi: {pl_number(row.lower_band)} – {pl_number(row.upper_band)}"
                     f"<br>Plan: {row.scheduled_execution_week or '—'}<br>" +
                     ("<br>".join(trade_text(t) for t in actual.itertuples()) or "Brak transakcji"))
    markers(fig, conf.available_at, conf.price, hover, "Potwierdzenie", "circle-open", INK)
    for reason, group in trades.groupby("reason", sort=False):
        trade_markers(fig, reason, group.execution_week, group.side.map({"buy": 1, "sell": 0}),
                      ([row] for row in group.itertuples()), yaxis="y2")
    return fig


def composition(portfolio):
    fig = figure("Udział w NAV", 390)
    weekly = portfolio.weekly
    for comp in COMPONENTS:
        if f"exposure_{comp}" not in weekly:
            continue
        fig.add_scatter(x=weekly.week_key.tolist(), y=weekly[f"exposure_{comp}"].tolist(), stackgroup="market",
                        name=label(comp), mode="lines", line=dict(width=.4, color=COLORS[comp]), fillcolor=COLORS[comp],
                        hovertemplate=label(comp) + " · %{x|%Y-%m-%d}<br>%{y:.2%}<extra></extra>")
    for s in SLEEVES:
        line(fig, weekly.week_key, weekly[f"target_{s}"], f"Cel · {label(s)}", COLORS.get(s, "#555"),
             "Cel strategiczny · " + label(s) + "<br>%{y:.2%}", "dash", visible="legendonly")
    fig.update_yaxes(tickformat=".0%", range=[0, 1])
    return fig


def rebalance_chart(rows):
    fig = figure("Odchylenie · p.p.", 250)
    for row in rows.itertuples():
        if row.trigger_source_week:
            line(fig, [row.trigger_source_week, row.week_key], [100 * row.max_deviation] * 2,
                 "Termin", "#afa8b8", "%{x|%Y-%m-%d}", showlegend=False)
    for col, name, symbol, color in [("trigger_source_week", "Tydzień wyzwolenia", "circle-open", INK),
                                     ("week_key", "Wykonanie", "diamond", category("band_rebalance")[3])]:
        markers(fig, rows[col], 100 * rows.max_deviation,
                [f"{name}: {getattr(r, col)}<br>Odchylenie przy korekcie: {pl_number(100*r.max_deviation)} p.p."
                 for r in rows.itertuples()], name, symbol, color)
    return fig


def timeline(events):
    fig = figure("", 290)
    fig.update_yaxes(tickvals=[0, 1, 2], ticktext=["BTC", "Złoto", "Akcje"], range=[-.5, 2.5])
    for reason, rows in events.groupby("reason", sort=False):
        trade_markers(fig, reason, rows.execution_week, rows.asset.map({"stocks": 2, "gold": 1, "btc": 0}),
                      ([row] for row in rows.itertuples()))
    return fig


def relative_performance(active, benchmark):
    nav = active.weekly.set_index("week_key").nav_end
    passive = benchmark.weekly.set_index("week_key").nav_end
    nav, passive = nav.align(passive, join="inner")
    fig = figure("Przewaga NAV · %", 270)
    line(fig, nav.index, 100 * (nav / passive - 1), "Względem pasywnego", TEAL,
         "%{x|%Y-%m-%d}<br>%{y:.2f}%")
    return fig
