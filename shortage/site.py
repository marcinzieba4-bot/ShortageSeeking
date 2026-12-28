"""Pages of ShortageSeeker on zembihf.xyz (Discretionary AI section) and its card on the home page.

    python -m shortage.site            build into build/site/
    python -m shortage.site --deploy   build, back up what is replaced, upload, invalidate, check

Shared files (hub page, registry, home page, signal feed) belong to several strategies. They are read live, only
this strategy's part is changed, and every other entry is checked to be still there before anything is uploaded."""
import html, json, os, re, sys, time
from datetime import datetime, timezone
import pandas as pd
from .live import LIVE, NAME, ROOT, SID, good
from .site_kit import CHART_HELPERS, CSS, FRAME_JS

BUCKET, PREFIX, DIST, HOST = "s3bucketmz", "veerock-site/static/", "E15IJW4438D21G", "https://zembihf.xyz"
BUILD = os.path.join(ROOT, "build", "site"); BASE = f"/discretionary-ai/{SID}"
TABS = [("now", "What is on now"), ("strategy", "Strategy"), ("backtest", "Backtest"), ("trades", "Trades")]
JFILES = ["trades.csv", "decisions.csv", "nav.csv", "revisions.csv", "runs.csv"]
GOLD, BLUE, GREEN, RED = "#9a6f12", "#2a78d6", "#1baf7a", "#dc2626"
ALL = "All 51 baskets"
e = lambda x: html.escape(str(x), quote=True)
cls = lambda x: "" if x is None else ("pos" if x > 0 else ("neg" if x < 0 else ""))
num = lambda x, n=2: "—" if x is None else f"{round(x, n) + 0:.{n}f}".replace("-", "−")
day = lambda s, y=True: pd.Timestamp(s).strftime("%-d %b %Y" if y else "%-d %b")
dow = lambda s: pd.Timestamp(s).strftime("%a %-d %b")
mon = lambda s: pd.Period(s, "M").strftime("%b %Y")
join = lambda L: L[0] if len(L) == 1 else ", ".join(L[:-1]) + " and " + L[-1]


def sg(x, n=1, u="%"):
    if x is None or x != x: return "—"
    s = f"{abs(x):,.{n}f}{u}"; return s if round(abs(x), n) == 0 else ("+" if x > 0 else "−") + s


