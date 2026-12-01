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
