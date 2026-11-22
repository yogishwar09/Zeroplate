"""
ZeroPlate core logic: features, model, predictions, impact, NGO matching, alerts.
Kept free of Streamlit so it can be tested on its own.
"""
import json
import math
import os
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta

import joblib
import numpy as np
import pandas as pd

import config as C

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
MODEL_DIR = os.path.join(ROOT, "model")
HISTORY_CSV = os.path.join(DATA, "mess_history.csv")
NGO_CSV = os.path.join(DATA, "ngos.csv")
WASTE_LOG_CSV = os.path.join(DATA, "waste_log.csv")
MODEL_PATH = os.path.join(MODEL_DIR, "zeroplate_model.joblib")
METRICS_PATH = os.path.join(MODEL_DIR, "metrics.json")

CAT_FEATURES = ["meal", "dish", "category"]
NUM_FEATURES = ["day_of_week", "is_weekend", "is_holiday", "is_exam", "is_event",
                "is_rainy", "temp_c", "is_rotating", "rotating_popularity"]
FEATURES = CAT_FEATURES + NUM_FEATURES
HEAD_CAT = ["meal"]
HEAD_NUM = ["day_of_week", "is_weekend", "is_holiday", "is_exam", "is_event",
            "is_rainy", "temp_c", "rotating_popularity"]
HEAD_FEATURES = HEAD_CAT + HEAD_NUM

# When a dish ran out we only saw part of the demand. Estimate the hidden part.
RAN_OUT_UPLIFT = 1.10


# ---------- features ----------

def learn_popularity(df):
    """Popularity of each rotating dish learned from history:
    kg eaten per student, relative to the average rotating dish at that meal."""
    rot = df[df.is_rotating == 1].copy()
    rot["per_head"] = training_target(rot) / rot.headcount.clip(lower=1)
    per_dish = rot.groupby(["meal", "dish"]).per_head.mean()
    per_meal = rot.groupby("meal").per_head.mean()
    return {f"{m}|{d}": round(float(v / per_meal[m]), 3) for (m, d), v in per_dish.items()}


def popularity_of(pop_map, meal, dish):
    return pop_map.get(f"{meal}|{dish}", 1.0)


def add_features(df, pop_map):
    df = df.copy()
    # Popularity of the rotating dish served at that meal, so staples "know" what they are paired with
    rot = df[df.is_rotating == 1][["date", "meal", "dish"]].rename(columns={"dish": "rot_dish"})
    df = df.merge(rot, on=["date", "meal"], how="left")
    df["rotating_popularity"] = [popularity_of(pop_map, m, d) if isinstance(d, str) else 1.0
                                 for m, d in zip(df.meal, df.rot_dish)]
    return df.drop(columns=["rot_dish"])


def training_target(df):
    return np.where(df.ran_out == 1, df.consumed_kg * RAN_OUT_UPLIFT, df.consumed_kg)


def staff_usual_kg(meal, category):
    """What the kitchen cooks today without ZeroPlate."""
    return C.HOSTEL_STRENGTH * C.STAFF_USUAL_TURNOUT[meal] * C.PORTION_KG[category] * C.STAFF_SAFETY_BUFFER


# ---------- model ----------

def load_model():
    if not os.path.exists(MODEL_PATH):
        return None
    return joblib.load(MODEL_PATH)


def load_metrics():
    if not os.path.exists(METRICS_PATH):
        return None
    with open(METRICS_PATH) as f:
        return json.load(f)


def build_menu_rows(day: date, menu: dict, conditions: dict, pop_map: dict):
    """menu: {meal: {"rotating": dish, "dessert": dish or None}}"""
    rows = []
    for meal in C.MEALS:
        pick = menu[meal]["rotating"]
        dessert = menu[meal].get("dessert")
        items = [(n, cat, 0) for n, cat in C.STAPLES[meal]]
        items.append((pick, C.ROTATING[meal][pick][0], 1))
        if dessert:
            items.append((dessert, "dessert", 0))
        for name, cat, is_rot in items:
            rows.append({
                "date": day.isoformat(), "meal": meal, "dish": name, "category": cat,
                "is_rotating": is_rot, "day_of_week": day.weekday(),
                "is_weekend": int(day.weekday() >= 5),
                "is_holiday": int(conditions.get("holiday", False)),
                "is_exam": int(conditions.get("exam", False)),
                "is_event": int(conditions.get("event", False)),
                "is_rainy": int(conditions.get("rainy", False)),
                "temp_c": float(conditions.get("temp_c", 29.0)),
                "rotating_popularity": popularity_of(pop_map, meal, pick),
            })
    return pd.DataFrame(rows)