def shell(title, active, body, data=None, charts=""):
    nav = "".join(f'<a href="{BASE}/{k}/index.html" class="{"on" if k == active else ""}">{e(v)}</a>' for k, v in TABS)
    js = f"<script>window.D={json.dumps(data, separators=(',', ':'))};</script>" if data is not None else ""
    ch = f'<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script><script>{CHART_HELPERS}{charts}</script>' if charts else ""
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)} — ZembiHF</title><meta name="description" content="{NAME}, a Discretionary AI strategy on ZembiHF: {e(title)}.">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&family=Playfair+Display:wght@700&display=swap">
<style>{CSS}</style><script>{FRAME_JS}</script></head><body>
<nav class="topnav"><div class="in"><a class="brand" href="/discretionary-ai/#{SID}/{active}">ZembiHF <span>·</span> {NAME}</a>{nav}<a href="/discretionary-ai/">All strategies</a></div></nav>
<div class="wrap">{body}
<footer class="pg">{NAME} is model output from AI-written research, tracked on paper; it is not investment advice. Past and simulated performance is not indicative of future results.</footer>
</div>{js}{ch}</body></html>"""


legend = lambda items: '<div class="legend">' + "".join(f'<span><i style="background:{c}"></i>{e(t)}</span>' for t, c in items) + "</div>"
tile = lambda k, v, s="", c="", x="": f'<div class="tile"><div class="k">{e(k)}</div><div class="v {c}">{v}</div><div class="s">{s}</div>' + (f'<div class="s muted">{x}</div>' if x else "") + "</div>"
FILTER = "<script>function flt(i,id){var q=i.value.toLowerCase();document.querySelectorAll('#'+id+' tbody tr').forEach(function(r){r.style.display=r.textContent.toLowerCase().indexOf(q)<0?'none':''})}</script>"
SRCNAME = {"price": "price", "news": "news talk", "calls": "earnings calls"}
srcs = lambda s: " + ".join(SRCNAME.get(x, x) for x in s.split("+"))


def table(head, rows, attr=""):
    """head: [(label, css class)], rows: [html <tr>]"""
    return f'<div class="tscroll"{attr}><table><thead><tr>' + "".join(f'<th class="{c}">{h}</th>' for h, c in head) + "</tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>"


# ----------------------------------------------------------------------------- What is on now
def nearest(S, n=3): return [x for x in S["watch"]["price"] if not x["on"]][:n]


def page_now(S):
    A, P, W = S["asof"], S["performance"], S["watch"]; per = {x["label"]: x for x in P["periods"]}; pos, orders, act = S["positions"], S["orders"], S["active"]
    B = []
    for o in orders: B.append(f'<li><b>{o["side"]} {e(o["theme"])}</b> ({e(", ".join(o["assets"]))}), {o["weight"]:.0f}% of capital, at the close on {dow(o["trade"])}. <span class="sub">{e(o["why"])}.</span></li>')
    if not orders: B.append(f'<li><b>No trade at the next close</b> ({dow(A["next_session"])}).</li>')
    keep = [p for p in pos if p["action"] == "hold"]
    if keep: B.append(f'<li><b>Hold {e(join([p["theme"] for p in keep]))}</b>, {keep[0]["weight"]:.0f}% each; {S["active_after"]["cash"]:.0f}% in T-bills after today\'s orders.</li>')
    elif not orders: B.append("<li><b>All money is in T-bills.</b> No theme has a shortage signal on.</li>")
    if not S["positions"] and not act:
        what = [["World Bank commodity prices"], ["palladium"], ["uranium", "lithium"], ["lumber", "used cars", "eggs", "chips"], ["news talk"]]; when = {}
        for w_, f in zip(what, S["feeds"]): when.setdefault(f["next"][:10], []).extend(w_)
        B.append("<li><b>A new signal is bought at once,</b> without waiting for the re-pick, because nothing is held. The next monthly figures count from: " + "; ".join(f"{dow(d)}, {join(v)}" for d, v in sorted(when.items())) + ".</li>")
    B.append(f'<li><b>Next scheduled re-pick:</b> decided at the close on {dow(A["next_repick"])}, traded on {dow(A["next_repick_trade"])} ({A["sessions_to_repick"]} sessions from the last close).</li>')
    if S["calls"]["dormant"]: B.append(f'<li><b>One of three signal sources is dormant.</b> The open earnings-call dataset ends on {day(S["calls"]["last_call"])}, so only price and news can turn a signal on. {S["calls_only"]} of the 51 themes are tracked through calls alone and cannot fire until it returns.</li>')

    def pt(lab, short, extra=""):
        r = per[lab]; none = r["days"] == 0
        return tile(short, "—" if none else sg(r["strategy"]), "starts with the next session" if none else f'S&amp;P 500 {sg(r["spy"])}', "" if none else cls(r["strategy"]), extra or f'from {day(r["start"], False)}')
    inc = per["Since inception"]; st = P["stats"]
    tiles = pt("Month to date", "Month to date") + pt("Quarter to date", "Quarter to date") + pt("Year to date", "Year to date") + pt("Last 12 months", "Last 12 months") + pt("Since the rules were fixed", "Since the rules were fixed", f'rebuilt before {day(A["first_live"], False)}') + pt("Since live signals", "Since live signals") + \
        tile("Backtest since 2018", sg(st["cagr"]), f'a year · S&amp;P 500 {sg(next(x for x in P["table"] if "SPY" in x["book"])["cagr"])}', "pos", f'drawdown now {sg(P["drawdown_now"])}')
    prow = [f'<tr><td><b>{e(p["theme"])}</b></td><td class="l">{e(", ".join(p["assets"]))}</td><td>{p["weight"]:.0f}%</td><td class="l">{e(srcs(p["source"]))}</td><td>{day(p["entry"], False)}</td><td>{p["days"]}</td><td class="{cls(p["ret"])}">{sg(p["ret"])}</td><td class="{cls(p["spy"])}">{sg(p["spy"])}</td><td class="l"><span class="pill {"on" if p["action"] == "hold" else "warn"}">{e(p["action"])}</span></td></tr>' for p in pos]
    ptab = table([("Theme", ""), ("Held through", "l"), ("Weight", ""), ("Signal", "l"), ("Bought", ""), ("Days", ""), ("Return", ""), ("S&amp;P 500", ""), ("Action", "l")], prow) if pos else f'<div class="panel">Nothing held: 100% in T-bills since {day(next((d["trade"] for d in reversed(S["decisions"]) if d["sold"]), A["market"]))}.</div>'
    arow = [f'<tr class="{"hl" if a["held"] else ""}"><td>{a["rank"]}</td><td class="l"><b>{e(a["theme"])}</b></td><td class="l">{e(srcs(a["source"]))}</td><td>{day(a["since"], False)}</td><td class="{cls(a["ret6"])}">{sg(a["ret6"])}</td><td class="w">{e(a["why"])}</td></tr>' for a in act]
    atab = table([("Rank", ""), ("Theme", "l"), ("Source", "l"), ("On since", ""), ("Basket, 6 months", ""), ("Why", "w")], arow) if act else '<div class="panel">None of the 51 themes has a shortage signal on.</div>'
    need = lambda x: (f'below {sg(x["need"])}' if x["on"] else sg(x["need"]))
    wrow = [f'<tr class="{"hl" if x["on"] else ""}"><td><b>{e(x["item"])}</b></td><td class="l">{e(x["theme"])}</td><td>{mon(x["month"])}</td><td class="{cls(x["chg6"])}">{sg(x["chg6"])}</td><td>{num(x["z"], 1)}</td><td>{"at high" if x["below_high"] == 0 else sg(x["below_high"])}</td><td><b>{need(x)}</b></td><td class="l"><span class="pill {"on" if x["on"] else ""}">{"ON" if x["on"] else "off"}</span></td></tr>' for x in W["price"]]
    nrow = [f'<tr class="{"hl" if x["on"] else ""}"><td><b>{e(x["theme"])}</b></td><td>{num(x["heat"])}×</td><td>{x["mentions"]}</td><td>{num(x["glut"])}×</td><td class="l"><span class="pill {"on" if x["on"] else ""}">{"ON" if x["on"] else "off"}</span></td></tr>' for x in W["news"]]
    head_w = [("Series", ""), ("Theme", "l"), ("Latest", ""), ("6 months", ""), ("Std devs", ""), ("vs 24-month high", ""), ("Needed next month", ""), ("Signal", "l")]; head_n = [("Theme", ""), ("Shortage talk vs norm", ""), ("Mentions, 3 months", ""), ("Glut talk vs norm", ""), ("Signal", "l")]
    drow = [f'<tr><td>{day(d["date"])}</td><td>{day(d["trade"], False)}</td><td class="l">{e(d["kind"])}</td><td class="l">{e(", ".join(d["bought"])) or "—"}</td><td class="l">{e(", ".join(d["sold"])) or "—"}</td><td class="l">{e(", ".join(d["holds"])) or "T-bills"}</td></tr>' for d in reversed(S["decisions"])]
    frow = [f'<tr><td><b>{e(f["name"])}</b></td><td class="l">{e(f["what"])}</td><td>{mon(f["latest"]) if len(f["latest"]) == 7 else day(f["latest"])}</td><td class="l">{e(f["next"]) if not re.match(r"[0-9]{4}-", f["next"]) else day(f["next"][:10]) + e(f["next"][10:])}</td><td class="l"><span class="pill {"warn" if f.get("dormant") else "on"}">{"dormant" if f.get("dormant") else "current"}</span></td></tr>' for f in S["feeds"]]
    C = S["calls"]; prob = "".join(f"<li>{e(x)}</li>" for x in S["problems"])
    near = nearest(S)
    body = f"""
<div class="eyebrow">What is on now</div>
<h1>{e(headline(S))}</h1>
<p class="sub">Prices through the close on {day(A["market"])}. Refreshed every morning, Tuesday to Saturday.</p>
<div class="action"><h3>What to do</h3><ul>{"".join(B)}</ul></div>
<div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(136px,1fr))">{tiles}</div>
<div class="panel">{legend([(NAME, GOLD), ("S&P 500 (SPY)", BLUE), (ALL + ", always held", GREEN)])}<div class="chart"><canvas id="c_1y"></canvas></div><p class="note">Total return over the last 12 months, after costs for {NAME}.</p></div>

<h2>Positions</h2>{ptab}
<h2>Shortages detected now</h2><p class="sub">Every theme with a signal on, strongest basket first. Highlighted themes are held or being bought. The top three are chosen again at each re-pick.</p>{atab}

