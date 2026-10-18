import type { Scan, Stage, Status } from "../domain/type";
import './ScanList.css'

const STATUS_LABEL: Record<Status, string> = {
  UPLOADED: "Uploaded", QUEUED: "Queued", RUNNING: "Running",
  SUCCEEDED: "Done", FAILED: "Failed", CANCELLED: "Cancelled",
};
const STAGE_LABEL: Record<Stage, string> = {
  PREPROCESS: "Preprocessing", DETECT: "Detecting", SEGMENT: "Segmenting",
  CLASSIFY: "Classifying", EXPLAIN: "Explaining",
};

const formatSize = (b: number) =>
  b >= 1e6 ? `${(b / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1e3))} KB`;

type Props = {
  scans: Scan[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  onCancel: (id: string) => void;
  onRetry: (id: string) => void;
  onRemove: (id: string) => void;
};

export default function ScanList({ scans, selectedId, onSelect, onCancel, onRetry, onRemove }: Props) {
  if (scans.length === 0) {
    return <p className="muted">No scans yet. Drop a file above to start an analysis.</p>;
  }

  return (
    <ul className="scan-list">
      {scans.map((s) => {
        const active = s.status === "QUEUED" || s.status === "RUNNING";
        return (
          <li key={s.id} className={s.id === selectedId ? "selected" : ""}>
            <button className="scan-main" onClick={() => onSelect(s.id)}>
              <span className="scan-name">
                <strong>{s.filename}</strong>
                <span className="muted">{s.format} | {formatSize(s.size_bytes)}</span>
              </span>
              <span className={`pill ${s.status}`}>{STATUS_LABEL[s.status]}</span>
            </button>

            {active && (
              <div className="scan-progress">
                <div className="bar"><div style={{ width: `${s.progress}%` }} /></div>
                <span className="muted">
                  {s.status === "QUEUED" ? "Waiting for a worker" : `${s.stage ? STAGE_LABEL[s.stage] : ""} ${s.progress}%`}
                </span>
              </div>
            )}
            {s.error && <p className="scan-error">{s.error.message}</p>}

            <div className="scan-actions">
              {active && <button onClick={() => onCancel(s.id)}>Cancel</button>}
              {(s.status === "FAILED" || s.status === "CANCELLED") && <button onClick={() => onRetry(s.id)}>Retry</button>}
              <button onClick={() => onRemove(s.id)}>Remove</button>
            </div>
          </li>
        );
      })}
    </ul>
  );
}