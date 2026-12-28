"""ShortageSeeker, live: what the rules hold now, what they are waiting for, the backtest to date and the journal.

The strategy is the monthly top-3 rotation of README version 6, unchanged, with two things that only matter live:
  execution   decided on a close, traded at the NEXT close (the refresh runs after the close it uses)
  releases    a monthly figure counts from the first session whose refresh had it (live/releases.csv), so a late
              release neither ends a signal early nor back-dates a trade

    build_state()  -> dict (live/state.json) plus live/daily.csv, trades.csv, monthly.csv
    journal(S)     -> live/journal/*: append-only record, final two business days after the date"""
import json, os
from datetime import datetime, timezone
import numpy as np, pandas as pd
from pandas.tseries.holiday import (AbstractHolidayCalendar, GoodFriday, Holiday, USLaborDay, USMartinLutherKingJr, USMemorialDay,
                                    USPresidentsDay, USThanksgivingDay, nearest_workday, sunday_to_monday)
from . import backtest as B, bottleneck as BN, config as C, universe as UN

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIVE = os.path.join(ROOT, "live"); J = os.path.join(LIVE, "journal")
NAME, SID = "ShortageSeeker", "shortageseeker"
FROZEN = "2026-11-10"          # last change to the rules (git)
LIVE_FROM = "2026-12-28"       # first session after publication
TOP, EVERY, DELAY, LOOK = 3, 21, 2, 126
TECH = ["chips", "memory", "gpu", "Advanced packaging (CoWoS, substrates)", "Leading-edge wafers / foundry", "Optical components",
        "Hard drives / storage", "Semiconductor equipment"]
AI_CHAIN = TECH + ["power_eq", "Electric power / grid connection", "Gas turbines", "Data-centre cooling", "Data-centre space"]
SRC = (("price", "P"), ("news", "N"), ("calls", "C"))
FINAL_LAG = 2                  # business days after which a recorded day is final
r2 = lambda x, n=2: None if x is None or not np.isfinite(x) else round(float(x), n)
D = lambda d: str(pd.Timestamp(d).date())
now = lambda: datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
cum = lambda x: float((1 + x).prod() - 1)


SHORT = {"Eggs, retail price": "eggs", "Cotton, A Index": "cotton", "Coal, Australian": "Australian coal", "Wheat, US HRW": "US wheat", "Iron ore": "iron ore"}


def good(x):
    """'Sugar, world' -> 'world sugar', 'Semiconductor PPI' -> 'semiconductor PPI'"""
    if x in SHORT: return SHORT[x]
    if ", " in x: a, b = x.split(", ", 1); return (b if b[0].isupper() and b != "world" else b.lower()) + " " + a[0].lower() + a[1:]
    return x if x[:2].isupper() else x[0].lower() + x[1:]


# ----------------------------------------------------------------------------- calendar
class NYSE(AbstractHolidayCalendar):
    rules = [Holiday("NewYear", month=1, day=1, observance=sunday_to_monday), USMartinLutherKingJr, USPresidentsDay, GoodFriday, USMemorialDay,
             Holiday("Juneteenth", month=6, day=19, start_date="2022-01-01", observance=nearest_workday),
             Holiday("Independence", month=7, day=4, observance=nearest_workday), USLaborDay, USThanksgivingDay,
             Holiday("Christmas", month=12, day=25, observance=nearest_workday)]


def sessions_after(last, n):
    last = pd.Timestamp(last)
    return pd.bdate_range(last + pd.Timedelta(days=1), periods=n + 12, freq=pd.offsets.CustomBusinessDay(calendar=NYSE()))[:n]


# ----------------------------------------------------------------------------- release log
REL = os.path.join(LIVE, "releases.csv")
RCOL = ["feed", "month", "due", "first_seen", "late", "recorded"]


def releases_load():
    return pd.read_csv(REL, dtype=str, keep_default_na=False) if os.path.exists(REL) else pd.DataFrame(columns=RCOL)


def releases_seen(R):
    out = {}
    for x in R[R.late == "True"].itertuples(): out.setdefault(x.feed, {})[x.month] = pd.Timestamp(x.first_seen)
    return out


