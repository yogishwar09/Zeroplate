"""
Generate a realistic synthetic history for the campus canteen.

Run:  python data/generate_data.py
Output: data/mess_history.csv, data/ngos.csv

The overall waste level is calibrated to published campus studies (see README,
"Real-world evidence"), because the canteen's own waste figures aren't measured
yet. Replace mess_history.csv with real logs (same columns) when you have them.
"""
import os
import sys
from datetime import date, timedelta

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config as C  # noqa: E402

rng = np.random.default_rng(42)
HERE = os.path.dirname(os.path.abspath(__file__))

START, END = date(2026, 7, 1), date(2026, 11, 21)

HOLIDAYS = {date(2026, 8, 15), date(2026, 8, 28), date(2026, 9, 14), date(2026, 10, 2),
            date(2026, 10, 19), date(2026, 10, 20), date(2026, 10, 21),
            date(2026, 11, 7), date(2026, 11, 8), date(2026, 11, 9), date(2026, 11, 10)}
EXAM_DAYS = {date(2026, 9, 21) + timedelta(d) for d in range(9)} | \
            {date(2026, 11, 16) + timedelta(d) for d in range(6)}
EVENT_DAYS = {date(2026, 8, 7), date(2026, 9, 5), date(2026, 10, 9), date(2026, 10, 10),
              date(2026, 10, 11), date(2026, 11, 1)}


def weather(d):
    rain_p = {7: 0.55, 8: 0.55, 9: 0.45, 10: 0.25, 11: 0.10}[d.month]
    rainy = rng.random() < rain_p
    base_t = {7: 30, 8: 29, 9: 30, 10: 29, 11: 27}[d.month]
    temp = base_t + rng.normal(0, 1.8) - (2.5 if rainy else 0)
    return int(rainy), round(temp, 1)


def turnout_rate(meal, dow, ctx):
    rate = {"Breakfast": 0.60, "Lunch": 0.78, "Dinner": 0.76}[meal]
    if dow >= 5:
        rate -= {"Breakfast": 0.18, "Lunch": 0.12, "Dinner": 0.09}[meal]
    if ctx["holiday"]:
        rate *= 0.40
    if ctx["exam"]:
        rate += 0.07
    if ctx["event"]:
        rate -= {"Breakfast": 0.0, "Lunch": 0.10, "Dinner": 0.22}[meal]
    if ctx["rainy"]:
        rate += 0.05
    if ctx["temp"] > 33 and meal == "Lunch":
        rate -= 0.03
    return float(np.clip(rate * rng.normal(1, 0.04), 0.05, 0.98))


def item_effect(meal, dish, dow, ctx, curry_pop):
    """How each item's demand reacts to the day (beyond turnout)."""
    e = 1.0
    if dish == "Biryani":
        e *= 1.35 if dow in (2, 6) else 1.0     # Wednesday & Sunday biryani days
        e *= 1.10 if dow >= 5 else 1.0
    if dish == "Puri":
        e *= 1.45 if dow == 6 else 1.0          # Sunday puri
        e *= 1.12 if ctx["rainy"] else 1.0
    if dish == "Wada":
        e *= 1.22 if ctx["rainy"] else 1.0      # hot, fried snacks on rainy days
    if dish == "Dosa":
        e *= 1.10 if ctx["exam"] else 1.0
    if dish == "Frankie":
        e *= 1.15 if ctx["temp"] > 33 else 1.0
        e *= 1.20 if ctx["exam"] else 1.0       # quick grab-and-go
        e *= 1.30 if ctx["event"] else 1.0
    if dish == "Meals":
        e *= 1.10 if ctx["holiday"] else 1.0
    if dish == "Roti":
        e *= 1 + (curry_pop - 1) * 0.6          # roti follows the curry
    return e


def main():
    records = []
    curries = list(C.CURRY_OPTIONS)
    d = START
    while d <= END:
        rainy, temp = weather(d)
        ctx = {"rainy": rainy, "temp": temp, "holiday": int(d in HOLIDAYS),
               "exam": int(d in EXAM_DAYS), "event": int(d in EVENT_DAYS)}
        dow = d.weekday()
        for meal in C.MEALS:
            curry = None
            if meal in C.CURRY_MEALS:
                curry = "Chicken Curry" if (meal == "Lunch" and dow == 6) else rng.choice(curries)
            curry_pop = C.CURRY_OPTIONS.get(curry, 1.0)
            headcount = int(round(C.CANTEEN_FOOTFALL * turnout_rate(meal, dow, ctx)))
            for name, cat, pk, is_curry in C.items_for(meal, curry):
                share = C.CURRY_SHARE * curry_pop if is_curry else C.ITEMS[meal][name]["share"]
                demand = headcount * share * pk * item_effect(meal, name, dow, ctx, curry_pop)
                demand *= rng.normal(1, 0.07)
                cooked = C.usual_kg(meal, name, cat) * rng.normal(1, 0.05)
                records.append({
                    "date": d.isoformat(), "meal": meal, "dish": name, "category": cat,
                    "is_rotating": is_curry, "headcount": headcount,
                    "cooked_kg": round(cooked, 1), "demand_kg": round(demand, 1),
                    "consumed_kg": round(min(demand, cooked), 1),
                    "wasted_kg": round(max(cooked - demand, 0), 1),
                    "ran_out": int(demand > cooked),
                    "day_of_week": dow, "month": d.month, "is_weekend": int(dow >= 5),
                    "is_holiday": ctx["holiday"], "is_exam": ctx["exam"], "is_event": ctx["event"],
                    "is_rainy": rainy, "temp_c": temp,
                })
        d += timedelta(1)

    df = pd.DataFrame(records)
    df.to_csv(os.path.join(HERE, "mess_history.csv"), index=False)

    ngos = pd.DataFrame([  # SAMPLE partners: replace with real local organisations
        {"name": "Annapurna Food Bank", "contact": "+91-90000-00001", "lat": 17.4512, "lon": 78.3561, "capacity_kg": 40},
        {"name": "Hope Shelter Home", "contact": "+91-90000-00002", "lat": 17.4380, "lon": 78.3402, "capacity_kg": 25},
        {"name": "Roti Seva Volunteers", "contact": "+91-90000-00003", "lat": 17.4601, "lon": 78.3333, "capacity_kg": 60},
        {"name": "Little Stars Orphanage", "contact": "+91-90000-00004", "lat": 17.4295, "lon": 78.3650, "capacity_kg": 20},
        {"name": "City Night Shelter", "contact": "+91-90000-00005", "lat": 17.4700, "lon": 78.3700, "capacity_kg": 50},
    ])
    ngos.to_csv(os.path.join(HERE, "ngos.csv"), index=False)

    days = df.date.nunique()
    print(f"{len(df)} rows, {days} days")
    print(f"Cooked {df.cooked_kg.sum():,.0f} kg | wasted {df.wasted_kg.sum():,.0f} kg "
          f"({df.wasted_kg.sum() / df.cooked_kg.sum():.1%}) | {df.wasted_kg.sum() / days:,.0f} kg/day "
          f"| ran out {df.ran_out.sum()} times")


if __name__ == "__main__":
    main()
