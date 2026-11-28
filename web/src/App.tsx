import type { ReactNode } from "react";
import { Interventions } from "./components/Interventions";
import { Measurements } from "./components/Measurements";
import { Twin } from "./components/Twin";
import { RUN, runUrl, useFileExists, useRunFile } from "./data";
import type { Animation, ExperimentResult, Observations, Site } from "./types";

interface SectionProps {
  step: number;
  title: string;
  note: string;
  children: ReactNode;
}

const FOOTAGE = "annotated.mp4";

function Section({ step, title, note, children }: SectionProps) {
  return (
    <section>
      <header>
        <span className="step">{step}</span>
        <h2>{title}</h2>
        <span className="muted">{note}</span>
      </header>
      {children}
    </section>
  );
}

export function App() {
  const site = useRunFile<Site>("site.json");
  const observations = useRunFile<Observations>("observations.json");
  const experiment = useRunFile<ExperimentResult>("experiment.json");
  const baseline = useRunFile<Animation>("animation.baseline.json");
  const proposed = useRunFile<Animation>("animation.searched.json");
  const hasFootage = useFileExists(FOOTAGE);

  if (site.status === "loading" || observations.status === "loading") return <p className="page muted">Loading run “{RUN}”…</p>;
  if (site.status === "missing" || observations.status === "missing") {
    return (
      <p className="page">
        Run “{RUN}” has no site.json / observations.json in <code>results/</code> or <code>runs/</code>. Try <code>make demo</code>, then{" "}
        <code>?run=demo</code>.
      </p>
    );
  }
  const provenance = observations.data.provenance;

  return (
    <div className="page viz-root">
      {provenance.source === "synthetic" && (
        <div className="banner" role="alert">
          ⚠ Synthetic input. Generated fixture, not a measurement of any real intersection. Nothing on this page is a result.
        </div>
      )}
      <h1>{site.data.name}</h1>
      <p className="muted">
        run <code>{RUN}</code> · {provenance.generator} · {Math.round(provenance.duration_s / 60)} min observed · signal plan{" "}
        <span className="tag">{site.data.signal.evidence}</span>
      </p>

      <Section step={1} title="Footage" note="what the camera saw">
        {hasFootage ? (
          <video src={runUrl(FOOTAGE)} controls muted loop />
        ) : (
          <p className="empty">
            No <code>{FOOTAGE}</code> in this run{provenance.source === "synthetic" ? " (synthetic runs have no footage)" : ""}.
          </p>
        )}
        {provenance.note && <p className="muted">{provenance.note}</p>}
      </Section>

      <Section step={2} title="Measurements" note={`extracted from ${provenance.source === "synthetic" ? "the fixture" : "the video"}`}>
        <Measurements site={site.data} observations={observations.data} />
      </Section>

      <Section step={3} title="Digital twin" note="microscopic simulation of the same demand">
        {baseline.status === "ready" && proposed.status === "ready" ? (
          <Twin baseline={baseline.data} proposed={proposed.data} />
        ) : (
          <p className="empty">{baseline.status === "loading" || proposed.status === "loading" ? "Loading animation…" : "No animation files. Run: trafficlab animate"}</p>
        )}
      </Section>

      <Section step={4} title="Interventions" note="simulated effect with uncertainty">
        {experiment.status === "ready" ? (
          <>
            <Interventions site={site.data} experiment={experiment.data} />
            <h3>Limitations</h3>
            <ul className="muted">
              {experiment.data.limitations.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          </>
        ) : (
          <p className="empty">{experiment.status === "loading" ? "Loading…" : "No experiment.json. Run: trafficlab optimize"}</p>
        )}
      </Section>
    </div>
  );
}
