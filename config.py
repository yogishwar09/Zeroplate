"""
ZeroPlate configuration: the campus canteen menu and every assumption in one place.

Values marked ASSUMPTION are placeholders. Replace them with your canteen's real
figures once you have them (the waste audit in README.md shows how in 7 days).
"""

CAMPUS_NAME = "Campus Canteen"
CAMPUS_LAT, CAMPUS_LON = 17.4450, 78.3489  # ASSUMPTION: change to your campus

# People who could eat at the canteen on a normal day (hostel students + day scholars).
CANTEEN_FOOTFALL = 800  # ASSUMPTION

MEALS = ["Breakfast", "Lunch", "Dinner"]

# Items served every day.
#   plate_kg: weight of one plate as served
#   share:    share of customers at that meal who order the item on a normal day
ITEMS = {
    "Breakfast": {
        "Idly":  {"plate_kg": 0.25, "share": 0.34, "unit": "plate (3 idly + sambar)"},
        "Dosa":  {"plate_kg": 0.22, "share": 0.30, "unit": "plate (1 dosa + chutney)"},
        "Wada":  {"plate_kg": 0.14, "share": 0.24, "unit": "plate (2 wada + chutney)"},
        "Puri":  {"plate_kg": 0.25, "share": 0.22, "unit": "plate (3 puri + curry)"},
    },
    "Lunch": {
        "Meals":   {"plate_kg": 0.55, "share": 0.38, "unit": "thali"},
        "Biryani": {"plate_kg": 0.40, "share": 0.26, "unit": "plate"},
        "Frankie": {"plate_kg": 0.20, "share": 0.14, "unit": "roll"},
        "Roti":    {"plate_kg": 0.08, "share": 0.45, "unit": "plate (2 roti)"},
    },
    # ASSUMPTION: dinner menu was not specified, so it mirrors lunch. Edit freely.
    "Dinner": {
        "Meals":   {"plate_kg": 0.55, "share": 0.30, "unit": "thali"},
        "Biryani": {"plate_kg": 0.40, "share": 0.30, "unit": "plate"},
        "Frankie": {"plate_kg": 0.20, "share": 0.18, "unit": "roll"},
        "Roti":    {"plate_kg": 0.08, "share": 0.50, "unit": "plate (2 roti)"},
    },
}

# "Curry" changes daily at lunch and dinner. Popularity 1.0 = an average curry.
CURRY_MEALS = ["Lunch", "Dinner"]
CURRY_PLATE_KG = 0.18
CURRY_SHARE = 0.30
CURRY_OPTIONS = {
    "Paneer Butter Masala": 1.30,
    "Chicken Curry": 1.45,
    "Egg Curry": 1.15,
    "Chole": 1.10,
    "Dal Tadka": 0.90,
    "Veg Kurma": 0.80,
    "Aloo Gobi": 0.75,
    "Mixed Veg": 0.70,
}

# What the kitchen does today: prepare the same "usual" quantity every day.
STAFF_USUAL_TURNOUT = {"Breakfast": 0.62, "Lunch": 0.80, "Dinner": 0.78}
STAFF_SAFETY_BUFFER = 1.08  # calibrated: ~60 kg wasted on a normal weekday, ~108 kg/day on average, in line with the 60–100 kg/day reported for IIT Bombay hostel messes

# ZeroPlate cooks predicted demand plus a small buffer so nobody goes hungry.
ZEROPLATE_BUFFER = 1.12

# Impact conversion factors
KG_PER_MEAL = 0.40         # ASSUMPTION: one plate of food
COST_PER_KG_INR = 60       # ASSUMPTION: ingredients + fuel + labour per cooked kg
CO2E_PER_KG_FOOD = 2.5     # ASSUMPTION: kg CO2e per kg food wasted; replace with the factor you cite

# Surplus redistribution
SURPLUS_ALERT_KG = 8.0     # leftovers at or above this trigger an NGO alert
PICKUP_WINDOW_MIN = 90     # cooked food must be picked up quickly to stay safe


def items_for(meal, curry=None):
    """All items served at a meal: (name, category, plate_kg, is_curry)."""
    out = [(n, n.lower(), v["plate_kg"], 0) for n, v in ITEMS[meal].items()]
    if meal in CURRY_MEALS and curry:
        out.append((curry, "curry", CURRY_PLATE_KG, 1))
    return out


