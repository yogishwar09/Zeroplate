"""
Export everything the web platform (docs/) needs into docs/data.json.

Run after training:  python model/export_web.py

The browser can't run scikit-learn, so this pre-computes the trained model's
prediction for every combination of curry, calendar flags and weather band,
plus backtest results, error ranges and summary statistics.
"""
import itertools
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "model"))
import config as C  # noqa: E402
import core  # noqa: E402
from train import TEST_DAYS, make_pipeline  # noqa: E402

TEMPS = {"cool": 24, "mild": 29, "hot": 35}
OUT = os.path.join(ROOT, "docs", "data.json")


def prediction_grid(bundle):
    pop, rows, keys = bundle["popularity"], [], []
    for meal in C.MEALS:
        curries = list(C.CURRY_OPTIONS) if meal in C.CURRY_MEALS else ["-"]
        for curry, wk, ex, ho, ev, rn, t in itertools.product(curries, [0, 1], [0, 1], [0, 1], [0, 1], [0, 1], TEMPS):
            base = dict(meal=meal, day_of_week=6 if wk else 2, is_weekend=wk, is_holiday=ho, is_exam=ex,
                        is_event=ev, is_rainy=rn, temp_c=TEMPS[t],
                        rotating_popularity=core.popularity_of(pop, meal, curry) if curry != "-" else 1.0)
            k = f"{meal}|{curry}|{wk}{ex}{ho}{ev}{rn}|{t}"
            for name, cat, _, is_rot in C.items_for(meal, None if curry == "-" else curry):
                rows.append({**base, "dish": name, "category": cat, "is_rotating": is_rot})
                keys.append((k, name))
    df = pd.DataFrame(rows)
    df["p"] = bundle["dish_model"].predict(df[core.FEATURES]).clip(min=0)
    df["h"] = bundle["headcount_model"].predict(df[core.HEAD_FEATURES])
    grid = {}
    for (k, n), p, h in zip(keys, df.p, df.h):
        g = grid.setdefault(k, {"h": int(round(h)), "d": {}})
        g["d"][n] = round(float(p), 1)
    return grid


def backtest(raw):
    dates = sorted(raw.date.unique())
    cut = dates[-TEST_DAYS]
    tr, te = raw[raw.date < cut], raw[raw.date >= cut]
    pop = core.learn_popularity(tr)
    tr, te = core.add_features(tr, pop), core.add_features(te, pop)
    m = make_pipeline(core.CAT_FEATURES, core.NUM_FEATURES)
    m.fit(tr[core.FEATURES], core.training_target(tr))
    te = te.copy()
    te["pred"] = m.predict(te[core.FEATURES]).clip(min=0)
    te["rel"] = (te.demand_kg - te.pred) / te.pred.clip(lower=1)
    te["wz"] = np.clip(te.pred * C.ZEROPLATE_BUFFER - te.demand_kg, 0, None)
    te["wu"] = np.clip(te.cooked_kg - te.demand_kg, 0, None)
    sigma = {c: round(float(g.rel.std()), 3) for c, g in te.groupby("category")}
    daily = te.groupby("date").agg(a=("demand_kg", "sum"), p=("pred", "sum"), u=("cooked_kg", "sum"),
                                   wz=("wz", "sum"), wu=("wu", "sum"), hol=("is_holiday", "max"),
                                   ex=("is_exam", "max"), ev=("is_event", "max")).reset_index()
    bt = [{"d": pd.Timestamp(r.date).strftime("%d %b"), "a": round(r.a), "p": round(r.p), "u": round(r.u),
           "wz": round(r.wz), "wu": round(r.wu),
           "tag": "Holiday" if r.hol else "Exam" if r.ex else "Event" if r.ev else ""} for r in daily.itertuples()]
    mape = float((abs(daily.p - daily.a) / daily.a).mean())
    return sigma, bt, round(mape * 100, 1)


def feature_importance(bundle):
    rf = bundle["dish_model"].named_steps["rf"]
    names = bundle["dish_model"].named_steps["pre"].get_feature_names_out()
    imp = pd.Series(rf.feature_importances_, index=names)
    labels = [("meal", "Meal"), ("dish", "Item"), ("category", "Item type"), ("is_holiday", "Holiday"),
              ("is_exam", "Exams"), ("is_event", "Events"), ("is_rainy", "Rain"), ("temp_c", "Temperature"),
              ("day_of_week", "Day of week"), ("is_weekend", "Weekend"), ("is_rotating", "Curry flag"),
              ("rotating_popularity", "Curry popularity")]

    def grp(n):
        n = n.split("__")[1]
        return next((l for k, l in labels if n.startswith(k)), n)
    fi = imp.groupby([grp(n) for n in imp.index]).sum().sort_values(ascending=False)
    return [{"f": k, "v": round(float(v) * 100, 1)} for k, v in fi.items()]


