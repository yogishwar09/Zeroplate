# 🍛 ZeroPlate

**AI-powered food waste prediction & redistribution for campus canteens.**
Cook what students will actually eat, and get what's left to people who need it before it spoils.

Built around a real campus canteen menu:

| Meal | Items |
|---|---|
| Breakfast | Idly, Dosa, Wada, Puri |
| Lunch | Meals (thali), Biryani, Frankie, Roti + curry of the day |
| Dinner | Meals, Biryani, Frankie, Roti + curry of the day *(assumed to mirror lunch; edit in `config.py`)* |

## Results on 3 weeks of held-out data

| | Today's method | ZeroPlate |
|---|---|---|
| Food wasted | 3,008 kg | 1,528 kg (**−49%**) |
| Times an item ran out | 80 | 45 (**−44%**) |
| Forecast error per item | 11.8 kg | 4.3 kg |

That's about **70 kg of food saved per day** for a canteen with a footfall of 800, or roughly 21 tonnes a year. The closest real-world comparison: an Indian university canteen halved its waste after changes that included better estimates of how many students needed meals (see below).

> **About the data.** The canteen's own waste hasn't been measured yet, so `data/mess_history.csv` is synthetic, calibrated to published figures: about 61 kg wasted on a normal weekday and 108 kg on an average day (IIT Bombay reports 60–100 kg per hostel mess per day), 15% of cooked food overall. Run the 7-day waste audit below to replace it with real numbers.

## Why Random Forest? Model comparison

`python model/compare_models.py` trains three models on the same features and tests them on the same 21 unseen days (1–21 Nov 2026):

| Model | Error per item (kg) | Accuracy | R² | Food wasted (kg) | Times ran out |
|---|---|---|---|---|---|
| Usual cooking (today) | 11.81 | – | – | 3,008 | 80 |
| Linear Regression | 7.50 | 82.0% | 0.885 | 2,031 | 103 |
| Decision Tree | 4.97 | 88.1% | 0.955 | 1,511 | 78 |
| **Random Forest (ZeroPlate)** | **4.28** | **89.7%** | **0.960** | **1,528** | **45** |

- **Linear Regression** assumes every factor adds a fixed amount, so it can't learn that a holiday hits Biryani differently from Idly. It runs out most often.
- **A single Decision Tree** learns those interactions and gives readable rules, but one tree is jumpy: it ran out 78 times.
- **Random Forest** averages 300 trees: the lowest error and the fewest run-outs for almost the same waste. That's why ZeroPlate uses it.

Results are saved to `model/model_comparison.json`, including the first levels of the decision tree's rules.

## What's new for the final round
- **Student app with RSVP blending:** students tap *I'll eat* or *Skip*. Unlike pre-booking apps, ZeroPlate doesn't need everyone to respond. It weights the RSVPs against the AI forecast by their uncertainty (inverse-variance weighting), so even 25% participation sharpens the plan (`core.fuse_headcount`).
- **Kitchen logger, real data from day one:** staff log each item in about 10 seconds on a phone, and a vessel's fill level is converted to kg, so no scale is needed. The logger analyses real logs in the browser and suggests tomorrow's plates; `python data/import_kitchen_log.py` turns the logs into training data.
- **Real calendar and weather:** Telangana's 2026–27 state holidays are built in (Christmas, Sankranti and others), Hyderabad's monthly climate normals fill in when offline, and live forecasts come from Open-Meteo (free, no key) on the hosted site and in the Python app.
- **Validated on a real public dataset:** `python model/validate_public.py` runs the same approach on Genpact's *Food Demand Forecasting* dataset (145 weeks of real orders, free on Kaggle) and compares it with "repeat last week".
- **Food & Distribution Point and collection network:** each college runs its own point (for example *MGIT Food & Distribution Point*; the name is set in `config.COLLEGE_NAME`). Good leftover food is packed in sealed boxes, passes a 4-point safety checklist and gets a label (`MGIT-04`) and a safe-until time. Delivery partners collect from every partner college at the same time, loads meet at a transfer station, and one van delivers to the nearest NGOs, shelters and old-age homes. Any batch that couldn't reach a home in time via the station goes direct, or to compost if it's too late (`distribution.py`, and the *Food & Distribution Point* screen).
- **Live food delivery (golden window):** like an ambulance's golden hour, cooked food has a safe window. When a batch is packed at the MGIT food point, ZeroPlate assigns the nearest free vehicle that can carry it. The vehicle picks up, then delivers to the nearest old-age home and nearest orphanage, with a live countdown, arrival times, a map and signed receipts. If a trip can't finish inside the window, it's flagged (`distribution.dispatch_trip`, and the *Live food delivery* screen). The screen shows a **3D city map** you can rotate, with a vehicle driving the real road path. **Route optimisation** finds the fastest road path (Dijkstra on a city road network, where main roads and the expressway are faster), tries every free vehicle and both visiting orders, and compares them with the usual pick. A **peak-hour traffic** switch shows it re-routing around a jammed junction.
- **Golden-hour dispatch on the real Hyderabad map:** on the hosted site, the delivery screen loads a tilted **3D map of real Hyderabad streets and buildings** (MapLibre with OpenStreetMap and OpenFreeMap tiles; free, no key). **Real road routes** come from OSRM, and its travel-time table compares every vehicle and visiting order. A **3D vehicle** drives the actual roads with the camera following it, and an **"Open driver route in Google Maps"** button gives the driver turn-by-turn navigation (no API key needed). Times multiply OSRM's free-flow estimate by 1.5 (2.3 at peak hour) for city traffic. Without internet, the screen falls back to the 3D schematic city automatically. MGIT's pin is approximate (Gandipet Main Rd, Kokapet); correct it in `config.PARTNER_COLLEGES` and `DV_PLACES` in `docs/index.html`.
- **Why ZeroPlate:** a comparison with smart-bin trackers (Winnow, Leanpath, Orbisk), mess pre-booking apps (Mess Maestro, MessMate, JGU Food Saver) and food-rescue networks.

