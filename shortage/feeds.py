"""Keeps every input current.  python -m shortage.feeds   (prices, commodity series, news counts, call transcripts)

data.py was written around the db.nomics mirror, whose IMF and BLS copies stopped updating in January and
June 2025. The same series are read here from their publishers: IMF (api.imf.org, PCPS) and BLS (through
FRED). On the months both cover they agree value for value.

Every feed is optional: when a download fails or looks wrong, the cached copy is kept and the failure is
returned, so the caller can report it. A series is never shortened by a refresh."""
import io, json, os, re, subprocess, time, warnings
import numpy as np, pandas as pd
from . import config as C, data as D, filings as F, hn as HN

RAW = D.RAW
SERIES = os.path.join(RAW, "publisher_series.csv")       # month x item, the six IMF / BLS items
PRICES = os.path.join(RAW, "prices_daily.csv")
CALLS2 = F.CALLS.replace("call_scores.json", "call_scores_2.json")
HF_SET = "Rogersurf/earnings-call-transcripts"
WB_PAGE = "https://www.worldbank.org/en/research/commodity-markets"
IMF = {"uranium": "PURAN", "lithium": "PLITH"}
FRED = {"lumber": "PCU3211133211133", "used_cars": "CUUR0000SETA02", "eggs": "APU0000708111", "chips": "PCU334413334413"}


def get(url, timeout=120, tries=3):
    for i in range(tries):
        r = subprocess.run(["curl", "-sS", "--fail", "-L", "-m", str(timeout), url], capture_output=True)
        if r.returncode == 0: return r.stdout
        time.sleep(3 * (i + 1))
    raise RuntimeError(r.stderr.decode()[-160:].strip() or f"curl {r.returncode}")


def _imf(code):
    x = get(f"https://api.imf.org/external/sdmx/2.1/data/IMF.RES,PCPS/G001.{code}.USD.M").decode()
    ob = re.findall(r'TIME_PERIOD="(\d{4})-M(\d{2})" OBS_VALUE="([^"]+)"', x)
    return pd.Series({f"{y}-{m}": float(v) for y, m, v in ob}).sort_index()