def predict_day(model_bundle, day, menu, conditions, buffer=None):
    buffer = buffer or C.ZEROPLATE_BUFFER
    rows = build_menu_rows(day, menu, conditions, model_bundle["popularity"])
    rows["predicted_kg"] = model_bundle["dish_model"].predict(rows[FEATURES]).clip(min=0)
    rows["recommended_kg"] = rows.predicted_kg * buffer
    rows["usual_kg"] = [staff_usual_kg(m, c) for m, c in zip(rows.meal, rows.category)]
    rows["saving_kg"] = rows.usual_kg - rows.recommended_kg

    meal_rows = rows.groupby("meal", sort=False).first().reset_index()
    meal_rows["predicted_headcount"] = model_bundle["headcount_model"].predict(
        meal_rows[HEAD_FEATURES]).round().astype(int)
    rows = rows.merge(meal_rows[["meal", "predicted_headcount"]], on="meal")
    return rows


# ---------- impact ----------

def impact_from_kg(kg):
    return {
        "kg": kg,
        "meals": kg / C.KG_PER_MEAL,
        "inr": kg * C.COST_PER_KG_INR,
        "co2e_kg": kg * C.CO2E_PER_KG_FOOD,
    }


# ---------- waste log & NGOs ----------

WASTE_LOG_COLS = ["timestamp", "date", "meal", "dish", "cooked_kg", "leftover_kg",
                  "alert_sent", "ngo", "status"]


def read_waste_log():
    if os.path.exists(WASTE_LOG_CSV):
        return pd.read_csv(WASTE_LOG_CSV)
    return pd.DataFrame(columns=WASTE_LOG_COLS)


def append_waste_log(entry: dict):
    log = read_waste_log()
    log = pd.concat([log, pd.DataFrame([entry])[WASTE_LOG_COLS]], ignore_index=True)
    log.to_csv(WASTE_LOG_CSV, index=False)
    return log


def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def rank_ngos(surplus_kg):
    ngos = pd.read_csv(NGO_CSV)
    ngos["distance_km"] = [haversine_km(C.CAMPUS_LAT, C.CAMPUS_LON, la, lo)
                           for la, lo in zip(ngos.lat, ngos.lon)]
    ngos["can_take_all"] = ngos.capacity_kg >= surplus_kg
    # Prefer NGOs that can take everything, then the closest
    return ngos.sort_values(["can_take_all", "distance_km"], ascending=[False, True]).reset_index(drop=True)


def alert_message(dish, meal, surplus_kg, ngo_name, now=None):
    now = now or datetime.now()
    pickup_by = now + timedelta(minutes=C.PICKUP_WINDOW_MIN)
    return (f"🍛 ZeroPlate surplus alert\n"
            f"{surplus_kg:.1f} kg of freshly cooked {dish} ({meal}) available at {C.CAMPUS_NAME}.\n"
            f"≈ {surplus_kg / C.KG_PER_MEAL:.0f} meals.\n"
            f"Assigned to: {ngo_name}\n"
            f"Please pick up by {pickup_by:%I:%M %p}.")


def send_telegram(text, token, chat_id):
    """Send a Telegram message. Returns (ok, detail)."""
    if not token or not chat_id:
        return False, "Telegram not configured: running in simulation mode"
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    body = urllib.parse.urlencode({"chat_id": chat_id, "text": text}).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=body), timeout=10) as r:
            ok = json.loads(r.read()).get("ok", False)
            return ok, "Sent via Telegram" if ok else "Telegram returned an error"
    except Exception as e:  # network errors, bad token
        return False, f"Telegram send failed: {e}"
