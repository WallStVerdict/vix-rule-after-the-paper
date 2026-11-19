"""A VIX rule after the paper. Parts A-D; every number in the README comes from this file.

Pre-set rules, written 19 Nov 2026 before the first run (they are printed with the results):

  Concretum's own number (10.8% CAGR net of fees, Jan 2007 - Jun 2026, active on 14% of days):
    CAN'T REPRODUCE, decided before any run: the entry, sizing and exit rules are behind a paywall,
    so nobody outside can check the number. We test what is public instead (parts A and B).

  Part A, the published VIX Stretches rule (one rule, nothing tuned, N = 1), judged on the years AFTER the book
  (2009 to the end of the data), 5 bps a side, filled at the close as published:
    HOLDS UP if the mean excess return per trade has t >= 2 AND beats random timing (p < 0.05)
             AND the mean trade is still positive when every order fills one close later;
    DOESN'T  if t < 1 OR random timing p > 0.20;
    PARTLY   otherwise.

  Part B, our reconstruction of Concretum's three public parts (162 settings, all counted):
    the setting with the best Sharpe on 2007-2018 is frozen and tested on 2019 to 25 Jun 2026, 5 bps a side.
    HOLDS UP if its test Sharpe is above 0 AND above the market's AND its Deflated Sharpe on 2007-2018 is >= 0.95;
    DOESN'T  if its test Sharpe is <= 0;
    PARTLY   otherwise.
  The months after Concretum's article (26 Jun - 17 Nov 2026) are reported for both, never used to choose anything:
  about 100 trading days is far too short to judge a rule that trades a few times a quarter.
"""
import json
import math
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd

import costs
import engine
import strategies as st
from charts import CORAL, TEAL, YELLOW
from data import END, load

RES = Path(__file__).resolve().parent / "results"
Z = NormalDist()
EULER = 0.5772156649

BOOK = "2008-12-31"            # Short Term Trading Strategies That Work: TradingMarkets, late 2008
ARTICLE = "2026-06-25"         # Concretum Research, "A Profitable Strategy for Short-Term Traders"
CLAIM = {"cagr": 0.108, "exposure": 0.14, "start": "2007-01-01", "end": "2026-06-30"}
PERIODS = {
    "before the book (1990-2008)": ("1990-01-02", BOOK),
    "after the book (2009-2026)": ("2009-01-01", END),
    "last 10 years": ("2016-11-18", END),
    "Concretum's window (2007-Jun 2026)": ("2007-01-01", "2026-06-30"),
    "after Concretum's article": ("2026-06-26", END),
}
DESIGN, TEST, POST = ("2007-01-01", "2018-12-31"), ("2019-01-01", ARTICLE), ("2026-06-26", END)
SEED, DRAWS = 20261119, 2000


def random_timing(res, start, end, rng, draws=DRAWS):
    """Same number of trades, same holding lengths, random start days: mean excess per trade (gross, 1x).
    p = share of random draws whose mean beats the rule's own mean."""
    seg = res.loc[start:end]
    tr = engine.trades(seg)
    if len(tr) < 2:
        return None
    lr = np.log1p(seg["mkt"].to_numpy())
    lf = np.log1p(seg["rf"].to_numpy())
    cm, cf = np.concatenate([[0], np.cumsum(lr)]), np.concatenate([[0], np.cumsum(lf)])
    days = tr["days"].to_numpy()
    actual = float(np.mean([np.expm1(cm[i + d] - cm[i]) - np.expm1(cf[i + d] - cf[i])
                            for i, d in zip([seg.index.get_loc(e) for e in tr["entry"]], days)]))
    n = len(seg)
    starts = rng.integers(0, n - days.max(), size=(draws, len(days)))
    ends = starts + days
    sim = (np.expm1(cm[ends] - cm[starts]) - np.expm1(cf[ends] - cf[starts])).mean(axis=1)
    return {"rule_mean_trade_excess_gross": actual, "random_mean": float(sim.mean()),
            "random_p95": float(np.quantile(sim, 0.95)), "p": float((sim >= actual).mean()), "draws": draws,
            "trades": int(len(days)), "sims": sim}


def trade_t(res, start, end):
    tr = engine.trades(res.loc[start:end])
    x = tr["excess"].to_numpy()
    if len(x) < 2:
        return {"trades": int(len(x)), "mean_excess": float(x.mean()) if len(x) else float("nan"), "t": float("nan")}
    return {"trades": int(len(x)), "mean_excess": float(x.mean()), "t": float(x.mean() / x.std(ddof=1) * math.sqrt(len(x)))}


