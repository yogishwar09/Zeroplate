# 🍛 ZeroPlate

**AI-powered food waste prediction & redistribution for campus messes.**
Cook what students will actually eat, and get what's left to people who need it before it spoils.

## Web platform (no install needed)
`docs/` holds the full ZeroPlate operations platform as a static site: command centre, forecast & newsvendor optimiser with explainable forecasts, live service control, multi-NGO surplus dispatch, model performance, menu optimiser and an ESG / SDG 12.3 report.

- **Run locally:** `cd docs && python -m http.server 8000`, then open http://localhost:8000
- **Host it free:** on GitHub, Settings → Pages → Deploy from branch → `main` / `docs`

## Results on 3 weeks of held-out data (synthetic demo dataset)

| | Today's method | ZeroPlate |
|---|---|---|
| Food wasted | 6,405 kg | 2,180 kg (**−66%**) |
| Times a dish ran out | 33 | 18 (**−45%**) |
| Forecast error per dish | 31.6 kg | 7.1 kg |

That's about **200 kg of food saved per day** for an 800-student hostel. ZeroPlate wastes less food *and* runs out less often, because it cooks more of the popular dishes and less of the unpopular ones.

## Features
- **🔮 Plan tomorrow:** pick the date, menu and conditions (exam, holiday, fest, rain, temperature) and get the predicted turnout per meal plus a recommended cooking quantity for every dish, with a downloadable kitchen sheet.
- **♻️ Log leftovers & donate:** staff enter leftover kg. At 8 kg or more, the best-matched NGO (big enough to take it all, then closest) gets a Telegram alert with a 90-minute pickup deadline.
- **📊 Impact:** kg saved, meals, ₹ and CO₂e, plus a yearly projection, the most wasted dishes, and waste by type of day.

## Run it

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt

python data/generate_data.py    # creates data/mess_history.csv and data/ngos.csv
python model/train.py           # trains the models, prints the metrics above
streamlit run app.py            # opens http://localhost:8501
```

## Live Telegram alerts (for the demo moment)
1. In Telegram, message **@BotFather**, send `/newbot` and copy the token.
2. Create a group (e.g. "ZeroPlate NGO Alerts"), add your bot, and have the judges join via the invite link or QR code.
3. Send any message in the group, then open `https://api.telegram.org/bot<TOKEN>/getUpdates` and copy the `chat.id` (starts with `-100`).
4. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and paste in both values.
5. Restart the app. The sidebar shows **🟢 Telegram live**.

Without these steps the app runs in simulation mode and shows the message on screen.

## Using real data
Replace `data/mess_history.csv` with your mess's records using the same columns, then run `python model/train.py` again. Minimum needed per dish per meal: `date, meal, dish, category, is_rotating, headcount, cooked_kg, consumed_kg, ran_out`, plus the calendar and weather flags. Even 4–6 weeks of real logs make the pitch much stronger.

Edit `config.py` for your campus: hostel strength, coordinates, menu, cost per kg and the emission factor. **Every value marked ASSUMPTION should be replaced with real figures or a cited source before judging.**

## How the model works
- Two Random Forest models (scikit-learn): one predicts **kg eaten per dish**, the other predicts **headcount per meal**.
- Features: meal, dish, dish category, weekday, weekend, holiday, exam, event, rain, temperature, and the *learned* popularity of the day's main dish (so staples know when they'll be eaten more because the curry is unpopular).
- When a dish ran out, the true demand was higher than what was eaten, so those rows are adjusted up by 10% for training.
- Recommended quantity = prediction × 1.12 safety buffer (adjustable in the app). 12% was chosen because it cuts waste by about two thirds while also reducing run-outs.
- Evaluation: trained on Jul 1 – Oct 31 and tested on Nov 1 – 21, which the model never saw.

## Project structure
```
zeroplate/
├── app.py                 Streamlit dashboard
├── core.py                features, predictions, NGO matching, alerts, impact
├── config.py              campus settings and assumptions
├── data/generate_data.py  synthetic mess history + NGO list
├── model/train.py         training + evaluation → metrics.json
└── requirements.txt
```

## Roadmap (for the "what's next" slide)
- Smart scale at the waste bin, so logging takes zero effort
- Student meal pre-booking ("skip tomorrow's dinner") for exact headcounts
- Integration with food rescue networks and a FSSAI-compliant safety checklist
- Multi-tenant SaaS for hostels, hospitals and corporate cafeterias