def releases_update(R, U, run):
    """Log months seen for the first time. The first run only sets the starting point."""
    cal, T = U["cal"], U["cal"][-1]; last = R.groupby("feed").month.max().to_dict(); rows = []
    feeds = {k: (g.index, C.LAG[U["src"][k][0]]) for k, g in U["up"].items()}
    feeds["news"] = (next(iter(U["news"].values())).index, C.V2["sent_lag"]); feeds["calls"] = (next(iter(U["calls"].values())).index, BN.B["lag"])
    for k, (ix, lag) in feeds.items():
        for m in ix[-1:] if k not in last else [m for m in ix if str(m) > last[k]]:
            due = B.trade_date(m, lag, cal)
            late = k in last and due is not None and T > due
            rows.append(dict(feed=k, month=str(m), due=D(due) if due is not None else "", first_seen=D(T) if k in last else "", late=str(bool(late)), recorded=run[:10]))
    return pd.concat([R, pd.DataFrame(rows, columns=RCOL)], ignore_index=True), [r for r in rows if r["late"] == "True"]


# ----------------------------------------------------------------------------- reasons
def known(U, d, lag):
    m = d.to_period("M")
    for k in range(4):
        t = B.trade_date(m - k - 1, lag, U["cal"])
        if t is not None and t <= d: return m - k - 1


def reasons(U, d, t):
    """Why theme t counts as short on day d, one phrase per source."""
    out = []
    if U["P"].at[d, t] > 0:
        for k, (s, th) in U["src"].items():
            if th != t: continue
            g = U["up"][k]; m = known(U, d, C.LAG[s]); m = m if m in g.index else g.index[-1]
            if g.state[m]:
                lab = next(l for kk, l, *_ in C.ITEMS if kk == k); p = g.price; z = g.z[m]
                nm = good(lab); nm = nm[0].upper() + nm[1:] + ("" if nm.endswith("PI") else " price"); out.append(f"{nm} {p[m] / p.shift(6)[m] - 1:+.0%} in 6 months" + (f" ({z:.1f} standard deviations above its norm)" if pd.notna(z) and z > 0 else ""))
    if U["N"].at[d, t] > 0 and t in U["nar"]:
        n = U["nar"][t]; m = known(U, d, C.V2["sent_lag"]); m = m if m in n.index else n.index[-1]
        out.append(f"shortage talk on Hacker News {n.at[m, 'heat_s']:.1f}x its 2-year norm ({int(n.at[m, 'n3_s'])} mentions in 3 months)")
    if U["C"].at[d, t] > 0:
        k = {v: a for a, v in UN.SAME.items()}.get(t, t); h = U["H"].get(k); m = known(U, d, BN.B["lag"])
        if h is not None: m = m if m in h.index else h.index[-1]; out.append(f"{int(h.at[m, 'n_s'])} S&P 500 companies cited a shortage of it on earnings calls, {h.at[m, 'heat_s']:.1f}x the 2-year norm")
    return "; ".join(out)


sources = lambda U, d, t: "+".join(n for n, k in SRC if U[k].at[d, t] > 0)


# ----------------------------------------------------------------------------- trades
def trade_log(U, W, w, mom):
    """One row per unbroken holding of a theme. Signal day = the close that decided it, trade day = the next close."""
    idx, tr, ON = U["idx"], U["tr"].reindex(U["idx"]), U["ON"].reindex(U["idx"]); spy = U["spy"].reindex(idx); n = len(idx); rows = []
    nxt = sessions_after(idx[-1], 1)[0]
    rank = lambda d, t: (int((mom.loc[d, ON.columns[ON.loc[d] > 0]]).rank(ascending=False)[t]), int((ON.loc[d] > 0).sum()))
    for t in W:
        h = (W[t].values > 0).astype(int); st = np.flatnonzero(np.diff(np.r_[0, h]) == 1); en = np.flatnonzero(np.diff(np.r_[h, 0]) == -1)
        for a, b in zip(st, en):
            held = idx[a + 2:b + 3]; out = b < n - 1; closed = b + 2 <= n - 1
            d = idx[a]; rk, of = rank(d, t); ret = cum(tr.loc[held, t]) if len(held) else 0.0; sp = cum(spy[held]) if len(held) else 0.0
            why = "still held"
            if out:
                x = idx[b + 1]
                if ON.at[x, t] == 0: why = "shortage signal ended"
                else: q, o = rank(x, t); why = f"replaced at the re-pick (rank {q} of {o})"
            px = U["px"].loc[:d, [a_ for a_ in U["baskets"][t] if a_ in U["px"]]].iloc[-10:].ffill().iloc[-1].dropna()
            rows.append(dict(id=f"{t}|{D(d)}", theme=U["names"].get(t, t), assets=" ".join(px.index), source=sources(U, d, t), signal=D(d),
                             entry=D(idx[a + 1]) if a + 1 < n else D(nxt), exit_signal=D(idx[b + 1]) if out else "", exit=D(idx[b + 2]) if closed else (D(nxt) if out else ""),
                             status="closed" if closed else ("pending" if a + 1 >= n else ("selling" if out else "open")), days=len(held), ret=round(ret * 100, 2), spy=round(sp * 100, 2),
                             contrib=round(float((w.loc[held, t] * tr.loc[held, t]).sum()) * 100, 3) if len(held) else 0.0,
                             why_bought=f"{reasons(U, d, t)}; 6-month return {mom.at[d, t]:+.0%}, ranked {rk} of {of} active", why_sold=why, key=t))
    return pd.DataFrame(rows).sort_values(["signal", "theme"]).reset_index(drop=True)


