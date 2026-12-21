"""Matplotlib figures for the notebook. Each function takes data and returns a figure.

Colour follows meaning and stays fixed across every chart:
blue = the unhedged fund, orange = the hedged fund, aqua = the gap between
them (and the pieces of that gap), grey = reference lines.
"""

from __future__ import annotations

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

from to_hedge_or_not.metrics import drawdown

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
GREY = "#9c9c9c"
GRID = "#e6e6e6"
TEXT = "#333333"
FUND_COLOURS = {"unhedged": BLUE, "hedged": ORANGE}


def apply_style() -> None:
    """White background, sans-serif text, light solid gridlines, 2px lines."""
    plt.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.facecolor": "white",
            "font.family": "sans-serif",
            "font.size": 10,
            "text.color": TEXT,
            "axes.labelcolor": TEXT,
            "axes.edgecolor": GREY,
            "xtick.color": TEXT,
            "ytick.color": TEXT,
            "axes.titlesize": 12,
            "axes.titleweight": "bold",
            "axes.titlelocation": "left",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "axes.grid.axis": "y",
            "grid.color": GRID,
            "grid.linewidth": 0.8,
            "axes.axisbelow": True,
            "lines.linewidth": 2,
            "legend.frameon": False,
            "figure.dpi": 110,
            "savefig.dpi": 160,
            "savefig.bbox": "tight",
        }
    )


def _percent_axis(axis) -> None:
    """Show decimals such as 0.05 as '5%' on the tick labels."""
    # Adding 0.0 turns a floating-point "-0" into "0".
    axis.set_major_formatter(FuncFormatter(lambda value, _: f"{round(value * 100) + 0.0:.0f}%"))


def _points_axis(axis, decimals: int = 0) -> None:
    """Show decimals such as 0.05 as '+5' (percentage points) on the tick labels."""

    def label(value, _):
        return "0" if abs(value) < 1e-9 else f"{value * 100:+.{decimals}f}"

    axis.set_major_formatter(FuncFormatter(label))


def growth_of_10k(pair: pd.DataFrame, labels: dict, start_value: float = 10_000) -> Figure:
    """What $10,000 invested on the first day would be worth in each fund."""
    growth = pair / pair.iloc[0] * start_value
    fig, ax = plt.subplots(figsize=(9, 4.8))
    for name in ("unhedged", "hedged"):
        ax.plot(growth.index, growth[name], color=FUND_COLOURS[name], label=labels[name])
        # Label only the end point; the axis carries the rest.
        ax.annotate(
            f"${growth[name].iloc[-1]:,.0f}",
            xy=(growth.index[-1], growth[name].iloc[-1]),
            xytext=(6, 0),
            textcoords="offset points",
            va="center",
            color=FUND_COLOURS[name],
            fontweight="bold",
        )
    ax.set_title(f"Growth of ${start_value:,.0f} since {growth.index[0]:%B %Y}")
    ax.set_ylabel("Value in Canadian dollars, distributions reinvested")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"${value:,.0f}"))
    ax.set_ylim(bottom=0)
    ax.margins(x=0.01)
    ax.legend(loc="upper left")
    return fig


def gap_vs_fx(table: pd.DataFrame, label_years: list[int]) -> Figure:
    """Each year's return gap against that year's move in USD/CAD.

    The grey line is where the gap would equal the currency move exactly.
    """
    fig, ax = plt.subplots(figsize=(7, 5.6))
    low = min(table["fx_change"].min(), table["gap"].min()) - 0.02
    high = max(table["fx_change"].max(), table["gap"].max()) + 0.02
    ax.plot([low, high], [low, high], color=GREY, linewidth=1.5, label="Gap = currency move")
    ax.scatter(
        table["fx_change"],
        table["gap"],
        s=70,
        color=AQUA,
        edgecolor="white",
        linewidth=2,
        zorder=3,
        label="One calendar year",
    )
    for year in label_years:
        ax.annotate(
            str(year),
            xy=(table.loc[year, "fx_change"], table.loc[year, "gap"]),
            xytext=(8, -4),
            textcoords="offset points",
        )
    ax.axhline(0, color=GRID, linewidth=0.8)
    ax.axvline(0, color=GRID, linewidth=0.8)
    ax.grid(True, axis="x")
    ax.set_xlim(low, high)
    ax.set_ylim(low, high)
    ax.set_aspect("equal")
    _percent_axis(ax.xaxis)
    _points_axis(ax.yaxis)
    ax.set_title("Yearly return gap against the move in USD/CAD")
    ax.set_xlabel("Change in USD/CAD over the year (positive = US dollar rose)")
    ax.set_ylabel("Unhedged minus hedged return (percentage points)")
    ax.legend(loc="upper left")
    return fig


def residual_bars(table: pd.DataFrame) -> Figure:
    """The part of each year's gap that the currency move does not explain."""
    fig, ax = plt.subplots(figsize=(9, 4.2))
    years = [str(year) for year in table.index]
    ax.bar(years, table["residual"], color=AQUA, width=0.6)
    ax.axhline(0, color=GREY, linewidth=1)
    # Label only the largest and smallest bars.
    for year in (table["residual"].idxmax(), table["residual"].idxmin()):
        value = table.loc[year, "residual"]
        ax.annotate(
            f"{value * 100:+.1f}",
            xy=(str(year), value),
            xytext=(0, 4 if value >= 0 else -4),
            textcoords="offset points",
            ha="center",
            va="bottom" if value >= 0 else "top",
        )
    _points_axis(ax.yaxis, decimals=1)
    ax.margins(y=0.15)
    ax.set_title("What is left of the gap after removing the currency effect")
    ax.set_ylabel("Residual (percentage points)\npositive = hedged fund fell short")
    return fig


def crisis_drawdowns(pair: pd.DataFrame, labels: dict, years: tuple = ("2020", "2022")) -> Figure:
    """Distance below the previous peak during each sell-off year, both funds."""
    falls = pair.apply(drawdown)
    fig, axes = plt.subplots(1, len(years), figsize=(10, 4.4), sharey=True)
    for ax, year in zip(axes, years):
        window = falls.loc[year]
        for name in ("unhedged", "hedged"):
            # The lowest point goes in the legend, so no label sits on the lines.
            label = f"{labels[name]}: lowest {window[name].min() * 100:.0f}%"
            ax.plot(window.index, window[name], color=FUND_COLOURS[name], label=label)
        ax.set_title(year)
        ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=(1, 4, 7, 10)))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
        ax.margins(x=0.02)
        ax.legend(loc="lower right")
    _percent_axis(axes[0].yaxis)
    axes[0].set_ylabel("Below the previous peak")
    lowest = min(falls.loc[year].min().min() for year in years)
    axes[0].set_ylim(lowest - 0.12, 0.01)  # room under the lines for the legends
    fig.suptitle("Drawdowns in the 2020 and 2022 sell-offs", x=0.01, ha="left", fontweight="bold")
    fig.tight_layout()
    return fig
