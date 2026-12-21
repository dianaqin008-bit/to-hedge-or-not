"""Cleaning steps on made-up data, plus checks on the downloaded price file.

The last two tests need the real prices and are skipped until they have been
downloaded (the notebook does that on its first run).

Nothing here touches the network.
"""

import pandas as pd
import pytest

from to_hedge_or_not import data
from to_hedge_or_not.valet import parse_observations, splice_usdcad


def test_undo_phantom_splits_removes_the_fake_loss():
    # Made-up fund: the true price is flat at 50. Yahoo recorded a 0.98
    # "split" on day 3 and scaled the two earlier prices up by 1 / 0.98.
    dates = pd.bdate_range("2021-12-28", periods=4)
    history = pd.DataFrame(
        {
            "Close": [50 / 0.98, 50 / 0.98, 50.0, 50.0],
            "Adj Close": [50 / 0.98, 50 / 0.98, 50.0, 50.0],
            "Stock Splits": [0.0, 0.0, 0.98, 0.0],
        },
        index=dates,
    )
    fixed = data.undo_phantom_splits(history)
    assert list(fixed["Adj Close"]) == pytest.approx([50, 50, 50, 50])
    assert history["Close"].iloc[0] == pytest.approx(50 / 0.98)  # input untouched


def test_real_splits_are_left_alone():
    dates = pd.bdate_range("2024-08-07", periods=3)
    history = pd.DataFrame(
        {"Close": [45.0, 45.5, 45.2], "Adj Close": [44.0, 44.5, 44.2], "Stock Splits": [0, 2.0, 0]},
        index=dates,
    )
    pd.testing.assert_frame_equal(data.undo_phantom_splits(history), history)


def test_zero_volume_days():
    dates = pd.bdate_range("2015-01-05", periods=3)
    history = pd.DataFrame({"Volume": [1200, 0, 300]}, index=dates)
    assert list(data.zero_volume_days(history)) == [dates[1]]


def test_pair_prices_keeps_common_dates_and_respects_the_start():
    dates = pd.bdate_range("2015-12-29", periods=4)
    prices = pd.DataFrame({"AAA": [None, 10, 11, 12], "BBB": [20, 21, 22, 23.0]}, index=dates)
    both = data.pair_prices(prices, {"unhedged": "AAA", "hedged": "BBB", "start": None})
    assert list(both.columns) == ["unhedged", "hedged"]
    assert both.index[0] == dates[1]  # AAA has no price on the first day

    later = data.pair_prices(prices, {"unhedged": "AAA", "hedged": "BBB", "start": "2015-12-31"})
    assert later.index[0] == pd.Timestamp("2015-12-31")


# Shape copied from a real Valet response.
PAYLOAD = {
    "observations": [
        {"d": "2017-01-04", "FXUSDCAD": {"v": "1.3315"}},
        {"d": "2017-01-03", "FXUSDCAD": {"v": "1.3435"}},
        {"d": "2017-01-02"},  # a date with no value for this series
    ]
}


def test_parse_observations_returns_sorted_floats():
    series = parse_observations(PAYLOAD, "FXUSDCAD")
    assert list(series.values) == [1.3435, 1.3315]
    assert series.index.is_monotonic_increasing
    assert parse_observations({}, "FXUSDCAD").empty


def test_splice_usdcad_switches_series_on_the_first_daily_date():
    noon = pd.Series(
        [1.3427, 1.3438, 1.3293], index=pd.to_datetime(["2016-12-30", "2017-01-03", "2017-01-04"])
    )
    daily = pd.Series([1.3435, 1.3315], index=pd.to_datetime(["2017-01-03", "2017-01-04"]))
    joined = splice_usdcad(noon, daily)
    assert list(joined.values) == [1.3427, 1.3435, 1.3315]
    assert joined.index.is_unique


def test_ensure_prices_reads_the_saved_file_without_downloading(tmp_path, monkeypatch):
    path = tmp_path / "prices.csv"
    made_up = pd.DataFrame({"AAA": [10.0, 11.0]}, index=pd.bdate_range("2024-01-02", periods=2))
    made_up.index.name = "date"
    data.save_prices(made_up, path)

    def no_download(*args, **kwargs):
        raise AssertionError("a saved file must not be downloaded again")

    monkeypatch.setattr(data, "build_dataset", no_download)
    assert data.ensure_prices(path)["AAA"].tolist() == [10.0, 11.0]


def test_ensure_prices_builds_the_file_once_when_nothing_is_saved(tmp_path, monkeypatch):
    made_up = pd.DataFrame({"AAA": [10.0, 11.0]}, index=pd.bdate_range("2024-01-02", periods=2))
    made_up.index.name = "date"
    monkeypatch.setattr(data, "build_dataset", lambda: made_up)
    path = tmp_path / "processed" / "prices.csv"
    assert data.ensure_prices(path)["AAA"].tolist() == [10.0, 11.0]
    assert path.exists()


needs_prices = pytest.mark.skipif(
    not data.PRICES_FILE.exists(),
    reason="no prices downloaded yet: run python -m to_hedge_or_not.data",
)


@needs_prices
def test_saved_prices_file_is_complete():
    prices = data.load_prices()
    assert list(prices.columns) == data.TICKERS + ["USDCAD"]
    assert prices.index.is_monotonic_increasing and prices.index.is_unique
    assert prices["USDCAD"].notna().all()
    for pair in data.PAIRS:
        both = data.pair_prices(prices, pair)
        assert len(both) > 2500  # more than ten years of trading days
        assert (both > 0).all().all()


@needs_prices
def test_saved_exchange_rate_matches_published_bank_of_canada_values():
    # Year-end USD/CAD rates as published by the Bank of Canada.
    usdcad = data.load_prices()["USDCAD"]
    assert usdcad["2021-12-31"] == pytest.approx(1.2678)
    assert usdcad["2022-12-30"] == pytest.approx(1.3544)
    assert usdcad["2022-12-30"] / usdcad["2021-12-31"] - 1 == pytest.approx(0.0683, abs=0.0001)
