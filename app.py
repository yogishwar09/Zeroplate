"""
ZeroPlate — AI-powered food waste prediction & redistribution for campus messes.

Run:  streamlit run app.py
"""
import os
from datetime import date, datetime, timedelta

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import config as C
import core

st.set_page_config(page_title="ZeroPlate", page_icon="🍛", layout="wide")

GREEN, RED, GREY = "#1E8E5A", "#D9534F", "#9AA0A6"


# ---------------- data ----------------

@st.cache_data
def load_history():
    return pd.read_csv(core.HISTORY_CSV, parse_dates=["date"])


@st.cache_resource
def load_bundle():
    return core.load_model()


def secret(name):
    try:
        if name in st.secrets:
            return st.secrets[name]
    except Exception:
        pass
    return os.environ.get(name)


history = load_history()
bundle = load_bundle()
metrics = core.load_metrics()

if bundle is None or metrics is None:
    st.error("Model not found. Run `python data/generate_data.py` then `python model/train.py` first.")
    st.stop()


def impact_cards(kg, label_suffix=""):
    imp = core.impact_from_kg(kg)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(f"Food saved{label_suffix}", f"{imp['kg']:,.0f} kg")
    c2.metric("Meals", f"{imp['meals']:,.0f}")
    c3.metric("Money saved", f"₹{imp['inr']:,.0f}")
    c4.metric("CO₂e avoided", f"{imp['co2e_kg']:,.0f} kg")


# ---------------- sidebar ----------------

st.sidebar.title("🍛 ZeroPlate")
st.sidebar.caption("Cook what students eat. Share what's left.")
page = st.sidebar.radio("Go to", ["🏠 Overview", "🔮 Plan tomorrow", "♻️ Log leftovers & donate", "🏫 Food & Distribution Point", "📊 Impact"])
st.sidebar.divider()
telegram_ready = bool(secret("TELEGRAM_BOT_TOKEN") and secret("TELEGRAM_CHAT_ID"))
st.sidebar.write("NGO alerts:", "🟢 Telegram live" if telegram_ready else "🟡 Simulation mode")
st.sidebar.caption(C.CAMPUS_NAME)


# ---------------- overview ----------------

if page == "🏠 Overview":
    st.title("ZeroPlate")
    st.subheader("AI-powered food waste prediction & redistribution for campus messes")

    total_cooked = history.cooked_kg.sum()
    total_wasted = history.wasted_kg.sum()
    days = history.date.nunique()

    st.markdown("### The problem: what happens today")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Food cooked", f"{total_cooked / 1000:,.1f} t", f"{days} days")
    c2.metric("Thrown away", f"{total_wasted / 1000:,.1f} t", f"{total_wasted / total_cooked:.0%} of all food",
              delta_color="inverse")
    c3.metric("Wasted per day", f"{total_wasted / days:,.0f} kg",
              f"≈ {total_wasted / days / C.KG_PER_MEAL:,.0f} meals", delta_color="off")
    c4.metric("Times a dish ran out", f"{history.ran_out.sum()}", "students left hungry", delta_color="inverse")

    st.markdown("### The fix: what ZeroPlate did on 3 weeks of unseen data")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Waste reduced", f"{metrics['waste_reduction_pct']:.0f}%")
    c2.metric("Food saved per day", f"{metrics['kg_saved_per_day']:,.0f} kg")
    c3.metric("Dishes ran out", f"{metrics['zeroplate_ran_out']}",
              f"{metrics['zeroplate_ran_out'] - metrics['usual_ran_out']} vs today", delta_color="inverse")
    c4.metric("Forecast accuracy", f"{metrics['dish_accuracy_pct']:.0f}%")

    fig = go.Figure(go.Bar(
        x=["Today's method", "With ZeroPlate"],
        y=[metrics["usual_waste_kg"], metrics["zeroplate_waste_kg"]],
        marker_color=[RED, GREEN],
        text=[f"{metrics['usual_waste_kg']:,.0f} kg", f"{metrics['zeroplate_waste_kg']:,.0f} kg"],
        textposition="outside"))
    fig.update_layout(title=f"Food wasted, {metrics['test_period']}", yaxis_title="kg", height=380,
                      margin=dict(t=50, b=10))
    st.plotly_chart(fig, use_container_width=True)

    st.markdown("""
**How it works**
1. **Predict:** the model learns from attendance, menu, weekday, weather, exams, holidays and campus events.
2. **Recommend:** the kitchen gets a cooking quantity for every dish, with a safety buffer so nobody goes hungry.
3. **Redistribute:** surplus over the threshold alerts the nearest NGO, with a pickup deadline to keep the food safe.
4. **Measure:** every kg saved is turned into meals, rupees and CO₂ on the impact dashboard.
""")
    st.caption("Results use a synthetic dataset for the demo. Swap in your mess's real records to get live numbers.")


