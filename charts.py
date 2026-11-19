"""House charts: midnight background, yellow and teal, coral only for the bad news. 16:9 PNGs at 1920x1080.

Every chart also writes <name>_anchors.json: pixel points (origin top-left) the screencast tool can zoom to.
"""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.ticker import FuncFormatter, LogLocator  # noqa: E402

BG, PANEL, FG, MUTED, GRID = "#080d18", "#122036", "#f4f6fa", "#a0acc0", "#2a3a55"
YELLOW, TEAL, CORAL = "#ffcc33", "#4fd2c2", "#ff8a65"

HERE = Path(__file__).resolve().parent
BODY, TITLE = "DejaVu Sans", "DejaVu Sans"
for f in sorted((HERE / "fonts").glob("Inter-*.ttf")):
    font_manager.fontManager.addfont(str(f))
    BODY = TITLE = "Inter"
for p in [HERE / "fonts/Anton-Regular.ttf", Path.home() / ".local/share/fonts/Anton-Regular.ttf",
          Path("/usr/share/fonts/truetype/anton/Anton-Regular.ttf")]:
    if p.exists():
        font_manager.fontManager.addfont(str(p))
        TITLE = "Anton"
        break
plt.rcParams.update({"font.family": BODY, "axes.unicode_minus": False})


def figure():
    fig, ax = plt.subplots(figsize=(16, 9), dpi=120, facecolor=BG)
    ax.set_facecolor(BG)
    ax.tick_params(colors=MUTED, labelsize=17)
    for s in ax.spines.values():
        s.set_color(GRID)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(color=GRID, lw=0.8, alpha=0.6)
    ax.set_axisbelow(True)
    return fig, ax


def titles(fig, title, sub=None, foot=None):
    fig.text(0.035, 0.945, title, color=FG, fontsize=36, family=TITLE, va="top")
    if sub:
        fig.text(0.035, 0.858, sub, color=MUTED, fontsize=19, va="top")
    if foot:
        fig.text(0.035, 0.025, foot, color=MUTED, fontsize=13, va="bottom")


def save(fig, ax, path, points, texts=None):
    """points: {key: (x, y) in data coords of ax}; texts: {key: matplotlib Text} (anchor = its centre)."""
    fig.canvas.draw()
    w, h = fig.canvas.get_width_height()
    an = {"size": [w, h]}
    for k, t in (texts or {}).items():
        bb = t.get_window_extent()
        an[k] = [round((bb.x0 + bb.x1) / 2), round(h - (bb.y0 + bb.y1) / 2)]
    for k, (x, y) in points.items():
        X, Y = ax.transData.transform((mdates.date2num(x) if hasattr(x, "year") else x, y))
        an[k] = [round(float(X)), round(float(h - Y))]
    fig.savefig(path, facecolor=BG)
    plt.close(fig)
    Path(path).with_name(Path(path).stem + "_anchors.json").write_text(json.dumps(an))


def pct(x, _=None):
    return f"{x:.0%}"


def dollars(x, _=None):
    return f"${x:,.0f}"


FOOT = "Data: Cboe VIX via FRED; US market (CRSP) via Ken French data library, S&P 500 via FRED after 30 Sep 2026. Education, not advice."


def _money(v, _=None):
    return f"${v / 1e6:,.2f}M" if v >= 1e6 else f"${v / 1000:,.0f}k"


def _endlabels(ax, curves):
    fig = ax.figure
    fig.canvas.draw()
    last_y = -1e9
    for s, lab, col, lw in sorted(curves, key=lambda c: c[0].iloc[-1]):
        y = ax.transData.transform((mdates.date2num(s.index[-1]), s.iloc[-1]))[1]
        dy = max(0.0, last_y + 30 - y)
        last_y = y + dy
        ax.annotate(_money(s.iloc[-1]), (s.index[-1], s.iloc[-1]), xytext=(10, dy * 72 / 120),
                    textcoords="offset points", color=col, fontsize=18, va="center", weight="bold")


