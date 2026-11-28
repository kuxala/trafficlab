"""Site (+ Scenario) -> SUMO network, signal program and route file.

The network is generated from the contract, never hand-edited, so every lane or signal intervention is a
reproducible parameter change. Microscopic SUMO only: the previous Tbilisi study showed the mesoscopic
model cannot represent signal dynamics faithfully.
"""
from __future__ import annotations

import math
import os
import subprocess
from pathlib import Path

import sumo
import sumolib

from trafficlab.contracts import CalibratedModel, Lane, Phase, Scenario, SignalPlan, Site

TLS_ID = "C"
NETCONVERT = os.path.join(sumo.SUMO_HOME, "bin", "netconvert")
VTYPE_SHAPE = {  # length m, maxSpeed m/s, SUMO vClass
    "car": (4.5, 50.0, "passenger"),
    "bus": (12.0, 25.0, "bus"),
    "truck": (9.0, 25.0, "truck"),
    "motorcycle": (2.2, 50.0, "motorcycle"),
}


def effective(site: Site, scenario: Scenario) -> tuple[dict[str, list[Lane]], SignalPlan]:
    """Lane layout and signal plan after applying the scenario."""
    if scenario.banned_movements:
        raise NotImplementedError(
            "Turn bans need an explicit demand-reassignment rule (where do the banned drivers go?). "
            "Dropping their demand would fake an improvement. Owner: WS3."
        )
    lanes = {a.id: scenario.lanes_in.get(a.id, a.lanes_in) for a in site.arms}
    return lanes, scenario.signal or site.signal


def _to_lane(turn: str, lane: int, n_in: int, n_out: int) -> int:
    if turn == "left":
        return max(0, n_out - 1 - (n_in - 1 - lane))
    return min(lane, n_out - 1)