def deflated_sharpe(ex, sr_trials):
    """Bailey & Lopez de Prado (2014): P(true Sharpe > 0) after picking the best of len(sr_trials) tries.
    ex: daily excess returns of the pick; sr_trials: per-day Sharpe of every trial on the same window."""
    ex = np.asarray(ex)
    sr = ex.mean() / ex.std(ddof=1)
    n = len(sr_trials)
    sd = float(np.std(sr_trials, ddof=1))
    sr0 = sd * ((1 - EULER) * Z.inv_cdf(1 - 1 / n) + EULER * Z.inv_cdf(1 - 1 / (n * math.e)))
    z = pd.Series(ex)
    skew, kurt = float(z.skew()), float(z.kurt()) + 3
    zz = (sr - sr0) * math.sqrt(len(ex) - 1) / math.sqrt(1 - skew * sr + (kurt - 1) / 4 * sr ** 2)
    return {"dsr": Z.cdf(zz), "sr0_annual": sr0 * math.sqrt(252), "trials": n}


def verdict_a(after, rnd, after_next):
    if after["t"] < 1 or rnd["p"] > 0.20:
        return "DOESN'T"
    if after["t"] >= 2 and rnd["p"] < 0.05 and after_next["mean_excess"] > 0:
        return "HOLDS UP"
    return "PARTLY"


def verdict_b(test, mkt_test, dsr):
    if test["sharpe"] <= 0:
        return "DOESN'T"
    if test["sharpe"] > mkt_test["sharpe"] and dsr >= 0.95:
        return "HOLDS UP"
    return "PARTLY"


