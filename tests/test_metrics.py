"""The inputs here are made-up prices, small enough to check by hand."""

import pandas as pd
import pytest

from to_hedge_or_not.metrics import (
    annualized_return,
    annualized_volatility,
    calendar_year_returns,
    daily_returns,
    drawdown,
    max_drawdown,
    summary_table,
    total_return,
)


def prices(values, dates):
    return pd.Series(values, index=pd.to_datetime(dates), dtype=float)


def test_daily_returns_by_hand():
    series = prices([100, 110, 99], ["2024-01-02", "2024-01-03", "2024-01-04"])
    # 100 -> 110 is +10%, 110 -> 99 is -10%.
    assert list(daily_returns(series)) == pytest.approx([0.10, -0.10])


def test_total_return_by_hand():
    series = prices([100, 110, 99, 121], ["2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05"])
    assert total_return(series) == pytest.approx(0.21)


def test_annualized_return_compounds():
    # +21% over two years is 10% a year, because 1.10 x 1.10 = 1.21.
    series = prices([100, 121], ["2021-01-01", "2023-01-01"])
    assert annualized_return(series) == pytest.approx(0.10, abs=0.001)


def test_annualized_return_of_one_year_is_the_total_return():
    series = prices([200, 230], ["2022-06-30", "2023-06-30"])
    assert annualized_return(series) == pytest.approx(0.15, abs=0.001)


def test_annualized_return_needs_two_dates():
    with pytest.raises(ValueError):
        annualized_return(prices([100], ["2024-01-02"]))


def test_annualized_volatility_by_hand():
    # Daily returns are exactly +1%, -1%, +1%, -1%. Their mean is 0, so the
    # sample variance is 4 x 0.0001 / (4 - 1) and the daily standard deviation
    # is 0.011547. Times the square root of 252 gives 0.18330.
    values = [100.0]
    for change in (0.01, -0.01, 0.01, -0.01):
        values.append(values[-1] * (1 + change))
    series = prices(values, pd.bdate_range("2024-01-01", periods=5))
    assert annualized_volatility(series) == pytest.approx(0.18330, abs=1e-5)


def test_drawdown_and_max_drawdown_by_hand():
    series = prices([100, 120, 90, 108, 130], pd.bdate_range("2024-01-01", periods=5))
    # Peak so far: 100, 120, 120, 120, 130.
    assert list(drawdown(series)) == pytest.approx([0, 0, -0.25, -0.10, 0])
    assert max_drawdown(series) == pytest.approx(-0.25)  # 120 down to 90


def test_max_drawdown_is_zero_when_prices_only_rise():
    series = prices([1, 2, 3], pd.bdate_range("2024-01-01", periods=3))
    assert max_drawdown(series) == 0


def test_calendar_year_returns_use_year_end_prices_and_complete_years_only():
    series = prices(
        [100, 110, 100, 132, 120, 125],
        ["2021-12-30", "2021-12-31", "2022-06-15", "2022-12-30", "2023-12-29", "2024-03-01"],
    )
    yearly = calendar_year_returns(series)
    # 2021 has no earlier year-end to start from and 2024 is not over.
    assert list(yearly.index) == [2022, 2023]
    assert yearly[2022] == pytest.approx(132 / 110 - 1)  # +20%
    assert yearly[2023] == pytest.approx(120 / 132 - 1)  # -9.09%


def test_summary_table_has_one_row_per_fund():
    dates = pd.bdate_range("2024-01-01", periods=4)
    pair = pd.DataFrame({"unhedged": [100, 101, 99, 103], "hedged": [100, 102, 97, 101]}, index=dates)
    table = summary_table(pair.astype(float))
    assert list(table.index) == ["unhedged", "hedged"]
    assert list(table.columns) == ["annualized_return", "annualized_volatility", "max_drawdown"]
    assert table.loc["hedged", "max_drawdown"] == pytest.approx(97 / 102 - 1)
