"""qlab-bt (S3): a small vectorised daily backtester. Our code, MIT.

A strategy returns a target weight for each day, decided with information up to that day's close.
  fill="close":      the order fills at the same close (a market-on-close order, as the strategies are published).
  fill="next_close": the order fills one close later. No same-day information can leak in.
The weight then earns the market's return from the fill close to the next close; the rest sits in cash at the T-bill rate.
Costs: `bps` per side times the change in weight, charged on the fill day. Weights are held fixed while a position is
open (the tiny daily drift rebalancing that implies is not charged; it is under 1% of the traded value here).
"""
import numpy as np
import pandas as pd


def run(df, target, bps=0.0, fill="close"):
    """df: frame with ret, rf. target: weight series on df.index. Returns a frame with r (net), w, cost, gross."""
    lag = {"close": 1, "next_close": 2}[fill]
    w = target.reindex(df.index).fillna(0.0).shift(lag).fillna(0.0)    # weight earning day t's return
    traded = w.diff().abs().fillna(w.abs())
    cost = traded * bps / 1e4
    gross = w * df["ret"] + (1 - w) * df["rf"]
    return pd.DataFrame({"r": gross - cost, "gross": gross, "w": w, "cost": cost, "rf": df["rf"], "mkt": df["ret"]})


def trades(res):
    """Round trips from the held-weight path: entry day, exit day, days held, compounded return (net and market)."""
    w = res["w"].to_numpy()
    out, start = [], None
    for i in range(len(w)):
        if w[i] > 0 and start is None:
            start = i
        if start is not None and (w[i] == 0 or i == len(w) - 1):
            end = i if w[i] == 0 else i + 1
            seg = res.iloc[start:end]
            out.append({"entry": seg.index[0], "exit": seg.index[-1], "days": len(seg),
                        "ret": float(np.prod(1 + seg["r"]) - 1),
                        "excess": float(np.prod(1 + seg["r"]) - np.prod(1 + seg["rf"])),
                        "mkt": float(np.prod(1 + seg["mkt"]) - 1),
                        "max_w": float(seg["w"].max())})
            start = None
    return pd.DataFrame(out)


def stats(res, start=None, end=None):
    r = res.loc[start:end]
    if len(r) < 2:
        return {}
    ex = r["r"] - r["rf"]
    eq = np.cumprod(1 + r["r"].to_numpy())
    yrs = len(r) / 252
    sd = ex.std(ddof=1)
    tr = trades(r)
    return {
        "start": f"{r.index[0]:%Y-%m-%d}", "end": f"{r.index[-1]:%Y-%m-%d}", "days": len(r),
        "cagr": float(eq[-1] ** (1 / yrs) - 1),
        "total": float(eq[-1] - 1),
        "vol": float(r["r"].std(ddof=1) * np.sqrt(252)),
        "sharpe": float(ex.mean() / sd * np.sqrt(252)) if sd > 0 else 0.0,
        "t_stat": float(ex.mean() / sd * np.sqrt(len(ex))) if sd > 0 else 0.0,
        "max_dd": float((eq / np.maximum.accumulate(eq) - 1).min()),
        "exposure": float((r["w"] > 0).mean()),
        "trades": int(len(tr)),
        "win_rate": float((tr["ret"] > 0).mean()) if len(tr) else float("nan"),
        "avg_trade": float(tr["ret"].mean()) if len(tr) else float("nan"),
        "avg_days": float(tr["days"].mean()) if len(tr) else float("nan"),
        "cost_drag": float(r["cost"].sum() / yrs),
    }


def golden_test(df):
    """Buy and hold through the engine must equal compounding the raw returns by hand (less one entry cost)."""
    res = run(df, pd.Series(1.0, index=df.index), bps=5.0)
    r = df["ret"].to_numpy()
    by_hand = (1 + df["rf"].iloc[0]) * (1 + r[1] - 5e-4) * np.prod(1 + r[2:])
    engine = np.prod(1 + res["r"])
    assert abs(engine / by_hand - 1) < 1e-9, (engine, by_hand)
    return float(engine)
