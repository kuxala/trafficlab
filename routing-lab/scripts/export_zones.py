"""Build evening-peak demand zones for the browser sim from OSM buildings and POIs.

Evening rush: trips leave activity areas (offices, shops, schools, commercial buildings)
and head to residential areas. Weights are floor-area proxies (building levels), not counts.

Usage: python scripts/export_zones.py <buildings.json> <pois.json> [city_dir]
Reads <city_dir>/network.json and writes <city_dir>/zones.json (default city_dir: dist/).
"""
import json
import math
import pathlib
import sys
from collections import defaultdict

APP = pathlib.Path(__file__).resolve().parents[1]
CELL_KM = 0.9
MAX_DEST_ZONES = 200  # one routing tree per destination zone per strategy, so this bounds memory and CPU
RES_TYPES = {"yes", "apartments", "house", "residential", "detached", "semidetached_house", "terrace", "dormitory"}
ACT_BUILDINGS = {"retail", "commercial", "office", "school", "university", "college", "hospital", "kindergarten",
                 "industrial", "public", "hotel", "civic", "government", "warehouse"}
DEFAULT_LEVELS = {"apartments": 9, "yes": 2, "house": 2, "detached": 2, "residential": 5}
ENDPOINT_KINDS = {"highway.residential", "highway.tertiary", "highway.secondary", "highway.unclassified",
                  "highway.living_street", "highway.primary"}
LAT0 = 41.72
KM_PER_LON = 111.32 * math.cos(math.radians(LAT0))
KM_PER_LAT = 110.57


def cell_of(lon, lat):
    return int(lon * KM_PER_LON // CELL_KM), int(lat * KM_PER_LAT // CELL_KM)


def centre(cell):
    return [(cell[0] + 0.5) * CELL_KM / KM_PER_LON, (cell[1] + 0.5) * CELL_KM / KM_PER_LAT]


def levels(tags):
    try:
        return max(1.0, float(tags.get("building:levels", "").split(";")[0]))
    except ValueError:
        return DEFAULT_LEVELS.get(tags.get("building"), 2)


def main():
    if len(sys.argv) < 3:
        sys.exit("usage: export_zones.py <buildings.json> <pois.json> [city_dir]")
    city_dir = pathlib.Path(sys.argv[3]) if len(sys.argv) > 3 else APP / "dist"
    edges = json.loads((city_dir / "network.json").read_text())
    endpoints = defaultdict(list)
    for index, edge in enumerate(edges):
        if edge["kind"] not in ENDPOINT_KINDS or edge["length"] < 20:
            continue
        lon, lat = edge["coords"][len(edge["coords"]) // 2]
        endpoints[cell_of(lon, lat)].append(index)

    home = defaultdict(float)
    activity = defaultdict(float)
    for element in json.loads(pathlib.Path(sys.argv[1]).read_text())["elements"]:
        point = element.get("center")
        if not point:
            continue
        tags = element.get("tags", {})
        kind = tags.get("building")
        cell = cell_of(point["lon"], point["lat"])
        if kind in RES_TYPES:
            home[cell] += levels(tags)
            activity[cell] += 0.3 * levels(tags)
        elif kind in ACT_BUILDINGS:
            activity[cell] += 3.0 * levels(tags)
    for element in json.loads(pathlib.Path(sys.argv[2]).read_text())["elements"]:
        point = element.get("center") or element
        if "lat" in point:
            activity[cell_of(point["lon"], point["lat"])] += 1.0

    origins = [{"w": round(w, 1), "c": centre(c), "edges": endpoints[c]} for c, w in activity.items()
               if w > 0 and endpoints.get(c)]
    dest_cells = sorted((c for c in home if endpoints.get(c)), key=lambda c: -home[c])[:MAX_DEST_ZONES]
    kept = sum(home[c] for c in dest_cells) / sum(home[c] for c in home if endpoints.get(c))
    dests = [{"w": round(home[c], 1), "c": centre(c), "edges": endpoints[c]} for c in dest_cells]

    out = city_dir / "zones.json"
    out.write_text(json.dumps({"cell_km": CELL_KM, "origins": origins, "dests": dests}, separators=(",", ":")))
    print(f"{len(origins)} origin zones, {len(dests)} destination zones "
          f"({kept:.0%} of residential weight), {out.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