def build_network(site: Site, scenario: Scenario, out_dir: Path) -> tuple[Path, Path]:
    """Returns (net.xml, tls.add.xml)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    lanes, plan = effective(site, scenario)
    nodes = [f'<node id="{TLS_ID}" x="0" y="0" type="traffic_light" tl="{TLS_ID}"/>']
    edges, conns = [], []
    for arm in site.arms:
        b = math.radians(arm.bearing_deg)
        x, y = arm.length_m * math.sin(b), arm.length_m * math.cos(b)
        speed = arm.speed_limit_kmh / 3.6
        nodes.append(f'<node id="{arm.id}_end" x="{x:.2f}" y="{y:.2f}" type="dead_end"/>')
        if lanes[arm.id]:  # one-way arms have only an in-edge or only an out-edge
            edges.append(f'<edge id="{arm.id}_in" from="{arm.id}_end" to="{TLS_ID}" numLanes="{len(lanes[arm.id])}" speed="{speed:.2f}" priority="1"/>')
        if arm.lanes_out:
            edges.append(f'<edge id="{arm.id}_out" from="{TLS_ID}" to="{arm.id}_end" numLanes="{arm.lanes_out}" speed="{speed:.2f}" priority="1"/>')
        for lane in lanes[arm.id]:
            for mid in lane.movements:
                m = site.movement(mid)
                to_lane = _to_lane(m.turn, lane.index, len(lanes[arm.id]), site.arm(m.to_arm).lanes_out)
                conns.append(f'<connection from="{arm.id}_in" to="{m.to_arm}_out" fromLane="{lane.index}" toLane="{to_lane}"/>')
    files = {"nod": ("nodes", nodes), "edg": ("edges", edges), "con": ("connections", conns)}
    for ext, (tag, rows) in files.items():
        (out_dir / f"site.{ext}.xml").write_text(f"<{tag}>\n" + "\n".join(rows) + f"\n</{tag}>\n")
    net_path = out_dir / "site.net.xml"
    proc = subprocess.run(
        [NETCONVERT, "-n", out_dir / "site.nod.xml", "-e", out_dir / "site.edg.xml", "-x", out_dir / "site.con.xml",
         "-o", net_path, "--no-turnarounds", "true", "--tls.default-type", "static", "--junctions.corner-detail", "5"],
        capture_output=True, text=True, check=False,
    )
    (out_dir / "netconvert.log").write_text(proc.stdout + proc.stderr)
    if proc.returncode != 0 or not net_path.exists():
        raise RuntimeError(f"netconvert failed, see {out_dir / 'netconvert.log'}")
    tls_path = out_dir / "tls.add.xml"
    tls_path.write_text(_tls_program(site, plan, net_path))
    return net_path, tls_path


def _link_movements(net_path: Path) -> dict[int, str]:
    net = sumolib.net.readNet(str(net_path), withPrograms=False)
    links = {}
    for in_lane, out_lane, index in net.getTLS(TLS_ID).getConnections():
        from_arm = in_lane.getEdge().getID().removesuffix("_in")
        to_arm = out_lane.getEdge().getID().removesuffix("_out")
        links[index] = f"{from_arm}_{to_arm}"
    return links


def _green_char(site: Site, phase: Phase, movement_id: str) -> str:
    """'G' = protected, 'g' = permissive (must yield to a conflicting stream that is green in the same phase)."""
    m = site.movement(movement_id)
    others = [site.movement(o) for o in phase.green if site.movement(o).from_arm != m.from_arm]
    if m.turn == "left" and any(o.turn == "through" for o in others):
        return "g"
    if m.turn == "right" and any(o.turn == "through" and o.to_arm == m.to_arm for o in others):
        return "g"
    return "G"


def _tls_program(site: Site, plan: SignalPlan, net_path: Path) -> str:
    links = _link_movements(net_path)
    n = max(links) + 1
    rows = []
    for i, phase in enumerate(plan.phases):
        nxt = plan.phases[(i + 1) % len(plan.phases)]
        green = ["r"] * n
        for index, mid in links.items():
            if mid in phase.green:
                green[index] = _green_char(site, phase, mid)
        keep = {index for index, mid in links.items() if mid in phase.green and mid in nxt.green and len(plan.phases) > 1}
        yellow = [c if i_ in keep else ("y" if c in "Gg" else "r") for i_, c in enumerate(green)]
        red = [c if i_ in keep else "r" for i_, c in enumerate(green)]
        rows.append(f'<phase duration="{phase.green_s:g}" state="{"".join(green)}" name="{phase.name}"/>')
        if phase.yellow_s > 0:
            rows.append(f'<phase duration="{phase.yellow_s:g}" state="{"".join(yellow)}"/>')
        if phase.all_red_s > 0:
            rows.append(f'<phase duration="{phase.all_red_s:g}" state="{"".join(red)}"/>')
    body = "\n".join("    " + r for r in rows)
    return f'<additional>\n  <tlLogic id="{TLS_ID}" type="static" programID="site" offset="0">\n{body}\n  </tlLogic>\n</additional>\n'


def write_routes(site: Site, model: CalibratedModel, demand_scale: float, out_path: Path) -> Path:
    """Poisson arrivals per movement / class / interval. Vehicle id = '<movement>__<class>__<t0>.<n>'."""
    d = {k: p.value for k, p in model.driver.items()}
    rows = []
    for vclass, (length, vmax, sumo_class) in VTYPE_SHAPE.items():
        rows.append(
            f'<vType id="{vclass}" vClass="{sumo_class}" length="{length}" maxSpeed="{vmax}" accel="{d["accel"]}" '
            f'decel="{d["decel"]}" tau="{d["tau"]}" minGap="{d["minGap"]}" sigma="{d["sigma"]}" speedDev="{d["speedDev"]}"/>'
        )
    for row in sorted(model.demand, key=lambda r: (r.t0_s, r.movement, r.vclass)):
        rate = row.veh_per_h * demand_scale / 3600
        if rate <= 0:
            continue
        m = site.movement(row.movement)
        rows.append(
            f'<flow id="{row.movement}__{row.vclass}__{row.t0_s:g}" type="{row.vclass}" begin="{row.t0_s:g}" end="{row.t1_s:g}" '
            f'from="{m.from_arm}_in" to="{m.to_arm}_out" period="exp({rate:.6f})" departLane="best" departSpeed="max"/>'
        )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("<routes>\n" + "\n".join("  " + r for r in rows) + "\n</routes>\n")
    return out_path


def lane_geometry(net_path: Path) -> list[dict]:
    """Lane polylines for the web viewer."""
    net = sumolib.net.readNet(str(net_path), withInternal=True)
    return [
        {"id": lane.getID(), "width": lane.getWidth(), "internal": edge.getFunction() == "internal",
         "shape": [[round(x, 2), round(y, 2)] for x, y in lane.getShape()]}
        for edge in net.getEdges(withInternal=True) for lane in edge.getLanes()
    ]
