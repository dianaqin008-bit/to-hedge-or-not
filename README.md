# To Hedge or Not

A study of whether currency-hedged US equity ETFs have paid off for Canadian investors.

## The question

A Canadian who buys a US stock fund also owns US dollars. Fund companies sell two versions of the same S&P 500 fund in Toronto: one that leaves the currency alone, and one that hedges it back to Canadian dollars. For three such pairs (VFV and VSP, XUS and XSP, ZSP and ZUE), when did hedging help, when did it hurt, and what did it cost? Advisors and asset managers get this question from clients all the time.

## Findings

- Over this period the unhedged fund won clearly. $10,000 put into VFV on 8 November 2012 became about $92,300 by 18 December 2026, against about $56,600 in the hedged VSP (17.1% a year against 13.1%). Most of that difference is one currency move: the US dollar rose 44% against the Canadian dollar, from 0.9986 to 1.4426.
- The exchange rate decides the winner each year. The hedged Vanguard fund had the higher return in 6 of the 13 complete years, and USD/CAD fell in every one of those six. The yearly change in USD/CAD explains 97% to 98.5% of the yearly gap between the two versions, depending on the fund family.
- Hedging has a cost. After removing the currency effect, the hedged funds fell short of a perfect, free hedge by about 0.9 to 1.3 points a year. The shortfall was largest in 2020, at 2.5 to 2.8 points. This figure is a catch-all that includes fees and tracking differences, so it is an upper estimate of the hedging cost itself.
- In this sample hedging made the crash worse. In March 2020 the hedged VSP fell 35.6% from its peak and the unhedged VFV fell 27.4%, because the US dollar rose 9.5% while stocks were falling and cushioned the unhedged fund. The hedged fund was also more volatile over the whole period (16.8% a year against 15.8%).
- I would tell a client that the choice is mostly a view on the Canadian dollar. This period cannot say which version will win next, because it contains one long rise in the US dollar.

## Results from the first run (2026-12-20)

Prices run to 2026-12-18. These are the numbers the notebook produced, not conclusions.

| Pair | Period | Annualized return | Annualized volatility | Maximum drawdown |
|---|---|---|---|---|
| VFV (unhedged) | 2012-11-08 to 2026-12-18 | 17.1% | 15.8% | -27.4% |
| VSP (hedged) | same | 13.1% | 16.8% | -35.6% |
| XUS (unhedged) | 2015-12-31 to 2026-12-18 | 14.2% | 16.4% | -27.2% |
| XSP (hedged) | same | 12.4% | 18.1% | -36.1% |
| ZSP (unhedged) | 2012-11-27 to 2026-12-18 | 17.1% | 15.6% | -26.9% |
| ZUE (hedged) | same | 13.0% | 17.0% | -35.6% |

- $10,000 in VFV on 2012-11-08 became about $92,300; the same in VSP became about $56,600.
- USD/CAD went from 0.9986 to 1.4426 over that period, a 44% rise in the US dollar. That one move drives most of the difference above, so these results describe this period and are not a forecast.
- The hedged fund had the higher calendar-year return in 6 of 13 complete years for Vanguard and BMO (2013 to 2025) and 6 of 10 for iShares (2016 to 2025). USD/CAD fell in every one of those years.
- A straight line through yearly gap against yearly USD/CAD change has an R-squared of 0.985 (Vanguard), 0.971 (iShares) and 0.981 (BMO).
- After removing the currency effect, the hedged fund fell short of a perfect, free hedge by an average of 0.87 percentage points a year for Vanguard and 0.98 for BMO (2013 to 2025), and 1.33 for iShares (2016 to 2025). The largest yearly residual was in 2020: 2.6, 2.8 and 2.5 points.
- In March 2020 VSP fell 35.6% from its peak and VFV 27.4%, while USD/CAD rose 9.5% between 2020-02-19 and 2020-03-23. In 2022 the lows were 25.5% and 22.2%.