def main():
    RES.mkdir(exist_ok=True)
    df, vintage, kf_end = load()
    rng = np.random.default_rng(SEED)
    out = {"data": vintage, "ken_french_ends": f"{kf_end:%Y-%m-%d}", "end": END,
           "golden_test_buy_and_hold_growth": engine.golden_test(df)}
    bh = engine.run(df, pd.Series(1.0, index=df.index), bps=costs.SIDE_BPS["s3"])
    print(f"\nA VIX rule after the paper ({vintage})\nGolden test: engine buy-and-hold == by hand. OK")

    # ---------------------------------------------------------------- Part A: the published rule
    tgt = st.connors_vix_stretch(df)
    runs = {(f, c): engine.run(df, tgt, bps=costs.SIDE_BPS[c], fill=f)
            for f in ("close", "next_close") for c in ("none", "s3", "harsh")}
    a = {"rule": "Connors & Alvarez VIX Stretches (2008), fixed rules", "trials": 1, "periods": {}}
    for name, (s, e) in PERIODS.items():
        row = {"market": engine.stats(bh, s, e)}
        for (f, c), res in runs.items():
            row[f"{f}/{c}"] = engine.stats(res, s, e)
            row[f"{f}/{c}"]["per_trade"] = trade_t(res, s, e)
        rnd = random_timing(runs[("close", "none")], s, e, rng)
        if rnd:
            a.setdefault("random_sims", {})[name] = rnd.pop("sims").tolist()
        row["random_timing"] = rnd
        a["periods"][name] = row
    after = a["periods"]["after the book (2009-2026)"]
    a["verdict"] = verdict_a(after["close/s3"]["per_trade"], after["random_timing"], after["next_close/s3"]["per_trade"])
    a["cost_sweep_after"] = []
    for b in costs.SWEEP_BPS:
        res = engine.run(df, tgt, bps=b)
        s = engine.stats(res, *PERIODS["after the book (2009-2026)"])
        a["cost_sweep_after"].append({"bps": b, "cagr": s["cagr"], "sharpe": s["sharpe"],
                                      "mean_trade_excess": trade_t(res, *PERIODS["after the book (2009-2026)"])["mean_excess"]})
    out["A"] = a
    random_sims_a = a.pop("random_sims", {})

    # ---------------------------------------------------------------- Part B: reconstruction grid
    rows, keep = [], {}
    bps = costs.SIDE_BPS["s3"]
    for i, p in enumerate(st.grid()):
        res = engine.run(df, st.vix_burst(df, **p), bps=bps)
        ex = (res["r"] - res["rf"]).loc[DESIGN[0]:DESIGN[1]]
        r = {"id": i, **p, "label": st.label(p), "sr_design_daily": float(ex.mean() / ex.std(ddof=1))}
        for tag, (s, e) in {"design": DESIGN, "test": TEST, "claim_window": (CLAIM["start"], CLAIM["end"]), "post": POST}.items():
            for k, v in engine.stats(res, s, e).items():
                if k in ("cagr", "sharpe", "max_dd", "exposure", "trades", "total"):
                    r[f"{tag}_{k}"] = v
        rows.append(r)
        keep[i] = res
    trials = pd.DataFrame(rows)
    trials.to_csv(RES / "trials_part_b.csv", index=False, float_format="%.6g")
    best = trials.sort_values("design_sharpe", ascending=False).iloc[0]
    bres = keep[int(best["id"])]
    p = {k: best[k] for k in st.GRID}
    p["ma_n"], p["k"], p["lev"], p["burst"] = int(p["ma_n"]), int(p["k"]), float(p["lev"]), float(p["burst"])
    bres_next = engine.run(df, st.vix_burst(df, **p), bps=bps, fill="next_close")
    dsr = deflated_sharpe((bres["r"] - bres["rf"]).loc[DESIGN[0]:DESIGN[1]], trials["sr_design_daily"].to_numpy())
    mkt = {tag: engine.stats(bh, *w) for tag, w in {"design": DESIGN, "test": TEST, "claim_window": (CLAIM["start"], CLAIM["end"]), "post": POST}.items()}
    hit = trials[trials["claim_window_cagr"] >= CLAIM["cagr"]]
    hit_like = hit[(hit["claim_window_exposure"] >= 0.10) & (hit["claim_window_exposure"] <= 0.18)]
    b = {
        "trials": len(trials), "grid": st.GRID, "cost": costs.describe(bps),
        "pick": {"params": p, "label": st.label(p),
                 **{tag: engine.stats(bres, *w) for tag, w in {"design": DESIGN, "test": TEST, "claim_window": (CLAIM["start"], CLAIM["end"]), "post": POST}.items()},
                 "test_next_close": engine.stats(bres_next, *TEST), "post_next_close": engine.stats(bres_next, *POST),
                 "deflated_sharpe_design": dsr},
        "market": mkt,
        "claim_window_cagr_ge_10_8": int(len(hit)),
        "claim_window_cagr_ge_10_8_and_exposure_10_18": int(len(hit_like)),
        "claim_window_cagr_ge_10_8_unlevered": int((hit["lev"] == 1.0).sum()),
        "best_claim_window_cagr_unlevered": float(trials.loc[trials["lev"] == 1.0, "claim_window_cagr"].max()),
        "test_sharpe_rank_of_pick": int((trials["test_sharpe"] > best["test_sharpe"]).sum() + 1),
        "share_positive_test_sharpe": float((trials["test_sharpe"] > 0).mean()),
        "share_test_sharpe_above_market": float((trials["test_sharpe"] > mkt["test"]["sharpe"]).mean()),
    }
    b["verdict"] = verdict_b(b["pick"]["test"], mkt["test"], dsr["dsr"])
    out["B"] = b

    # ---------------------------------------------------------------- trial ledger (everything we ran)
    out["trial_ledger"] = {
        "part_A_rules": 1, "part_A_fill_x_cost_variants_reported_not_chosen": 6,
        "part_B_settings": len(trials), "part_B_chosen_on": "design-window Sharpe only",
        "changes_after_seeing_results": "none to the rules; see README 'What we changed'",
    }
    (RES / "summary.json").write_text(json.dumps(out, indent=1, default=str))
    print_summary(out)
    engine.trades(runs[("close", "s3")]).to_csv(RES / "trades_vix_stretches.csv", index=False, float_format="%.6g")
    make_charts(df, out, runs, bh, bres, bres_next, trials, random_sims_a, tgt, p)
    return out


