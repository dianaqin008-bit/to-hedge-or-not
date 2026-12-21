"""Return and risk measures for a daily price series.

Every function takes a pandas Series of prices indexed by date. Returns are
decimals everywhere in this module (5% is 0.05).
"""

from __future__ import annotations

import pandas as pd

TRADING_DAYS_PER_YEAR = 252
DAYS_PER_YEAR = 365.25


def daily_returns(prices: pd.Series) -> pd.Series:
    """Percentage change from one trading day to the next."""
    return prices.pct_change().dropna()


def total_return(prices: pd.Series) -> float:
    """Growth from the first price to the last (0.50 means +50%)."""
    return prices.iloc[-1] / prices.iloc[0] - 1


def annualized_return(prices: pd.Series) -> float:
    """The constant yearly return that gives the same total growth.

    Also called CAGR. Two years that return +21% in total annualize to 10%,
    not 10.5%, because the second year's gain compounds on the first.
    """
    years = (prices.index[-1] - prices.index[0]).days / DAYS_PER_YEAR
    if years <= 0:
        raise ValueError("need prices on at least two different dates")
    return (1 + total_return(prices)) ** (1 / years) - 1


def annualized_volatility(prices: pd.Series) -> float:
    """Standard deviation of daily returns, scaled to a year.

    Daily volatility is multiplied by the square root of 252 trading days.
    That scaling assumes one day's return does not predict the next.
    """
    return daily_returns(prices).std() * TRADING_DAYS_PER_YEAR**0.5


def drawdown(prices: pd.Series) -> pd.Series:
    """How far each day's price sits below the highest price seen so far.

    0 means a new high; -0.20 means 20% below the previous peak.
    """
    return prices / prices.cummax() - 1


def max_drawdown(prices: pd.Series) -> float:
    """The worst peak-to-trough fall over the whole series (a negative number)."""
    return drawdown(prices).min()


def year_end_values(series: pd.Series) -> pd.Series:
    """The last value of each calendar year, indexed by year."""
    return series.groupby(series.index.year).last()


def calendar_year_returns(prices: pd.Series) -> pd.Series:
    """Return for each complete calendar year, indexed by year.

    A year's return runs from the last price of the previous year to the last
    price of that year. The first year is dropped because it has no previous
    year-end to start from, and the final year is dropped because the data
    cannot show that it is over.
    """
    returns = year_end_values(prices).pct_change()
    return returns.iloc[1:-1]


def summary(prices: pd.Series) -> dict:
    """The three headline numbers for one fund."""
    return {
        "annualized_return": annualized_return(prices),
        "annualized_volatility": annualized_volatility(prices),
        "max_drawdown": max_drawdown(prices),
    }


def summary_table(pair: pd.DataFrame) -> pd.DataFrame:
    """Headline numbers for the unhedged and hedged fund, one row each."""
    return pd.DataFrame({name: summary(pair[name]) for name in pair.columns}).T
