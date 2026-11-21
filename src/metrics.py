"""
Metrics and forecast for the retail dashboard.

All calculations live here, separate from the Streamlit interface,
so they can be tested in the terminal:
    python -m src.metrics
"""

import os

import pandas as pd

DATA_PATH = os.path.join("data", "orders.csv")
RANGE_MULTIPLIER = 1.5  # forecast range = mean +/- 1.5 * daily std


def load_orders(path=DATA_PATH):
    """Read the orders CSV and parse dates."""
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"{path} not found. Run: python -m src.generate_data"
        )
    return pd.read_csv(path, parse_dates=["date"])


def filter_orders(df, store=None, category=None):
    """Keep only the chosen store and/or category (None = all)."""
    if store:
        df = df[df["store"] == store]
    if category:
        df = df[df["category"] == category]
    return df


def split_periods(df, days):
    """
    Split the data into the current period and the previous one of the
    same length. days=None means "all time" (no previous period).

    Periods are counted back from the last date in the data.
    """
    last_date = df["date"].max()
    if days is None:
        return df, None

    current_start = last_date - pd.Timedelta(days=days - 1)
    previous_start = current_start - pd.Timedelta(days=days)

    current = df[df["date"] >= current_start]
    previous = df[(df["date"] >= previous_start) & (df["date"] < current_start)]
    return current, previous


def kpis(df):
    """Main numbers for a set of orders."""
    orders = len(df)
    revenue = df["revenue"].sum()
    return {
        "revenue": revenue,
        "orders": orders,
        "avg_check": revenue / orders if orders else 0,
        "customers": df["customer_id"].nunique(),
    }


def change_percent(current, previous):
    """Percent change versus the previous period (None if not computable)."""
    if previous is None or previous == 0:
        return None
    return (current - previous) / previous * 100


def kpis_with_change(current, previous):
    """KPIs of the current period plus the % change for each of them."""
    now = kpis(current)
    before = kpis(previous) if previous is not None and len(previous) else None
    result = {}
    for name, value in now.items():
        change = change_percent(value, before[name]) if before else None
        result[name] = {"value": value, "change": change}
    return result


def daily_revenue(df):
    """Revenue and order count per day (days without orders count as zero)."""
    daily = df.groupby("date").agg(revenue=("revenue", "sum"),
                                   orders=("revenue", "size"))
    full_range = pd.date_range(daily.index.min(), daily.index.max(), freq="D")
    return daily.reindex(full_range, fill_value=0).rename_axis("date")


def forecast_next_days(df, horizon=7, base_days=7):
    """
    Transparent forecast, easy to explain:
      1. base  = average daily revenue of the last `base_days` days
      2. range = base +/- 1.5 * standard deviation of those days
      3. total for `horizon` days = base * horizon

    It ignores trend and seasonality, so it is a rough plan, not a model.
    """
    daily = daily_revenue(df)["revenue"].tail(base_days)
    base = daily.mean()
    spread = daily.std() * RANGE_MULTIPLIER
    return {
        "daily": base,
        "daily_low": max(base - spread, 0),
        "daily_high": base + spread,
        "total": base * horizon,
        "total_low": max(base - spread, 0) * horizon,
        "total_high": (base + spread) * horizon,
        "horizon": horizon,
        "base_days": base_days,
    }


if __name__ == "__main__":
    # Self-check: print numbers for the last 30 days
    df = load_orders()
    current, previous = split_periods(df, 30)
    print(f"Data: {df['date'].min().date()} to {df['date'].max().date()}")
    print("\n=== KPIs, last 30 days (change vs previous 30 days) ===")
    for name, item in kpis_with_change(current, previous).items():
        change = item["change"]
        change_text = f"{change:+.1f}%" if change is not None else "n/a"
        print(f"  {name:10s} {item['value']:>14,.0f}  {change_text}")

    plan = forecast_next_days(df)
    print("\n=== Forecast for the next 7 days ===")
    print(f"  Base (avg of last {plan['base_days']} days): {plan['daily']:,.0f} rub/day")
    print(f"  Daily range: {plan['daily_low']:,.0f} - {plan['daily_high']:,.0f}")
    print(f"  7-day total: {plan['total']:,.0f} "
          f"({plan['total_low']:,.0f} - {plan['total_high']:,.0f})")