def main():
    bundle = core.load_model()
    raw = pd.read_csv(core.HISTORY_CSV)
    h = raw.copy()
    h["date"] = pd.to_datetime(h.date)

    weekly = h.set_index("date").resample("W").agg({"wasted_kg": "sum", "cooked_kg": "sum"}).reset_index()
    weekly = [{"w": d.strftime("%d %b"), "pct": round(100 * w / c, 1)}
              for d, w, c in zip(weekly.date, weekly.wasted_kg, weekly.cooked_kg)]

    item_waste = h.groupby(["meal", "dish"]).wasted_kg.mean().sort_values(ascending=False).head(10)
    bydish = [{"dish": d, "meal": m, "kg": round(v, 1)} for (m, d), v in item_waste.items()]

    def label(r):
        return "Holiday" if r.is_holiday else "Event" if r.is_event else "Exam" if r.is_exam \
            else "Weekend" if r.is_weekend else "Normal day"
    day_type = h.groupby("date").first().apply(label, axis=1)
    daily = h.groupby("date").wasted_kg.sum()
    bytype = [{"t": t, "kg": round(float(daily[day_type == t].mean()))}
              for t in ["Normal day", "Weekend", "Exam", "Event", "Holiday"]]

    curry = h[h.is_rotating == 1].groupby(["meal", "dish"]).agg(waste=("wasted_kg", "mean"),
                                                                 n=("date", "count")).reset_index()
    curry_stats = [{"meal": r.meal, "dish": r.dish, "waste": round(r.waste, 1), "n": int(r.n),
                    "pop": bundle["popularity"].get(f"{r.meal}|{r.dish}", 1.0)} for r in curry.itertuples()]

    sigma, bt, mape = backtest(raw)
    usual = {f"{m}|{n}": round(C.usual_kg(m, n, cat), 1)
             for m in C.MEALS for n, cat, _, _ in C.items_for(m, "Dal Tadka")}
    for m in C.CURRY_MEALS:
        usual[f"{m}|curry"] = round(C.usual_kg(m, "curry", "curry"), 1)

    ngos = core.rank_ngos(0)[["name", "contact", "capacity_kg", "distance_km", "lat", "lon"]].round(4)
    out = {
        "grid": prediction_grid(bundle), "metrics": core.load_metrics(), "weekly": weekly, "bydish": bydish,
        "bytype": bytype, "usual": usual, "sigma": sigma, "backtest": bt, "mape": mape,
        "fi": feature_importance(bundle), "curryStats": curry_stats, "popularity": bundle["popularity"],
        "summary": {"days": int(h.date.nunique()), "cooked": round(h.cooked_kg.sum()), "wasted": round(h.wasted_kg.sum()),
                    "ranout": int(h.ran_out.sum()),
                    "normalDay": round(float(daily[day_type == "Normal day"].mean()))},
        "cfg": {"footfall": C.CANTEEN_FOOTFALL, "buffer": C.ZEROPLATE_BUFFER, "kgMeal": C.KG_PER_MEAL,
                "inr": C.COST_PER_KG_INR, "co2": C.CO2E_PER_KG_FOOD, "thresh": C.SURPLUS_ALERT_KG,
                "window": C.PICKUP_WINDOW_MIN, "meals": C.MEALS, "curryMeals": C.CURRY_MEALS,
                "items": {m: {n: {"plate": v["plate_kg"], "unit": v["unit"]} for n, v in C.ITEMS[m].items()}
                          for m in C.MEALS},
                "curries": list(C.CURRY_OPTIONS), "curryPlate": C.CURRY_PLATE_KG},
        "ngos": ngos.to_dict("records"), "campus": [C.CAMPUS_LAT, C.CAMPUS_LON],
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        json.dump(out, f, separators=(",", ":"))
    print(f"wrote {OUT} ({os.path.getsize(OUT) / 1024:.0f} KB, {len(out['grid'])} grid cells)")


if __name__ == "__main__":
    main()