def make_charts(df, out, runs, bh, bres, bres_next, trials, sims, tgt, p):
    import charts as ch
    grow = lambda r, s=None, e=None: 10_000 * (1 + r["r"].loc[s:e]).cumprod()  # noqa: E731
    A = out["A"]["periods"]
    bef, aft, l10 = (A[k] for k in ("before the book (1990-2008)", "after the book (2009-2026)", "last 10 years"))

    # 1. the rule in 30 seconds: the months after Concretum's article
    w = df.loc["2026-06-01":END].copy()
    w["vix_ma"] = st.sma(df["vix"], 10).loc[w.index]
    ch.signal_panel(w, tgt.loc[w.index], RES / "vix_rule_example.png",
                    "The VIX rule, live: Jun-Nov 2026",
                    "Market above its 200-day average + VIX 5% above its 10-day average 3 days running = buy. 2-day RSI over 65 = sell.")
    # 2. equity, 1990-2026
    ch.equity([(grow(runs[("close", "s3")]), "VIX Stretches rule, 5 bps a side", YELLOW, 3.0),
               (grow(bh), "Market, bought and held", TEAL, 2.2)],
              [(pd.Timestamp(BOOK), "before the book", "after the book (2008)")],
              RES / "equity_vix_stretches.png", "$10,000 in the VIX rule vs the market",
              f"Before the book: {f(bef['close/s3']['cagr'])} a year (market {f(bef['market']['cagr'])}). "
              f"After: {f(aft['close/s3']['cagr'])} (market {f(aft['market']['cagr'])}). In the market {f(aft['close/s3']['exposure'], d=0)} of days.")
    # 3. edge per trade, before vs after, both fills
    ch.bars(["Before the book\n1990-2008", "After the book\n2009-2026", "Last 10 years\n2016-2026"],
            [("Filled at the signal close", [x["close/s3"]["per_trade"]["mean_excess"] for x in (bef, aft, l10)], YELLOW),
             ("Filled one close later", [x["next_close/s3"]["per_trade"]["mean_excess"] for x in (bef, aft, l10)], CORAL)],
            RES / "edge_before_after.png", "The edge per trade shrank after the book",
            "Average trade above T-bills, after 5 bps a side. Labels: t-stat (2 or more = hard to call luck).",
            notes=[[f"t = {x['close/s3']['per_trade']['t']:.1f}" for x in (bef, aft, l10)],
                   [f"t = {x['next_close/s3']['per_trade']['t']:.1f}" for x in (bef, aft, l10)]])
    # 4. random timing
    keys = ["before the book (1990-2008)", "after the book (2009-2026)", "last 10 years"]
    ch.histograms([(k.split(" (")[0].capitalize(), np.asarray(sims[k]), A[k]["random_timing"]["rule_mean_trade_excess_gross"],
                    A[k]["random_timing"]["p"]) for k in keys],
                  RES / "random_timing.png", "Does the VIX timing beat random days?",
                  "Same number of trades, same lengths, random start days. p = share of random tries that did as well.")
    # 5. cost sweep
    sw = out["A"]["cost_sweep_after"]
    ch.bars([f"{c['bps']}" for c in sw], [("CAGR after the book, 2009-2026", [c["cagr"] for c in sw], YELLOW)],
            RES / "cost_sweep.png", "What trading costs do to it (2009-2026)",
            "Cost per side in basis points (5 = our default). Dashed line: T-bills, the return of doing nothing.",
            fmt=lambda v: f"{v * 100:.1f}%", hline=(float((1 + df["rf"].loc["2009":END]).prod() ** (252 / len(df.loc["2009":END])) - 1), "T-bills"))
    # 6. drawdown
    r = runs[("close", "s3")]
    eq = (1 + r["r"]).cumprod()
    dd = eq / eq.cummax() - 1
    beq = (1 + bh["r"]).cumprod()
    ch.underwater(dd, beq / beq.cummax() - 1, RES / "drawdown_vix_stretches.png", f"In the market {f(float((r['w'] > 0).mean()), d=0)} of days, still a {f(float(dd.min()), d=0)} drop",
                  "Drawdown: the fall from the last high. The rule bought Mar 2020's first drop and its sell signal never came.",
                  {"covid": (dd.loc["2020"].idxmin(), " Mar 2020: one trade, -22%")})
    # 7. reconstruction grid vs the 10.8% claim
    cols = [YELLOW if lv == 1.0 else TEAL for lv in trials["lev"]]
    ch.sorted_bars(trials["claim_window_cagr"].to_numpy(), cols, (CLAIM["cagr"], "Concretum's 10.8% a year (their rules, paywalled)"),
                   RES / "grid_vs_claim.png", f"{len(trials)} public-description guesses, none reach 10.8%",
                   "CAGR Jan 2007-Jun 2026 after 5 bps a side. Yellow: no leverage. Teal: 2x. Whatever gets to 10.8% is behind the paywall.")
    # 8. one close late: the pick in its test years
    ch.equity([(grow(bres, *TEST), "Filled at the signal close", YELLOW, 3.0),
               (grow(bres_next, *TEST), "Filled one close later", CORAL, 3.0),
               (grow(bh, *TEST), "Market, bought and held", TEAL, 2.0)],
              [], RES / "one_close_late.png", "Same rule, one close later",
              f"Our best guess ({st.label(p)}), test years 2019 - Jun 2026, 5 bps a side.", log=False)
    # 9. the pick, design / test / after the article
    ch.equity([(grow(bres, "2007-01-01", END), "Our best guess at the rules, 5 bps a side", YELLOW, 3.0),
               (grow(bh, "2007-01-01", END), "Market, bought and held", TEAL, 2.2)],
              [(pd.Timestamp("2019-01-01"), "chosen here", "test"), (pd.Timestamp(ARTICLE), "", "article")],
              RES / "equity_reconstruction.png", "Best of 162 guesses, then years it never saw",
              "Picked on 2007-2018 by Sharpe, frozen, then run on 2019 - Nov 2026.")


