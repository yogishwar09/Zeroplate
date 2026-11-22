"""
Train ZeroPlate's demand models and measure them against current kitchen practice.

Run:  python model/train.py
Output: model/zeroplate_model.joblib, model/metrics.json
"""
import json
import os
import sys

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config as C  # noqa: E402
import core  # noqa: E402

TEST_DAYS = 21  # hold out the last 3 weeks: the model never sees them


def make_pipeline(cat, num):
    pre = ColumnTransformer([("cat", OneHotEncoder(handle_unknown="ignore"), cat)],
                            remainder="passthrough")
    model = RandomForestRegressor(n_estimators=300, min_samples_leaf=2, random_state=42, n_jobs=-1)
    return Pipeline([("pre", pre), ("rf", model)])


def meal_level(df):
    return df.groupby(["date", "meal"], sort=False).first().reset_index()


def main():
    raw = pd.read_csv(core.HISTORY_CSV)
    dates = sorted(raw.date.unique())
    cutoff = dates[-TEST_DAYS]
    train_raw, test_raw = raw[raw.date < cutoff], raw[raw.date >= cutoff]

    pop = core.learn_popularity(train_raw)
    train, test = core.add_features(train_raw, pop), core.add_features(test_raw, pop)
    y_train = core.training_target(train)

    dish_model = make_pipeline(core.CAT_FEATURES, core.NUM_FEATURES)
    dish_model.fit(train[core.FEATURES], y_train)

    mtrain, mtest = meal_level(train), meal_level(test)
    head_model = make_pipeline(core.HEAD_CAT, core.HEAD_NUM)
    head_model.fit(mtrain[core.HEAD_FEATURES], mtrain.headcount)

    # ---- evaluation on the unseen 3 weeks ----
    pred = dish_model.predict(test[core.FEATURES]).clip(min=0)
    recommended = pred * C.ZEROPLATE_BUFFER
    # True demand: synthetic data has it; with real data fall back to the estimated target
    true_demand = test.demand_kg.values if "demand_kg" in test else core.training_target(test)

    usual_waste = np.clip(test.cooked_kg.values - true_demand, 0, None)
    zp_waste = np.clip(recommended - true_demand, 0, None)
    usual_short = int((true_demand > test.cooked_kg.values).sum())
    zp_short = int((true_demand > recommended).sum())

    head_pred = head_model.predict(mtest[core.HEAD_FEATURES])
    days = test.date.nunique()

    metrics = {
        "test_period": f"{test.date.min()} to {test.date.max()}",
        "test_days": int(days),
        "dish_mae_kg": round(float(mean_absolute_error(true_demand, pred)), 2),
        "dish_accuracy_pct": round(float(100 * (1 - np.abs(pred - true_demand).sum() / true_demand.sum())), 1),
        "usual_method_mae_kg": round(float(mean_absolute_error(true_demand, test.cooked_kg)), 2),
        "headcount_mae": round(float(mean_absolute_error(mtest.headcount, head_pred)), 1),
        "usual_waste_kg": round(float(usual_waste.sum()), 1),
        "zeroplate_waste_kg": round(float(zp_waste.sum()), 1),
        "waste_reduction_pct": round(float(100 * (1 - zp_waste.sum() / usual_waste.sum())), 1),
        "usual_ran_out": usual_short,
        "zeroplate_ran_out": zp_short,
        "dishes_served": int(len(test)),
        "kg_saved_per_day": round(float((usual_waste.sum() - zp_waste.sum()) / days), 1),
    }

    os.makedirs(core.MODEL_DIR, exist_ok=True)
    # Final models are refit on all data so the app uses everything we know
    full_pop = core.learn_popularity(raw)
    full = core.add_features(raw, full_pop)
    dish_model.fit(full[core.FEATURES], core.training_target(full))
    head_model.fit(meal_level(full)[core.HEAD_FEATURES], meal_level(full).headcount)
    joblib.dump({"dish_model": dish_model, "headcount_model": head_model, "popularity": full_pop},
                core.MODEL_PATH, compress=3)
    with open(core.METRICS_PATH, "w") as f:
        json.dump(metrics, f, indent=2)

    for k, v in metrics.items():
        print(f"{k:>22}: {v}")


if __name__ == "__main__":
    main()