def _fred(sid):
    d = pd.read_csv(io.BytesIO(get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}")), na_values=".")
    return pd.Series(d.iloc[:, 1].values, index=d.iloc[:, 0].str[:7]).dropna()


def publisher_series():
    """Uranium, lithium, lumber, used cars, eggs, chips -> publisher_series.csv. Returns a list of problems."""
    bad = []
    have = pd.read_csv(SERIES, index_col=0) if os.path.exists(SERIES) else pd.DataFrame()
    for k, code in {**IMF, **FRED}.items():
        try:
            s = _imf(code) if k in IMF else _fred(code)
            old = have[k].dropna() if k in have else pd.Series(dtype=float)
            if len(s) < 100 or (len(old) and s.index[-1] < old.index[-1]): raise RuntimeError(f"short series ({len(s)} months to {s.index[-1] if len(s) else '-'})")
            m = pd.concat([old.rename("o"), s.rename("n")], axis=1).dropna()
            if len(m) and ((m.n / m.o - 1).abs() > 0.05).mean() > 0.02: raise RuntimeError("history changed, not the same series")
            s = s.combine_first(old)
            have = have.reindex(have.index.union(s.index)); have[k] = s
        except Exception as x:
            bad.append(f"{k}: {str(x)[:120]}")
    have.sort_index().round(6).to_csv(SERIES)
    return bad


def worldbank():
    """Pink Sheet workbook. The link carries the edition year, so it is read from the World Bank's own page."""
    p = os.path.join(RAW, "CMO-Historical-Data-Monthly.xlsx")
    old = D.worldbank() if os.path.exists(p) else None
    urls = []
    try: urls = re.findall(r'https?://[^"\s]*CMO-Historical-Data-Monthly\.xlsx', get(WB_PAGE).decode("utf-8", "ignore"))
    except Exception: pass
    err = "no link"
    for u in dict.fromkeys(urls + [C.WB_URL]):
        try:
            b = get(u); keep = open(p, "rb").read() if old is not None else None
            open(p, "wb").write(b)
            try:
                new = D.worldbank(); assert len(new) >= 700 and (old is None or new.index[-1] >= old.index[-1]), "older than the cached copy"
                assert all(sid in new for _, _, s, sid, _ in C.ITEMS if s == "wb"), "a commodity column is missing"
                return []
            except Exception as x:
                if keep is not None: open(p, "wb").write(keep)
                raise x
        except Exception as x: err = str(x)[:120]
    return [f"World Bank: {err}"]


def palladium():
    """Monthly mean of the front future. The month in progress is written too and dropped when read."""
    import yfinance as yf
    try:
        h = yf.download("PA=F", start="2000-01-01", progress=False, auto_adjust=True)["Close"]
        h = (h.iloc[:, 0] if isinstance(h, pd.DataFrame) else h).dropna(); h.index = pd.to_datetime(h.index).tz_localize(None)
        assert len(h) > 5000
        h.groupby(h.index.to_period("M")).mean().to_csv(os.path.join(RAW, "yahoo_PA_F_monthly.csv")); return []
    except Exception as x: return [f"palladium: {str(x)[:120]}"]


CONTRACTS = {"CC=F": "HKNUZ", "KC=F": "HKNUZ", "SB=F": "HKNV", "CT=F": "HKNVZ"}     # ICE soft commodities


def futures_tail(t, old):
    """Yahoo sometimes loses the history of a continuous contract. Carry the cached series on with the daily
    returns of a listed contract that traded through the gap (expiring at least 45 days from now)."""
    import yfinance as yf
    now = pd.Timestamp.today().normalize(); months = dict(zip("FGHJKMNQUVXZ", range(1, 13)))
    cand = sorted((pd.Timestamp(y, months[c], 1), f"{t[:2]}{c}{y % 100}.NYB") for y in (now.year, now.year + 1) for c in CONTRACTS[t])
    for exp, sym in [x for x in cand if x[0] >= now + pd.Timedelta(days=45)][:3]:
        d = yf.download(sym, start=str(old.index[-1].date() - pd.Timedelta(days=5)), progress=False, auto_adjust=True)["Close"]
        d = (d.iloc[:, 0] if isinstance(d, pd.DataFrame) else d).dropna()
        if not len(d): continue
        d.index = pd.to_datetime(d.index).tz_localize(None)
        if old.index[-1] in d.index: return pd.concat([old, d[d.index > old.index[-1]] / d[old.index[-1]] * old.iloc[-1]]), sym
    return None, None


def prices(tickers):
    """Full re-download of adjusted closes. A ticker that fails, or whose history no longer matches the cached
    one, keeps its cached column. Returns (problems, stale) where stale = {ticker: last date}."""
    import yfinance as yf
    warnings.filterwarnings("ignore")
    old = pd.read_csv(PRICES, index_col=0, parse_dates=True) if os.path.exists(PRICES) else pd.DataFrame()
    old = old.dropna(axis=1, how="all"); new = {}
    for attempt in range(3):
        need = [t for t in tickers if t not in new and (attempt == 0 or t in old)]     # never had data: ask once
        if not need: break
        if attempt: time.sleep(15)
        for i in range(0, len(need), 25):
            ch = need[i:i + 25]
            try: d = yf.download(ch, start=C.PRICE_START, progress=False, auto_adjust=True, threads=4)["Close"]
            except Exception: continue
            if isinstance(d, pd.Series): d = d.to_frame(ch[0])
            d.index = pd.to_datetime(d.index).tz_localize(None)
            for t in d:
                if d[t].notna().sum() > 60: new[t] = d[t].dropna()
            time.sleep(0.5)
    bad, cols = [], {}
    for t in tickers:
        o = old[t].dropna() if t in old else None
        n = new.get(t)
        if n is None:
            if o is not None:
                x, sym = futures_tail(t, o) if t in CONTRACTS else (None, None)
                cols[t] = o if x is None else x
                bad.append(f"{t}: no download, " + (f"cached to {o.index[-1].date()}" if x is None else f"continued with {sym}"))
            continue                                     # delisted before the study began (PCH): never in a basket
        if o is not None and len(o) > 60:
            a = pd.concat([o.pct_change().rename("o"), n.pct_change().rename("n")], axis=1).dropna().iloc[:-1]
            off = ((a.o - a.n).abs() > 0.01).mean()
            if n.index[-1] < o.index[-1] or len(n) < 0.98 * len(o) or off > 0.02:
                cols[t] = o; bad.append(f"{t}: new history differs from the cached one ({off:.1%} of days), cached kept"); continue
        cols[t] = n
    P = pd.DataFrame(cols).sort_index()
    if "SPY" in old and "SPY" in P:                     # the 21-day clock counts SPY sessions: no session may vanish
        was = old["SPY"].dropna().index; lost = [d for d in was if d not in P["SPY"].dropna().index]
        if lost: raise RuntimeError(f"SPY lost {len(lost)} sessions, first {lost[0].date()}")
    P.round(6).to_csv(PRICES)
    last = P["SPY"].dropna().index[-1]
    return bad, {t: str(P[t].dropna().index[-1].date()) for t in P if (last - P[t].dropna().index[-1]).days > 7}


def news():
    try:
        got, asked = HN.download(); return [] if got == asked else [f"news counts: {asked - got} of {asked} queries failed"]
    except Exception as x: return [f"news counts: {str(x)[:120]}"]


def calls():
    """New edition of the open call-transcript dataset? Score only the calls after the last one stored."""
    meta = os.path.join(RAW, "call_dataset.json"); was = json.load(open(meta)) if os.path.exists(meta) else {}
    try:
        info = json.loads(get(f"https://huggingface.co/api/datasets/{HF_SET}"))
        if info["lastModified"] == was.get("lastModified"): return []
        have = json.load(open(CALLS2)); last = max(x["date"] for x in have)
        if info["lastModified"][:10] > last[:7] + "-31":
            import pyarrow.parquet as pq
            f = next(s["rfilename"] for s in info["siblings"] if s["rfilename"].endswith(".parquet"))
            t = pq.read_table(io.BytesIO(get(f"https://huggingface.co/datasets/{HF_SET}/resolve/main/{f}", 900))).to_pandas()
            low = {c.lower(): c for c in t}; pick = lambda *n: next(low[x] for x in n if x in low)
            sy, dt, tx = pick("symbol", "ticker"), pick("date", "call_date", "datetime"), pick("content", "transcript", "text")
            t["_d"] = t[dt].astype(str).str[:10]; t = t[t["_d"] > last]
            have += [F._score_call((s, d, x)) for s, d, x in zip(t[sy], t["_d"], t[tx])]
            json.dump(have, open(CALLS2, "w"))
        json.dump(dict(lastModified=info["lastModified"], checked=time.strftime("%Y-%m-%d"), last_call=max(x["date"] for x in have)), open(meta, "w"))
        return []
    except Exception as x: return [f"call transcripts: {str(x)[:120]}"]


def refresh(tickers):
    """Everything, the slow sources side by side (Yahoo calls stay in one thread). Returns (problems, stale)."""
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(4) as ex:
        jobs = [ex.submit(f) for f in (worldbank, publisher_series, news, calls)]
        bad = palladium(); b, stale = prices(tickers)
        return sum((j.result() for j in jobs), []) + bad + b, stale


if __name__ == "__main__":
    from . import universe as UN
    print(refresh(UN.tickers()))