def equity(curves, lines, path, title, sub, foot=FOOT, log=True):
    """curves: (series of $ value, label, color, lw). lines: [(date, left text, right text)]."""
    fig, ax = figure()
    fig.subplots_adjust(left=0.09, right=0.88, top=0.80, bottom=0.10)
    pts = {}
    for i, (s, lab, col, lw) in enumerate(curves):
        ax.plot(s.index, s, color=col, lw=lw, label=lab)
        pts[f"end{i}"] = (s.index[-1], s.iloc[-1])
    if log:
        ax.set_yscale("log")
        ax.yaxis.set_major_locator(LogLocator(base=10, subs=(1.0, 2.0, 5.0)))
        ax.yaxis.set_minor_formatter(FuncFormatter(lambda v, _: ""))
    ax.yaxis.set_major_formatter(FuncFormatter(_money))
    ax.set_xlim(curves[0][0].index[0], curves[0][0].index[-1])
    hi = ax.get_ylim()[1]
    for j, (d, left, right) in enumerate(lines):
        ax.axvline(d, color=FG, lw=1.8, ls="--")
        ax.text(d, hi, f"  {right}", color=FG, fontsize=17, va="top")
        if left:
            ax.text(d, hi, f"{left}  ", color=MUTED, fontsize=17, va="top", ha="right")
        pts[f"line{j}"] = (d, curves[0][0].asof(d))
    ax.legend(loc="upper left", bbox_to_anchor=(0.0, 0.93), frameon=False, labelcolor=FG, fontsize=17)
    _endlabels(ax, curves)
    titles(fig, title, sub, foot)
    save(fig, ax, path, pts)


def underwater(dd, other, path, title, sub, notes, foot=FOOT):
    fig, ax = figure()
    fig.subplots_adjust(left=0.08, right=0.96, top=0.80, bottom=0.10)
    ax.plot(other.index, other, color=TEAL, lw=1.6, label="Market, bought and held")
    ax.fill_between(dd.index, dd, 0, color=CORAL, alpha=0.55, lw=0, label="VIX Stretches rule, 5 bps a side")
    ax.plot(dd.index, dd, color=CORAL, lw=1.2)
    ax.yaxis.set_major_formatter(FuncFormatter(pct))
    ax.set_ylim(min(dd.min(), other.min()) * 1.15, 0.03)
    ax.set_xlim(dd.index[0], dd.index[-1])
    pts = {}
    for key, (d, label) in notes.items():
        ax.annotate(label, (d, dd.loc[d]), xytext=(-18, -6), textcoords="offset points", color=FG, fontsize=18, va="top", ha="right")
        pts[key] = (d, dd.loc[d])
    ax.legend(loc="lower left", frameon=False, labelcolor=FG, fontsize=17)
    titles(fig, title, sub, foot)
    save(fig, ax, path, pts)


def bars(groups, series, path, title, sub, fmt=lambda v: f"{v * 100:.2f}%", notes=None, foot=FOOT, hline=None):
    """groups: x labels. series: [(label, values, color)]. notes: per series list of small labels under values."""
    import numpy as np
    fig, ax = figure()
    fig.subplots_adjust(left=0.08, right=0.97, top=0.78, bottom=0.17)
    n = len(series)
    x = np.arange(len(groups))
    wdt = 0.8 / n
    pts, texts = {}, {}
    for j, (lab, vals, col) in enumerate(series):
        xs = x - 0.4 + wdt * (j + 0.5)
        ax.bar(xs, vals, wdt * 0.9, color=col, label=lab)
        for i, (xx, v) in enumerate(zip(xs, vals)):
            extra = f"\n{notes[j][i]}" if notes else ""
            t = ax.text(xx, v if v >= 0 else 0, fmt(v) + extra, color=FG, ha="center", va="bottom", fontsize=17, weight="bold")
            texts[f"s{j}g{i}"] = t
    if hline is not None:
        ax.axhline(hline[0], color=FG, lw=1.5, ls="--")
        ax.text(len(groups) - 0.5, hline[0], hline[1], color=FG, fontsize=16, ha="right", va="bottom")
    ax.axhline(0, color=MUTED, lw=1)
    ax.set_xticks(x, groups, color=FG, fontsize=19)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: fmt(v).split("\n")[0]))
    lo, hi = ax.get_ylim()
    ax.set_ylim(min(lo, 0), hi * 1.25)
    ax.legend(loc="upper right", frameon=False, labelcolor=FG, fontsize=17)
    titles(fig, title, sub, foot)
    save(fig, ax, path, pts, texts)


