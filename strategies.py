"""The strategies, as target weights decided at each close. Our code, MIT.

1. connors_vix_stretch: the "VIX Stretches" rule as published by Larry Connors and Cesar Alvarez in
   Short Term Trading Strategies That Work (TradingMarkets, 2008). Fixed rules, nothing tuned:
     - SPY closes above its 200-day simple moving average;
     - the VIX closes 5% or more above its 10-day simple moving average, 3 or more days in a row;
     - buy on the close;
     - sell on the close when SPY's 2-day RSI closes above 65.
2. vix_burst: our reconstruction of the three parts Concretum Research describes in public for its
   25 Jun 2026 article (the rules themselves are paywalled, so this is NOT their system):
     - "a VIX-based signal to identify volatility bursts": the VIX closes more than `burst` above its `ma_n`-day average;
     - "position-sizing rules to exploit prolonged weakness": buy one unit, add a unit on every lower close, up to `k` units;
     - "exit criteria designed to capture a potential market rebound": `exit` = first up close / close above the
       5-day average / 2-day RSI above 65;
     - `lev` = total weight at k units (1 = no leverage, 2 = 2x).
"""
import itertools

import numpy as np
import pandas as pd


def sma(s, n):
    return s.rolling(n, min_periods=n).mean()


def rsi(px, n=2):
    """Wilder's RSI (the smoothing Connors uses)."""
    d = px.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def connors_vix_stretch(df):
    px, vix = df["px"], df["vix"]
    trend = (px > sma(px, 200)).to_numpy()
    stretched = (vix >= 1.05 * sma(vix, 10)).astype(float)
    setup = (stretched.rolling(3).sum() == 3).to_numpy()
    r2 = rsi(px).to_numpy()
    w, on = np.zeros(len(df)), False
    for i in range(len(df)):
        if not on and trend[i] and setup[i]:
            on = True
        elif on and r2[i] > 65:
            on = False
        w[i] = 1.0 if on else 0.0
    return pd.Series(w, index=df.index)


EXITS = ("up_close", "ma5", "rsi2_65")


def vix_burst(df, ma_n=10, burst=0.10, k=1, exit="up_close", lev=1.0):
    px, vix = df["px"], df["vix"]
    sig = (vix > (1 + burst) * sma(vix, ma_n)).to_numpy()
    down = (px < px.shift()).to_numpy()
    ex = {"up_close": px > px.shift(), "ma5": px > sma(px, 5), "rsi2_65": rsi(px) > 65}[exit].to_numpy()
    w, units = np.zeros(len(df)), 0
    for i in range(len(df)):
        if units == 0:
            units = 1 if sig[i] else 0
        elif ex[i]:
            units = 0
        elif down[i] and units < k:
            units += 1
        w[i] = lev * units / k
    return pd.Series(w, index=df.index)


GRID = {"ma_n": [5, 10, 20], "burst": [0.10, 0.15, 0.25], "k": [1, 2, 3], "exit": list(EXITS), "lev": [1.0, 2.0]}


def grid():
    keys = list(GRID)
    return [dict(zip(keys, v)) for v in itertools.product(*GRID.values())]


def label(p):
    return (f"VIX {p['burst']:.0%} over its {p['ma_n']}-day avg, up to {p['k']} unit{'s' * (p['k'] > 1)}, "
            f"exit {p['exit']}, {p['lev']:g}x")
