"""The gap decomposition, checked against numbers worked out by hand."""

import pandas as pd
import pytest

from to_hedge_or_not.gap import decompose_gap, fx_fit, yearly_gap_table


def test_perfect_free_hedge_leaves_no_residual():
    # US stocks +10% in US dollars, US dollar +5% against the Canadian dollar.
    # Unhedged: 1.10 x 1.05 - 1 = 15.5%. A perfect free hedge returns 10%.
    parts = decompose_gap(unhedged_return=0.155, hedged_return=0.10, fx_change=0.05)
    assert parts["usd_return"] == pytest.approx(0.10)
    assert parts["gap"] == pytest.approx(0.055)
    assert parts["fx_effect"] == pytest.approx(0.055)  # all of the gap is currency
    assert parts["residual"] == pytest.approx(0.0)


def test_hedging_cost_shows_up_as_the_residual():
    # Same year, but the hedged fund returned 9%: it fell 1 point short.
    parts = decompose_gap(unhedged_return=0.155, hedged_return=0.09, fx_change=0.05)
    assert parts["gap"] == pytest.approx(0.065)
    assert parts["fx_effect"] == pytest.approx(0.055)
    assert parts["residual"] == pytest.approx(0.01)


def test_falling_us_dollar_makes_the_fx_effect_negative():
    # US stocks +20%, US dollar -10%: unhedged = 1.20 x 0.90 - 1 = +8%.
    parts = decompose_gap(unhedged_return=0.08, hedged_return=0.20, fx_change=-0.10)
    assert parts["fx_effect"] == pytest.approx(-0.12)
    assert parts["gap"] == pytest.approx(-0.12)
    assert parts["residual"] == pytest.approx(0.0)


@pytest.mark.parametrize(
    "unhedged, hedged, fx",
    [(0.25, 0.30, -0.05), (-0.12, -0.19, 0.07), (0.03, -0.07, 0.09), (0.0, 0.0, 0.0)],
)
def test_the_two_pieces_always_add_up_to_the_gap(unhedged, hedged, fx):
    parts = decompose_gap(unhedged, hedged, fx)
    assert parts["fx_effect"] + parts["residual"] == pytest.approx(parts["gap"])


def test_yearly_gap_table_on_made_up_year_end_prices():
    dates = pd.to_datetime(["2020-12-31", "2021-12-31", "2022-12-30", "2023-01-03"])
    # 2021: US stocks +10%, US dollar +5%, hedge costs nothing.
    # 2022: US stocks -20%, US dollar +10%, hedged fund falls 1 point short.
    pair = pd.DataFrame(
        {
            "unhedged": [100, 115.5, 115.5 * 0.80 * 1.10, 100],
            "hedged": [100, 110, 110 * (1 - 0.20 - 0.01), 100],
        },
        index=dates,
    )
    usdcad = pd.Series([1.25, 1.3125, 1.44375, 1.44], index=dates)

    table = yearly_gap_table(pair, usdcad)

    assert list(table.index) == [2021, 2022]  # 2023 is not a complete year
    assert table.loc[2021, "fx_change"] == pytest.approx(0.05)
    assert table.loc[2021, "gap"] == pytest.approx(0.055)
    assert table.loc[2021, "residual"] == pytest.approx(0.0)
    assert table.loc[2022, "unhedged"] == pytest.approx(-0.12)
    assert table.loc[2022, "hedged"] == pytest.approx(-0.21)
    assert table.loc[2022, "fx_effect"] == pytest.approx(0.08)  # -12% minus -20%
    assert table.loc[2022, "residual"] == pytest.approx(0.01)


def test_fx_fit_recovers_a_known_line():
    fx_change = pd.Series([-0.05, 0.0, 0.05, 0.10])
    gap = 0.01 + 1.1 * fx_change  # exactly on a line, so R-squared is 1
    fit = fx_fit(gap, fx_change)
    assert fit["slope"] == pytest.approx(1.1)
    assert fit["intercept"] == pytest.approx(0.01)
    assert fit["r_squared"] == pytest.approx(1.0)


def test_fx_fit_r_squared_by_hand():
    # x = 1, 2, 3 and y = 1, 3, 2: the correlation is 0.5, so R-squared is 0.25.
    fit = fx_fit(pd.Series([1.0, 3.0, 2.0]), pd.Series([1.0, 2.0, 3.0]))
    assert fit["slope"] == pytest.approx(0.5)
    assert fit["r_squared"] == pytest.approx(0.25)