## Real data: three ways
1. **Our own canteen (best):** use the Kitchen logger for 7 days, copy the CSV to `data/kitchen_log.csv`, then run `python data/import_kitchen_log.py --append` and `python model/train.py`.
2. **Public benchmark:** download *Food Demand Forecasting* from Kaggle into `data/public/`, then run `python model/validate_public.py`.
3. **Real context:** the holiday calendar is in `config.TELANGANA_HOLIDAYS` and live weather in `core.fetch_weather`.

## How ZeroPlate compares
| | Smart-bin trackers | Mess pre-booking apps | Food-rescue networks | **ZeroPlate** |
|---|---|---|---|---|
| Predicts demand before cooking | Partly | No | No | **Yes** |
| Works without every student booking | Yes | No | Yes | **Yes** |
| No extra hardware | No | Yes | Yes | **Yes** |
| Adjusts during service | No | No | No | **Yes** |
| Redistributes surplus with a safety timer | No | No | Partly | **Yes** |
| Multi-college pickup network with a transfer station | No | No | Partly | **Yes** |

## Real-world evidence

| Source | Finding | How ZeroPlate uses it |
|---|---|---|
| [UNEP Food Waste Index Report 2024](https://www.unep.org/resources/publication/food-waste-index-report-2024) | 1.05 billion tonnes of food wasted in 2022 (about 19% of food available to consumers); food service accounts for 290 million tonnes. India needs more representative measurement | The ESG screen reports against SDG 12.3; kitchen logs produce measured data |
| [IIT Bombay, *Insight*](https://issuu.com/insightiitbombay/docs/18.2/6) | Each hostel mess wastes an estimated 60–100 kg of food a day, 260–432 tonnes a year across 16 hostels | Demo data is calibrated to this range |
| [Amrita Vishwa Vidyapeetham, 2025](https://webfiles.amrita.edu/2025/10/campus-food-waste-tracking-at-amrita-vishwa-vidyapeetham.pdf) | A South Indian mess serving 3,000 meals a day wasted about 120 kg a day; 35% kitchen-side, 65% plate waste | ZeroPlate targets the kitchen side; the curry planner targets taste-driven plate waste |
| [Sustainability 14(9):5486, 2022](https://www.mdpi.com/2071-1050/14/9/5486) | An Indian university canteen's waste fell 50% after changes including better estimates of student numbers and fewer menu choices (COVID-era changes also contributed); posters alone cut a UK canteen's waste 13% | Benchmark for the 49% result |
| [Hostel mess seasonal study](https://library.kab.ac.ug/Record/doaj-art-5152b220a7cb46829cb2cf02dfe7b737/Description) | Hostel mess food waste varies with time and temperature; neural networks were used to forecast it | Why the model uses calendar and weather features |
| [WRAP](https://www.wrap.org.uk/content/overview-waste-hospitality-and-food-service-sector) | Food service waste: 45% preparation, 21% spoilage, 34% plates | Forecasting cuts overproduction; dispatch rescues fresh surplus |
| [FSSAI Surplus Food Regulations, 2019](https://www.fssai.gov.in/upload/uploadfiles/files/Press_Release_Gazette_Notification_Surplus_Food_06_08_2019.pdf) | Legal framework for donating surplus food in good faith; agencies register with FSSAI and keep donation records | The dispatch log captures donor, item, quantity and time |
| [Robin Hood Army](https://robinhoodarmy.com/sites/main/join-us) | Volunteer, zero-funds network redistributing surplus food from restaurants and events | A ready redistribution partner |

## Measure your own canteen in 7 days
1. Put a kitchen scale and a sheet by the serving counter (the web platform's *Real-world evidence* screen copies a ready template).
2. Log how much of every item was cooked at every meal, in plates or kg.
3. After service, weigh what's left in the vessels (overproduction).
4. Weigh the plate-waste bin once per meal.
5. Note the day type (normal, weekend, exam, event, holiday) and rain.
6. Paste the rows into `data/mess_history.csv` and run `python model/train.py`.

## Web platform (no install needed)
`docs/` holds the full ZeroPlate operations platform as a static site with 12 screens: command centre (with the real holiday calendar), forecast & newsvendor optimiser with explainable forecasts, student app, kitchen logger, live service control, multi-NGO surplus dispatch, model performance, curry planner, real-world evidence, Why ZeroPlate and an ESG / SDG 12.3 report.

- **Run locally:** `cd docs && python -m http.server 8000`, then open http://localhost:8000
- **Host it free:** on GitHub, Settings → Pages → Deploy from branch → `main` / `docs`
- **Refresh its data** after retraining: `python model/export_web.py`

## Run the Python app

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt

python data/generate_data.py    # creates data/mess_history.csv and data/ngos.csv
python model/train.py           # trains the models, prints the metrics above
python model/export_web.py      # refreshes docs/data.json for the web platform
streamlit run app.py            # opens http://localhost:8501
```

## Live Telegram alerts
1. In Telegram, message **@BotFather**, send `/newbot` and copy the token.
2. Create a group, add your bot, and send any message in it.
3. Open `https://api.telegram.org/bot<TOKEN>/getUpdates` and copy the `chat.id` (starts with `-100`).
4. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and paste in both values.

Without these steps the app runs in simulation mode.

## How the model works
- Two Random Forest models (scikit-learn): one predicts **kg needed per item**, the other **customers per meal**.
- Features: meal, item, weekday, weekend, holiday, exam, event, rain, temperature, and the *learned* popularity of the day's curry, so roti and the curry itself go up or down with it.
- Item behaviour in the demo data: biryani peaks on Wednesday and Sunday, puri on Sunday, wada and puri on rainy days, Frankie during exams, events and hot days.
- When an item ran out, true demand was higher than what was eaten, so those rows are adjusted up 10% for training.
- The web platform picks each cook quantity with the **newsvendor model**, balancing the cost of leftovers (₹60/kg) against the cost of a student going hungry (adjustable).
- Evaluation: trained on 1 July to 31 October, tested on 1 to 21 November, which the model never saw.

Edit `config.py` for your canteen: footfall, menu, plate sizes, cost per kg and the emission factor. Values marked ASSUMPTION are placeholders. NGO names in `data/ngos.csv` are samples; replace them with registered agencies (FSSAI IFSA) near campus.

## Project structure
```
zeroplate/
├── app.py                 Streamlit dashboard
├── core.py                features, predictions, NGO matching, alerts, impact
├── config.py              canteen menu, college name, network and assumptions
├── distribution.py        Food & Distribution Point routing (station / direct / compost)
├── data/generate_data.py  calibrated synthetic history + sample NGO list
├── model/train.py         training + evaluation → metrics.json
├── model/export_web.py    exports predictions for the web platform
├── model/validate_public.py  validation on the real Genpact food-demand dataset
├── data/import_kitchen_log.py  real kitchen logs → training data
├── docs/                  web platform (index.html + data.json)
└── requirements.txt
```