# ----------------------------------------------------------------------------- what would trigger
def watch_price(U):
    """For every price series: is it on, and what next month's average has to be to switch it."""
    P = C.PARAMS; rows = []
    for k, lab, s, _, th in C.ITEMS:
        g = U["up"][k]; p = g.price; r = np.log(p / p.shift(P["lookback"])).dropna().iloc[-P["z_window"]:]; on = bool(g.state.iloc[-1])
        need = p.iloc[-5:].mean() if on else max(p.iloc[-P["high_window"]:].max(), p.iloc[-P["lookback"]] * np.exp(r.mean() + P["z_entry"] * r.std()))
        rows.append(dict(item=lab, theme=U["names"].get(th, th), month=str(g.index[-1]), on=on, z=r2(g.z.iloc[-1]), chg6=r2((p.iloc[-1] / p.iloc[-7] - 1) * 100, 1),
                         below_high=r2((p.iloc[-1] / p.iloc[-P["high_window"]:].max() - 1) * 100, 1), need=r2((need / p.iloc[-1] - 1) * 100, 1), feed=k))
    return sorted(rows, key=lambda x: (not x["on"], x["need"]))


def watch_news(U):
    rows = []
    for t, n in U["nar"].items():
        x = n.iloc[-1]; on = bool(U["news"][t].state.iloc[-1]) if t in U["news"] else False
        rows.append(dict(theme=U["names"].get(t, t), month=str(n.index[-1]), on=on, heat=r2(x.heat_s), mentions=int(x.n3_s), glut=r2(x.heat_g)))
    return sorted(rows, key=lambda x: (not x["on"], -x["heat"]))


# ----------------------------------------------------------------------------- statistics
def stat(r, cash):
    p = B.perf(r); x = r - cash.reindex(r.index); eq = (1 + r).cumprod(); dd = eq / eq.cummax().clip(lower=1) - 1; dn = np.minimum(r, 0)
    under = (dd < 0).astype(int); run = under.groupby((under == 0).cumsum()).sum().max()
    m = r.groupby(r.index.to_period("M")).apply(cum); y = r.groupby(r.index.year).apply(cum)
    return dict(cagr=r2(p["cagr"] * 100, 1), vol=r2(p["vol"] * 100, 1), sharpe=r2(p["sharpe"]), sharpe_xs=r2(x.mean() / x.std() * 252 ** .5), sortino=r2(r.mean() * 252 / (np.sqrt((dn ** 2).mean()) * 252 ** .5)),
                maxdd=r2(dd.min() * 100, 1), dd_date=D(dd.idxmin()), dd_months=int(round(run / 21)), total=r2(p["total"] * 100, 0), up_years=f"{int((y > 0).sum())}/{len(y)}", worst_year=r2(y.min() * 100, 1), worst_year_date=int(y.idxmin()),
                worst_month=r2(m.min() * 100, 1), worst_month_date=str(m.idxmin()), months_up=r2((m > 0).mean() * 100, 0))