<h2>What would turn a signal on</h2>
<h3>1 · Prices of the scarce goods</h3>
<p class="sub"><b>Needed next month</b> is how much the monthly average has to move from the latest one to switch the signal: up to turn it on (a 24-month high and a rise of 1.5 standard deviations), or down to turn a running one off.{" Closest now: " + join([f'{e(good(x["item"]))} ({sg(x["need"])})' for x in near]) + "." if near else ""}</p>
{table(head_w, wrow[:12])}<details><summary>All {len(wrow)} series</summary>{table(head_w, wrow[12:])}</details>
<h3>2 · News talk</h3>
<p class="sub">Hacker News posts and comments through {mon(W["news"][0]["month"])}. A signal needs at least 2× the 2-year norm and 5 mentions in 3 months.</p>
{table(head_n, nrow[:8])}<details><summary>All {len(nrow)} themes</summary>{table(head_n, nrow[8:])}</details>
<h3>3 · Earnings calls</h3>
<p class="sub">{f'Dormant: the last transcript in the open dataset is dated {day(C["last_call"])}. Its last signals ({e(", ".join(C["ended_themes"]))}) were switched off on {day(C["ended"])} because the data ended, not because those shortages had eased. The refresh looks for a new edition every day.' if C["dormant"] else f'Last transcript {day(C["last_call"])}. On now: {e(", ".join(C["on"])) or "none"}.'}</p>

<h2>Decisions since the rules were fixed</h2>
{table([("Decided", ""), ("Traded", ""), ("Reason", "l"), ("Bought", "l"), ("Sold", "l"), ("Held after", "l")], drow)}
<h2>Data</h2>
{table([("Source", ""), ("Covers", "l"), ("Latest", ""), ("Next counts from", "l"), ("Status", "l")], frow)}
{f'<details><summary>Notes from the last download ({len(S["problems"])})</summary><ul>{prob}</ul></details>' if prob else ""}
<p class="note">Generated {e(A["generated"])}.</p>"""
    charts = f"""var d=D.y;C('c_1y',{{type:'line',data:{{labels:d.map(function(r){{return r[0]}}),datasets:[line('{NAME}',d.map(function(r){{return r[1]}}),'{GOLD}',2.4),line('S&P 500',d.map(function(r){{return r[2]}}),'{BLUE}',1.6),line('{ALL}',d.map(function(r){{return r[3]}}),'{GREEN}',1.6)]}},options:base()}});"""
    return shell(f"{NAME} — What is on now", "now", body, dict(y=P["daily_1y"]), charts)


def headline(S):
    pos = [p["theme"] for p in S["positions"] if p["action"] == "hold"]; buy = [o["theme"] for o in S["orders"] if o["side"] == "BUY"]; sell = [o["theme"] for o in S["orders"] if o["side"] == "SELL"]
    bits = ([f"Buy {join(buy)}"] if buy else []) + ([f"sell {join(sell)}"] if sell else []) + ([f"hold {join(pos)}"] if pos else [])
    t = "; ".join(bits) if bits else "In cash: no shortage signal is on"; return t[0].upper() + t[1:]


# ----------------------------------------------------------------------------- strategy document
def page_strategy(S):
    import markdown
    P, R = S["performance"], S["robust"]; st = P["stats"]; rb = lambda s: next(x for x in R["rows"] if x["label"].startswith(s)); o = R["offset_summary"]; ab = lambda x, n=1: num(x, n) + "%"
    spy, ew = rb("S&P 500"), rb("All 51"); f = rb("Momentum without"); nt = rb("No technology themes"); nc = rb("No earnings-call")
    ordn = lambda n: f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
    uni = ["| Theme | Held through | Price tracked | News | Calls |", "|---|---|---|---|---|"] + [f"| {u['theme']} | {', '.join(u['assets'])} | {u['tracked'] or '—'} | {'yes' if u['news'] else '—'} | {'yes' if u['calls'] else '—'} |" for u in S["universe"]]
    v = dict(cagr=ab(st["cagr"]), vol=ab(st["vol"]), sharpe=num(st["sharpe"]), maxdd=ab(st["maxdd"]), spy_cagr=ab(spy["cagr"]), spy_sharpe=num(spy["sharpe"]), spy_maxdd=ab(spy["maxdd"]), ew_cagr=ab(ew["cagr"]), ew_sharpe=num(ew["sharpe"]),
             off_min=ab(o["cagr"]["min"], 0), off_max=ab(o["cagr"]["max"], 0), off_med=ab(o["cagr"]["median"], 0), off_rank=ordn(o["cagr"]["rank"]), off_dd=ab(o["maxdd"]["min"], 0), top10=ab(S["trades"]["top10"], 0), dd_now=ab(P["drawdown_now"]),
             nofilter_cagr=ab(f["cagr"]), nofilter_maxdd=ab(f["maxdd"]), nofilter_sharpe=num(f["sharpe"]), notech_cagr=ab(nt["cagr"]), notech_sharpe=num(nt["sharpe"]), nocalls_cagr=ab(nc["cagr"]), nocalls_sharpe=num(nc["sharpe"]), nocalls_maxdd=ab(nc["maxdd"]),
             last_call=day(S["calls"]["last_call"]), calls_only=str(S["calls_only"]), calls_ended=day(S["calls"]["ended"]) if S["calls"]["ended"] else "—", universe="\n".join(uni))
    md = open(os.path.join(ROOT, "STRATEGY.md")).read(); miss = set(re.findall(r"\{\{(\w+)\}\}", md)) - set(v); assert not miss, miss
    md = re.sub(r"\{\{(\w+)\}\}", lambda m: v[m[1]], md)
    b = markdown.markdown(md, extensions=["tables", "sane_lists"]).replace("<table>", '<div class="tscroll"><table>').replace("</table>", "</table></div>")
    return shell(f"{NAME} — Strategy", "strategy", '<div class="doc">' + re.sub(r"^<h1>", '<div class="eyebrow">Strategy document</div><h1>', b) + "</div>")


# ----------------------------------------------------------------------------- backtest
def heat(v):
    if v is None: return "<td></td>"
    a = min(abs(v) / 15, 1); return f'<td style="background:rgba({"21,128,61" if v > 0 else "220,38,38"},{0.06 + 0.45 * a:.2f})">{sg(v, 1, "")}</td>'


def page_backtest(S):
    P, R, T = S["performance"], S["robust"], S["trades"]; st = P["stats"]; o = R["offset_summary"]; spy = next(x for x in P["table"] if "SPY" in x["book"]); ew = next(x for x in P["table"] if x["book"].startswith("All 51")); nc = next(x for x in R["rows"] if x["label"].startswith("No earnings")); ex = {x["label"]: x["ytd"] for x in R["rows"]}; yr = S["asof"]["market"][:4]
    tiles = tile("Return a year", sg(st["cagr"]), f'S&amp;P 500 {sg(spy["cagr"])}', "pos") + tile("Volatility", f'{st["vol"]:.1f}%', f'S&amp;P 500 {spy["vol"]:.1f}%') + tile("Sharpe", num(st["sharpe"]), f'{num(st["sharpe_xs"])} over T-bills · S&amp;P 500 {num(spy["sharpe"])}') + \
        tile("Max drawdown", sg(st["maxdd"]), f'{mon(st["dd_date"][:7])} · longest {st["dd_months"]} months', "neg") + tile("Positive years", st["up_years"], f'worst {sg(st["worst_year"])} ({st["worst_year_date"]})') + tile("Months up", f'{st["months_up"]:.0f}%', f'worst {sg(st["worst_month"])} ({mon(st["worst_month_date"])})') + \
        tile("Average invested", f'{P["invested"]:.0f}%', "the rest in T-bills") + tile("Correlation with S&P 500", num(P["corr_spy"]), "daily")
    prow = [f'<tr class="{"hl" if x["book"] == NAME else ""}{" sep" if i % 3 == 0 and i else ""}"><td>{e(x["book"])}</td><td class="l">{x["era"]}</td><td class="{cls(x["cagr"])}">{sg(x["cagr"])}</td><td>{x["vol"]:.1f}%</td><td><b>{num(x["sharpe"])}</b></td><td>{num(x["sortino"])}</td><td class="neg">{sg(x["maxdd"])}</td><td>{x["dd_months"]}</td><td>{x["up_years"]}</td><td class="{cls(x["worst_year"])}">{sg(x["worst_year"])}</td></tr>' for i, x in enumerate(P["table"])]
    yrow = [f'<tr><td>{y["year"]}</td><td class="{cls(y["strategy"])}"><b>{sg(y["strategy"])}</b></td><td class="{cls(y["spy"])}">{sg(y["spy"])}</td><td class="{cls(y["all_themes"])}">{sg(y["all_themes"])}</td></tr>' for y in reversed(P["yearly"])]
    M = {}; [M.setdefault(x["month"][:4], {}).__setitem__(int(x["month"][5:]), x["strategy"]) for x in P["monthly"]]; Y = {str(y["year"]): y["strategy"] for y in P["yearly"]}
    hrow = [f'<tr><td>{y}</td>{"".join(heat(M[y].get(m)) for m in range(1, 13))}<td class="{cls(Y[y])}"><b>{sg(Y[y])}</b></td></tr>' for y in sorted(M, reverse=True)]
    lab = {"me": "", "exec": "Execution", "universe": "Signals and themes", "bench": "Benchmarks"}; last = "me"; rrow = []
    for x in R["rows"]:
        if x["kind"] != last: rrow.append(f'<tr><td colspan="7" class="note" style="padding-top:14px"><b>{lab[x["kind"]]}</b></td></tr>'); last = x["kind"]
        rrow.append(f'<tr class="{"hl" if x["kind"] == "me" else ""}"><td class="w"><b>{e(x["label"])}</b>{f"<br><span class=note>{e(x["note"])}</span>" if x["note"] else ""}</td><td class="{cls(x["cagr"])}">{sg(x["cagr"])}</td><td>{x["vol"]:.1f}%</td><td><b>{num(x["sharpe"])}</b></td><td>{num(x["sharpe_xs"])}</td><td class="neg">{sg(x["maxdd"])}</td><td class="{cls(x["ytd"])}">{sg(x["ytd"])}</td></tr>')
    top = max(abs(x["contrib"]) for x in T["by_theme"]); tr_ = lambda x: f'<tr><td>{e(x["theme"])}</td><td>{x["n"]}</td><td>{x["won"]:.0f}%</td><td class="{cls(x["contrib"])}">{sg(x["contrib"])}</td><td class="l" style="min-width:150px"><span class="hbar {"n" if x["contrib"] < 0 else ""}" style="width:{abs(x["contrib"]) / top * 140:.0f}px"></span></td></tr>'
    hd = [("Theme", ""), ("Trades", ""), ("Won", ""), ("Contribution", ""), ("", "l")]
    srow = [f'<tr><td>{e(srcs(x["source"]))}</td><td>{x["n"]}</td><td>{x["won"]:.0f}%</td><td class="{cls(x["avg"])}">{sg(x["avg"])}</td><td class="{cls(x["contrib"])}">{sg(x["contrib"])}</td></tr>' for x in T["by_source"]]
    body = f"""
