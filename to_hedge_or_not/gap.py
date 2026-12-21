"""Split the unhedged-minus-hedged return gap into currency and "everything else".

The idea, for one period:

    unhedged return = (1 + US-dollar return) x (1 + change in USD/CAD) - 1

A Canadian holding the unhedged fund earns the index return in US dollars and
then converts back, so a rising US dollar adds to the return. A perfect, free
hedge would remove the second factor and leave just the US-dollar return.

So we can back out the US-dollar return from the unhedged fund and compare it
with what the hedged fund actually delivered:

    US-dollar return = (1 + unhedged) / (1 + FX change) - 1
    FX effect        = unhedged - US-dollar return
    residual         = US-dollar return - hedged
    gap              = unhedged - hedged = FX effect + residual   (exactly)

The residual is how far the hedged fund fell short of a perfect, free hedge.
It collects the cost of hedging (driven by the gap between Canadian and US
short-term interest rates), any difference in fees between the two funds, and
tracking and timing noise.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from to_hedge_or_not.metrics import calendar_year_returns, year_end_values


def decompose_gap(unhedged_return: float, hedged_return: float, fx_change: float) -> dict:
    """Split one period's return gap into the FX effect and the residual.

    All inputs are decimals. `fx_change` is the change in USD/CAD quoted as
    Canadian dollars per US dollar (+0.05 means the US dollar rose 5%).
    """
    usd_return = (1 + unhedged_return) / (1 + fx_change) - 1
    return {
        "gap": unhedged_return - hedged_return,
        "fx_effect": unhedged_return - usd_return,
        "residual": usd_return - hedged_return,
        "usd_return": usd_return,
    }


def yearly_gap_table(pair: pd.DataFrame, usdcad: pd.Series) -> pd.DataFrame:
    """One row per complete calendar year for one pair of funds.

    `pair` has columns 'unhedged' and 'hedged'. `usdcad` must cover the same
    dates, so that each year's FX change is measured between the same two
    year-end days as the fund returns.
    """
    usdcad = usdcad.reindex(pair.index)
    table = pd.DataFrame(
        {
            "unhedged": calendar_year_returns(pair["unhedged"]),
            "hedged": calendar_year_returns(pair["hedged"]),
            "fx_change": year_end_values(usdcad).pct_change(),
        }
    ).dropna()
    parts = [
        decompose_gap(row.unhedged, row.hedged, row.fx_change) for row in table.itertuples()
    ]
    for column in ("gap", "fx_effect", "residual"):
        table[column] = [part[column] for part in parts]
    table.index.name = "year"
    return table


def fx_fit(gap: pd.Series, fx_change: pd.Series) -> dict:
    """How closely the yearly gap follows the yearly move in USD/CAD.

    Fits the straight line  gap = intercept + slope x fx_change.
    R-squared is the share of the year-to-year variation in the gap that the
    line accounts for (1.0 would mean currency explains all of it). Expect a
    slope a little above 1: in a year when stocks rise, the currency gain is
    earned on the stock gain as well as on the starting amount.
    """
    slope, intercept = np.polyfit(fx_change, gap, 1)
    correlation = np.corrcoef(fx_change, gap)[0, 1]
    return {
        "slope": float(slope),
        "intercept": float(intercept),
        "r_squared": float(correlation**2),
    }


# TODO(you): stretch goal 1 - rolling correlation between USD/CAD and US stocks.
#   Why do unhedged funds often fall less for Canadians in a crash? Because the
#   US dollar tends to rise when stocks fall. To show it:
#     1. Get the index in US dollars. You can back it out day by day with
#        `decompose_gap`-style maths: (1 + unhedged daily return) / (1 + daily
#        USD/CAD change) - 1, or download ^GSPC or SPY from yfinance.
#     2. daily_returns(usd_index).rolling(126).corr(daily_returns(usdcad))
#     3. Plot it and mark March 2020 and 2022. Expect it to be negative most
#        of the time, and most negative in sell-offs.
#   Careful: the Bank of Canada rate is not measured at the 4 pm close, so
#   daily correlations are noisier than weekly ones. Try weekly returns too.


# TODO(you): stretch goal 2 - compare the residual with the interest-rate gap.
#   Theory (covered interest parity) says hedging USD back to CAD costs about
#   the US short rate minus the Canadian short rate, per year. To test it:
#     1. Canadian rate: Bank of Canada Valet series V39079 (policy rate), with
#        `valet.fetch_series`. US rate: FRED series DFF (fed funds), which has
#        a CSV link that needs no key:
#        https://fred.stlouisfed.org/graph/fredgraph.csv?id=DFF
#     2. Average each over the calendar year and take US minus Canada.
#     3. Put it next to the `residual` column from `yearly_gap_table`. Do
#        they move together? Look up each fund's MER on its fact sheet first,
#        so you know whether fees explain any of the residual.
