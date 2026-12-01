"""
Turn real kitchen logs into training data for the model.

1. Log meals with the Kitchen logger screen (or the paper sheet), then copy the CSV to
   data/kitchen_log.csv with columns:
       date,meal,item,plates_cooked,leftover_kg,day_type[,rain]
   day_type is one of: Normal day, Weekend, Exam, Event, Holiday
2. Run:  python data/import_kitchen_log.py            (replace the demo data)
   or:   python data/import_kitchen_log.py --append   (keep the demo data and add yours)
3. Run:  python model/train.py

Weather comes from Open-Meteo's archive when online; otherwise a 29 C default is used.
"""
import argparse
import json
import os
import sys
import urllib.request

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import config as C  # noqa: E402

LOG = os.path.join(ROOT, "data", "kitchen_log.csv")
HISTORY = os.path.join(ROOT, "data", "mess_history.csv")


def archive_weather(start, end):
    url = ("https://archive-api.open-meteo.com/v1/archive?latitude={}&longitude={}&start_date={}&end_date={}"
           "&daily=temperature_2m_max,precipitation_sum&timezone=Asia%2FKolkata").format(
        C.CAMPUS_LAT, C.CAMPUS_LON, start, end)
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            d = json.loads(r.read())["daily"]
        return {t: (tx, pr or 0.0) for t, tx, pr in zip(d["time"], d["temperature_2m_max"], d["precipitation_sum"])}
    except Exception:
        return {}


def convert(log):
    log = log.copy()
    log["date"] = pd.to_datetime(log.date).dt.date.astype(str)
    wx = archive_weather(log.date.min(), log.date.max())
    rows = []
    for r in log.itertuples():
        meal, item = r.meal, r.item
        is_curry = item not in C.ITEMS[meal]
        pk = C.CURRY_PLATE_KG if is_curry else C.ITEMS[meal][item]["plate_kg"]
        cooked = float(r.plates_cooked) * pk
        left = min(float(r.leftover_kg), cooked)
        dow = pd.Timestamp(r.date).dayofweek
        t, rain = wx.get(r.date, (29.0, 0.0))
        rain_flag = int(getattr(r, "rain", "no") in ("yes", "1", 1, True)) if hasattr(r, "rain") else int(rain >= 2)
        rows.append({
            "date": r.date, "meal": meal, "dish": item, "category": "curry" if is_curry else item.lower(),
            "is_rotating": int(is_curry), "headcount": None,
            "cooked_kg": round(cooked, 1), "consumed_kg": round(cooked - left, 1), "wasted_kg": round(left, 1),
            # A dish that came back empty may have sold out: treat as possible run-out.
            "ran_out": int(left <= 0.05 * cooked),
            "day_of_week": dow, "month": pd.Timestamp(r.date).month, "is_weekend": int(dow >= 5),
            "is_holiday": int(r.day_type == "Holiday" or r.date in C.TELANGANA_HOLIDAYS),
            "is_exam": int(r.day_type == "Exam"), "is_event": int(r.day_type == "Event"),
            "is_rainy": rain_flag, "temp_c": t,
        })
    df = pd.DataFrame(rows)
    # Headcount isn't logged; estimate customers per meal from plates of the main items eaten.
    mains = df[df.category.isin(["idly", "dosa", "wada", "puri", "meals", "biryani", "frankie"])].copy()
    mains["plates"] = mains.consumed_kg / mains.dish.map(lambda n: next(v["plate_kg"] for m in C.ITEMS.values() for k, v in m.items() if k == n))
    hc = mains.groupby(["date", "meal"]).plates.sum().round().astype(int)
    df["headcount"] = [hc.get((d, m), 0) for d, m in zip(df.date, df.meal)]
    # Real logs have no hidden "true demand"; the trainer falls back to consumed_kg.
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--append", action="store_true", help="keep the demo history and add real logs")
    a = ap.parse_args()
    if not os.path.exists(LOG):
        sys.exit(f"No {LOG}. Copy your kitchen logs there first (see the docstring).")
    real = convert(pd.read_csv(LOG))
    if a.append and os.path.exists(HISTORY):
        demo = pd.read_csv(HISTORY)
        out = pd.concat([demo[~demo.date.isin(real.date)], real], ignore_index=True)
    else:
        out = real
    out.to_csv(HISTORY, index=False)
    days = real.date.nunique()
    print(f"Imported {len(real)} rows over {days} days: {real.wasted_kg.sum():.0f} kg left over "
          f"({real.wasted_kg.sum() / real.cooked_kg.sum():.1%} of food prepared).")
    if days < 21 and not a.append:
        print("Tip: with under 3 weeks of logs, run with --append or keep logging before trusting the model.")


if __name__ == "__main__":
    main()