<div class="eyebrow">Backtest</div>
<h1>{NAME}, 2018 – {day(S["asof"]["market"])}</h1>
<p class="sub">Daily returns after 10 basis points a side, traded at the close after each signal. Re-run with every refresh.</p>
<div class="grid">{tiles}</div>
<div class="callout"><b>Read the headline with these in mind</b><ul>
<li><b>The list was drawn up in 2026,</b> with today's knowledge of which industries ran short. Holding all 51 baskets all the time already made {sg(ew["cagr"])} a year. Against that, the rules raised the Sharpe from {num(ew["sharpe"])} to {num(st["sharpe"])}.</li>
<li><b>The start day matters.</b> The same rules started on another of the 21 possible days made {num(o["cagr"]["min"], 0)}% to {num(o["cagr"]["max"], 0)}% a year (median {num(o["cagr"]["median"], 0)}%), with drawdowns down to {sg(o["maxdd"]["min"], 0)}.</li>
<li><b>So does the day of the trade.</b> {yr} to date is {sg(ex["Traded at the signal's own close"], 0)} if each trade is made at the signal's own close, {sg(ex[NAME], 0)} one session later (the version tracked) and {sg(ex["Traded two closes later"], 0)} two sessions later. Over the whole history the three are almost equal.</li>
<li><b>Ten trades of {T["n"]} made {T["top10"]:.0f}% of the gains.</b></li>
<li><b>Today it runs on two sources, not three.</b> Without earnings calls the backtest is {sg(nc["cagr"])} a year, Sharpe {num(nc["sharpe"])}, drawdown {sg(nc["maxdd"])}.</li></ul></div>
<div class="panel">{legend([(NAME, GOLD), ("S&P 500 (SPY)", BLUE), (ALL + ", always held", GREEN)])}<div class="chart"><canvas id="c_eq"></canvas></div><p class="note">Growth of $1 since January 2018, logarithmic scale.</p></div>
<div class="panel"><h3 style="margin-top:0">Drawdown</h3><div class="chart xs"><canvas id="c_dd"></canvas></div><p class="note">{NAME}, % below its previous peak. Now {sg(P["drawdown_now"])}.</p></div>