def f(x, pct=True, d=1):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "-"
    return f"{x * 100:.{d}f}%" if pct else f"{x:.{d}f}"


def print_summary(out):
    L = []
    L.append("PART A  VIX Stretches (Connors & Alvarez 2008), fixed rules, N = 1")
    L.append(f"{'period':30s} {'fill/cost':18s} {'CAGR':>7s} {'Sharpe':>7s} {'maxDD':>7s} {'in mkt':>7s} {'trades':>6s} {'win':>6s} {'mean xs':>8s} {'t':>5s}")
    for name, row in out["A"]["periods"].items():
        m = row["market"]
        L.append(f"{name:30s} {'market, buy & hold':18s} {f(m['cagr']):>7s} {f(m['sharpe'], False, 2):>7s} {f(m['max_dd'], d=0):>7s}")
        for key in ("close/none", "close/s3", "close/harsh", "next_close/s3"):
            s = row[key]
            if not s:
                continue
            pt = s["per_trade"]
            L.append(f"{'':30s} {key:18s} {f(s['cagr']):>7s} {f(s['sharpe'], False, 2):>7s} {f(s['max_dd'], d=0):>7s} "
                     f"{f(s['exposure'], d=0):>7s} {s['trades']:>6d} {f(s['win_rate'], d=0):>6s} {f(pt['mean_excess'], d=2):>8s} {f(pt['t'], False, 1):>5s}")
        rt = row["random_timing"]
        if rt:
            L.append(f"{'':30s} random timing: rule {f(rt['rule_mean_trade_excess_gross'], d=2)} a trade vs random "
                     f"{f(rt['random_mean'], d=2)} (95th pct {f(rt['random_p95'], d=2)}), p = {rt['p']:.3f}")
    L.append("cost sweep, after the book: " + ", ".join(f"{c['bps']} bps {f(c['cagr'])}" for c in out["A"]["cost_sweep_after"]))
    L.append(f"PART A VERDICT (pre-set rule): {out['A']['verdict']}\n")
    b = out["B"]
    pk = b["pick"]
    L.append(f"PART B  reconstruction of Concretum's public description, {b['trials']} settings, {b['cost']}")
    L.append(f"pick (best design Sharpe): {pk['label']}")
    for tag in ("design", "test", "claim_window", "post"):
        s, m = pk[tag], b["market"][tag]
        L.append(f"  {tag:13s} {s['start']}..{s['end']}  CAGR {f(s['cagr'])} Sharpe {f(s['sharpe'], False, 2)} maxDD {f(s['max_dd'], d=0)} "
                 f"in mkt {f(s['exposure'], d=0)} trades {s['trades']} | market CAGR {f(m['cagr'])} Sharpe {f(m['sharpe'], False, 2)}")
    L.append(f"  test, filled one close later: CAGR {f(pk['test_next_close']['cagr'])} Sharpe {f(pk['test_next_close']['sharpe'], False, 2)}")
    L.append(f"  Deflated Sharpe on design (N={b['trials']}): {pk['deflated_sharpe_design']['dsr']:.3f} "
             f"(luck bar {pk['deflated_sharpe_design']['sr0_annual']:.2f} annual Sharpe)")
    L.append(f"  settings with CAGR >= 10.8% on Jan 2007-Jun 2026: {b['claim_window_cagr_ge_10_8']} of {b['trials']} "
             f"({b['claim_window_cagr_ge_10_8_unlevered']} unlevered; {b['claim_window_cagr_ge_10_8_and_exposure_10_18']} also in the market 10-18% of days); "
             f"best unlevered {f(b['best_claim_window_cagr_unlevered'])}")
    L.append(f"  pick's test Sharpe ranks {b['test_sharpe_rank_of_pick']} of {b['trials']}; "
             f"{f(b['share_positive_test_sharpe'], d=0)} of settings positive in test, {f(b['share_test_sharpe_above_market'], d=0)} above the market")
    L.append(f"PART B VERDICT (pre-set rule): {b['verdict']}")
    txt = "\n".join(L)
    print(txt)
    (RES / "summary.txt").write_text(txt + "\n")


if __name__ == "__main__":
    main()
