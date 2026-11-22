"""
ZeroPlate configuration.

Every number marked ASSUMPTION is a placeholder. Before the final pitch,
replace them with figures from your own mess / canteen (strength, cost per kg)
and cite a source for the emission factor.
"""

CAMPUS_NAME = "Demo University Hostel Mess"
CAMPUS_LAT, CAMPUS_LON = 17.4450, 78.3489  # ASSUMPTION: change to your campus

HOSTEL_STRENGTH = 800  # ASSUMPTION: registered students eating at the mess

MEALS = ["Breakfast", "Lunch", "Dinner"]

# Average kg eaten per student who turns up, by dish category. ASSUMPTION.
PORTION_KG = {
    "breakfast_main": 0.20,
    "rice": 0.18,
    "roti": 0.12,
    "dal": 0.15,
    "curry": 0.15,
    "dessert": 0.08,
}

# Fixed items served every day
STAPLES = {
    "Breakfast": [("Tea / Milk", "dessert")],
    "Lunch": [("Rice", "rice"), ("Roti", "roti"), ("Dal", "dal")],
    "Dinner": [("Rice", "rice"), ("Roti", "roti"), ("Dal", "dal")],
}

# Rotating menu items -> (category, popularity multiplier)
ROTATING = {
    "Breakfast": {
        "Idli Sambar": ("breakfast_main", 1.10),
        "Poha": ("breakfast_main", 0.85),
        "Upma": ("breakfast_main", 0.65),
        "Aloo Paratha": ("breakfast_main", 1.25),
        "Bread Omelette": ("breakfast_main", 1.05),
        "Dosa": ("breakfast_main", 1.20),
    },
    "Lunch": {
        "Paneer Butter Masala": ("curry", 1.30),
        "Rajma": ("curry", 1.05),
        "Chole": ("curry", 1.10),
        "Mixed Veg": ("curry", 0.70),
        "Bhindi Fry": ("curry", 0.80),
        "Kadhi": ("curry", 0.60),
        "Chicken Curry": ("curry", 1.40),
    },
    "Dinner": {
        "Paneer Butter Masala": ("curry", 1.30),
        "Aloo Gobi": ("curry", 0.75),
        "Chole": ("curry", 1.10),
        "Mixed Veg": ("curry", 0.70),
        "Egg Curry": ("curry", 1.15),
        "Lauki Sabzi": ("curry", 0.50),
        "Chicken Biryani": ("curry", 1.50),
    },
}

DESSERTS = {"Gulab Jamun": 1.3, "Kheer": 1.0, "Fruit Custard": 0.8}

# What the kitchen does today without ZeroPlate: cook for a fixed share of the
# hostel strength plus a safety buffer, the same amount for every curry.
STAFF_USUAL_TURNOUT = {"Breakfast": 0.60, "Lunch": 0.78, "Dinner": 0.82}
STAFF_SAFETY_BUFFER = 1.15

# ZeroPlate cooks predicted demand plus a small buffer so nobody goes hungry.
ZEROPLATE_BUFFER = 1.12

# Impact conversion factors
KG_PER_MEAL = 0.40         # ASSUMPTION: one plate of food
COST_PER_KG_INR = 60       # ASSUMPTION: ingredients + fuel + labour per cooked kg
CO2E_PER_KG_FOOD = 2.5     # ASSUMPTION: kg CO2e per kg food wasted; cite FAO / UNEP figure you use

# Surplus redistribution
SURPLUS_ALERT_KG = 8.0     # leftovers at or above this trigger an NGO alert
PICKUP_WINDOW_MIN = 90     # cooked food must be picked up quickly to stay safe
