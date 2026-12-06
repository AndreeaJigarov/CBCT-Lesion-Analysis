import { useState } from "react";
import type { Label, Result } from "../domain/type";
import "./ResultPanel.css";

const NAMES: Record<Label, string> = {
  AME: "Ameloblastoma",
  KCOT: "Keratocystic odontogenic tumour",
  DC: "Dentigerous cyst",
  RC: "Radicular cyst",
};

const pct = (p: number) => `${(p * 100).toFixed(1)}%`;
const volume = (mm3: number) => (mm3 >= 1000 ? `${(mm3 / 1000).toFixed(1)} cm³` : `${Math.round(mm3)} mm³`);

export default function ResultPanel({ result }: { result: Result }) {
  const [open, setOpen] = useState(true);
  const { label, probabilities } = result.classification;
  const probs = (Object.entries(probabilities) as [Label, number][]).sort((a, b) => b[1] - a[1]);

  if (!open) {
    return <button className="result-toggle" onClick={() => setOpen(true)}>Show result</button>;
  }

  return (
    <aside className="result-panel">
      <div className="result-head">
        <span className="muted">Most likely lesion type</span>
        <button className="result-close" onClick={() => setOpen(false)} aria-label="Hide result">×</button>
      </div>
      <div className="result-label">
        {NAMES[label] ?? label} <span className="result-code">{label}</span>
      </div>
      <div className="result-main-prob">{pct(probabilities[label])} probability</div>

      <ul className="result-probs">
        {probs.map(([c, p]) => (
          <li key={c} className={c === label ? "top" : ""}>
            <span className="result-class">{c}</span>
            <span className="result-bar"><span style={{ width: pct(p) }} /></span>
            <span className="result-value">{pct(p)}</span>
          </li>
        ))}
      </ul>

      {result.lesions.length > 0 && (
        <>
          <div className="muted result-subtitle">Lesions found (red on the scan)</div>
          <ul className="result-lesions">
            {result.lesions.map((l) => (
              <li key={l.id}>
                #{l.id}: {volume(l.volume_mm3)}, confidence {pct(l.score)}
                {l.id === 1 && result.lesions.length > 1 && <span className="muted"> (classified)</span>}
              </li>
            ))}
          </ul>
        </>
      )}

      <p className="result-note">Decision support only: the diagnosis stays with the physician.</p>
    </aside>
  );
}