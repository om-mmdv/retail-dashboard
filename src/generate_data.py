"""
Synthetic retail sales generator.

Run from the project folder:
    python -m src.generate_data

Creates data/orders.csv: one row per order, with a date, store, category,
quantity, price and customer id. The data has a growth trend, a weekly
pattern and a November-December peak, plus random noise.

The data is synthetic: it contains no real customers or real sales.
"""

import os

import numpy as np
import pandas as pd

SEED = 42
START_DATE = "2025-01-01"
END_DATE = "2025-12-31"
OUTPUT_PATH = os.path.join("data", "orders.csv")

STORES = {"Store North": 1.0, "Store South": 0.7}  # relative popularity

# category: (typical price in rubles, share of orders)
CATEGORIES = {
    "Electronics": (12000, 0.12),
    "Clothing": (3500, 0.25),
    "Home": (2800, 0.20),
    "Beauty": (1500, 0.18),
    "Sports": (4200, 0.10),
    "Toys": (1900, 0.15),
}

# Multiplier of the daily order count by weekday (Monday = index 0)
WEEKDAY_FACTOR = [0.85, 0.85, 0.9, 0.95, 1.1, 1.3, 1.25]


def daily_orders(date, store_weight):
    """Expected number of orders on a given date for one store."""
    day_of_year = date.dayofyear
    base = 55 * store_weight
    trend = 1 + 0.35 * day_of_year / 365            # grows 35% over the year
    weekly = WEEKDAY_FACTOR[date.weekday()]
    # Seasonality: a smooth bump in November-December
    season = 1 + 0.45 * np.exp(-((day_of_year - 335) ** 2) / (2 * 25 ** 2))
    return base * trend * weekly * season


def generate():
    rng = np.random.default_rng(SEED)
    dates = pd.date_range(START_DATE, END_DATE, freq="D")

    category_names = list(CATEGORIES)
    category_probs = [CATEGORIES[c][1] for c in category_names]

    rows = []
    for date in dates:
        for store, weight in STORES.items():
            n_orders = rng.poisson(daily_orders(date, weight))  # random count
            categories = rng.choice(category_names, size=n_orders, p=category_probs)
            for category in categories:
                typical_price = CATEGORIES[category][0]
                # Prices follow a log-normal shape: mostly near typical, some high
                price = round(typical_price * rng.lognormal(0, 0.35), -1)
                rows.append({
                    "date": date,
                    "store": store,
                    "category": category,
                    "quantity": int(rng.choice([1, 1, 1, 2, 3])),
                    "price": price,
                    "customer_id": int(rng.integers(1, 9000)),
                })

    df = pd.DataFrame(rows)
    df["revenue"] = df["price"] * df["quantity"]
    return df


def main():
    os.makedirs("data", exist_ok=True)
    df = generate()
    df.to_csv(OUTPUT_PATH, index=False)

    print(f"Saved {len(df):,} orders to {OUTPUT_PATH}")
    print(f"Period: {df['date'].min().date()} to {df['date'].max().date()}")
    print(f"Total revenue: {df['revenue'].sum():,.0f} rub")
    print("\nRevenue by category:")
    print(df.groupby("category")["revenue"].sum().sort_values(ascending=False).round(0))


if __name__ == "__main__":
    main()