def plate_kg(meal, dish):
    if dish in ITEMS[meal]:
        return ITEMS[meal][dish]["plate_kg"]
    return CURRY_PLATE_KG


def usual_kg(meal, dish, category):
    """What the kitchen prepares today, the same every day."""
    share = CURRY_SHARE if category == "curry" else ITEMS[meal][dish]["share"]
    pk = CURRY_PLATE_KG if category == "curry" else ITEMS[meal][dish]["plate_kg"]
    return CANTEEN_FOOTFALL * STAFF_USUAL_TURNOUT[meal] * share * pk * STAFF_SAFETY_BUFFER


# Real Telangana state holidays (government lists for 2026 and 2027). Add your
# college's own academic calendar (exams, fests, vacations) alongside these.
TELANGANA_HOLIDAYS = {
    "2026-12-24": "Christmas Eve (optional)", "2026-12-25": "Christmas", "2026-12-26": "Day after Christmas",
    "2027-01-01": "New Year's Day", "2027-01-14": "Bhogi", "2027-01-15": "Sankranti",
    "2027-01-26": "Republic Day",
}

# Student RSVPs: share of students who say "I'll eat" and actually turn up.
RSVP_SHOWUP = 0.92

# Kitchen logger: a vessel's fill level is converted to kg with this density (kg per litre).
FOOD_DENSITY_KG_PER_L = 0.9


# Food & Distribution Point: each college that adopts ZeroPlate names its own point.
COLLEGE_NAME = "MGIT"
DISTRIBUTION_POINT = f"{COLLEGE_NAME} Food & Distribution Point"
SAFE_MINUTES = {"insulated_hot_box": 240, "covered_container": 120}  # from cooking time; ASSUMPTION, confirm with FSSAI guidance

# Collection network (approximate locations; recipients are SAMPLES to replace with registered agencies)
PARTNER_COLLEGES = [
    {"id": "MGIT", "name": "MGIT, Gandipet", "lat": 17.4116, "lon": 78.3207},
    {"id": "CMR", "name": "CMR, Kandlakoya", "lat": 17.5959, "lon": 78.4869},
    {"id": "PEC", "name": "Pallavi Engineering College, Kuntloor", "lat": 17.3608, "lon": 78.6115},
]
TRANSFER_STATION = {"name": "Transfer station (sample)", "lat": 17.4033, "lon": 78.4627}
RECIPIENTS = [
    {"name": "Old-age home (sample), Mehdipatnam", "lat": 17.3945, "lon": 78.4386, "capacity_kg": 30},
    {"name": "Night shelter (sample), Secunderabad", "lat": 17.4399, "lon": 78.4983, "capacity_kg": 45},
    {"name": "Children's home (sample), Uppal", "lat": 17.4058, "lon": 78.5591, "capacity_kg": 25},
    {"name": "Food bank (sample), Kukatpally", "lat": 17.4948, "lon": 78.3996, "capacity_kg": 60},
]

# Live food delivery: vehicles and homes near the campus (SAMPLES; replace with real ones)
DELIVERY_VEHICLES = [
    {"id": "ZP-V1", "type": "Electric auto", "lat": 17.4330, "lon": 78.3400, "capacity_kg": 60, "busy": False},
    {"id": "ZP-V2", "type": "Mini van", "lat": 17.3780, "lon": 78.3820, "capacity_kg": 150, "busy": False},
    {"id": "ZP-V3", "type": "Electric auto", "lat": 17.4450, "lon": 78.3700, "capacity_kg": 60, "busy": True},
]
NEARBY_HOMES = [
    {"name": "Old-age home (sample), Narsingi", "kind": "Old-age home", "lat": 17.3870, "lon": 78.3570, "capacity_kg": 25},
    {"name": "Orphanage (sample), Kokapet", "kind": "Orphanage", "lat": 17.3990, "lon": 78.3380, "capacity_kg": 20},
    {"name": "Old-age home (sample), Manikonda", "kind": "Old-age home", "lat": 17.4040, "lon": 78.3860, "capacity_kg": 30},
    {"name": "Orphanage (sample), Bandlaguda", "kind": "Orphanage", "lat": 17.3650, "lon": 78.3990, "capacity_kg": 25},
]