def robustness(U, mom, cash):
    """The same rules with one thing changed, so the headline can be judged against its neighbours."""
    ON, idx = U["ON"], U["idx"]; yr = idx[-1].year; tr = U["tr"].reindex(idx)
    run = lambda A=None, **k: UN.rotate(U, ON if A is None else A, rank=k.pop("rank", (mom if A is None else mom[A.columns])), top=TOP, every=EVERY, **{"delay": DELAY, **k})[0]
    drop = lambda L: ON.drop(columns=[c for c in L if c in ON])
    def row(lab, r, note="", kind=""):
        s = stat(r, cash); return dict(label=lab, kind=kind, note=note, ytd=r2(cum(r[r.index.year == yr]) * 100, 1), **{k: s[k] for k in ("cagr", "vol", "sharpe", "sharpe_xs", "maxdd")})
    every_on = ON.reindex(idx).shift(DELAY).fillna(0); wa = every_on.div(every_on.sum(axis=1).replace(0, np.nan), axis=0).fillna(0)
    rnd = pd.DataFrame([{k: row("", UN.rotate(U, ON, top=TOP, every=EVERY, seed=s, delay=DELAY)[0])[k] for k in ("cagr", "vol", "sharpe", "sharpe_xs", "maxdd", "ytd")} for s in range(200)])
    rows = [row(NAME, run(), "as run: decided at the close, traded at the next close", "me"),
            row("Traded at the signal's own close", run(delay=1), "the version in the original research", "exec"),
            row("Traded two closes later", run(delay=3), "", "exec"),
            row("Costs doubled to 20 bp a side", run(cost_bps=20), "", "exec"),
            row("No technology themes", run(drop(TECH)), "chips, memory, AI chips, packaging, foundry, optics, drives, chip equipment", "universe"),
            row("No technology or AI power themes", run(drop(AI_CHAIN)), "also without grid equipment, power producers, turbines, data-centre cooling and space", "universe"),
            row("No earnings-call signals", run(((U["P"] + U["N"]) > 0).astype(float)), "what is running while the call data is dormant", "universe"),
            row("Price signals only", run((U["P"] > 0).astype(float)), "", "universe"),
            dict(label="Three active shortages at random", kind="bench", note="median of 200 draws: what the momentum ranking adds", **{k: r2(rnd[k].median(), 2 if "sharpe" in k else 1) for k in rnd}),
            row("Momentum without the shortage filter", run(pd.DataFrame(1.0, index=ON.index, columns=ON.columns)), "top 3 of all 51 baskets: what the shortage filter adds", "bench"),
            row("All 51 baskets, always held", tr.mean(axis=1), "equal weight, no costs: what choosing the baskets in 2026 adds", "bench"),
            row("S&P 500 (SPY)", U["spy"].reindex(idx), "", "bench")]
    off = pd.DataFrame([{k: row("", run(offset=o))[k] for k in ("cagr", "sharpe", "maxdd", "ytd")} for o in range(EVERY)])
    return dict(rows=rows, offsets=[dict(offset=int(i), **{k: float(v) for k, v in x.items()}) for i, x in off.iterrows()],
                offset_summary={k: dict(min=r2(off[k].min()), median=r2(off[k].median()), max=r2(off[k].max()), ours=r2(off[k][0]), rank=int((off[k] > off[k][0]).sum()) + 1) for k in off},
                random_beaten=r2((rnd.sharpe < rows[0]["sharpe"]).mean() * 100, 0))


