"""
Food & Distribution Point: route packed surplus from partner colleges to NGOs and
old-age homes through a transfer station, inside the food-safety window.

    from distribution import Batch, plan_run
    plan = plan_run([Batch("MGIT-01", "MGIT", "Meals", 18, minutes_since_cooked=40)])
"""
from dataclasses import dataclass

import config as C
from core import haversine_km

SPEED_KMH, HANDLE_MIN, ROAD_FACTOR = 22, 10, 1.3


@dataclass
class Batch:
    code: str
    college: str
    item: str
    kg: float
    minutes_since_cooked: float
    packed_in: str = "insulated_hot_box"

    @property
    def minutes_left(self):
        return C.SAFE_MINUTES[self.packed_in] - self.minutes_since_cooked


def _college(cid):
    return next(c for c in C.PARTNER_COLLEGES if c["id"] == cid)


def travel_min(a, b):
    return haversine_km(a["lat"], a["lon"], b["lat"], b["lon"]) * ROAD_FACTOR / SPEED_KMH * 60


def route_for(batch):
    """'station', 'direct' or 'compost' for one batch, with the reason."""
    c, hub, left = _college(batch.college), C.TRANSFER_STATION, batch.minutes_left
    if left <= 0:
        return "compost", None
    home_hub = min(C.RECIPIENTS, key=lambda h: travel_min(hub, h))
    via = travel_min(c, hub) + travel_min(hub, home_hub) + 3 * HANDLE_MIN
    if via + 15 <= left:
        return "station", home_hub
    near = min(C.RECIPIENTS, key=lambda h: travel_min(c, h))
    if travel_min(c, near) + HANDLE_MIN + 10 <= left:
        return "direct", near
    return "compost", None


def plan_run(batches):
    """Parallel pickups (one partner per college) to the station, then one van delivers.
    Batches that would arrive after their safe time are moved to direct delivery."""
    hub = C.TRANSFER_STATION
    via = [b for b in batches if route_for(b)[0] == "station"]
    while True:
        colleges = {b.college for b in via}
        arrive = max((travel_min(_college(c), hub) + HANDLE_MIN for c in colleges), default=0) + HANDLE_MIN
        load, t, cur, drops = sum(b.kg for b in via), arrive, hub, []
        for h in sorted(C.RECIPIENTS, key=lambda h: travel_min(hub, h)):
            if load <= 0.05:
                break
            give = min(h["capacity_kg"], load)
            t += travel_min(cur, h) + HANDLE_MIN
            drops.append({"to": h["name"], "kg": round(give, 1), "eta_min": round(t)})
            load, cur = load - give, h
        last = drops[-1]["eta_min"] if drops else 0
        late = [b for b in via if b.minutes_left < last + 10]
        if not late:
            break
        via = [b for b in via if b not in late]
    direct = [(b.code, route_for(b)[1]["name"]) for b in batches if b not in via and route_for(b)[0] != "compost"]
    compost = [b.code for b in batches if route_for(b)[0] == "compost"]
    return {"station_arrival_min": round(arrive), "deliveries": drops, "direct": direct, "compost": compost,
            "kg_via_station": round(sum(b.kg for b in via), 1)}


if __name__ == "__main__":
    demo = [Batch("CMR-01", "CMR", "Meals", 22, 50), Batch("PEC-01", "PEC", "Biryani", 15, 35),
            Batch("MGIT-01", "MGIT", "Roti", 9, 70), Batch("MGIT-02", "MGIT", "Meals", 18, 200)]
    print(C.DISTRIBUTION_POINT)
    for k, v in plan_run(demo).items():
        print(f"  {k}: {v}")


# ---------- live food delivery: golden-window dispatch ----------
DELIVERY_SPEED_KMH, LOAD_MIN, DROP_MIN = 20, 8, 6


def _mins(a, b, speed=DELIVERY_SPEED_KMH):
    return haversine_km(a["lat"], a["lon"], b["lat"], b["lon"]) * ROAD_FACTOR / speed * 60