Caveats: the residual is a catch-all (hedging cost, fees, tracking, and the exchange rate being measured at a different time of day than the fund's close), and the 2013 and 2014 residuals disagree between fund families. 2026 is not in the yearly tables because the year was not over. None of these numbers has been checked against the fund companies' published returns yet.

![Growth of $10,000 in VFV and VSP](figures/growth_of_10k.png)

![Yearly return gap against the move in USD/CAD](figures/gap_vs_fx.png)

## Run it

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
jupyter notebook notebooks/analysis.ipynb
```

The first run downloads the prices from Yahoo Finance and the Bank of Canada, which takes about a minute, and saves `data/processed/prices.csv` on your machine. After that the notebook runs without a network connection.

Run the tests:

```bash
pytest
```

Refresh the data and rebuild the notebook (delete `data/raw/` first to force new downloads):

```bash
python -m to_hedge_or_not.data
jupytext --to ipynb notebooks/analysis.py
jupyter nbconvert --to notebook --execute --inplace notebooks/analysis.ipynb
```

Edit `notebooks/analysis.py`, not the `.ipynb`. The `.py` file is the source and shows up cleanly in a diff.

## How it works

| File | What it does |
|---|---|
| `to_hedge_or_not/data.py` | Downloads ETF prices, fixes two data problems, saves one small table |
| `to_hedge_or_not/valet.py` | Downloads USD/CAD from the Bank of Canada and joins its two series |
| `to_hedge_or_not/metrics.py` | Annualized return, volatility, drawdown, calendar-year returns |
| `to_hedge_or_not/gap.py` | Splits the yearly return gap into a currency effect and a residual |
| `to_hedge_or_not/charts.py` | Builds the matplotlib charts |
| `notebooks/analysis.py` | The report, as a notebook in plain-text form |
| `notebooks/analysis.ipynb` | The same notebook, executed, with tables and charts |
| `figures/` | The charts as PNG files |
| `tests/` | Checks every calculation against numbers worked out by hand |

**Returns and risk.** Annualized return is the constant yearly return that gives the same total growth. Volatility is the standard deviation of daily returns times the square root of 252. Maximum drawdown is the worst fall from a previous peak. Each pair is measured over the days when both funds have a usable price.

**The gap.** A Canadian in the unhedged fund earns the index return in US dollars and then converts back:

`1 + unhedged return = (1 + US-dollar return) x (1 + change in USD/CAD)`

A perfect, free hedge would return just the US-dollar return. So for each calendar year the code backs the US-dollar return out of the unhedged fund and splits the gap into two pieces that add up exactly:

- FX effect = unhedged return minus that US-dollar return
- Residual = that US-dollar return minus the hedged fund's actual return

**Data cleaning.** Two problems in the Yahoo data are handled in `data.py`, and both are worth being able to explain:

- Yahoo records a 0.972 "split" for XSP and a 0.998 "split" for XUS on 2021-12-30. These were year-end distributions paid in units and consolidated immediately, which does not change the price. Left alone, XSP's 2021 return comes out at 24.2% when VSP and ZUE show 27.9%. After the fix it is 27.8%.
- XUS has 206 zero-volume days between 2014-12-08 and 2016-02-25, where Yahoo repeats an old price. The iShares pair therefore starts on 2015-12-31.

## Data

| What | Source | ID | Frequency |
|---|---|---|---|
| ETF adjusted close, in CAD | Yahoo Finance via [`yfinance`](https://github.com/ranaroussi/yfinance) | `VFV.TO`, `VSP.TO`, `XUS.TO`, `XSP.TO`, `ZSP.TO`, `ZUE.TO` | Daily |
| USD/CAD noon rate, to 2016-12-30 | [Bank of Canada Valet API](https://www.bankofcanada.ca/valet/docs) | `IEXE0101` | Daily |
| USD/CAD daily average, from 2017-01-03 | Bank of Canada Valet API | `FXUSDCAD` | Daily |

Neither source needs a key or an account. The Bank of Canada's terms of use are at <https://www.bankofcanada.ca/terms/>. No price data is stored in this repository, because Yahoo's terms cover personal use and do not clearly allow passing its data on. The notebook downloads the prices on its first run, caches the raw files in `data/raw/` and saves the cleaned table `data/processed/prices.csv` (3,542 rows). The sample is pinned to end on 2026-12-18 so everyone gets the same days.

## Limitations

- One period, and the US dollar rose 44% against the Canadian dollar during it. A period where it fell would look very different.
- Prices are Yahoo's adjusted closes: market closing prices, not the funds' net asset values, with distributions as Yahoo recorded them. They have not been checked against the fund companies' published calendar-year returns.
- The exchange rate is a noon reading up to 2016 and a daily average after that, while the funds close at 4 pm. The mismatch on the two year-end days ends up in the residual.
- The residual is everything the currency move does not explain. It is not a clean measure of hedging cost.
- A few one-day price glitches that reverse the next day are left in (for example VSP on 2026-05-25). They nudge volatility up slightly and do not affect returns.
- The iShares pair covers a shorter period, so its numbers are not directly comparable with the other two.
- Before tax and trading costs.

## Roadmap

- [x] Return, volatility, drawdown and calendar-year returns, with tests
- [x] Yearly gap split into currency effect and residual
- [x] Charts and an executed notebook
- [x] Write the Findings section and the notebook's conclusion
- [ ] Check three or four calendar-year returns against the fund fact sheets
- [ ] Rolling correlation between USD/CAD and US stocks (why unhedged funds often fall less in a crash)
- [ ] Residual versus the gap between US and Canadian short-term interest rates
