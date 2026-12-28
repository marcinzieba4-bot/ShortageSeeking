"""The daily refresh of ShortageSeeker, one command:

    python live_refresh.py              download, signals, backtest, journal, pages, deploy, check
    python live_refresh.py --no-deploy  everything but the upload
    python live_refresh.py --no-data    use the cached data (after a failed upload, say)

The last line is either  SHORTAGESEEKER OK - ...  or  SHORTAGESEEKER FAILED: ...   A line starting with TRADE is
printed for every order. Files worth committing are staged; committing and pushing is left to the caller."""
import json, os, subprocess, sys, time, traceback
import pandas as pd
from shortage import feeds as FD, live as L, site as W, universe as UN

ROOT = os.path.dirname(os.path.abspath(__file__)); os.chdir(ROOT)
say = lambda *a: print(*a, flush=True)


def restore_journal():
    """The site holds a second copy of the journal. If a run was deployed but never pushed, take that copy."""
    c, _ = W.aws(); key = W.PREFIX + W.BASE.strip("/") + "/data/"; mine = L.load("runs.csv", ["run"])
    try: theirs = pd.read_csv(c.get_object(Bucket=W.BUCKET, Key=key + "journal/runs.csv")["Body"], dtype=str, keep_default_na=False)
    except c.exceptions.NoSuchKey: return "no copy on the site yet"
    if not len(theirs) or (len(mine) and mine.run.iloc[-1] >= theirs.run.iloc[-1]): return "up to date"
    for x in c.list_objects_v2(Bucket=W.BUCKET, Prefix=key + "journal/")["Contents"]:
        p = os.path.join(L.J, x["Key"][len(key + "journal/"):]); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "wb").write(c.get_object(Bucket=W.BUCKET, Key=x["Key"])["Body"].read())
    open(L.REL, "wb").write(c.get_object(Bucket=W.BUCKET, Key=key + "releases.csv")["Body"].read()); return f"restored from the site (run {theirs.run.iloc[-1]})"


def expected():
    """The last US session that has closed, with an hour for the data to settle."""
    t = pd.Timestamp.now(tz="America/New_York"); d = pd.bdate_range(end=t.normalize().tz_localize(None), periods=10, freq=pd.offsets.CustomBusinessDay(calendar=L.NYSE()))
    return d[-1] if d[-1] < t.normalize().tz_localize(None) or t.hour >= 17 else d[-2]


def download():
    problems, stale = FD.refresh(UN.tickers()); last = lambda: pd.read_csv(FD.PRICES, index_col=0, parse_dates=True)["SPY"].dropna().index[-1]
    want = expected()
    for wait in (60, 180):
        if last() >= want: break
        say(f"prices end {last().date()}, expected {want.date()}: trying again in {wait}s"); time.sleep(wait); b, stale = FD.prices(UN.tickers()); problems = [p for p in problems if "download" not in p] + b
    if last() < want: problems.insert(0, f"prices end {last().date()}, the last session was {want.date()}")
    return problems, stale


def stage():
    """Journal and small series every day; the two large files only when their copy in git is a month old."""
    small = ["live", "data/raw/hn_counts.csv", "data/raw/publisher_series.csv", "data/raw/call_dataset.json", "data/raw/yahoo_PA_F_monthly.csv", "data/raw/call_scores_2.json"]
    big = ["data/raw/prices_daily.csv", "data/raw/CMO-Historical-Data-Monthly.xlsx"]; g = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True).stdout.strip()
    when = g("log", "-1", "--format=%cs", "--", big[0]); old = not when or (pd.Timestamp.today() - pd.Timestamp(when)).days > 27
    g("add", *small, *(big if old else []))
    if not old: g("checkout", "--", *big)


def main():
    t0 = time.time(); deploy = "--no-deploy" not in sys.argv
    if deploy: say("journal:", restore_journal())
    problems, stale = ([], {}) if "--no-data" in sys.argv else download()
    for p in problems: say("data:", p)
    if stale: say("data: no recent price for", stale)
    S, daily, TR = L.build_state(problems, stale); S = L.journal(S, daily, TR); A, per = S["asof"], {x["label"]: x["strategy"] for x in S["performance"]["periods"]}
    if S["late"]: say("late releases:", ", ".join(f"{x['feed']} {x['month']}" for x in S["late"]))
    if S["journal"]["new_revisions"]: say("revisions this run:", S["journal"]["new_revisions"])
    for o in S["orders"]: say(f"TRADE {o['side']} {o['theme']} ({', '.join(o['assets'])}) {o['weight']:.0f}% at the close on {o['trade']}: {o['why']}")
    say("holding:", ", ".join(f"{p['theme']} {p['ret']:+.1f}%" for p in S["positions"]) or "T-bills only"); say("signals on:", ", ".join(f"{x['theme']} ({x['source']}, rank {x['rank']})" for x in S["active"]) or "none")
    say("closest price triggers:", ", ".join(f"{W.good(x['item'])} {x['need']:+.1f}%" for x in W.nearest(S))); say("closest news talk:", ", ".join(f"{x['theme']} {x['heat']:.2f}x" for x in S["watch"]["news"] if not x["on"]) .split(", ", 3)[:3])
    S, F = W.build(S)
    if deploy:
        W.deploy(S, F); bad = W.verify(S)
        if bad: raise RuntimeError("the site does not show this run: " + "; ".join(bad))
    stage()
    say(f"SHORTAGESEEKER OK - prices to {A['market']}, {len(S['positions'])} held, {len(S['orders'])} orders, {len(S['active'])} signals on, MTD {per['Month to date']:+.1f}%, YTD {per['Year to date']:+.1f}%, since live {per['Since live signals']:+.1f}%, next re-pick {A['next_repick']}, {len(problems)} data notes, {'deployed and checked' if deploy else 'not deployed'}, {time.time() - t0:.0f}s")


if __name__ == "__main__":
    try: main()
    except Exception as x:
        traceback.print_exc(); say(f"SHORTAGESEEKER FAILED: {type(x).__name__}: {str(x)[:300]}"); sys.exit(1)
