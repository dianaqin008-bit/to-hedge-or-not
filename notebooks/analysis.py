# ---
# jupyter:
#   jupytext:
#     text_representation:
#       extension: .py
#       format_name: percent
#   kernelspec:
#     display_name: Python 3
#     language: python
#     name: python3
# ---

# %% [markdown]
# # To Hedge or Not
#
# **Have currency-hedged US equity ETFs paid off for Canadian investors?**
#
# A Canadian who buys a US stock fund owns US dollars as well as US stocks. Fund
# companies sell two versions of the same S&P 500 fund on the Toronto exchange:
# one that leaves the currency alone (unhedged) and one that cancels it out
# (hedged to Canadian dollars). This notebook compares three such pairs and asks:
#
# 1. Which version returned more, and which was riskier?
# 2. In which years did hedging help, and in which did it hurt?
# 3. How much of the difference is simply the move in USD/CAD, and what is left over?
#
# The text under each chart describes what the first run showed, with prices up
# to 2026-12-18. If you rebuild the data, re-read those sentences against the new output.

# %% [markdown]
# ## Data
#
# | What | Source | Detail |
# |---|---|---|
# | ETF prices | Yahoo Finance via `yfinance` | Daily adjusted close (distributions added back), in Canadian dollars |
# | USD/CAD | Bank of Canada Valet API | `IEXE0101` noon rate to 2016, `FXUSDCAD` daily average from 2017 |
#
# | Fund family | Unhedged | Hedged to CAD |
# |---|---|---|
# | Vanguard | VFV | VSP |
# | iShares | XUS | XSP |
# | BMO | ZSP | ZUE |
#
# Two cleaning steps happen in `to_hedge_or_not/data.py` before the prices are saved:
#
# - Yahoo records a 0.972 "split" for XSP (and 0.998 for XUS) on 2021-12-30. It was a
#   year-end distribution paid in units and consolidated straight away, which does not
#   change the price. Left alone it makes XSP's 2021 return 24.2% when the other two
#   hedged funds show 27.9%. The scaling is undone.
# - XUS has 206 days with zero volume between 2014-12-08 and 2016-02-25, where Yahoo
#   repeats an old price. The iShares pair therefore starts on 2015-12-31.

# %%
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from IPython.display import display

# Works whether the notebook is run from the project folder or from notebooks/.
PROJECT_DIR = Path.cwd() if (Path.cwd() / "to_hedge_or_not").exists() else Path.cwd().parent
sys.path.insert(0, str(PROJECT_DIR))
FIGURES = PROJECT_DIR / "figures"
FIGURES.mkdir(exist_ok=True)

from to_hedge_or_not import charts, data, gap, metrics

charts.apply_style()
prices = data.ensure_prices()
usdcad = prices["USDCAD"]
print(f"{len(prices):,} trading days, {prices.index.min():%Y-%m-%d} to {prices.index.max():%Y-%m-%d}")


# %%
def as_percent(table: pd.DataFrame, decimals: int = 1) -> pd.DataFrame:
    """Decimals to percent for display only (0.05 becomes 5.0)."""
    return (table * 100).round(decimals)


pairs = {pair["name"]: data.pair_prices(prices, pair) for pair in data.PAIRS}
tickers = {pair["name"]: (pair["unhedged"], pair["hedged"]) for pair in data.PAIRS}

periods = pd.DataFrame(
    {
        "unhedged": {name: tickers[name][0] for name in pairs},
        "hedged": {name: tickers[name][1] for name in pairs},
        "first day": {name: f"{both.index.min():%Y-%m-%d}" for name, both in pairs.items()},
        "last day": {name: f"{both.index.max():%Y-%m-%d}" for name, both in pairs.items()},
        "years": {
            name: round((both.index.max() - both.index.min()).days / 365.25, 1)
            for name, both in pairs.items()
        },
    }
)
periods

# %% [markdown]
# Each pair is compared over its own common period: the days on which both funds
# have a usable price. The iShares period is shorter, so its numbers are not
# directly comparable with the other two.

# %% [markdown]
# ## 1. Return and risk over the whole period
#
# - **Annualized return**: the constant yearly return that gives the same total growth.
# - **Annualized volatility**: standard deviation of daily returns, times the square root of 252.
# - **Maximum drawdown**: the worst fall from a previous peak.

