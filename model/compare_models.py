"""
Compare three forecasting models on the same unseen test days:
Linear Regression, a single Decision Tree, and ZeroPlate's Random Forest.

Same features, same time split (train on everything before the last 21 days,
test on the last 21 days), same scoring as model/train.py.

Run:  python model/compare_models.py
Output: model/model_comparison.json and a table in the terminal
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeRegressor, export_text

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config as C  # noqa: E402
import core  # noqa: E402

TEST_DAYS = 21


def build(model, scale_numbers=False):
    num = StandardScaler() if scale_numbers else "passthrough"
    pre = ColumnTransformer([
        ("cat", OneHotEncoder(handle_unknown="ignore"), core.CAT_FEATURES),
        ("num", num, core.NUM_FEATURES),
    ])
    return Pipeline([("pre", pre), ("model", model)])


MODELS = {
    "Linear Regression": build(LinearRegression(), scale_numbers=True),
    "Decision Tree": build(DecisionTreeRegressor(max_depth=8, min_samples_leaf=5, random_state=42)),
    "Random Forest (ZeroPlate)": build(RandomForestRegressor(n_estimators=300, min_samples_leaf=2,
                                                             random_state=42, n_jobs=-1)),
}


def score(pred, test, true_demand):
    pred = np.clip(pred, 0, None)
    cook = pred * C.ZEROPLATE_BUFFER
    waste = np.clip(cook - true_demand, 0, None).sum()
    usual_waste = np.clip(test.cooked_kg.values - true_demand, 0, None).sum()
    return {
        "mae_kg": round(float(mean_absolute_error(true_demand, pred)), 2),
        "accuracy_pct": round(float(100 * (1 - np.abs(pred - true_demand).sum() / true_demand.sum())), 1),
        "r2": round(float(r2_score(true_demand, pred)), 3),
        "waste_kg": round(float(waste), 1),
        "waste_reduction_pct": round(float(100 * (1 - waste / usual_waste)), 1),
        "ran_out": int((true_demand > cook).sum()),
    }


def main():
    raw = pd.read_csv(core.HISTORY_CSV)
    dates = sorted(raw.date.unique())
    cutoff = dates[-TEST_DAYS]
    train_raw, test_raw = raw[raw.date < cutoff], raw[raw.date >= cutoff]
    pop = core.learn_popularity(train_raw)
    train, test = core.add_features(train_raw, pop), core.add_features(test_raw, pop)
    y_train = core.training_target(train)
    true_demand = test.demand_kg.values if "demand_kg" in test else core.training_target(test)

    results = {"test_period": f"{test.date.min()} to {test.date.max()}", "models": {}}
    results["models"]["Usual cooking (today)"] = {
        "mae_kg": round(float(mean_absolute_error(true_demand, test.cooked_kg)), 2),
        "waste_kg": round(float(np.clip(test.cooked_kg.values - true_demand, 0, None).sum()), 1),
        "ran_out": int((true_demand > test.cooked_kg.values).sum()),
    }
    for name, pipe in MODELS.items():
        pipe.fit(train[core.FEATURES], y_train)
        results["models"][name] = score(pipe.predict(test[core.FEATURES]), test, true_demand)

    # Print the top of the decision tree: readable rules a cook can follow
    tree = MODELS["Decision Tree"]
    names = list(tree.named_steps["pre"].get_feature_names_out())
    rules = export_text(tree.named_steps["model"], feature_names=names, max_depth=3, decimals=1)
    results["decision_tree_rules_top"] = rules.splitlines()[:40]

    out = os.path.join(core.MODEL_DIR, "model_comparison.json")
    os.makedirs(core.MODEL_DIR, exist_ok=True)
    with open(out, "w") as f:
        json.dump(results, f, indent=2)

    print(f"Test period: {results['test_period']}\n")
    print(f"{'Model':<28}{'MAE kg':>8}{'Acc %':>8}{'R²':>7}{'Waste kg':>10}{'Ran out':>9}")
    for name, m in results["models"].items():
        print(f"{name:<28}{m['mae_kg']:>8}{m.get('accuracy_pct', ''):>8}{m.get('r2', ''):>7}"
              f"{m['waste_kg']:>10}{m['ran_out']:>9}")
    print("\nDecision tree, first levels (how it splits the data):")
    print("\n".join(results["decision_tree_rules_top"][:20]))
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