# ---------------- plan tomorrow ----------------

elif page == "🔮 Plan tomorrow":
    st.title("🔮 Plan tomorrow's cooking")

    left, right = st.columns([1, 2])
    with left:
        day = st.date_input("Date", date.today() + timedelta(days=1))
        st.markdown("**Conditions**")
        exam = st.toggle("Exam week")
        hname = core.holiday_name(day)
        holiday = st.toggle("Holiday / long weekend", value=bool(hname), help=hname or None)
        if hname:
            st.caption(f"📅 {hname} is on the Telangana holiday list.")
        event = st.toggle("Campus event or fest (outside food)")
        wx = core.fetch_weather(day) if st.toggle("Use live weather (Open-Meteo)", value=True) else None
        if wx:
            st.caption(f"🌤 Live forecast: {wx['temp_c']:.0f} °C, {wx['rain_mm']:.1f} mm rain")
        rainy = st.toggle("Rain expected", value=bool(wx and wx["rain_mm"] >= 2))
        temp = st.slider("Temperature (°C)", 18, 42, int(round(wx["temp_c"])) if wx else 29)
        with st.expander("Student RSVPs (optional)"):
            st.caption("Responses from the student app for this date. They're blended with the AI forecast.")
            rsvp = {m: (st.number_input(f"{m}: responses", 0, C.CANTEEN_FOOTFALL, 0, step=10, key=f"r_{m}"),
                        st.slider(f"{m}: % saying they'll eat", 0, 100, 70, key=f"y_{m}") / 100) for m in C.MEALS}
        buffer_pct = st.slider("Safety buffer", 0, 25, int(round((C.ZEROPLATE_BUFFER - 1) * 100)),
                               format="%d%%", help="Extra food on top of the prediction so no one goes hungry")

    with right:
        st.markdown("**Today's menu**")
        st.caption("Breakfast: " + ", ".join(C.ITEMS["Breakfast"]) +
                   "  ·  Lunch & dinner: " + ", ".join(C.ITEMS["Lunch"]) + " + curry of the day")
        menu = {}
        cols = st.columns(2)
        for col, meal in zip(cols, C.CURRY_MEALS):
            menu[meal] = col.selectbox(f"{meal} curry of the day", list(C.CURRY_OPTIONS), key=f"curry_{meal}")

    conditions = {"exam": exam, "holiday": holiday, "event": event, "rainy": rainy, "temp_c": temp}
    plan = core.predict_day(bundle, day, menu, conditions, buffer=1 + buffer_pct / 100)

    st.divider()
    # Blend student RSVPs into the headcount and scale each meal's quantities to match
    sd_ml = 1.25 * metrics["headcount_mae"]
    for meal, (resp, yes) in rsvp.items():
        if resp >= 15:
            h = plan.loc[plan.meal == meal, "predicted_headcount"].iloc[0]
            fused, w = core.fuse_headcount(h, sd_ml, resp, yes)
            k = fused / max(h, 1)
            for col in ["predicted_kg", "recommended_kg"]:
                plan.loc[plan.meal == meal, col] *= k
            plan.loc[plan.meal == meal, "predicted_headcount"] = int(round(fused))
            st.info(f"{meal}: {resp} RSVPs moved the forecast from {h} to {fused:.0f} students ({w:.0%} weight on RSVPs).")
    plan["saving_kg"] = plan.usual_kg - plan.recommended_kg
    plan["recommended_plates"] = (plan.recommended_kg / plan.plate_kg).round().astype(int)
    hc = plan.groupby("meal", sort=False).predicted_headcount.first()
    c = st.columns(4)
    for col, meal in zip(c, C.MEALS):
        col.metric(f"{meal} turnout", f"{hc[meal]} students", f"{hc[meal] / C.CANTEEN_FOOTFALL:.0%} of footfall",
                   delta_color="off")
    total_saving = plan.saving_kg.clip(lower=0).sum()
    c[3].metric("Less food to cook", f"{total_saving:,.0f} kg", f"₹{total_saving * C.COST_PER_KG_INR:,.0f}")

    table = plan[["meal", "dish", "usual_plates", "recommended_plates", "usual_kg", "recommended_kg", "saving_kg"]].copy()
    table.columns = ["Meal", "Item", "Usual (plates)", "ZeroPlate (plates)", "Usual (kg)", "ZeroPlate (kg)",
                     "Difference (kg)"]
    st.dataframe(table.style.format({"Usual (kg)": "{:.1f}", "ZeroPlate (kg)": "{:.1f}",
                                     "Difference (kg)": "{:+.1f}"}),
                 use_container_width=True, hide_index=True)

    long = plan.melt(id_vars=["meal", "dish"], value_vars=["usual_kg", "recommended_kg"],
                     var_name="plan", value_name="kg")
    long["plan"] = long.plan.map({"usual_kg": "Usual", "recommended_kg": "ZeroPlate"})
    long["item"] = long.meal.str[0] + " · " + long.dish
    fig = px.bar(long, x="item", y="kg", color="plan", barmode="group",
                 color_discrete_map={"Usual": GREY, "ZeroPlate": GREEN})
    fig.update_layout(height=400, xaxis_title="", legend_title="", margin=dict(t=20))
    st.plotly_chart(fig, use_container_width=True)

    under = plan[plan.saving_kg < 0]
    if len(under):
        st.info("ZeroPlate suggests cooking **more** of: " +
                ", ".join(f"{r.dish} ({r.meal})" for r in under.itertuples()) +
                ". These usually run out with today's quantities.")

    st.download_button("⬇️ Download kitchen sheet (CSV)", table.round(1).to_csv(index=False),
                       file_name=f"zeroplate_plan_{day}.csv", mime="text/csv")


