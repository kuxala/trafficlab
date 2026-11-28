"""experiment.json + model.json -> self-contained report.html. Wording rules live here, not in prompts.

An effect is called an improvement only when its 95% CI excludes zero AND it is larger than the A/A noise
floor. Everything else is "no detectable difference". Synthetic inputs put a banner on the page.
"""
from __future__ import annotations

from html import escape
from pathlib import Path

from trafficlab import io
from trafficlab.contracts import ArmSummary, CalibratedModel, ExperimentResult, Observations, Site

CSS = """body{font:15px/1.5 system-ui,sans-serif;max-width:1000px;margin:32px auto;padding:0 16px;color:#111}
table{border-collapse:collapse;width:100%;margin:12px 0}td,th{border:1px solid #ccc;padding:6px 8px;text-align:right}
th:first-child,td:first-child{text-align:left}.banner{background:#b00020;color:#fff;padding:12px;font-weight:700}
.tag{font-size:12px;padding:1px 6px;border:1px solid #888;border-radius:3px}.good{color:#0a6b2d}.bad{color:#b00020}.muted{color:#666}"""


def verdict(arm: ArmSummary, noise_floor_pct: float) -> str:
    delta = next((d for d in arm.vs_baseline if d.metric == "mean_delay_s"), None)
    if delta is None:
        return "reference"
    if arm.constraint_violations:
        return '<span class="bad">violates constraints</span>'
    detectable = (delta.ci95_high < 0 or delta.ci95_low > 0) and abs(delta.pct_of_baseline) > noise_floor_pct
    if not detectable:
        return "no detectable difference"
    return '<span class="good">lower simulated delay</span>' if delta.mean < 0 else '<span class="bad">higher simulated delay</span>'


def build(run_dir: Path) -> Path:
    site = io.load(run_dir, io.SITE, Site)
    obs = io.load(run_dir, io.OBSERVATIONS, Observations)
    model = io.load(run_dir, io.MODEL, CalibratedModel)
    exp = io.load(run_dir, io.EXPERIMENT, ExperimentResult)
    h = [f"<!doctype html><meta charset=utf-8><title>{escape(site.name)}</title><style>{CSS}</style>"]
    if obs.provenance.source == "synthetic":
        h.append('<div class="banner">SYNTHETIC INPUT - generated fixture, not a measurement of any real intersection. Not a result.</div>')
    h.append(f"<h1>{escape(site.name)}</h1><p class=muted>{escape(obs.provenance.generator)} - {obs.provenance.duration_s / 60:.0f} min observed "
             f"- signal plan <span class=tag>{site.signal.evidence}</span> - demand <span class=tag>{model.demand_evidence}</span></p>")

    h.append("<h2>1. Model fit</h2><table><tr><th>Window</th><th>GEH &lt; 5 (share of movements)</th><th>Queue RMSE (veh)</th>"
             "<th>Travel time observed (s)</th><th>simulated (s)</th><th>Seeds</th></tr>")
    for f in model.fit:
        fmt = lambda v: "n/a" if v is None else f"{v:.1f}"
        h.append(f"<tr><td>{f.window}</td><td>{f.geh_pass_share:.0%}</td><td>{fmt(f.queue_rmse_veh)}</td><td>{fmt(f.delay_obs_s)}</td>"
                 f"<td>{fmt(f.delay_sim_s)}</td><td>{f.n_seeds}</td></tr>")
    h.append("</table><p>Driver parameters: " + ", ".join(f"{k}={p.value:g} <span class=tag>{p.evidence}</span>" for k, p in model.driver.items()) + "</p>")

    h.append(f"<h2>2. Interventions (simulated)</h2><p>{len(exp.test_seeds)} held-out seeds per arm, paired with the baseline. "
             f"A/A noise floor: <b>{exp.noise_floor_pct:.1f}%</b> of baseline mean delay. Candidates searched: {exp.n_candidates_evaluated}.</p>")
    h.append("<table><tr><th>Scenario</th><th>Demand</th><th>Mean delay (s)</th><th>&Delta; vs baseline (95% CI)</th><th>p95 delay (s)</th>"
             "<th>Max queue (veh)</th><th>Unfinished</th><th>Worst arm / mean</th><th>Verdict</th></tr>")
    for arm in exp.arms:
        d = next((x for x in arm.vs_baseline if x.metric == "mean_delay_s"), None)
        delta = "-" if d is None else f"{d.pct_of_baseline:+.1f}% ({d.ci95_low:+.1f} to {d.ci95_high:+.1f} s)"
        m = arm.mean
        h.append(f"<tr><td>{escape(arm.scenario.label)}</td><td>x{arm.demand_scale:g}</td><td>{m['mean_delay_s']:.1f}</td><td>{delta}</td>"
                 f"<td>{m['p95_delay_s']:.0f}</td><td>{m['max_queue_veh']:.0f}</td><td>{m['unfinished_veh']:.0f}</td>"
                 f"<td>{m['fairness_max_over_mean']:.2f}</td><td>{verdict(arm, exp.noise_floor_pct)}</td></tr>")
    h.append("</table><h3>Signal plans</h3><table><tr><th>Scenario</th><th>Greens (s)</th><th>Cycle (s)</th><th>Constraint check</th></tr>")
    for arm in [a for a in exp.arms if a.demand_scale == 1.0]:
        plan = arm.scenario.signal or site.signal
        greens = ", ".join(f"{p.name} {p.green_s:g}" for p in plan.phases)
        h.append(f"<tr><td>{escape(arm.scenario.label)}</td><td>{greens}</td><td>{plan.cycle_s:g}</td>"
                 f"<td>{escape('; '.join(arm.constraint_violations)) or 'ok'}</td></tr>")
    h.append("</table><h2>3. Limitations</h2><ul>" + "".join(f"<li>{escape(x)}</li>" for x in exp.limitations) + "</ul>")
    out = Path(run_dir) / io.REPORT
    out.write_text("\n".join(h))
    return out