# %%
headline = pd.concat({name: metrics.summary_table(both) for name, both in pairs.items()})
headline.columns = ["annualized return (%)", "annualized volatility (%)", "maximum drawdown (%)"]
as_percent(headline)

# %% [markdown]
# In all three pairs the unhedged fund returned more per year, with lower
# volatility and a smaller maximum drawdown. For the two pairs that go back to
# 2012 the return difference is about 4 percentage points a year; for the iShares
# pair, which starts at the end of 2015, it is under 2.

# %%
MAIN = "Vanguard"  # the pair used for the charts; the tables cover all three
main_pair = pairs[MAIN]
labels = {
    "unhedged": f"{tickers[MAIN][0].removesuffix('.TO')} (unhedged)",
    "hedged": f"{tickers[MAIN][1].removesuffix('.TO')} (hedged to CAD)",
}

fig = charts.growth_of_10k(main_pair, labels)
fig.savefig(FIGURES / "growth_of_10k.png")
plt.show()

# %% [markdown]
# 10,000 dollars put into each Vanguard fund on 2012-11-08 was worth about
# 92,300 dollars unhedged and 56,600 dollars hedged on 2026-12-18. Most of the difference built up in
# 2013 to 2015 and again from 2022. Between the end of 2015 and the end of 2021
# the two funds grew by similar amounts (see the yearly table below).

# %% [markdown]
# ## 2. Calendar-year returns side by side
#
# Complete years only. A year's return runs from the last trading day of the
# previous year to the last trading day of that year.

# %%
gap_tables = {name: gap.yearly_gap_table(both, usdcad) for name, both in pairs.items()}

side_by_side = pd.concat(
    {name: table[["unhedged", "hedged"]] for name, table in gap_tables.items()}, axis=1
)
side_by_side[("USD/CAD", "change")] = gap_tables[MAIN]["fx_change"]
as_percent(side_by_side)

# %%
wins = pd.DataFrame(
    {
        "complete years": {name: len(table) for name, table in gap_tables.items()},
        "years unhedged was ahead": {name: int((table["gap"] > 0).sum()) for name, table in gap_tables.items()},
        "years hedged was ahead": {name: int((table["gap"] < 0).sum()) for name, table in gap_tables.items()},
    }
)
wins

# %% [markdown]
# The hedged fund was ahead in 6 of 13 complete years for Vanguard and BMO, and 6
# of 10 for iShares. In every one of those years USD/CAD fell. The four years the
# unhedged fund won by the most (2015, 2024, 2018, 2014) are the four years
# USD/CAD rose the most.

# %% [markdown]
# ## 3. Where does the gap come from?
#
# For one year, a Canadian in the unhedged fund earns the US-dollar return of the
# index and then converts back to Canadian dollars:
#
# `1 + unhedged return = (1 + US-dollar return) x (1 + change in USD/CAD)`
#
# A perfect, free hedge would return just the US-dollar return. So the gap between
# the two funds can be split into two pieces that add up exactly:
#
# - **FX effect** = unhedged return minus the US-dollar return backed out of it
# - **Residual** = that US-dollar return minus what the hedged fund actually returned
#
# The residual is how far the hedged fund fell short of a perfect, free hedge. It
# collects the cost of hedging, any difference in fees, and tracking and timing noise.

# %%
main_table = gap_tables[MAIN]
as_percent(main_table, 2)

# %%
label_years = sorted(
    set(main_table["gap"].nlargest(2).index)
    | {main_table["gap"].idxmin(), main_table["residual"].idxmax()}
)
fig = charts.gap_vs_fx(main_table, label_years)
fig.savefig(FIGURES / "gap_vs_fx.png")
plt.show()

# %%
fits = pd.DataFrame(
    {name: gap.fx_fit(table["gap"], table["fx_change"]) for name, table in gap_tables.items()}
).T
fits["intercept"] = fits["intercept"] * 100  # percentage points
fits.columns = ["slope", "intercept (pp)", "R-squared"]
fits.round(3)

# %% [markdown]
# Each dot is one calendar year for the Vanguard pair. The dots sit close to the
# grey line, where the gap equals the currency move, and the fitted line has an
# R-squared of about 0.97 to 0.99 for all three pairs. Ten of the 13 dots sit
# slightly above the grey line: in those years the unhedged fund did a little
# better against the hedged fund than the currency move alone would give.

# %%
fig = charts.residual_bars(main_table)
fig.savefig(FIGURES / "residual_by_year.png")
plt.show()