# ---------------- log leftovers ----------------

elif page == "♻️ Log leftovers & donate":
    st.title("♻️ Log leftovers & redistribute")
    st.caption(f"Leftovers of {C.SURPLUS_ALERT_KG:.0f} kg or more alert the best-matched NGO, "
               f"with a {C.PICKUP_WINDOW_MIN}-minute pickup window to keep food safe.")

    with st.form("log"):
        c1, c2, c3 = st.columns(3)
        log_date = c1.date_input("Date", date.today())
        meal = c2.selectbox("Meal", C.MEALS)
        dishes = list(C.ITEMS[meal]) + (list(C.CURRY_OPTIONS) if meal in C.CURRY_MEALS else [])
        dish = c3.selectbox("Dish", dishes)
        c4, c5 = st.columns(2)
        cooked = c4.number_input("Cooked (kg)", 0.0, 500.0, 90.0, step=1.0)
        leftover = c5.number_input("Leftover, still fresh (kg)", 0.0, 500.0, 15.0, step=0.5)
        submitted = st.form_submit_button("Log & check surplus", type="primary")

    if submitted:
        entry = {"timestamp": datetime.now().isoformat(timespec="seconds"), "date": log_date.isoformat(),
                 "meal": meal, "dish": dish, "cooked_kg": cooked, "leftover_kg": leftover,
                 "alert_sent": False, "ngo": "", "status": "logged"}

        if leftover >= C.SURPLUS_ALERT_KG:
            ngos = core.rank_ngos(leftover)
            best = ngos.iloc[0]
            msg = core.alert_message(dish, meal, leftover, best["name"])
            ok, detail = core.send_telegram(msg, secret("TELEGRAM_BOT_TOKEN"), secret("TELEGRAM_CHAT_ID"))
            entry.update({"alert_sent": True, "ngo": best["name"],
                          "status": "alert sent" if ok else "alert simulated"})

            st.success(f"Surplus detected: **{leftover:.1f} kg** ≈ {leftover / C.KG_PER_MEAL:.0f} meals. "
                       f"Assigned to **{best['name']}** ({best['distance_km']:.1f} km away).")
            (st.toast if ok else st.warning)(detail)
            st.code(msg, language=None)

            map_df = pd.concat([
                pd.DataFrame([{"lat": C.CAMPUS_LAT, "lon": C.CAMPUS_LON, "who": "Campus", "size": 18}]),
                ngos.assign(who=ngos.name, size=[14] + [8] * (len(ngos) - 1))[["lat", "lon", "who", "size"]],
            ])
            if hasattr(px, "scatter_map"):  # plotly >= 5.24
                fig = px.scatter_map(map_df, lat="lat", lon="lon", hover_name="who", size="size",
                                     color="who", zoom=12.5, height=380, map_style="open-street-map")
            else:
                fig = px.scatter_mapbox(map_df, lat="lat", lon="lon", hover_name="who", size="size",
                                        color="who", zoom=12.5, height=380, mapbox_style="open-street-map")
            fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), showlegend=False)
            st.plotly_chart(fig, use_container_width=True)

            st.dataframe(ngos[["name", "distance_km", "capacity_kg", "contact"]].round(1),
                         hide_index=True, use_container_width=True)
        else:
            st.info(f"{leftover:.1f} kg logged. Below the {C.SURPLUS_ALERT_KG:.0f} kg alert threshold, "
                    "so it goes to the campus compost.")
            entry["status"] = "composted"

        core.append_waste_log(entry)

    log = core.read_waste_log()
    if len(log):
        st.markdown("### Today's log")
        st.dataframe(log.iloc[::-1], hide_index=True, use_container_width=True)


