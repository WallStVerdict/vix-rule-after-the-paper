"""Open data only: the VIX from FRED, the US stock market from the Ken French data library, a short S&P 500 tail from FRED.

Every file is downloaded on first run into data/ (none of it is ours to redistribute) and checked against data.sha256.
The FRED requests are pinned to an end date (END), so the same request returns the same rows unless FRED revises them.
`python data.py --refresh` downloads again and rewrites data.sha256.

The market series we trade:
  - Ken French daily market return (Mkt-RF + RF): the whole US stock market, value-weighted, dividends included (CRSP).
    Our stand-in for SPY. It ends on the last day of the library's CRSP vintage (30 Sep 2026 for vintage 202609).
  - After that day, FRED's S&P 500 index (SP500), price only (no dividends), to END. Marked src="sp500" in the frame.
  - Cash earns the 1-month T-bill (Ken French RF); after the vintage ends, the 3-month T-bill (FRED DTB3) / 252.
"""
import hashlib
import io
import re
import sys
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
SUMS = HERE / "data.sha256"
END = "2026-11-17"   # the last day FRED had a VIX close when we pulled (19 Nov 2026)
UA = "vix-rule-after-the-paper (research; 351215329+WallStVerdict@users.noreply.github.com)"
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd={start}&coed=" + END
KF = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_daily_CSV.zip"
FILES = {
    "VIXCLS.csv": FRED.format(sid="VIXCLS", start="1990-01-01"),    # CBOE VIX, daily close
    "SP500.csv": FRED.format(sid="SP500", start="2016-01-01"),      # S&P 500 price index (FRED keeps 10 years)
    "DTB3.csv": FRED.format(sid="DTB3", start="2016-01-01"),        # 3-month T-bill, % a year
    "F-F_Research_Data_Factors_daily.csv": KF,                      # Mkt-RF, RF, daily, in %
}


def sha256(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=90) as r:
        return r.read()


def download(name):
    raw = _get(FILES[name])
    if name.startswith("F-F"):
        z = zipfile.ZipFile(io.BytesIO(raw))
        member = next(m for m in z.namelist() if m.lower() == name.lower())
        raw = z.read(member)
    (DATA / name).write_bytes(raw)


def fetch(refresh=False):
    DATA.mkdir(exist_ok=True)
    known = {}
    if SUMS.exists():
        for line in SUMS.read_text().splitlines():
            if line.strip():
                h, f = line.split()
                known[Path(f).name] = h
    for name in FILES:
        if refresh or not (DATA / name).exists():
            print(f"      download {name}", flush=True)
            download(name)
        h = sha256(DATA / name)
        if name in known and known[name] != h and not refresh:
            print(f"      WARNING {name} does not match data.sha256: these are not the published numbers")
            continue
        known[name] = h
    if refresh or not SUMS.exists():
        SUMS.write_text("".join(f"{known[n]}  data/{n}\n" for n in FILES))
    head = (DATA / "F-F_Research_Data_Factors_daily.csv").read_text(errors="replace")
    m = re.search(r"(\d{6}) CRSP", head)
    return f"FRED to {END}; Ken French CRSP vintage {m.group(1) if m else '?'}"


def _fred(name):
    df = pd.read_csv(DATA / name, na_values=".")
    df.columns = ["date", "v"]
    df["date"] = pd.to_datetime(df["date"])
    return df.dropna().set_index("date")["v"].astype(float)


def _kf():
    rows, header = [], None
    for line in (DATA / "F-F_Research_Data_Factors_daily.csv").read_text(errors="replace").splitlines():
        if line.startswith(","):
            header = [c.strip() for c in line.split(",")[1:]]
            continue
        if header and re.match(r"^\s*\d{8}\s*,", line):
            parts = [c.strip() for c in line.split(",")]
            rows.append([parts[0]] + [float(x) for x in parts[1:]])
    df = pd.DataFrame(rows, columns=["date"] + header)
    df["date"] = pd.to_datetime(df["date"], format="%Y%m%d")
    df = df.set_index("date") / 100.0
    return pd.DataFrame({"ret": df["Mkt-RF"] + df["RF"], "rf": df["RF"]})


def load():
    """Daily frame from 1990: ret (market total return), rf (cash), px (index level built from ret), vix, src."""
    vintage = fetch()
    kf = _kf()
    kf["src"] = "kf"
    sp = _fred("SP500.csv")
    tb = _fred("DTB3.csv")
    tail = pd.DataFrame({"ret": sp.pct_change()}).loc[sp.index > kf.index[-1]]
    tail["rf"] = (tb / 100.0 / 252).reindex(tail.index).ffill()
    tail["src"] = "sp500"
    mk = pd.concat([kf, tail])
    vix = _fred("VIXCLS.csv")
    df = mk.loc["1990-01-02":END].copy()
    # every market day is kept (dropping a day would drop its return); a missing VIX print carries the last one
    df["vix_missing"] = ~df.index.isin(vix.index)
    df["vix"] = vix.reindex(df.index).ffill()
    df["px"] = (1 + df["ret"]).cumprod() * 100
    assert df["ret"].notna().all() and df["rf"].notna().all(), "gap in the market series"
    return df, vintage, kf.index[-1]


if __name__ == "__main__":
    print(fetch(refresh="--refresh" in sys.argv))
    df, vintage, kf_end = load()
    print(df.head(2), df.tail(2), f"rows {len(df)}, Ken French ends {kf_end:%Y-%m-%d}", sep="\n")
