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
SYMBOLS = {"signal_exit": "triangle-down", "signal_reentry": "triangle-up", "band_rebalance": "diamond",
           "sell_to_pay": "square", "terminal_liquidation": "x"}
EVENT_COLORS = {"signal_exit": "#ac4538", "signal_reentry": TEAL, "band_rebalance": "#7766a1",
                "sell_to_pay": "#96682f", "terminal_liquidation": INK}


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
                      legend=dict(orientation="h", y=-.18, x=0, font=dict(size=11)),
                      xaxis=dict(type="date", tickformat="%Y-%m", showgrid=False, automargin=True),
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
    text = (f"<b>{label(row.asset)} · {label(row.side)}</b> · {escape(row.reason)}"
            f"<br>Wykonanie: {row.execution_week} · {pl_number(row.gross_traded_value)} PLN")
    if pd.notna(row.signal_available_at):
        text += (f"<br>Tydzień potwierdzenia: {row.confirm_week} · dostępne: {row.signal_available_at}"
                 f"<br>Cena sygnałowa: {pl_number(row.signal_price)} · SMA: {pl_number(row.signal_sma)}"
                 f"<br>Progi: {pl_number(row.signal_lower_band)} – {pl_number(row.signal_upper_band)}")
    return text


def performance(active, benchmark, events, inception):
    nav, dd = figure("NAV · PLN"), figure("Obsunięcie", 245)
    dd.update_yaxes(tickformat=".0%")
    series = [(active, "Aktywny", TEAL)]
    if benchmark:
        series.append((benchmark, "Pasywny", "#646e87"))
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
        if p is active:
            for row in events[events.phase == "terminal"].itertuples():
                terminal_hover += "<br>" + trade_text(row)
        markers(nav, [p.terminal["last_week"]], [p.terminal["after_tax_terminal_wealth"]],
                [terminal_hover], name + " · po rozliczeniu", "star", color)
    # A single NAV ordinate per week. List every underlying execution in its hover.
    weekly = events[events.phase == "weekly"]
    groups = weekly.groupby("execution_week", sort=True)
    dates = list(groups.groups)
    markers(nav, dates, active.weekly.set_index("week_key").loc[dates, "nav_end"],
            ["<br>".join(trade_text(row) for row in group.itertuples()) for _, group in groups],
            "Transakcje aktywne", "circle", ORANGE)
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
        markers(fig, group.execution_week, group.side.map({"buy": 1, "sell": 0}),
                [trade_text(t) for t in group.itertuples()], REASONS.get(reason, ("", reason))[1],
                SYMBOLS.get(reason, "hexagon"), EVENT_COLORS.get(reason, "#555"), yaxis="y2")
    return fig


def composition(portfolio):
    fig = figure("Udział w NAV", 390)
    weekly = portfolio.weekly
    for comp in COMPONENTS:
        fig.add_scatter(x=weekly.week_key.tolist(), y=weekly[f"exposure_{comp}"].tolist(), stackgroup="market",
                        name=label(comp), mode="lines", line=dict(width=.4, color=COLORS[comp]), fillcolor=COLORS[comp],
                        hovertemplate=label(comp) + " · %{x|%Y-%m-%d}<br>%{y:.2%}<extra></extra>")
    for s in SLEEVES:
        line(fig, weekly.week_key, weekly[f"target_{s}"], f"Cel · {label(s)}", COLORS.get(s, "#555"),
             "Cel strategiczny · " + label(s) + "<br>%{y:.2%}", "dash", visible="legendonly")
    fig.update_yaxes(tickformat=".0%", range=[0, 1.02])
    return fig


def rebalance_chart(rows):
    fig = figure("Odchylenie · p.p.", 250)
    for row in rows.itertuples():
        if row.trigger_source_week:
            line(fig, [row.trigger_source_week, row.week_key], [100 * row.max_deviation] * 2,
                 "Termin", "#afa8b8", "%{x|%Y-%m-%d}", showlegend=False)
    for col, name, symbol, color in [("trigger_source_week", "Tydzień wyzwolenia", "circle-open", INK),
                                     ("week_key", "Wykonanie", "diamond", "#7766a1")]:
        markers(fig, rows[col], 100 * rows.max_deviation,
                [f"{name}: {getattr(r, col)}<br>Odchylenie przy korekcie: {pl_number(100*r.max_deviation)} p.p."
                 for r in rows.itertuples()], name, symbol, color)
    return fig


def timeline(events):
    fig = figure("", 290)
    fig.update_yaxes(tickvals=[0, 1, 2], ticktext=["BTC", "Złoto", "Akcje"], range=[-.5, 2.5])
    for reason, rows in events.groupby("reason", sort=False):
        markers(fig, rows.execution_week, rows.asset.map({"stocks": 2, "gold": 1, "btc": 0}),
                [trade_text(t) for t in rows.itertuples()], REASONS.get(reason, ("", reason))[1],
                SYMBOLS.get(reason, "hexagon"), EVENT_COLORS.get(reason, "#555"))
    return fig