# ---------------- impact ----------------

elif page == "🏫 Food & Distribution Point":
    import distribution as DS

    college = st.text_input("This campus", st.session_state.get("college", C.COLLEGE_NAME))
    st.session_state["college"] = college
    st.title(f"🏫 {college} Food & Distribution Point")
    st.caption("Good leftover food is packed, labelled and checked here. Delivery partners collect from every partner "
               "college, combine loads at a transfer station and deliver to the nearest NGOs and old-age homes, "
               "inside the food-safety window.")

    if "batches" not in st.session_state:  # sample batches from partner colleges
        st.session_state["batches"] = [
            {"code": "CMR-01", "college": "CMR", "item": "Meals", "kg": 22.0, "cooked": datetime.now() - timedelta(minutes=50), "box": "insulated_hot_box", "status": "Packed"},
            {"code": "PEC-01", "college": "PEC", "item": "Biryani", "kg": 15.0, "cooked": datetime.now() - timedelta(minutes=35), "box": "insulated_hot_box", "status": "Packed"},
            {"code": "MGIT-01", "college": "MGIT", "item": "Roti", "kg": 9.0, "cooked": datetime.now() - timedelta(minutes=70), "box": "insulated_hot_box", "status": "Packed"},
        ]
        st.session_state["seq"] = 1
    batches = st.session_state["batches"]

    def as_batch(b):
        ago = (datetime.now() - b["cooked"]).total_seconds() / 60
        return DS.Batch(b["code"], b["college"], b["item"], b["kg"], ago, b["box"])

    with st.form("pack"):
        st.subheader("Pack a batch")
        c1, c2, c3 = st.columns(3)
        meal = c1.selectbox("Meal", C.MEALS, index=1)
        item = c2.selectbox("Item", list(C.ITEMS[meal]) + (list(C.CURRY_OPTIONS) if meal in C.CURRY_MEALS else []))
        kg = c3.number_input("Good food packed (kg)", 0.5, 200.0, 18.0, step=0.5)
        c4, c5 = st.columns(2)
        ago = c4.number_input("Cooked how long ago (minutes)", 0, 300, 40, step=5)
        box = c5.selectbox("Packed in", list(C.SAFE_MINUTES),
                           format_func=lambda k: f"{k.replace('_', ' ').capitalize()} (safe {C.SAFE_MINUTES[k] // 60} h)")
        checks = [st.checkbox(t) for t in ["Food is fresh and untouched (not plate leftovers)", "Containers sealed and labelled",
                                           "Kept hot or cool, away from the floor", "Smell and look checked by staff"]]
        if st.form_submit_button("Add to distribution shelf", type="primary"):
            if not all(checks):
                st.error("Tick every safety check before adding food to the shelf.")
            elif ago >= C.SAFE_MINUTES[box]:
                st.error("This food is past its safe time. Send it to compost.")
            else:
                st.session_state["seq"] += 1
                prefix = "".join(ch for ch in college.upper() if ch.isalnum())[:6] or "CAMPUS"
                code = f"{prefix}-{st.session_state['seq']:02d}"
                batches.append({"code": code, "college": "MGIT", "item": item, "kg": kg,
                                "cooked": datetime.now() - timedelta(minutes=ago), "box": box, "status": "Packed"})
                st.success(f"Labelled {code} and added to the shelf.")

    st.subheader("Ready for distribution")
    rows = []
    for b in batches:
        bt = as_batch(b)
        route, to = DS.route_for(bt)
        left = max(int(bt.minutes_left), 0)
        rows.append({"Label": b["code"], "College": DS._college(b["college"])["name"], "Food": b["item"], "kg": b["kg"],
                     "Safe for": f"{left // 60}h {left % 60:02d}m" if left else "expired",
                     "Route": {"station": "Via transfer station", "direct": "Direct", "compost": "Compost"}[route],
                     "To": to["name"] if to else "", "Status": b["status"]})
    table = pd.DataFrame(rows)
    ready = table[table.Route != "Compost"]
    k1, k2, k3 = st.columns(3)
    k1.metric("Ready across the network", f"{ready.kg.sum():.1f} kg")
    k2.metric("Meals", f"{ready.kg.sum() / C.KG_PER_MEAL:.0f}")
    k3.metric("Colleges with food waiting", ready.College.nunique())
    st.dataframe(table, hide_index=True, use_container_width=True)

    c1, c2 = st.columns(2)
    if c1.button("Plan tonight's pickup run", type="primary"):
        st.session_state["plan"] = DS.plan_run([as_batch(b) for b in batches if b["status"] == "Packed"])
    if c2.button("Advance statuses"):
        order = ["Packed", "Picked up", "At transfer station", "Delivered"]
        for b, r in zip(batches, rows):
            if r["Route"] != "Compost" and b["status"] != "Delivered":
                b["status"] = order[order.index(b["status"]) + 1]
        st.rerun()

    plan = st.session_state.get("plan")
    if plan:
        now = datetime.now()
        st.subheader(f"Pickup run: {plan['kg_via_station']} kg via the transfer station")
        st.write(f"Delivery partners collect from each college at the same time and reach **{C.TRANSFER_STATION['name']}** "
                 f"by **{(now + timedelta(minutes=plan['station_arrival_min'])):%I:%M %p}**. Then one van delivers:")
        st.dataframe(pd.DataFrame([{"Deliver to": d["to"], "kg": d["kg"], "Meals": round(d["kg"] / C.KG_PER_MEAL),
                                    "Arrives": f"{now + timedelta(minutes=d['eta_min']):%I:%M %p}"} for d in plan["deliveries"]]),
                     hide_index=True, use_container_width=True)
        if plan["direct"]:
            st.warning("Direct (not enough safe time for the station): " + ", ".join(f"{c} → {t}" for c, t in plan["direct"]))
        if plan["compost"]:
            st.info("Compost (too late to deliver safely): " + ", ".join(plan["compost"]))

    st.subheader("🚐 Live food delivery: beat the golden window")
    st.caption("The nearest free vehicle picks up at the food point and delivers to the nearest old-age home "
               "and orphanage before the food's safe time runs out.")
    mine = [b for b in batches if b["college"] == "MGIT" and b["status"] == "Packed"]
    if mine:
        pick = st.selectbox("Batch to deliver", [b["code"] for b in mine])
        if st.button("Request pickup"):
            b = next(x for x in mine if x["code"] == pick)
            trip = DS.dispatch_trip(as_batch(b))
            now = datetime.now()
            m1, m2, m3 = st.columns(3)
            m1.metric("Vehicle", trip["vehicle"])
            m2.metric("Trip time", f"{trip['total_min']} min")
            m3.metric("Golden window to spare", f"{trip['golden_window_margin_min']} min",
                      delta="on time" if trip["on_time"] else "too late", delta_color="normal" if trip["on_time"] else "inverse")
            st.dataframe(pd.DataFrame([{"Time": f"{now + timedelta(minutes=t):%I:%M %p}", "Step": txt} for t, txt in trip["timeline"]]),
                         hide_index=True, use_container_width=True)
            b["status"] = "Picked up"
            veh = next(v for v in C.DELIVERY_VEHICLES if v["id"] == trip["vehicle"])
            homes = [next(h for h in C.NEARBY_HOMES if h["name"] == d["to"]) for d in trip["drops"]]
            stops = [veh, DS._college("MGIT"), *homes]
            st.link_button("Open driver route in Google Maps ↗", DS.google_maps_link(stops))
            real = DS.road_route(stops)
            if real:
                st.success(f"Real road route on Hyderabad streets (OSRM): {real['km']:.1f} km, about {real['min']:.0f} min with city traffic.")
            vmap = pd.DataFrame([{"lat": v["lat"], "lon": v["lon"], "who": v["id"], "kind": "Vehicle"} for v in C.DELIVERY_VEHICLES] +
                                [{"lat": h["lat"], "lon": h["lon"], "who": h["name"], "kind": h["kind"]} for h in C.NEARBY_HOMES] +
                                [{"lat": DS._college("MGIT")["lat"], "lon": DS._college("MGIT")["lon"], "who": f"{college} Food Point", "kind": "Food point"}])
            fn = px.scatter_map if hasattr(px, "scatter_map") else px.scatter_mapbox
            style = {"map_style": "open-street-map"} if hasattr(px, "scatter_map") else {"mapbox_style": "open-street-map"}
            vf = fn(vmap, lat="lat", lon="lon", color="kind", hover_name="who", zoom=12, height=380, **style)
            vf.update_traces(marker={"size": 14})
            if real:
                lon, lat = zip(*real["coords"])
                tr = go.Scattermap if hasattr(go, "Scattermap") else go.Scattermapbox
                vf.add_trace(tr(lon=list(lon), lat=list(lat), mode="lines", line={"width": 5, "color": "#e0a800"}, name="Route"))
            vf.update_layout(margin=dict(l=0, r=0, t=0, b=0), legend_title="")
            st.plotly_chart(vf, use_container_width=True)
    else:
        st.info("Pack an MGIT batch above to request a pickup.")

    pts = ([{"lat": c["lat"], "lon": c["lon"], "who": c["name"], "kind": "College"} for c in C.PARTNER_COLLEGES] +
           [{"lat": C.TRANSFER_STATION["lat"], "lon": C.TRANSFER_STATION["lon"], "who": C.TRANSFER_STATION["name"], "kind": "Transfer station"}] +
           [{"lat": r["lat"], "lon": r["lon"], "who": r["name"], "kind": "NGO / home"} for r in C.RECIPIENTS])
    mp = pd.DataFrame(pts)
    if hasattr(px, "scatter_map"):
        fig = px.scatter_map(mp, lat="lat", lon="lon", color="kind", hover_name="who", zoom=10, height=420, map_style="open-street-map")
    else:
        fig = px.scatter_mapbox(mp, lat="lat", lon="lon", color="kind", hover_name="who", zoom=10, height=420, mapbox_style="open-street-map")
    fig.update_traces(marker={"size": 14})
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), legend_title="")
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Locations are approximate; the transfer station and recipients are samples to replace with registered agencies.")


