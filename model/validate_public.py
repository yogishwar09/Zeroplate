"""
Validate the ZeroPlate modelling approach on a REAL public food-demand dataset.

Dataset: "Food Demand Forecasting" released by Genpact for an Analytics Vidhya hackathon
(145 weeks of real orders for 50+ meals across 77 fulfilment centres). Free on Kaggle:
    https://www.kaggle.com/datasets/kannanaikkal/food-demand-forecasting
Download it (Kaggle login needed) and put these files in data/public/:
    train.csv, meal_info.csv, fulfilment_center_info.csv

Run:  python model/validate_public.py

It holds out the last 10 weeks, exactly like the original challenge, and compares:
  - "usual" practice: repeat last week's orders (what a kitchen without forecasting does)
  - a 4-week average
  - ZeroPlate's Random Forest approach with calendar, price and promotion features
and reports the error and how much over-preparation each would cause.
"""
import os
import sys

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PUB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "data", "public")
HOLDOUT = 10


def load():
    tr = pd.read_csv(os.path.join(PUB, "train.csv"))
    meal = pd.read_csv(os.path.join(PUB, "meal_info.csv"))
    cen = pd.read_csv(os.path.join(PUB, "fulfilment_center_info.csv"))
    df = tr.merge(meal, on="meal_id", how="left").merge(cen, on="center_id", how="left")
    return df.sort_values(["center_id", "meal_id", "week"])


def features(df):
    g = df.groupby(["center_id", "meal_id"]).num_orders
    df["lag1"] = g.shift(1)
    df["lag2"] = g.shift(2)
    df["roll4"] = g.transform(lambda x: x.shift(1).rolling(4, min_periods=1).mean())
    df["discount"] = (df.base_price - df.checkout_price) / df.base_price
    for c in ["category", "cuisine", "center_type"]:
        df[c + "_code"] = df[c].astype("category").cat.codes
    return df


def scores(y, pred):
    mae = np.mean(np.abs(pred - y))
    over = np.clip(pred - y, 0, None).sum() / y.sum()
    under = np.clip(y - pred, 0, None).sum() / y.sum()
    return mae, over, under


def main():
    if not os.path.exists(os.path.join(PUB, "train.csv")):
        sys.exit(f"Put the Kaggle 'Food Demand Forecasting' files in {PUB} first (see the docstring).")
    df = features(load()).dropna(subset=["lag1", "lag2", "roll4"])
    cut = df.week.max() - HOLDOUT
    tr, te = df[df.week <= cut], df[df.week > cut]
    # Forecasting several weeks ahead means lags must come from before the cut-off.
    last = tr.sort_values("week").groupby(["center_id", "meal_id"]).tail(1)[["center_id", "meal_id", "num_orders"]]
    avg4 = tr[tr.week > cut - 4].groupby(["center_id", "meal_id"]).num_orders.mean().rename("avg4")
    te = te.merge(last.rename(columns={"num_orders": "last"}), on=["center_id", "meal_id"], how="left") \
           .merge(avg4, on=["center_id", "meal_id"], how="left")
    te["lag1"], te["lag2"], te["roll4"] = te["last"], te["last"], te["avg4"]
    te = te.dropna(subset=["last", "avg4"])

    feats = ["week", "center_id", "meal_id", "checkout_price", "base_price", "discount", "emailer_for_promotion",
             "homepage_featured", "op_area", "city_code", "region_code", "category_code", "cuisine_code",
             "center_type_code", "lag1", "lag2", "roll4"]
    tr_fit = tr.copy()
    tr_fit["lag1"], tr_fit["lag2"] = tr_fit.roll4, tr_fit.roll4  # match what is known at forecast time
    rf = RandomForestRegressor(n_estimators=150, min_samples_leaf=3, n_jobs=-1, random_state=42)
    sample = tr_fit.sample(min(len(tr_fit), 200_000), random_state=1)
    rf.fit(sample[feats], np.log1p(sample.num_orders))
    pred_rf = np.expm1(rf.predict(te[feats]))

    y = te.num_orders.values
    rows = [("Repeat last week (usual practice)", te["last"].values), ("4-week average", te["avg4"].values),
            ("ZeroPlate Random Forest", pred_rf)]
    print(f"Real dataset: {len(df):,} rows, {df.center_id.nunique()} centres, {df.meal_id.nunique()} meals; "
          f"testing on the last {HOLDOUT} weeks ({len(te):,} rows)\n")
    print(f"{'Method':38s}{'MAE (orders)':>14s}{'Over-prepared':>16s}{'Under-prepared':>16s}")
    base = None
    for name, p in rows:
        mae, over, under = scores(y, p)
        base = base or mae
        print(f"{name:38s}{mae:14.1f}{over:15.1%}{under:16.1%}")
    mae_rf = scores(y, pred_rf)[0]
    print(f"\nZeroPlate's approach cuts forecast error by {1 - mae_rf / base:.0%} vs repeating last week.")


if __name__ == "__main__":
    main()
