#!/usr/bin/env bash
# Build a city for the routing lab: OSM roads/buildings/POIs (Overpass) → SUMO net (same netconvert
# settings as the Tbilisi study) → dist/cities/<city>/{network.json,zones.json}.
# Usage: scripts/build_city.sh <city> <south,west,north,east> <python-with-pyproj-scipy>
set -euo pipefail
city=$1 bbox=$2 py=$3
here=$(cd "$(dirname "$0")/.." && pwd)
raw=$here/../runs/cities/$city          # git-ignored, regenerable
out=$here/dist/cities/$city
typemap=${TYP_FILE:?set TYP_FILE to the tbilisi.typ.xml path}
netconvert=$(dirname "$py")/netconvert
mkdir -p "$raw" "$out"
overpass() {
  for server in https://overpass-api.de/api/interpreter https://overpass.kumi.systems/api/interpreter https://overpass.private.coffee/api/interpreter; do
    curl -sS --fail -A "routing-lab/0.1" --max-time 600 --data-urlencode "data=$1" "$server" -o "$2.part" && mv "$2.part" "$2" && return 0
    echo "  $server failed, trying next" >&2; sleep 5
  done
  return 1
}

roads='^(motorway|motorway_link|trunk|trunk_link|primary|primary_link|secondary|secondary_link|tertiary|tertiary_link|unclassified|residential|living_street)$'
[ -s "$raw/roads.osm.xml" ] || overpass "[out:xml][timeout:300];(way[\"highway\"~\"$roads\"]($bbox););(._;>;);out body;" "$raw/roads.osm.xml"
[ -s "$raw/buildings.json" ] || overpass "[out:json][timeout:300];way[\"building\"]($bbox);out center tags;" "$raw/buildings.json"
[ -s "$raw/pois.json" ] || overpass "[out:json][timeout:300];(node[~\"^(amenity|shop|office)$\"~\".\"]($bbox);way[~\"^(amenity|shop|office)$\"~\".\"]($bbox););out center tags;" "$raw/pois.json"

"$netconvert" --osm-files "$raw/roads.osm.xml" -o "$raw/$city.net.xml" \
  --geometry.remove --ramps.guess --junctions.join --tls.guess-signals --tls.discard-simple --tls.join \
  --tls.default-type actuated --remove-edges.isolated --keep-edges.components 1 --roundabouts.guess \
  --no-turnarounds.except-deadend --osm.turn-lanes --edges.join --type-files "$typemap" \
  --default.lanewidth 3.2 --no-warnings > "$raw/netconvert.log" 2>&1

"$py" -I "$here/scripts/export_network.py" "$raw/$city.net.xml" "$out/network.json"
"$py" -I "$here/scripts/export_zones.py" "$raw/buildings.json" "$raw/pois.json" "$out"