# %%
residuals = pd.DataFrame({name: table["residual"] for name, table in gap_tables.items()})
display(as_percent(residuals, 2))

averages = pd.DataFrame(
    {name: table[["gap", "fx_effect", "residual"]].mean() for name, table in gap_tables.items()}
).T
averages.columns = ["average gap (pp)", "average FX effect (pp)", "average residual (pp)"]
as_percent(averages, 2)

# %% [markdown]
# After the currency effect is removed, the Vanguard hedged fund fell short of a
# perfect, free hedge in 11 of 13 years, by 0.9 percentage points a year on
# average (BMO 1.0 over the same years, iShares 1.3 over 2016 to 2025). The
# largest shortfall was 2.6 points in 2020. The three fund families give similar
# residuals from 2016 on; 2013 and 2014 disagree more, when the funds were new
# and the exchange rate is a noon reading rather than a daily average.

# %% [markdown]
# ## 4. Drawdowns in 2020 and 2022
#
# Distance below the highest price reached so far, for the same Vanguard pair.

# %%
fig = charts.crisis_drawdowns(main_pair, labels)
fig.savefig(FIGURES / "drawdowns_2020_2022.png")
plt.show()

# %%
lows = {}
for name, both in pairs.items():
    falls = both.apply(metrics.drawdown)
    for year in ("2020", "2022"):
        lows[(name, year)] = falls.loc[year].min()
lows = pd.DataFrame(lows).T
lows.columns = ["unhedged lowest (%)", "hedged lowest (%)"]
display(as_percent(lows))

crash = usdcad.loc["2020-02-19":"2020-03-23"]
print(f"USD/CAD from {crash.index[0]:%Y-%m-%d} to {crash.index[-1]:%Y-%m-%d}: "
      f"{crash.iloc[0]:.4f} to {crash.iloc[-1]:.4f} ({crash.iloc[-1] / crash.iloc[0] - 1:+.1%})")

# %% [markdown]
# In March 2020 the hedged fund fell 35.6% from its peak and the unhedged fund
# 27.4%; USD/CAD rose 9.5% over the same weeks. In 2022 the lows were 25.5% and
# 22.2%, and the unhedged fund ended the year closer to its peak.

# %% [markdown]
# ## What I conclude
#
# - Over this period the unhedged fund won clearly. 10,000 dollars put into VFV on 8 November 2012 became about 92,300 dollars by 18 December 2026, against about 56,600 dollars in the hedged VSP (17.1% a year against 13.1%). Most of that difference is one currency move: the US dollar rose 44% against the Canadian dollar, from 0.9986 to 1.4426.
#
# - The exchange rate decides the winner each year. The hedged Vanguard fund had the higher return in 6 of the 13 complete years, and USD/CAD fell in every one of those six. The yearly change in USD/CAD explains 97% to 98.5% of the yearly gap between the two versions, depending on the fund family.
#
# - Hedging has a cost. After removing the currency effect, the hedged funds fell short of a perfect, free hedge by about 0.9 to 1.3 points a year. The shortfall was largest in 2020, at 2.5 to 2.8 points. This figure is a catch-all that includes fees and tracking differences, so it is an upper estimate of the hedging cost itself.
#
# - In this sample hedging made the crash worse. In March 2020 the hedged VSP fell 35.6% from its peak and the unhedged VFV fell 27.4%, because the US dollar rose 9.5% while stocks were falling and cushioned the unhedged fund. The hedged fund was also more volatile over the whole period (16.8% a year against 15.8%).
#
# - I would tell a client that the choice is mostly a view on the Canadian dollar. This period cannot say which version will win next, because it contains one long rise in the US dollar.

# %% [markdown]
# ## Next steps

# %%
# TODO(you): stretch goal 1 - rolling correlation between USD/CAD and US stocks.
# See the notes at the bottom of to_hedge_or_not/gap.py. A starting point:
#
#   usd_index = (1 + metrics.daily_returns(main_pair["unhedged"])) / (
#       1 + metrics.daily_returns(usdcad.reindex(main_pair.index))
#   ) - 1
#   rolling = usd_index.rolling(126).corr(metrics.daily_returns(usdcad))
#
# Then add a chart function to charts.py and plot it here.

# %%
# TODO(you): stretch goal 2 - compare the yearly residual with the gap between
# US and Canadian short-term interest rates. See the notes in to_hedge_or_not/gap.py.