def dispatch_trip(batch, point=None):
    """Route optimisation: try every free vehicle and both visiting orders
    (food point -> nearest old-age home / nearest orphanage) and keep the fastest.

    Returns the chosen plan with a timeline in minutes from the request, the golden-window
    margin, and the "usual" plan (nearest vehicle as the crow flies, old-age home first)
    for comparison. The web platform does the same on a road graph with traffic.
    """
    point = point or next(c for c in C.PARTNER_COLLEGES if c["id"] == batch.college)
    free = [v for v in C.DELIVERY_VEHICLES if not v["busy"]]
    fits = [v for v in free if v["capacity_kg"] >= batch.kg] or free

    def nearest(kind):
        return min((h for h in C.NEARBY_HOMES if h["kind"] == kind), key=lambda h: _mins(point, h))
    homes = [nearest("Old-age home"), nearest("Orphanage")]

    def plan(v, order):
        legs = [_mins(v, point), _mins(point, order[0]), _mins(order[0], order[1])]
        return {"vehicle": v, "order": order, "total": sum(legs) + LOAD_MIN + 2 * DROP_MIN, "legs": legs}
    options = sorted((plan(v, o) for v in fits for o in (homes, homes[::-1])), key=lambda p: p["total"])
    best = options[0]
    crow = min(fits, key=lambda v: haversine_km(v["lat"], v["lon"], point["lat"], point["lon"]))
    usual = plan(crow, homes)  # old-age home first

    first = min(best["order"][0]["capacity_kg"], round(batch.kg / 2, 1))
    drops = [{"to": best["order"][0]["name"], "kg": first}, {"to": best["order"][1]["name"], "kg": round(batch.kg - first, 1)}]
    v, L = best["vehicle"], best["legs"]
    t, timeline = 0.0, [(0, f"{v['id']} ({v['type']}) assigned: fastest of {len(options)} options")]
    t += L[0]; timeline.append((round(t), "Arrived at the food point"))
    t += LOAD_MIN; timeline.append((round(t), f"Loaded {batch.kg} kg ({batch.code})"))
    for leg, d in zip(L[1:], drops):
        t += leg + DROP_MIN
        timeline.append((round(t), f"Delivered {d['kg']} kg to {d['to']}"))
    margin = batch.minutes_left - t
    return {"vehicle": v["id"], "drops": drops, "timeline": timeline, "total_min": round(t),
            "golden_window_margin_min": round(margin), "on_time": margin >= 0,
            "options_tried": len(options), "usual_plan_min": round(usual["total"]),
            "minutes_saved": round(usual["total"] - best["total"])}


# ---------- real roads (OSRM, free, no key) and Google Maps hand-off ----------
TRAFFIC_FACTOR = {"normal": 1.5, "peak": 2.3}  # OSRM gives free-flow car times; city traffic multiplier (assumption)


def road_route(stops, peak=False):
    """Real driving route through the stops on Hyderabad's roads via the public OSRM server.
    stops: list of dicts with lat/lon. Returns {"coords": [[lon, lat], ...], "km", "min"} or None when offline."""
    import json
    import urllib.request
    coords = ";".join(f"{s['lon']},{s['lat']}" for s in stops)
    url = f"https://router.project-osrm.org/route/v1/driving/{coords}?overview=full&geometries=geojson"
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            j = json.loads(r.read())
        rt = j["routes"][0]
        f = TRAFFIC_FACTOR["peak" if peak else "normal"]
        return {"coords": rt["geometry"]["coordinates"], "km": rt["distance"] / 1000, "min": rt["duration"] / 60 * f}
    except Exception:
        return None


def google_maps_link(stops):
    """Turn-by-turn navigation for the driver in Google Maps (no API key needed)."""
    o, d, mid = stops[0], stops[-1], stops[1:-1]
    way = "|".join(f"{s['lat']},{s['lon']}" for s in mid)
    return (f"https://www.google.com/maps/dir/?api=1&origin={o['lat']},{o['lon']}&destination={d['lat']},{d['lon']}"
            f"{'&waypoints=' + way if way else ''}&travelmode=driving")