def periods(d, inception):
    T = d.index[-1]; q0 = pd.Timestamp(T.year, 3 * ((T.month - 1) // 3) + 1, 1)
    spec = [("Month to date", pd.Timestamp(T.year, T.month, 1)), ("Quarter to date", q0), ("Year to date", pd.Timestamp(T.year, 1, 1)), ("Last 12 months", T - pd.DateOffset(years=1) + pd.Timedelta(days=1)),
            ("Since the rules were fixed", pd.Timestamp(FROZEN) + pd.Timedelta(days=1)), ("Since live signals", pd.Timestamp(LIVE_FROM)), ("Since inception", pd.Timestamp(inception))]
    return [dict(label=l, start=D(a), days=int((d.index >= a).sum()), **{c: r2(cum(d[c][d.index >= a]) * 100) for c in d}) for l, a in spec]


# ----------------------------------------------------------------------------- state
def build_state(problems=(), stale=None, run=None):
    os.makedirs(J, exist_ok=True); run = run or now()
    R = releases_load(); U = UN.build(releases_seen(R)); R, late = releases_update(R, U, run)
    if late: U = UN.build(releases_seen(R))
    idx, ON = U["idx"], U["ON"].reindex(U["idx"]); T = idx[-1]; n = len(idx); cash = U["cash"].reindex(idx)
    mom = U["level"] / U["level"].shift(LOOK) - 1
    W = UN.targets(U, U["ON"], mom, TOP, EVERY); r, w = UN.rotate(U, U["ON"], rank=mom, top=TOP, every=EVERY, delay=DELAY)
    daily = pd.DataFrame({"strategy": r, "spy": U["spy"].reindex(idx), "all_themes": U["tr"].reindex(idx).mean(axis=1)})
    TR = trade_log(U, W, w, mom); nm = lambda t: U["names"].get(t, t)
    fut = sessions_after(T, 45); left = EVERY - (n - 1) % EVERY; repick = fut[left - 1]

    act = ON.columns[ON.loc[T] > 0]; rk = mom.loc[T, act].rank(ascending=False)
    since = lambda t: D(ON.index[np.flatnonzero(ON[t].values == 0)[-1] + 1]) if (ON[t] == 0).any() else D(idx[0])
    active = sorted([dict(theme=nm(t), key=t, source=sources(U, T, t), since=since(t), ret6=r2(mom.at[T, t] * 100, 1), rank=int(rk[t]), held=bool(W.at[T, t] > 0), assets=U["baskets"][t], why=reasons(U, T, t)) for t in act], key=lambda x: x["rank"])
    before = W.iloc[-2] if n > 1 else W.iloc[-1] * 0; last = W.iloc[-1]; o = TR.set_index("id")
    live = TR[TR.status.isin(["open", "selling"])]
    pos = [dict(theme=x.theme, assets=x.assets.split(), source=x.source, weight=r2(100 / TOP, 1), signal=x.signal, entry=x.entry, days=int(x.days), ret=x.ret, spy=x.spy, contrib=x.contrib, action="sell at the next close" if x.status == "selling" else "hold", why=x.why_bought) for x in live.itertuples()]
    orders = [dict(side="BUY", theme=x.theme, assets=x.assets.split(), weight=r2(100 / TOP, 1), trade=x.entry, why=x.why_bought) for x in TR[TR.status == "pending"].itertuples()] + \
             [dict(side="SELL", theme=x.theme, assets=x.assets.split(), weight=r2(100 / TOP, 1), trade=x.exit, why=x.why_sold) for x in TR[TR.status == "selling"].itertuples()]

    # decision log: every close at which the target changed or a re-pick fell due
    dec = []
    for i in range(1, n):
        due = i % EVERY == 0; a, b = set(W.columns[W.iloc[i - 1] > 0]), set(W.columns[W.iloc[i] > 0])
        if idx[i] >= pd.Timestamp(FROZEN) and (due or a != b):
            dec.append(dict(date=D(idx[i]), trade=D(idx[i + 1]) if i + 1 < n else D(fut[0]), kind="scheduled re-pick" if due else ("signal ended" if a - b and not b - a else "new shortage while in cash"),
                            bought=[nm(t) for t in sorted(b - a)], sold=[nm(t) for t in sorted(a - b)], holds=[nm(t) for t in sorted(b)], active=[nm(t) for t in ON.columns[ON.iloc[i] > 0]]))
    wp, wn = watch_price(U), watch_news(U); calls = json.load(open(BN.F.CALLS.replace("call_scores.json", "call_scores_2.json"))); last_call = max(x["date"] for x in calls)
    cs = U["C"]; call_on = cs.columns[(cs.iloc[-1] > 0)]; ended = cs.index[cs.sum(axis=1) > 0]
    dormant = pd.Timestamp(last_call) < T - pd.Timedelta(days=75)
    lastm = lambda ks: min(str(U["up"][k].index[-1]) for k in ks)
    by = lambda s: [k for k, _, x, *_ in C.ITEMS if x == s]
    allday = U["cal"][-60:].union(fut)

    def nextrel(m, lag):                                    # the session on which the month after m takes effect
        x = [d for d in allday if d.to_period("M") == pd.Period(m, "M") + 2]
        return D(x[lag - 1]) + (" (late)" if x[lag - 1] < T else "")
    feeds = [dict(name="Commodity prices (World Bank)", what="24 series, oil to cotton", latest=lastm(by("wb")), next=nextrel(lastm(by("wb")), C.LAG["wb"])),
             dict(name="Palladium (futures)", what="1 series", latest=lastm(by("yahoo")), next=nextrel(lastm(by("yahoo")), C.LAG["yahoo"])),
             dict(name="Uranium, lithium (IMF)", what="2 series", latest=lastm(by("imf")), next=nextrel(lastm(by("imf")), C.LAG["imf"])),
             dict(name="Lumber, used cars, eggs, chips (BLS)", what="4 series", latest=lastm(by("bls")), next=nextrel(lastm(by("bls")), C.LAG["bls"])),
             dict(name="News talk (Hacker News)", what=f"{len(wn)} themes", latest=wn[0]["month"], next=nextrel(wn[0]["month"], C.V2["sent_lag"])),
             dict(name="Earnings calls (S&P 500)", what="35 inputs", latest=last_call, next="when a new edition of the open dataset appears", dormant=bool(dormant)),
             dict(name="Share and futures prices (Yahoo)", what=f"{len(U['px'].columns)} tickers", latest=D(T), next=D(fut[0]))]
    feeds[0]["what"] = f"{len(by('wb'))} series, oil to cotton"; feeds[5]["what"] = f"{len(U['H'])} inputs"
    weekly = (1 + daily).cumprod(); weekly = weekly[(np.arange(n)[::-1] % 5) == 0]
    eq = (1 + r).cumprod(); dd = eq / eq.cummax().clip(lower=1) - 1
    split = pd.Timestamp(C.V2["split"]); tab = []
    for lab, col in ((NAME, "strategy"), ("S&P 500 (SPY)", "spy"), ("All 51 baskets, always held", "all_themes")):
        for era, m in (("2018 to date", slice(None)), ("2018–2022", slice(None, split - pd.Timedelta(days=1))), ("2023 to date", slice(split, None))): tab.append(dict(book=lab, era=era, **stat(daily[col].loc[m], cash)))
    yearly = daily.groupby(daily.index.year).agg(cum); monthly = daily.groupby(daily.index.to_period("M")).agg(cum)
    done = TR[TR.status == "closed"]; big = TR.contrib.sort_values(ascending=False)
    th = TR.groupby("theme").agg(n=("ret", "size"), contrib=("contrib", "sum"), won=("ret", lambda x: (x > 0).mean() * 100)).sort_values("contrib", ascending=False)
    sr = TR.groupby("source").agg(n=("ret", "size"), avg=("ret", "mean"), won=("ret", lambda x: (x > 0).mean() * 100), contrib=("contrib", "sum")).sort_values("contrib", ascending=False)
    S = dict(name=NAME, id=SID,
             asof=dict(market=D(T), generated=run, first_live=LIVE_FROM, frozen=FROZEN, inception=D(idx[0]), next_session=D(fut[0]), last_repick=D(idx[(n - 1) // EVERY * EVERY]), next_repick=D(repick), next_repick_trade=D(sessions_after(repick, 1)[0]), sessions_to_repick=int(left)),
             positions=pos, orders=orders, cash=r2(100 - sum(p["weight"] for p in pos), 1), active=active, active_after=dict(cash=r2((1 - last.sum()) * 100, 1)), decisions=dec,
             watch=dict(price=wp, news=wn), calls=dict(last_call=last_call, dormant=bool(dormant), on=[nm(t) for t in call_on], ended=D(cs.index[cs.index.get_loc(ended[-1]) + 1]) if len(ended) and ended[-1] < T else None,
                        ended_themes=[nm(t) for t in cs.columns[cs.loc[ended[-1]] > 0]] if len(ended) else []),
             calls_only=sum(1 for k in U["baskets"] if k not in U["nar"] and k not in {t for *_, t in C.ITEMS}),
             feeds=feeds, problems=list(problems), stale=stale or {}, late=late,
             performance=dict(periods=periods(daily, D(idx[0])), stats=stat(r, cash), table=tab, drawdown_now=r2(dd.iloc[-1] * 100, 1), invested=r2(w.sum(axis=1).mean() * 100, 0),
                              yearly=[dict(year=int(y), **{c: r2(x[c] * 100, 1) for c in daily}) for y, x in yearly.iterrows()], monthly=[dict(month=str(m), **{c: r2(x[c] * 100, 1) for c in daily}) for m, x in monthly.iterrows()],
                              weekly=[[D(i), *(round(float(v), 4) for v in x)] for i, x in zip(weekly.index, weekly.values)], dd=[[D(i), r2(v * 100, 1)] for i, v in dd[weekly.index].items()],
                              daily_1y=[[D(i), *(r2(float(v) * 100) for v in x)] for i, x in zip(daily.index[-252:], ((1 + daily.iloc[-252:]).cumprod() - 1).values)],
                              corr_spy=r2(daily.strategy.corr(daily.spy))),
             trades=dict(n=len(TR), closed=len(done), won=r2((done.ret > 0).mean() * 100, 0), beat=r2((done.ret > done.spy).mean() * 100, 0), mean=r2(done.ret.mean(), 1), median=r2(done.ret.median(), 1), days=r2(done.days.mean(), 0), best=done.nlargest(1, "ret")[["theme", "entry", "ret"]].to_dict("records")[0], worst=done.nsmallest(1, "ret")[["theme", "entry", "ret"]].to_dict("records")[0],
                         top10=r2(big.head(10).sum() / big.sum() * 100, 0), by_theme=[dict(theme=t, n=int(x.n), contrib=r2(x.contrib, 1), won=r2(x.won, 0)) for t, x in th.iterrows()], by_source=[dict(source=t, n=int(x.n), avg=r2(x.avg, 1), won=r2(x.won, 0), contrib=r2(x.contrib, 1)) for t, x in sr.iterrows()]),
             robust=robustness(U, mom, cash), universe=[dict(theme=nm(k), assets=[a for a in v if a in U["px"] and U["px"][a].notna().any()], tracked=", ".join(l for kk, l, _, _, t in C.ITEMS if t == k), news=k in U["nar"], calls=k in UN.SAME.values() or k in U["H"]) for k, v in U["baskets"].items()])
    R.to_csv(REL, index=False); daily.round(8).to_csv(os.path.join(LIVE, "daily.csv"), index_label="date"); TR.drop(columns="key").to_csv(os.path.join(LIVE, "trades.csv"), index=False)
    (monthly * 100).round(2).to_csv(os.path.join(LIVE, "monthly.csv"), index_label="month")
    save(S); return S, daily, TR


def save(S): json.dump(S, open(os.path.join(LIVE, "state.json"), "w"), indent=1, default=str)


# ----------------------------------------------------------------------------- journal
NAV = ["date", "strategy", "spy", "all_themes", "holds", "status", "source", "recorded"]
TCOL = ["id", "theme", "assets", "source_signal", "signal", "entry", "why_bought", "status", "exit_signal", "exit", "why_sold", "days", "ret", "spy", "contrib", "source", "first_recorded", "closed_recorded", "note"]
DCOL = ["date", "trade", "kind", "bought", "sold", "holds", "active", "source", "first_recorded"]
VCOL = ["run", "kind", "key", "field", "recorded", "recomputed"]
load = lambda f, c: pd.read_csv(os.path.join(J, f), dtype=str, keep_default_na=False) if os.path.exists(os.path.join(J, f)) else pd.DataFrame(columns=c, dtype=str)


def tag(first, date, run):
    """live = written down by the refresh within four days of the date; backfill = rebuilt when the journal was started."""
    return "backfill" if first or date < LIVE_FROM and first else ("live" if (pd.Timestamp(run[:10]) - pd.Timestamp(date)).days <= 4 else "late")


def journal(S, daily, TR):
    run = S["asof"]["generated"]; T = pd.Timestamp(S["asof"]["market"]); revs = []; start = pd.Timestamp(FROZEN) + pd.Timedelta(days=1)
    os.makedirs(os.path.join(J, "snapshots"), exist_ok=True)
    # daily returns
    nav = load("nav.csv", NAV); first = nav.empty; rec = {x["date"]: x for x in nav.to_dict("records")}; cut = T - pd.offsets.BDay(FINAL_LAG)
    for d, x in daily[daily.index >= start].iterrows():
        k = D(d); old = rec.get(k); val = {c: f"{x[c] * 100:.4f}" for c in daily}
        if old and old["status"] == "final":
            if abs(float(old["strategy"]) - x.strategy * 100) > 0.01: revs.append(dict(run=run, kind="nav", key=k, field="strategy", recorded=old["strategy"], recomputed=val["strategy"]))
            continue
        holds = ", ".join(TR[(TR.entry < k) & ((TR.exit >= k) | (TR.exit == ""))].theme)
        rec[k] = dict(date=k, **val, holds=holds or "cash", status="final" if d <= cut else "provisional", source=old["source"] if old else tag(first, k, run), recorded=run[:10])
    nav = pd.DataFrame([rec[k] for k in sorted(rec)], columns=NAV)
    # trades: entry terms frozen when first written, exit terms when first seen closed
    led = load("trades.csv", TCOL); first = led.empty; rec = {x["id"]: x for x in led.to_dict("records")}; seen = set()
    for x in TR[(TR.exit == "") | (TR.exit >= D(start))].itertuples():
        new = dict(id=x.id, theme=x.theme, assets=x.assets, source_signal=x.source, signal=x.signal, entry=x.entry, why_bought=x.why_bought); mark = dict(days=str(x.days), ret=f"{x.ret:.2f}", spy=f"{x.spy:.2f}", contrib=f"{x.contrib:.3f}")
        old = rec.get(x.id); seen.add(x.id)
        if old is None: old = rec[x.id] = {**{c: "" for c in TCOL}, **new, "source": tag(first, x.signal, run), "first_recorded": run[:10]}
        else:
            for c in ("assets", "source_signal", "entry"):
                if old[c] != new[c]: revs.append(dict(run=run, kind="trade", key=x.id, field=c, recorded=old[c], recomputed=new[c]))
        if old["status"] == "closed":
            if old["exit"] != x.exit: revs.append(dict(run=run, kind="trade", key=x.id, field="exit", recorded=old["exit"], recomputed=x.exit or "open"))
            elif abs(float(old["ret"]) - x.ret) > 0.05 and (pd.Timestamp(run[:10]) - pd.Timestamp(old["exit"])).days > 5: revs.append(dict(run=run, kind="trade", key=x.id, field="ret", recorded=old["ret"], recomputed=mark["ret"]))
            elif pd.Timestamp(x.exit) > cut: old.update(mark)
            continue
        old.update(mark, status=x.status, exit_signal=x.exit_signal, exit=x.exit, why_sold=x.why_sold)
        if x.status == "closed": old["closed_recorded"] = run[:10]
    for k, old in rec.items():
        if k not in seen and old["status"] in ("open", "pending", "selling"):
            revs.append(dict(run=run, kind="trade", key=k, field="exists", recorded=old["status"], recomputed="not in model")); old.update(status="withdrawn", note="no longer produced by the model, see revisions.csv")
    led = pd.DataFrame(list(rec.values()), columns=TCOL).sort_values(["signal", "id"])
    # decisions
    dc = load("decisions.csv", DCOL); first = dc.empty; rec = {x["date"]: x for x in dc.to_dict("records")}; fresh = []
    for x in S["decisions"]:
        new = dict(date=x["date"], trade=x["trade"], kind=x["kind"], **{c: "; ".join(x[c]) for c in ("bought", "sold", "holds", "active")}); old = rec.get(x["date"])
        if old is None: rec[x["date"]] = dict(new, source=tag(first, x["date"], run), first_recorded=run[:10]); fresh.append(new)
        else:
            for c in ("bought", "sold", "holds"):
                if old[c] != new[c]: revs.append(dict(run=run, kind="decision", key=x["date"], field=c, recorded=old[c], recomputed=new[c]))
    for k, old in rec.items():
        if k not in {x["date"] for x in S["decisions"]}: revs.append(dict(run=run, kind="decision", key=k, field="exists", recorded=old["kind"], recomputed="not in model"))
    dc = pd.DataFrame([rec[k] for k in sorted(rec)], columns=DCOL)
    # the same disagreement is logged once, not on every run
    rv = load("revisions.csv", VCOL); was = {(x.kind, x.key, x.field, x.recomputed) for x in rv.itertuples()}; revs = [x for x in revs if (x["kind"], x["key"], x["field"], str(x["recomputed"])) not in was]
    if revs: rv = pd.concat([rv, pd.DataFrame(revs, columns=VCOL)], ignore_index=True)
    for f, x in (("nav.csv", nav), ("trades.csv", led), ("decisions.csv", dc), ("revisions.csv", rv)): x.to_csv(os.path.join(J, f), index=False)
    if fresh or not os.listdir(os.path.join(J, "snapshots")):       # the signal board as it stood at every decision
        json.dump(dict(recorded=run, **{k: S[k] for k in ("asof", "positions", "orders", "active", "watch", "calls", "feeds")}), open(os.path.join(J, "snapshots", f"{S['asof']['market']}.json"), "w"), indent=1)
    # the record, not the re-run, is what the performance table shows from the journal's start
    n = nav.set_index(pd.to_datetime(nav.date))[["strategy", "spy", "all_themes"]].astype(float) / 100; d = daily.copy(); d.loc[n.index.intersection(d.index)] = n.loc[n.index.intersection(d.index)]
    S["performance"]["periods"] = periods(d, S["asof"]["inception"]); fin = nav[nav.status == "final"]; lv = nav[nav.date >= LIVE_FROM]
    path = (1 + n).cumprod() - 1
    S["journal"] = dict(start=D(start), days=len(nav), live_days=len(lv), final_through=fin.date.iloc[-1] if len(fin) else None, trades=len(led), revisions=len(rv), new_revisions=len(revs), equity=[[D(i), r2(x.strategy * 100, 2), r2(x.spy * 100, 2)] for i, x in path.iterrows()])
    S["new_decisions"] = [x for x in fresh if x["date"] >= S["asof"]["market"]]
    p = {x["label"]: x["strategy"] for x in S["performance"]["periods"]}
    line = dict(run=run, market=S["asof"]["market"], holds=", ".join(x["theme"] for x in S["positions"]) or "cash", orders="; ".join(f"{o['side']} {o['theme']}" for o in S["orders"]), active=len(S["active"]), mtd=p["Month to date"], ytd=p["Year to date"], since_live=p["Since live signals"], late="; ".join(f"{x['feed']} {x['month']}" for x in S["late"]), problems=len(S["problems"]), revisions=len(revs))
    pd.concat([load("runs.csv", list(line)), pd.DataFrame([line]).astype(str)], ignore_index=True).to_csv(os.path.join(J, "runs.csv"), index=False)
    save(S); return S


if __name__ == "__main__":
    S, daily, TR = build_state(); S = journal(S, daily, TR)
    print(json.dumps({k: S[k] for k in ("asof", "positions", "orders", "active", "cash", "calls", "journal")}, indent=1, default=str)[:3000])
