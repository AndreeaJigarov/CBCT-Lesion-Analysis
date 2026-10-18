import { useState } from "react";
import FileDrop from "./components/FileDrop";
import ScanList from "./components/ScanList";
import type { ApiError, Scan, UploadResponse } from "./domain/type";
import "./App.css";

export default function App() {
  const { scans, connected, upload, cancel, retry, remove } = useScans();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [messages, setMessages] = useState<string[]>([]);

  const selected = scans.find((s: Scan) => s.id === selectedId) ?? null;
  const report = (e: unknown) => setMessages([(e as ApiError).message ?? "Something went wrong."]);

  async function handleFiles(files: File[]) {
    setMessages([]);
    try {
      const res: UploadResponse = await upload(files);
      setMessages(res.rejected.map((r) => `${r.filename} was not uploaded: ${r.message}`));
      if (res.accepted[0]) setSelectedId(res.accepted[0].id);
    } catch (e) {
      report(e);
    }
  }

  return (
    <div className="screen">

      <aside className="sidebar">
        <header>
          <h1>CBCT lesion analysis</h1>
          <span className={`conn ${connected ? "on" : "off"}`}>{connected ? "Live" : "Reconnecting…"}</span>
        </header>

        <FileDrop onFiles={handleFiles} />
        {messages.map((m, i) => <p key={i} className="notice">{m}</p>)}

        <ScanList
          scans={scans}
          selectedId={selectedId}
          onSelect={setSelectedId}
          onCancel={(id) => cancel(id).catch(report)}
          onRetry={(id) => retry(id).catch(report)}
          onRemove={(id) => remove(id).then(() => selectedId === id && setSelectedId(null)).catch(report)}
        />
      </aside>
    </div>
  );
}

function useScans(): { scans: any; connected: any; upload: any; cancel: any; retry: any; remove: any; } {
  throw new Error("Function not implemented.");
}
