"""Download, clean and save the prices this project uses.

The notebook builds `data/processed/prices.csv` the first time it runs (about a
minute) and reads that small file afterwards, so later runs are offline and
give the same answer. `python -m to_hedge_or_not.data` rebuilds it by hand.

The file stays on your machine and is not committed: Yahoo's terms cover
personal use and do not clearly allow passing its data on.

Prices are Yahoo Finance "adjusted close" values: the closing price with
distributions added back, so the change between two dates is a total return.
"""

from __future__ import annotations

import time
from pathlib import Path

import pandas as pd

from to_hedge_or_not import valet

PROJECT_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_DIR / "data" / "raw"  # cached downloads, not committed
PRICES_FILE = PROJECT_DIR / "data" / "processed" / "prices.csv"

# The sample is pinned so that everyone who runs the project gets the same numbers.
END_DATE = "2026-12-18"  # last complete trading day when the results were written

# Each pair is two Canadian-listed ETFs that track the same US index. The only
# intended difference is that the hedged one removes the USD/CAD exposure.
#
# `start` overrides the first date used for a pair. XUS.TO has stale quotes
# (Yahoo repeats an old price on days with zero volume) from 2014-12-08 to
# 2015-12-17, which would distort its 2014 and 2015 returns, so that pair
# starts at the last trading day of 2015.
PAIRS = [
    {"name": "Vanguard", "unhedged": "VFV.TO", "hedged": "VSP.TO", "start": None},
    {"name": "iShares", "unhedged": "XUS.TO", "hedged": "XSP.TO", "start": "2015-12-31"},
    {"name": "BMO", "unhedged": "ZSP.TO", "hedged": "ZUE.TO", "start": None},
]
TICKERS = [pair[side] for pair in PAIRS for side in ("unhedged", "hedged")]


def download_history(ticker: str, raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """Full daily history for one ticker from Yahoo Finance, cached as a CSV."""
    cache_file = raw_dir / f"{ticker}.csv"
    if cache_file.exists():
        return pd.read_csv(cache_file, index_col="date", parse_dates=True)

    import yfinance as yf  # only needed when downloading, not for the analysis

    history = yf.Ticker(ticker).history(period="max", auto_adjust=False)
    if history.empty:
        raise RuntimeError(f"Yahoo Finance returned no data for {ticker}")
    history.index = history.index.tz_localize(None).normalize()
    history.index.name = "date"
    raw_dir.mkdir(parents=True, exist_ok=True)
    history.to_csv(cache_file)
    time.sleep(1)  # be polite between downloads
    return history


def undo_phantom_splits(history: pd.DataFrame) -> pd.DataFrame:
    """Reverse "splits" that Yahoo recorded for reinvested distributions.

    At year-end a Canadian ETF sometimes pays a distribution in new units and
    immediately consolidates the units again. Nothing changes for the investor:
    same number of units, same price. Yahoo records some of these as a reverse
    split with a ratio just under 1 (XSP.TO shows 0.972 on 2021-12-30) and
    scales every earlier price up to match, which creates a fake one-day loss.

    A real reverse split is never that close to 1, so any ratio between 0.9
    and 1 is treated as a phantom and the scaling is undone.
    """
    fixed = history.copy()
    ratios = fixed["Stock Splits"]
    for date, ratio in ratios[(ratios > 0.9) & (ratios < 1)].items():
        before = fixed.index < date
        fixed.loc[before, ["Close", "Adj Close"]] *= ratio
    return fixed


def zero_volume_days(history: pd.DataFrame) -> pd.DatetimeIndex:
    """Dates with no reported trading, where the price may be a stale repeat."""
    return history.index[history["Volume"] == 0]


def build_dataset(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """One table: a column of adjusted prices per ETF, plus USD/CAD.

    The exchange rate is matched to ETF trading days. On the few days the
    Toronto exchange is open but the Bank of Canada publishes nothing, the
    previous day's rate is carried forward.
    """
    columns = {}
    for ticker in TICKERS:
        history = undo_phantom_splits(download_history(ticker, raw_dir))
        columns[ticker] = history["Adj Close"]
    prices = pd.DataFrame(columns).sort_index()

    # Keep rows from the day the first complete pair exists.
    first_dates = [
        prices[[pair["unhedged"], pair["hedged"]]].dropna().index.min() for pair in PAIRS
    ]
    prices = prices[(prices.index >= min(first_dates)) & (prices.index <= END_DATE)]

    start = (prices.index.min() - pd.Timedelta(days=10)).strftime("%Y-%m-%d")
    usdcad = valet.fetch_usdcad(start, raw_dir)
    prices["USDCAD"] = usdcad.reindex(prices.index, method="ffill")
    prices.index.name = "date"
    return prices.round(4)


def load_prices(path: Path = PRICES_FILE) -> pd.DataFrame:
    """Read the saved table of adjusted prices and USD/CAD."""
    return pd.read_csv(path, index_col="date", parse_dates=True)


def save_prices(table: pd.DataFrame, path: Path = PRICES_FILE) -> None:
    """Write the table that `load_prices` reads."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(path)


def ensure_prices(path: Path = PRICES_FILE) -> pd.DataFrame:
    """The price table, downloaded and cleaned the first time it is needed."""
    if not Path(path).exists():
        print("No saved prices yet. Downloading from Yahoo Finance and the "
              "Bank of Canada (about a minute)...")
        save_prices(build_dataset(), path)
    return load_prices(path)


def pair_prices(prices: pd.DataFrame, pair: dict) -> pd.DataFrame:
    """The two funds of one pair over the period where both have clean data.

    Columns are renamed to 'unhedged' and 'hedged' so the same code works for
    every pair.
    """
    both = prices[[pair["unhedged"], pair["hedged"]]].dropna()
    both.columns = ["unhedged", "hedged"]
    if pair["start"]:
        both = both[both.index >= pair["start"]]
    return both


def print_quality_report(raw_dir: Path = RAW_DIR) -> None:
    """Print what a careful analyst would check before trusting the prices."""
    for ticker in TICKERS:
        history = download_history(ticker, raw_dir)
        stale = zero_volume_days(history)
        splits = history["Stock Splits"]
        phantom = splits[(splits > 0.9) & (splits < 1)]
        print(
            f"{ticker}: {history.index.min():%Y-%m-%d} to {history.index.max():%Y-%m-%d}, "
            f"{len(stale)} zero-volume days"
            + (f" ({stale.min():%Y-%m-%d} to {stale.max():%Y-%m-%d})" if len(stale) else "")
            + "".join(f", phantom split {r} on {d:%Y-%m-%d}" for d, r in phantom.items())
        )


if __name__ == "__main__":
    print_quality_report()
    table = build_dataset()
    save_prices(table)
    print(f"Saved {len(table)} rows, {table.index.min():%Y-%m-%d} to "
          f"{table.index.max():%Y-%m-%d}, to {PRICES_FILE.relative_to(PROJECT_DIR)}")
