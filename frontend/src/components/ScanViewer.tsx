import { useEffect, useRef, useState } from "react";
import { Niivue } from "@niivue/niivue";
import { fileUrl, getResult, resolveUrl } from "../api/client";
import type { Result, Scan } from "../domain/type";
import ResultPanel from "./ResultPanel";
import "./ScanViewer.css";

type VolumeSpec = { url: string; name: string; colormap?: string; opacity?: number };

const MODES = [
  ["Multiplanar", "sliceTypeMultiplanar"],
  ["Axial", "sliceTypeAxial"],
  ["Coronal", "sliceTypeCoronal"],
  ["Sagittal", "sliceTypeSagittal"],
  ["3D", "sliceTypeRender"],
] as const;
type ModeKey = (typeof MODES)[number][1];

export default function ScanViewer({ scan }: { scan: Scan | null }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const nvRef = useRef<Niivue | null>(null);
  const [ready, setReady] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [mode, setModeState] = useState<ModeKey>("sliceTypeMultiplanar");
  const [result, setResult] = useState<Result | null>(null);

  const scanId = scan?.id;
  const filename = scan?.filename;
  const done = scan?.status === "SUCCEEDED";

  // 1. Create the viewer once.
  useEffect(() => {
    if (nvRef.current || !canvasRef.current) return; // guard against React StrictMode double-run
    const nv = new Niivue({ backColor: [0, 0, 0, 1] });
    nvRef.current = nv;
    (async () => {
      await nv.attachToCanvas(canvasRef.current!);
      nv.setSliceType(nv.sliceTypeMultiplanar);
      setReady(true);
    })();
  }, []);

  // 2. Load the original volume (plus the mask and the result once the scan is done).
  useEffect(() => {
    const nv = nvRef.current;
    if (!ready || !nv || !scanId || !filename) return;
    let cancelled = false;

    (async () => {
      setLoading(true);
      setError(null);
      setResult(null);
      try {
        const volumes: VolumeSpec[] = [{ url: fileUrl(scanId), name: filename }]; // name gives NiiVue the extension
        if (done) {
          const result = await getResult(scanId);
          if (!cancelled) setResult(result);
          if (result.artifacts.mask_url) {
            volumes.push({ url: resolveUrl(result.artifacts.mask_url), name: "mask.nii.gz", colormap: "red", opacity: 0.5 });
          }
        }
        if (cancelled) return;
        await nv.loadVolumes(volumes);
      } catch {
        if (!cancelled) setError("Could not load this volume. Check that the server has the file.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();

    return () => { cancelled = true; };
  }, [ready, scanId, filename, done]);

  const setMode = (key: ModeKey) => {
    const nv = nvRef.current;
    if (!nv) return;
    nv.setSliceType(nv[key]);
    setModeState(key);
  };

  return (
    <div className="viewer">
      <div className="viewer-toolbar">
        {MODES.map(([label, key]) => (
          <button key={key} className={key === mode ? "active" : ""} onClick={() => setMode(key)} disabled={!scan}>
            {label}
          </button>
        ))}
        {scan && <span className="viewer-title">{scan.filename}</span>}
      </div>

      <div className="viewer-stage">
        <canvas ref={canvasRef} />
        {!scan && <div className="viewer-overlay">Select a scan to view it. Scroll down to upload or pick one.</div>}
        {scan && loading && <div className="viewer-overlay translucent">Loading volume…</div>}
        {scan && error && <div className="viewer-overlay">{error}</div>}
        {scan && result && !loading && !error && <ResultPanel key={scan.id} result={result} />}
      </div>
    </div>
  );
}