elif page == "📊 Impact":
    st.title("📊 Impact dashboard")

    log = core.read_waste_log()
    donated = log[log.alert_sent.astype(str).str.lower() == "true"].leftover_kg.astype(float).sum() if len(log) else 0
    st.markdown("### Redistributed through ZeroPlate so far")
    impact_cards(donated, " (donated)")

    st.markdown("### Projected impact for one academic year")
    yearly = metrics["kg_saved_per_day"] * 300  # ~300 mess days a year
    impact_cards(yearly)
    st.caption(f"Based on {metrics['kg_saved_per_day']:.0f} kg/day saved in the held-out test "
               f"({metrics['test_period']}), × 300 mess days. "
               f"Conversions: {C.KG_PER_MEAL} kg/meal, ₹{C.COST_PER_KG_INR}/kg, {C.CO2E_PER_KG_FOOD} kg CO₂e/kg.")

    st.markdown("### Where the waste comes from")
    c1, c2 = st.columns(2)
    weekly = history.set_index("date").resample("W").agg({"wasted_kg": "sum", "cooked_kg": "sum"}).reset_index()
    weekly["waste_pct"] = 100 * weekly.wasted_kg / weekly.cooked_kg
    fig = px.line(weekly, x="date", y="waste_pct", markers=True, title="Share of food wasted each week (%)")
    fig.update_traces(line_color=RED)
    fig.update_layout(height=350, yaxis_title="% wasted", xaxis_title="")
    c1.plotly_chart(fig, use_container_width=True)

    by_dish = (history.groupby(["meal", "dish"]).wasted_kg.mean()
               .reset_index().sort_values("wasted_kg", ascending=True).tail(10))
    by_dish["item"] = by_dish.dish + " (" + by_dish.meal + ")"
    fig = px.bar(by_dish, x="wasted_kg", y="item", orientation="h",
                 title="Most wasted dishes (avg kg per serving)")
    fig.update_traces(marker_color=RED)
    fig.update_layout(height=350, yaxis_title="", xaxis_title="kg wasted")
    c2.plotly_chart(fig, use_container_width=True)

    worst = by_dish.iloc[-1]
    st.info(f"💡 Menu insight: **{worst.dish}** at {worst.meal.lower()} wastes about {worst.wasted_kg:.0f} kg "
            "every time it's served. Swap it for a more popular dish or serve it less often.")

    def label(r):
        if r.is_holiday: return "Holiday"
        if r.is_event: return "Event"
        if r.is_exam: return "Exam"
        if r.is_weekend: return "Weekend"
        return "Normal day"
    day_type = history.groupby("date").first().apply(label, axis=1).rename("day_type")
    daily = history.groupby("date").wasted_kg.sum().to_frame().join(day_type)
    fig = px.box(daily, x="day_type", y="wasted_kg", color="day_type",
                 category_orders={"day_type": ["Normal day", "Weekend", "Exam", "Event", "Holiday"]},
                 title="Daily waste by type of day (kg)")
    fig.update_layout(height=350, showlegend=False, xaxis_title="", yaxis_title="kg wasted per day")
    st.plotly_chart(fig, use_container_width=True)
