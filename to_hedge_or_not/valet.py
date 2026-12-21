"""Small client for the Bank of Canada Valet API, used here for USD/CAD.

Docs: https://www.bankofcanada.ca/valet/docs
No API key is needed. The rate is quoted as Canadian dollars per US dollar,
so a HIGHER number means the US dollar got stronger (good for a Canadian who
holds US assets without a hedge).
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import requests

BASE_URL = "https://www.bankofcanada.ca/valet"
HEADERS = {"User-Agent": "portfolio-research-client"}

# The Bank of Canada changed how it publishes exchange rates in 2017, so the
# history lives in two series that have to be joined.
NOON_RATE = "IEXE0101"  # legacy noon rate, ends 2017-04-28
DAILY_AVERAGE = "FXUSDCAD"  # daily average rate, starts 2017-01-03


def parse_observations(payload: dict, series_id: str) -> pd.Series:
    """Turn a Valet JSON response into a date-indexed Series of floats."""
    dates, values = [], []
    for obs in payload.get("observations", []):
        point = obs.get(series_id)
        if not point or point.get("v") in (None, ""):
            continue  # some dates have no value for a given series
        dates.append(obs["d"])
        values.append(float(point["v"]))
    return pd.Series(values, index=pd.to_datetime(dates), name=series_id).sort_index()


def fetch_series(
    series_id: str,
    start_date: str | None = None,
    cache_dir: Path | None = None,
    timeout: float = 30,
) -> pd.Series:
    """Download one series, or read it from `cache_dir` if it is already there.

    `start_date` is 'YYYY-MM-DD'; omit it for all history.
    """
    cache_file = cache_dir / f"valet_{series_id}.json" if cache_dir else None
    if cache_file and cache_file.exists():
        return parse_observations(json.loads(cache_file.read_text()), series_id)

    params = {"start_date": start_date} if start_date else {}
    response = requests.get(
        f"{BASE_URL}/observations/{series_id}/json",
        params=params,
        headers=HEADERS,
        timeout=timeout,
    )
    response.raise_for_status()
    payload = response.json()
    if cache_file:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps(payload))
    return parse_observations(payload, series_id)


def splice_usdcad(noon: pd.Series, daily: pd.Series) -> pd.Series:
    """Join the two USD/CAD series into one history.

    The noon rate is used up to the day before the daily-average series starts,
    and the daily average from then on. On the days where both exist they
    differ by a few tenths of a cent, because they are measured at different
    times of day.
    """
    first_daily = daily.index.min()
    joined = pd.concat([noon[noon.index < first_daily], daily])
    return joined.rename("USDCAD")


def fetch_usdcad(start_date: str, cache_dir: Path | None = None) -> pd.Series:
    """Daily USD/CAD (Canadian dollars per US dollar) from `start_date` to today."""
    noon = fetch_series(NOON_RATE, start_date, cache_dir)
    daily = fetch_series(DAILY_AVERAGE, start_date, cache_dir)
    return splice_usdcad(noon, daily)
