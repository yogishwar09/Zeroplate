"""
Generate a realistic synthetic history of a hostel mess.

Run:  python data/generate_data.py
Output: data/mess_history.csv, data/ngos.csv

Swap mess_history.csv for real data from your mess when you can: keep the
same column names and the rest of the project works unchanged.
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
              date(2026, 10, 11), date(2026, 11, 1)}  # fests, sports day, outside catering


def weather(d):
    rain_p = {7: 0.55, 8: 0.55, 9: 0.45, 10: 0.25, 11: 0.10}[d.month]
    rainy = rng.random() < rain_p
    base_t = {7: 30, 8: 29, 9: 30, 10: 29, 11: 27}[d.month]
    temp = base_t + rng.normal(0, 1.8) - (2.5 if rainy else 0)
    return int(rainy), round(temp, 1)


def turnout_rate(meal, dow, holiday, exam, event, rainy, temp):
    rate = {"Breakfast": 0.58, "Lunch": 0.76, "Dinner": 0.81}[meal]
    if dow >= 5:  # weekend: students sleep in / eat out
        rate -= {"Breakfast": 0.20, "Lunch": 0.14, "Dinner": 0.10}[meal]
    if holiday:
        rate *= 0.38
    if exam:
        rate += 0.08
    if event and meal == "Dinner":
        rate -= 0.25
    if event and meal == "Lunch":
        rate -= 0.10
    if rainy:
        rate += 0.05
    if temp > 33 and meal == "Lunch":
        rate -= 0.03
    return float(np.clip(rate * rng.normal(1, 0.04), 0.05, 0.98))


def rows_for_meal(d, meal, rotating_pick, dessert_pick, ctx):
    rainy, temp = ctx["rainy"], ctx["temp"]
    headcount = int(round(C.HOSTEL_STRENGTH * turnout_rate(
        meal, d.weekday(), ctx["holiday"], ctx["exam"], ctx["event"], rainy, temp)))

    items = [(n, cat, 1.0) for n, cat in C.STAPLES[meal]]
    cat, pop = C.ROTATING[meal][rotating_pick]
    items.append((rotating_pick, cat, pop))
    if dessert_pick:
        items.append((dessert_pick, "dessert", C.DESSERTS[dessert_pick]))

    # staples are eaten more when the curry is unpopular
    staple_boost = 1 + (1 - pop) * 0.35

    out = []
    for name, category, popularity in items:
        portion = C.PORTION_KG[category]
        eff_pop = popularity if name == rotating_pick or name == dessert_pick else staple_boost
        demand = headcount * portion * eff_pop * rng.normal(1, 0.07) * (1.04 if rainy else 1)

        # Current kitchen practice: fixed turnout guess, same for every dish
        cooked = C.HOSTEL_STRENGTH * C.STAFF_USUAL_TURNOUT[meal] * portion * C.STAFF_SAFETY_BUFFER
        cooked *= rng.normal(1, 0.05)
        consumed = min(demand, cooked)
        out.append({
            "date": d.isoformat(), "meal": meal, "dish": name, "category": category,
            "is_rotating": int(name == rotating_pick), "headcount": headcount,
            "cooked_kg": round(cooked, 1), "demand_kg": round(demand, 1),
            "consumed_kg": round(consumed, 1), "wasted_kg": round(max(cooked - demand, 0), 1),
            "ran_out": int(demand > cooked),
        })
    return out


def main():
    records = []
    d = START
    while d <= END:
        rainy, temp = weather(d)
        ctx = {"rainy": rainy, "temp": temp, "holiday": int(d in HOLIDAYS),
               "exam": int(d in EXAM_DAYS), "event": int(d in EVENT_DAYS)}
        for meal in C.MEALS:
            pick = rng.choice(list(C.ROTATING[meal]))
            if meal == "Lunch" and d.weekday() == 6:
                pick = "Chicken Curry"
            if meal == "Dinner" and d.weekday() == 2:
                pick = "Chicken Biryani"
            dessert = rng.choice(list(C.DESSERTS)) if meal == "Dinner" and d.weekday() in (2, 6) else None
            for r in rows_for_meal(d, meal, pick, dessert, ctx):
                r.update({"day_of_week": d.weekday(), "month": d.month, "is_weekend": int(d.weekday() >= 5),
                          "is_holiday": ctx["holiday"], "is_exam": ctx["exam"], "is_event": ctx["event"],
                          "is_rainy": rainy, "temp_c": temp})
                records.append(r)
        d += timedelta(1)

    df = pd.DataFrame(records)
    df.to_csv(os.path.join(HERE, "mess_history.csv"), index=False)

    ngos = pd.DataFrame([
        {"name": "Annapurna Food Bank", "contact": "+91-90000-00001", "lat": 17.4512, "lon": 78.3561, "capacity_kg": 40},
        {"name": "Hope Shelter Home", "contact": "+91-90000-00002", "lat": 17.4380, "lon": 78.3402, "capacity_kg": 25},
        {"name": "Roti Seva Volunteers", "contact": "+91-90000-00003", "lat": 17.4601, "lon": 78.3333, "capacity_kg": 60},
        {"name": "Little Stars Orphanage", "contact": "+91-90000-00004", "lat": 17.4295, "lon": 78.3650, "capacity_kg": 20},
        {"name": "City Night Shelter", "contact": "+91-90000-00005", "lat": 17.4700, "lon": 78.3700, "capacity_kg": 50},
    ])
    ngos.to_csv(os.path.join(HERE, "ngos.csv"), index=False)

    print(f"{len(df)} rows, {df.date.nunique()} days")
    print(f"Total cooked {df.cooked_kg.sum():,.0f} kg | wasted {df.wasted_kg.sum():,.0f} kg "
          f"({df.wasted_kg.sum() / df.cooked_kg.sum():.1%}) | ran out {df.ran_out.sum()} times")


if __name__ == "__main__":
    main()