<h2>By period</h2>{table([("", ""), ("Period", "l"), ("Return / yr", ""), ("Vol", ""), ("Sharpe", ""), ("Sortino", ""), ("Max DD", ""), ("Longest DD (months)", ""), ("Positive years", ""), ("Worst year", "")], prow)}
<h2>Calendar years</h2>
<div class="grid2"><div class="panel">{legend([(NAME, GOLD), ("S&P 500", BLUE)])}<div class="chart sm"><canvas id="c_yr"></canvas></div></div>{table([("Year", ""), (NAME, ""), ("S&amp;P 500", ""), (ALL, "")], yrow)}</div>
<h2>Monthly returns</h2><div class="tscroll"><table class="heat"><thead><tr><th>Year</th>{"".join(f"<th>{m}</th>" for m in "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}<th>Year</th></tr></thead><tbody>{"".join(hrow)}</tbody></table></div>

<h2>How much is the rule, how much is luck</h2>
<p class="sub">The same strategy with one thing changed at a time. It beat {R["random_beaten"]:.0f}% of 200 portfolios that picked three active shortages at random on the same days.</p>
{table([("Version", "w"), ("Return / yr", ""), ("Vol", ""), ("Sharpe", ""), ("Sharpe over T-bills", ""), ("Max DD", ""), (f"{yr} to date", "")], rrow)}
<div class="panel"><h3 style="margin-top:0">Return a year for each of the 21 possible start days</h3><div class="chart xs"><canvas id="c_off"></canvas></div><p class="note">Dark bar: the version tracked here (first session of 2018), {o["cagr"]["rank"]} of 21. The spread is luck, not skill.</p></div>

<h2>Trades</h2>
<div class="grid">{tile("Closed trades", T["closed"], f'{T["won"]:.0f}% made money · {T["beat"]:.0f}% beat the S&amp;P 500') + tile("Average trade", sg(T["mean"]), f'median {sg(T["median"])} · {T["days"]:.0f} days', "pos") + tile("Best", sg(T["best"]["ret"], 0), f'{e(T["best"]["theme"])}, {mon(T["best"]["entry"][:7])}', "pos") + tile("Worst", sg(T["worst"]["ret"], 0), f'{e(T["worst"]["theme"])}, {mon(T["worst"]["entry"][:7])}', "neg")}</div>
<h3>By signal at purchase</h3>{table([("Signal", ""), ("Trades", ""), ("Won", ""), ("Average", ""), ("Contribution", "")], srow)}
<h3>By theme</h3><p class="sub">Contribution: summed daily returns times weight, in % of capital.</p>
{table(hd, [tr_(x) for x in T["by_theme"][:12]])}<details><summary>All {len(T["by_theme"])} themes traded</summary>{table(hd, [tr_(x) for x in T["by_theme"][12:]])}</details>
<p class="note">Every trade with its reason is on the <a href="{BASE}/trades/index.html">Trades</a> tab.</p>"""
    data = dict(w=P["weekly"], dd=P["dd"], y=[[y["year"], y["strategy"], y["spy"]] for y in P["yearly"]], o=[x["cagr"] for x in R["offsets"]])
    charts = f"""
var w=D.w,o=base('');o.plugins.tooltip.callbacks.label=function(c){{return ' '+c.dataset.label+': '+money(c.parsed.y)}};o.scales.y.type='logarithmic';o.scales.y.ticks={{color:TICK,callback:function(v){{return [0.5,1,2,5,10,20,50].indexOf(v)<0?null:'$'+v}}}};
C('c_eq',{{type:'line',data:{{labels:w.map(function(r){{return r[0]}}),datasets:[line('{NAME}',w.map(function(r){{return r[1]}}),'{GOLD}',2.4),line('S&P 500',w.map(function(r){{return r[2]}}),'{BLUE}',1.6),line('{ALL}',w.map(function(r){{return r[3]}}),'{GREEN}',1.6)]}},options:o}});
var q=base();q.scales.y.max=0;C('c_dd',{{type:'line',data:{{labels:D.dd.map(function(r){{return r[0]}}),datasets:[Object.assign(line('Drawdown',D.dd.map(function(r){{return r[1]}}),'{RED}',1.4),{{fill:true,backgroundColor:'rgba(220,38,38,.12)'}})]}},options:q}});
var bar=function(l,d,c){{return{{label:l,data:d,backgroundColor:c,borderRadius:3,categoryPercentage:.75,barPercentage:.92}}}};
C('c_yr',{{type:'bar',data:{{labels:D.y.map(function(r){{return r[0]}}),datasets:[bar('{NAME}',D.y.map(function(r){{return r[1]}}),'{GOLD}'),bar('S&P 500',D.y.map(function(r){{return r[2]}}),'{BLUE}')]}},options:base()}});
var z=base();z.interaction={{mode:'nearest',intersect:true}};z.scales.x.ticks={{color:TICK,autoSkip:false,maxRotation:0,font:{{size:10}}}};z.plugins.tooltip.callbacks.title=function(c){{return 'Clock started on session '+c[0].label}};
C('c_off',{{type:'bar',data:{{labels:D.o.map(function(_,i){{return i+1}}),datasets:[bar('Return a year',D.o,D.o.map(function(_,i){{return i?'#d9c79a':'{GOLD}'}}))]}},options:z}});"""
    return shell(f"{NAME} — Backtest", "backtest", body, data, charts)


# ----------------------------------------------------------------------------- trades
def page_trades(S):
    rd = lambda p: pd.read_csv(os.path.join(LIVE, p), dtype=str, keep_default_na=False)
    T, L, V, N = rd("trades.csv"), rd("journal/trades.csv"), rd("journal/revisions.csv"), rd("journal/nav.csv"); JR = S["journal"]; A = S["asof"]
    st = lambda s: {"open": '<span class="pill on">open</span>', "pending": '<span class="pill gold">buy ordered</span>', "selling": '<span class="pill warn">sell ordered</span>', "withdrawn": '<span class="pill off">withdrawn</span>'}.get(s, "closed")
    f = lambda x, n=1: f'<td class="{cls(float(x))}">{sg(float(x), n)}</td>'
    def row(r, src=None): return f'<tr><td class="t"><b>{e(r.theme)}</b><br><span class="note">{e(r.assets)}</span></td><td>{day(r.entry)}</td><td>{day(r.exit) if r.exit else "—"}</td><td>{r.days}</td>{f(r.ret)}{f(r.spy)}{f(r.contrib)}<td class="l">{st(r.status)}</td><td class="w">{e(r.why_bought)}</td><td class="w" style="min-width:150px">{e(r.why_sold)}</td>' + (f'<td class="l">{src}</td>' if src is not None else "") + "</tr>"
    head = [("Theme", ""), ("Bought", ""), ("Sold", ""), ("Days", ""), ("Return", ""), ("S&amp;P 500", ""), ("Contribution", ""), ("Status", "l"), ("Why bought", "w"), ("Why sold", "w")]
    lab = {"backfill": '<span class="muted">rebuilt</span>', "live": "live", "late": '<span class="muted">late</span>'}
    jr = [row(r, lab.get(r.source, r.source)) for r in L.iloc[::-1].itertuples()]; rec = JR["equity"][-1] if JR["equity"] else [None, None, None]
    rv = ('<p class="note">No revisions: every recorded number still matches the model.</p>' if V.empty else f'<details><summary>Revisions ({len(V)})</summary>' + table([("Run", ""), ("What", "l"), ("Key", "l"), ("Field", "l"), ("Recorded (kept)", "l"), ("Model now", "l")], [f"<tr><td>{e(x.run)}</td><td class=l>{e(x.kind)}</td><td class=l>{e(x.key)}</td><td class=l>{e(x.field)}</td><td class=l>{e(x.recorded)}</td><td class=l>{e(x.recomputed)}</td></tr>" for x in V.iloc[::-1].itertuples()]) + "</details>")
    live = next(x for x in S["performance"]["periods"] if x["label"] == "Since live signals")
    body = f"""
<div class="eyebrow">Trades</div><h1>{NAME} trades</h1>
<h2>Trading journal, since {day(JR["start"])}</h2>
<p class="sub">The record as each refresh saw it. A day becomes final two business days later (final through {day(JR["final_through"]) if JR["final_through"] else "—"}) and is never rewritten; if a later run disagrees, the difference is listed as a revision. Entries before {day(A["first_live"])} were rebuilt from the model when the journal was opened.</p>
<div class="grid">{tile("Since the rules were fixed", sg(rec[1]), f'S&amp;P 500 {sg(rec[2])} · {JR["days"]} sessions', cls(rec[1])) + tile("Since live signals", "—" if not live["days"] else sg(live["strategy"]), f'{live["days"]} sessions, from {day(A["first_live"], False)}', "" if not live["days"] else cls(live["strategy"])) + tile("Trades in the journal", len(L), f'{int((L.status == "closed").sum())} closed') + tile("Revisions", len(V), "model against record")}</div>
<div class="panel">{legend([(NAME, GOLD), ("S&P 500 (SPY)", BLUE)])}<div class="chart" style="height:220px"><canvas id="c_j"></canvas></div><p class="note">Recorded return since {day(JR["start"])}.</p></div>
{table(head + [("Record", "l")], jr) if jr else '<div class="panel">No trade yet.</div>'}
{rv}
<p class="dl">Download the journal: {"".join(f'<a href="{BASE}/data/journal/{x}">{x}</a>' for x in JFILES)}</p>

<h2>Every trade since 2018</h2>
<p class="sub">{len(T)} trades, newest first, re-run with every refresh. A trade is one unbroken holding of a theme, at one third of capital. Contribution is in % of capital.</p>
<p class="dl">Download: <a href="{BASE}/data/trades.csv">Trades (CSV)</a><a href="{BASE}/data/monthly.csv">Monthly returns (CSV)</a><a href="{BASE}/data/daily.csv">Daily returns (CSV)</a><a href="/data/discretionary-ai/{SID}.json">Live state (JSON)</a></p>
<input class="filter" placeholder="Filter, e.g. copper, 2024, news" aria-label="Filter trades" oninput="flt(this,'tall')">
{table(head, [row(r) for r in T.iloc[::-1].itertuples()], ' style="max-height:720px;overflow:auto"').replace("<table>", '<table id="tall">', 1)}{FILTER}"""
    charts = f"""var j=D.j;C('c_j',{{type:'line',data:{{labels:j.map(function(r){{return r[0]}}),datasets:[line('{NAME}',j.map(function(r){{return r[1]}}),'{GOLD}',2.4),line('S&P 500',j.map(function(r){{return r[2]}}),'{BLUE}',1.6)]}},options:base()}});"""
    return shell(f"{NAME} — Trades", "trades", body, dict(j=JR["equity"]), charts)


# ----------------------------------------------------------------------------- shared files: registry, hub, home page, feed
def signal(S, short=False):
    A = S["asof"]; pos = [p["theme"] for p in S["positions"] if p["action"] == "hold"]; near = nearest(S, 1); us = lambda d: pd.Timestamp(d).strftime("%b %-d")
    od = "; ".join(f'{o["side"].lower()} {o["theme"]}' for o in S["orders"])
    if short:
        t = [("hold " + ", ".join(pos)) if pos else "in cash"] + ([f"{od} at the {us(S['orders'][0]['trade'])} close"] if od else []) + ([] if S["active"] else ["no shortage signal on"]) + [f"next re-pick {us(A['next_repick'])}"]
        return " · ".join(t)[0].upper() + " · ".join(t)[1:]
    t = (f"Holding {join(pos)}. " if pos else ("In cash. " if S["orders"] else "In cash: no shortage signal is on. ")) + (f"At the {day(S['orders'][0]['trade'], False)} close: {od}. " if od else "")
    if not S["active"] and near: t += f"Closest price trigger: {good(near[0]['item'])}, {sg(near[0]['need'])} needed next month. "
    return t + f"Next re-pick {day(A['next_repick'])}."


def registry_entry(S):
    P, st = S["performance"], S["performance"]["stats"]; per = {x["label"]: x for x in P["periods"]}; lv = per["Since live signals"]
    return dict(id=SID, name=NAME, group="Equities", eyebrow="Equities · Shortages",
                tagline="Finds goods the world is running short of, from commodity prices, news talk and earnings calls, and owns the producers of the three strongest shortages. Sits in T-bills when nothing is short.",
                assets=["Producer shares & ETFs (51 baskets)", "Soft-commodity futures", "T-bills"], horizon="1–9 months", rebalance="Re-pick every 21 sessions · daily check", status="Paper-tracked", live_since=S["asof"]["first_live"], asof=S["asof"]["market"],
                stats=[dict(label="YTD", value=per["Year to date"]["strategy"], unit="%"), dict(label="Since live signals", value=lv["strategy"], unit="%"), dict(label="Backtest Sharpe", value=st["sharpe"], unit=""), dict(label="Max drawdown", value=st["maxdd"], unit="%")],
                compare=dict(ytd=per["Year to date"]["strategy"], since_live=lv["strategy"], ann=st["cagr"], vol=st["vol"], sharpe=st["sharpe"], maxdd=st["maxdd"]), signal=signal(S), signal_asof=S["asof"]["market"],
                tabs=[dict(id=k, label=v, url=f"{BASE}/{k}/index.html") for k, v in TABS], feed=f"/data/discretionary-ai/{SID}.json", updated=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"))


def upsert_registry(reg, entry):
    L = list(reg.get("strategies", [])); i = next((k for k, x in enumerate(L) if x.get("id") == SID), None)
    if i is None: L.append(entry)
    else: L[i] = entry
    return {**reg, "strategies": L, "updated": entry["updated"]}


def patch_hub(h, reg):
    """The hub's layout belongs to whoever deployed it last: only its embedded copy of the registry is replaced."""
    a = h.index("window.__DAI__="); dec = json.JSONDecoder(); j = a + len("window.__DAI__="); _, n = dec.raw_decode(h[j:])
    h = h[:j] + json.dumps(reg, separators=(",", ":")).replace("</", "<\\/") + h[j + n:]
    links = " · ".join(f'<a class="text-vr-gold" href="{x["tabs"][0]["url"]}">{e(x["name"])}</a>' for x in reg["strategies"])
    return re.sub(r'(<noscript><p class="text-vr-muted">Strategies: ).*?(</p></noscript>)', lambda m: m[1] + links + m[2], h, count=1, flags=re.S)


CARD = "rounded-2xl border border-vr-border bg-vr-card p-7 flex flex-col"
el = lambda tag, props=None, ch=None: (tag, props or {}, ch)


def to_html(n):
    if isinstance(n, str): return n.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    tag, props, ch = n; at = "".join(f' {"class" if k == "className" else k}="{str(v).replace("&", "&amp;").replace(chr(34), "&quot;")}"' for k, v in props.items())
    return f"<{tag}{at}>" + ("" if ch is None else (to_html(ch) if isinstance(ch, str) else "".join(map(to_html, ch)))) + f"</{tag}>"


def to_rsc(n):
    if isinstance(n, str): return n
    tag, props, ch = n; p = dict(props)
    if ch is not None: p["children"] = to_rsc(ch) if isinstance(ch, str) else [to_rsc(c) for c in ch]
    return ["$", tag, None, p]


def home_card(S):
    A, st = S["asof"], S["performance"]["stats"]; per = {x["label"]: x for x in S["performance"]["periods"]}; y = per["Year to date"]["strategy"]; url = f"/discretionary-ai/#{SID}/now"
    return el("div", {"className": CARD}, [
        el("div", {"className": "flex items-start justify-between gap-3 mb-1"}, [
            el("a", {"href": url, "className": "font-serif text-2xl font-bold text-vr-text hover:text-vr-gold transition-colors min-w-0"}, NAME),
            el("span", {"className": "text-vr-faint text-[10px] font-semibold tracking-widest uppercase shrink-0 mt-1"}, "Discretionary AI")]),
        el("div", {"className": "text-vr-faint text-xs uppercase tracking-wide mb-6"}, "Producers of what the world is short of · top 3 shortages"),
        el("div", {"className": "mb-6"}, [
            el("div", {"className": "text-vr-muted text-[10px] font-semibold tracking-widest uppercase mb-2.5"}, "Current signals"),
            el("div", {"className": "flex items-center gap-2.5"}, [
                el("span", {"className": "w-1.5 h-1.5 rounded-full bg-vr-gold shrink-0", "id": f"sd-sigdot-{SID}"}),
                el("span", {"className": "text-vr-muted text-sm", "id": f"sd-sigtext-{SID}"}, f"{signal(S, True)} · as of {pd.Timestamp(A['market']).strftime('%b %-d, %Y')}")])]),
        el("div", {"className": "border-t border-vr-border pt-3 mt-auto"}, [
            el("div", {"className": "text-vr-muted text-[10px] font-semibold tracking-widest uppercase mb-2.5"}, "Model book · year to date"),
            el("div", {"className": "flex items-center justify-between mb-1"}, [
                el("span", {"className": f"font-serif text-2xl font-bold {'text-vr-green' if (y or 0) >= 0 else 'text-vr-red'}", "id": f"sd-pfval-{SID}", "data-sd": "1"}, sg(y)),
                el("span", {"className": "text-sm font-semibold text-vr-faint", "id": f"sd-pfdelta-{SID}"}, A["market"][:4])]),
            el("div", {"className": "text-vr-faint text-xs", "id": f"sd-pfnote-{SID}"}, [
                f"MTD {sg(per['Month to date']['strategy'])} · QTD {sg(per['Quarter to date']['strategy'])} · backtest Sharpe {st['sharpe']:.2f} · max drawdown {sg(st['maxdd'])} · paper · ",
                el("a", {"href": url, "className": "hover:text-vr-gold"}, "full report →")])])])


def _end_html(d, i):
    """index just past the <div> that starts at i"""
    depth = 0
    for m in re.finditer(r"<div\b|</div>", d[i:]):
        depth += 1 if m[0] != "</div>" else -1
        if depth == 0: return i + m.end()
    raise ValueError("unbalanced card")


def _end_rsc(t, i, esc):
    """index just past the JSON array that starts at i; esc: the text sits inside a JS string (index.html)"""
    q, qq = ('\\"', '\\\\\\"') if esc else ('"', '\\"'); depth, ins, k = 0, False, i
    while k < len(t):
        if t.startswith(qq, k): k += len(qq); continue
        if t.startswith(q, k): ins = not ins; k += len(q); continue
        if not ins:
            if t[k] == "[": depth += 1
            elif t[k] == "]":
                depth -= 1
                if depth == 0: return k + 1
        k += 1
    raise ValueError("unbalanced payload card")


def _put(t, starts, end, mine, card, sep):
    """Replace this strategy's card, or add it after the last card of the grid."""
    own = [i for i in starts if mine in t[i:end(t, i)]]
    if own: return t[:own[0]] + card + t[end(t, own[0]):]
    j = end(t, starts[-1]); return t[:j] + sep + card + t[j:]


LEDE = lambda t: re.sub(r"(\w+ systematic strategies)(?: and one paper-tracked Discretionary AI strategy)?, each with", r"\1 and one paper-tracked Discretionary AI strategy, each with", t)


def patch_home(doc, card):
    """index.html holds the cards twice: as HTML and, escaped, in the payload React reads when it takes over."""
    cut = doc.index("self.__next_f.push"); a, b = doc[:cut], doc[cut:]; key = f'<div class="{CARD}"'
    a = _put(a, [m.start() for m in re.finditer(re.escape(key), a)], _end_html, f"sd-pfval-{SID}", to_html(card), "")
    head = f'[\\"$\\",\\"div\\",null,{{\\"className\\":\\"{CARD}\\"'; raw = json.dumps(to_rsc(card), ensure_ascii=False, separators=(",", ":"))
    b = _put(b, [m.start() for m in re.finditer(re.escape(head), b)], lambda t, i: _end_rsc(t, i, True), f"sd-pfval-{SID}", json.dumps(raw, ensure_ascii=False)[1:-1], ",")
    return LEDE(a) + LEDE(b)


def patch_payload(t, card):
    head = f'["$","div",null,{{"className":"{CARD}"'
    return LEDE(_put(t, [m.start() for m in re.finditer(re.escape(head), t)], lambda x, i: _end_rsc(x, i, False), f"sd-pfval-{SID}", json.dumps(to_rsc(card), ensure_ascii=False, separators=(",", ":")), ","))


ids = lambda t: set(re.findall(r'sd-pfval-([\w-]+)', t))


def check_home(old, new, kind):
    """Nothing but this card and the lede may differ, and the payload must still parse."""
    assert ids(new) == ids(old) | {SID}, f"{kind}: cards {ids(new) ^ ids(old)}"
    n = 2 if kind == "index.html" else 1; assert new.count(f"sd-pfval-{SID}") == n, f"{kind}: {new.count(f'sd-pfval-{SID}')} copies"
    txt = "".join(json.loads('"' + m + '"') for m in re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', new, re.S)) if kind == "index.html" else new
    row = next(x for x in txt.split("\n") if f"sd-pfval-{SID}" in x); json.loads(row[row.index(":") + 1:])
    strip = lambda t: LEDE(t); a, b = strip(old), new
    if SID not in old: assert len(b) > len(a), kind
    return True


# ----------------------------------------------------------------------------- build and deploy
def build(S=None):
    S = S or json.load(open(os.path.join(LIVE, "state.json"))); rb = lambda p: open(os.path.join(LIVE, p), "rb").read(); p = BASE.strip("/")
    F = {f"{p}/now/index.html": page_now(S), f"{p}/strategy/index.html": page_strategy(S), f"{p}/backtest/index.html": page_backtest(S), f"{p}/trades/index.html": page_trades(S),
         f"{p}/index.html": f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{NAME} — ZembiHF</title><meta http-equiv="refresh" content="0;url=/discretionary-ai/#{SID}/now"><link rel="canonical" href="/discretionary-ai/#{SID}/now"></head><body><a href="/discretionary-ai/#{SID}/now">{NAME}</a></body></html>'}
    F = {k: v.encode() for k, v in F.items()}
    for f in ("trades.csv", "monthly.csv", "daily.csv", "releases.csv"): F[f"{p}/data/{f}"] = rb(f)
    for f in JFILES: F[f"{p}/data/journal/{f}"] = rb("journal/" + f)
    for f in sorted(os.listdir(os.path.join(LIVE, "journal", "snapshots"))): F[f"{p}/data/journal/snapshots/{f}"] = rb("journal/snapshots/" + f)
    F[f"data/discretionary-ai/{SID}.json"] = rb("state.json")
    for k, v in F.items():
        q = os.path.join(BUILD, k); os.makedirs(os.path.dirname(q), exist_ok=True); open(q, "wb").write(v)
    return S, F


def aws():
    import boto3
    s = boto3.Session(aws_access_key_id=os.environ["AWS_Key"], aws_secret_access_key=os.environ["AWS_Pass"]); return s.client("s3", region_name="eu-north-1"), s.client("cloudfront")


def headers(k):
    page = "public, max-age=60, must-revalidate"
    if k.endswith(".html"): return dict(ContentType="text/html; charset=utf-8", CacheControl=page)
    if k.endswith(".json"): return dict(ContentType="application/json", CacheControl=page)
    if k.endswith(".csv"): return dict(ContentType="text/csv; charset=utf-8", CacheControl="public, max-age=300")
    return dict(ContentType="text/x-component", CacheControl=page)


def shared(S, get):
    """The four shared files with this strategy's part brought up to date."""
    old = {k: get(k).decode() for k in ("data/discretionary-ai/registry.json", "discretionary-ai/index.html", "index.html", "index.txt", "data/strategy_desk.json")}
    was = json.loads(old["data/discretionary-ai/registry.json"]); reg = upsert_registry(was, registry_entry(S)); new = {"data/discretionary-ai/registry.json": json.dumps(reg, indent=1)}
    assert [x for x in reg["strategies"] if x["id"] != SID] == [x for x in was["strategies"] if x["id"] != SID], "registry: another strategy changed"
    new["discretionary-ai/index.html"] = patch_hub(old["discretionary-ai/index.html"], reg); card = home_card(S)
    new["index.html"], new["index.txt"] = patch_home(old["index.html"], card), patch_payload(old["index.txt"], card)
    for k in ("index.html", "index.txt"): check_home(old[k], new[k], k)
    fd = json.loads(old["data/strategy_desk.json"]); fd["strategies"][SID] = dict(status="awaiting", signal=dict(text=signal(S, True), as_of=S["asof"]["market"] + "T21:00:00+00:00")); fd["generated_at"] = datetime.now(timezone.utc).isoformat()
    new["data/strategy_desk.json"] = json.dumps(fd, indent=1); return old, new


def deploy(S, F):
    c, cf = aws(); get = lambda k: c.get_object(Bucket=BUCKET, Key=PREFIX + k)["Body"].read(); stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime())
    def put(k, v, back=True):
        if back:
            try: c.put_object(Bucket=BUCKET, Key=f"{PREFIX}backups/{stamp}-{SID}/{k}", Body=get(k), **headers(k))
            except c.exceptions.NoSuchKey: pass
        c.put_object(Bucket=BUCKET, Key=PREFIX + k, Body=v, **headers(k))
    for k, v in F.items(): put(k, v, back=k.endswith((".html", ".json")) and "snapshots" not in k)
    for k in shared(S, get)[1]:                                 # re-read right before each write: other routines share these
        _, new = shared(S, get); put(k, new[k].encode())
    cf.create_invalidation(DistributionId=DIST, InvalidationBatch=dict(Paths=dict(Quantity=5, Items=["/discretionary-ai/*", "/data/discretionary-ai/*", "/data/strategy_desk.json", "/index.*", "/"]), CallerReference=f"{SID}-{stamp}"))
    print(f"deployed {len(F)} files + 5 shared, backups/{stamp}-{SID}/"); return stamp


def verify(S, wait=240):
    """Reads the public site back until it shows this run."""
    import subprocess
    def web(p): return subprocess.run(["curl", "-sS", "-m", "30", "-L", f"{HOST}{p}?v={int(time.time())}"], capture_output=True).stdout.decode("utf-8", "ignore")
    t0 = time.time(); bad = []
    while time.time() - t0 < wait:
        bad = []
        try:
            if json.loads(web(f"/data/discretionary-ai/{SID}.json"))["asof"]["generated"] != S["asof"]["generated"]: bad.append("live state is an older run")
        except Exception as x: bad.append(f"live state: {str(x)[:60]}")
        for k, _ in TABS:
            if f"<title>{NAME} —" not in web(f"{BASE}/{k}/index.html"): bad.append(f"{k} tab")
        for p in ("/data/discretionary-ai/registry.json", "/discretionary-ai/"):
            if f'"id":"{SID}"' not in web(p).replace('"id": "', '"id":"'): bad.append(f"{p} lacks the strategy")
        if web("/").count(f"sd-pfval-{SID}") != 2: bad.append("home page card")
        if not bad: return []
        time.sleep(15)
    return bad


if __name__ == "__main__":
    S, F = build(); print("built", len(F), "files")
    if "--deploy" in sys.argv: deploy(S, F); print("check:", verify(S) or "ok")
