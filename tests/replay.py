"""Replays the daily refresh over past sessions, each day seeing only what had been published, and checks the journal.
    python tests/replay.py ontime | late | gap        (about a minute each; writes only to a temporary folder)
    python tests/replay.py pages                       draws every page for days with buys, sells and holdings"""
import os, sys, tempfile
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from shortage import backtest as B, config as C, data as D, hn as HN, live as L

mode = sys.argv[1]; tmp = tempfile.mkdtemp()
L.LIVE, L.J, L.REL = tmp, os.path.join(tmp, "journal"), os.path.join(tmp, "releases.csv"); L.LIVE_FROM = "2026-11-12"; L.robustness = lambda *a: {}
PX, IT, HC = D.prices, D.item_series(), HN.counts(); full = PX(L.UN.tickers()); cal = full["SPY"].dropna().index
LAG = {k: C.LAG[s] for k, _, s, *_ in C.ITEMS}; WB = [k for k, _, s, *_ in C.ITEMS if s == "wb"]; NOV = pd.Period("2026-11", "M")
days = [d for d in cal if pd.Timestamp("2026-11-10") <= d <= pd.Timestamp("2026-12-24")]
if mode == "pages": days = [pd.Timestamp(x) for x in ("2026-04-13", "2026-06-11", "2026-07-02", "2026-08-12", "2026-12-07")]
if mode == "gap": days = [d for d in days if not pd.Timestamp("2026-12-07") <= d <= pd.Timestamp("2026-12-09")]        # the routine did not run


def view(T):
    it = IT.copy()
    for k in it:
        for m in it.index[-9:]:
            due = B.trade_date(m, LAG[k], cal)
            if mode == "late" and k in WB and m == NOV: due = cal[cal.get_loc(due) + 2]                                  # World Bank two sessions late
            if due is None or due > T: it.loc[m, k] = float("nan")
    hn = [x[[B.trade_date(m, C.V2["sent_lag"], cal) is not None and B.trade_date(m, C.V2["sent_lag"], cal) <= T for m in x.index]] for x in HC]
    D.prices = lambda *a, **k: full[full.index <= T]; D.item_series = lambda *a, **k: it; HN.counts = lambda: hn


for T in days:
    view(T); run = f"{(T + pd.Timedelta(days=1)).date()} 04:30 UTC"
    S, d, tr = L.build_state(run=run); S = L.journal(S, d, tr); a = S["asof"]
    note = [f"{o['side']} {o['theme']} on {o['trade']}" for o in S["orders"]] + ([f"LATE {len(S['late'])} feeds"] if S["late"] else []) + ([f"{S['journal']['new_revisions']} REVISIONS"] if S["journal"]["new_revisions"] else [])
    if mode == "pages":
        from shortage import site as W
        W.LIVE, W.BUILD = tmp, os.path.join(tmp, "site", a["market"]); S["robust"] = W.json.load(open(os.path.join(L.ROOT, "live", "state.json")))["robust"]
        W.build(S); W.home_card(S); print(W.signal(S)); print(W.signal(S, True)); print(W.headline(S)); print(os.path.join(tmp, "site", a["market"]))
    print(a["market"], "holds", [p["theme"] for p in S["positions"]], "active", [x["theme"] for x in S["active"]], *note)
print(open(os.path.join(L.J, "revisions.csv")).read()); print(open(os.path.join(L.J, "decisions.csv")).read())
print(pd.read_csv(os.path.join(L.J, "trades.csv"))[["id", "status", "entry", "exit", "days", "ret", "source"]].to_string()); nav = pd.read_csv(os.path.join(L.J, "nav.csv")); print("recorded", round(((1 + nav.strategy / 100).prod() - 1) * 100, 2), "%", nav.source.value_counts().to_dict())