def histograms(panels, path, title, sub, foot=FOOT):
    """panels: [(label, sims array, rule value, p)] side by side."""
    import numpy as np
    fig, axes = plt.subplots(1, len(panels), figsize=(16, 9), dpi=120, facecolor=BG, sharey=True)
    fig.subplots_adjust(left=0.07, right=0.97, top=0.76, bottom=0.17, wspace=0.08)
    texts = {}
    for k, (ax, (lab, sims, rule, p)) in enumerate(zip(axes, panels)):
        ax.set_facecolor(BG)
        ax.tick_params(colors=MUTED, labelsize=15)
        for s in ax.spines.values():
            s.set_color(GRID)
        ax.spines[["top", "right"]].set_visible(False)
        lo, hi = np.quantile(sims, [0.001, 0.999])
        ax.hist(sims, bins=np.linspace(min(lo, rule) - 0.001, max(hi, rule) + 0.001, 50), color=TEAL, alpha=0.75)
        ax.axvline(rule, color=YELLOW, lw=3)
        texts[f"rule{k}"] = ax.text(rule, ax.get_ylim()[1] * 0.97, f" the rule\n {rule * 100:.2f}%\n p = {p:.2f}",
                                    color=YELLOW, fontsize=17, va="top", weight="bold")
        ax.set_title(lab, color=FG, fontsize=19, loc="left")
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v * 100:.1f}%"))
    fig.text(0.5, 0.085, "average return per trade above T-bills, before costs (random entry days, same trade lengths, 2,000 draws)",
             color=MUTED, fontsize=15, ha="center")
    titles(fig, title, sub, foot)
    fig.canvas.draw()
    save(fig, axes[0], path, {}, texts)


def signal_panel(df, w, path, title, sub, foot=FOOT, band=1.05, n=10):
    """Top: market index with buys (first day held) and sells. Bottom: VIX vs its n-day average x band."""
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(16, 9), dpi=120, facecolor=BG, sharex=True,
                                 gridspec_kw={"height_ratios": [1.5, 1]})
    fig.subplots_adjust(left=0.08, right=0.96, top=0.80, bottom=0.11, hspace=0.08)
    for ax in (a1, a2):
        ax.set_facecolor(BG)
        ax.tick_params(colors=MUTED, labelsize=15)
        for s in ax.spines.values():
            s.set_color(GRID)
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(color=GRID, lw=0.8, alpha=0.6)
    px, vix = df["px"], df["vix"]
    a1.plot(px.index, px, color=FG, lw=2)
    on = w > 0
    for s, e in _spans(on):
        a1.axvspan(s, e, color=YELLOW, alpha=0.18, lw=0)
    buys = on & ~on.shift(1, fill_value=False)
    sells = ~on & on.shift(1, fill_value=False)
    a1.scatter(px.index[buys.to_numpy()], px[buys], marker="^", s=170, color=YELLOW, zorder=5, label="buy at the close")
    a1.scatter(px.index[sells.to_numpy()], px[sells], marker="v", s=170, color=TEAL, zorder=5, label="sell at the close")
    a1.legend(loc="upper left", frameon=False, labelcolor=FG, fontsize=16, ncol=2)
    a1.set_ylabel("US market", color=MUTED, fontsize=16)
    ma = df["vix_ma"] * band
    a2.plot(vix.index, vix, color=CORAL, lw=2, label="VIX")
    a2.plot(ma.index, ma, color=MUTED, lw=1.6, ls="--", label=f"{n}-day average + {band - 1:.0%}")
    a2.legend(loc="upper left", frameon=False, labelcolor=FG, fontsize=16, ncol=2)
    a2.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    titles(fig, title, sub, foot)
    save(fig, a1, path, {f"buy{i}": (d, px.loc[d]) for i, d in enumerate(px.index[buys.to_numpy()])})


def _spans(on):
    out, start, prev = [], None, None
    for d, v in on.items():
        if v and start is None:
            start = d
        if not v and start is not None:
            out.append((start, prev))
            start = None
        prev = d
    if start is not None:
        out.append((start, prev))
    return out


def sorted_bars(vals, colors, line, path, title, sub, foot=FOOT):
    import numpy as np
    fig, ax = figure()
    fig.subplots_adjust(left=0.08, right=0.97, top=0.78, bottom=0.10)
    order = np.argsort(vals)
    ax.bar(np.arange(len(vals)), np.asarray(vals)[order], color=np.asarray(colors)[order], width=0.85)
    ax.axhline(line[0], color=YELLOW, lw=3)
    t = ax.text(1, line[0], line[1], color=YELLOW, fontsize=19, va="bottom", weight="bold")
    ax.set_xticks([])
    ax.set_xlabel("each bar = one setting we tried, sorted", color=MUTED, fontsize=16)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0%}"))
    titles(fig, title, sub, foot)
    save(fig, ax, path, {}, {"line": t})
