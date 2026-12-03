"""Small calculations every feature needs (Part 0, shared).

All of them take the DataFrame that PriceStorage.get_prices() returns:
a 'date' column (datetime) and a 'value' column (price index).
"""
import pandas as pd


def percent_change(start_value, end_value):
    """How much a price changed, in percent. 100 -> 105 gives 5.0."""
    return (end_value / start_value - 1) * 100


def annual_average(df, full_years_only=True):
    """Average price for each year: columns 'year', 'value', 'months'.

    Why averages: comparing whole years is fairer than comparing two single
    months, and it's how the government reports yearly inflation.

    full_years_only=True drops the LAST year if it isn't finished yet (for
    example 2026 before December's data comes out). "Finished" means it has
    the normal number of months: 12 for monthly series, 6 for Boston
    (published every other month).

    Earlier years are always kept, even with a gap. BLS couldn't collect
    prices in October 2025 because of the government shutdown, so most
    series have only 11 months in 2025, and 2025 is still a real year.
    """
    data = df.copy()
    data["year"] = data["date"].dt.year

    yearly = data.groupby("year")["value"].agg(["mean", "count"]).reset_index()
    yearly = yearly.rename(columns={"mean": "value", "count": "months"})

    if full_years_only and len(yearly) > 0:
        normal_count = yearly["months"].max()
        last_year = yearly["year"].max()
        last_year_months = yearly.loc[yearly["year"] == last_year, "months"].iloc[0]
        if last_year_months < normal_count:
            yearly = yearly[yearly["year"] != last_year]

    return yearly[["year", "value", "months"]].reset_index(drop=True)


def yoy_inflation(df):
    """Year-over-year inflation for each month: columns 'date', 'value', 'yoy_pct'.

    Each month is compared with the same month one year earlier. This is the
    number in the news ("prices are up 3% from a year ago"), and comparing the
    same month also cancels out seasonal patterns.

    We match dates instead of using pct_change(12), because Boston only has
    every other month: 12 rows back would be two years ago, not one.
    """
    current = df[["date", "value"]].copy()

    year_ago = df[["date", "value"]].copy()
    year_ago["date"] = year_ago["date"] + pd.DateOffset(years=1)  # move each row forward one year
    year_ago = year_ago.rename(columns={"value": "value_year_ago"})

    # Keep only months that have a value one year earlier
    merged = current.merge(year_ago, on="date", how="inner")
    merged["yoy_pct"] = percent_change(merged["value_year_ago"], merged["value"])

    return merged[["date", "value", "yoy_pct"]].reset_index(drop=True)
