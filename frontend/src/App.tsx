import { useState } from "react";
import FileDrop from "./components/FileDrop";
import ScanList from "./components/ScanList";
import ScanViewer from "./components/ScanViewer";
import type { ApiError, Scan, UploadResponse } from "./domain/type";
import { useScans } from "./hooks/useScans";
import "./App.css";

const scrollToViewer = () => window.scrollTo({ top: 0, behavior: "smooth" });

export default function App() {
  const { scans, connected, upload, cancel, retry, remove } = useScans();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [messages, setMessages] = useState<string[]>([]);

  const selected = scans.find((s: Scan) => s.id === selectedId) ?? null;
  const report = (e: unknown) => setMessages([(e as ApiError).message ?? "Something went wrong."]);

  function select(id: string) {
    setSelectedId(id);
    scrollToViewer(); // the list is below the viewer, so bring the viewer back into view
  }

  async function handleFiles(files: File[]) {
    setMessages([]);
    try {
      const res: UploadResponse = await upload(files);
      setMessages(res.rejected.map((r) => `${r.filename} was not uploaded: ${r.message}`));
      if (res.accepted[0]) select(res.accepted[0].id);
    } catch (e) {
      report(e);
    }
  }

  return (
    <div className="app">
      <header className="topbar">
        <h1>CBCT lesion analysis</h1>
        <div className="topbar-right">
          <a className="topbar-link" href="#library">Scans ({scans.length}) ↓</a>
          <span className={`conn ${connected ? "on" : "off"}`}>{connected ? "Live" : "Reconnecting…"}</span>
        </div>
      </header>

      <section className="viewer-section">
        <ScanViewer scan={selected} />
      </section>

      <section id="library" className="library">
        <div className="library-head">
          <h2>Scans</h2>
          <span className="muted">{scans.length} total</span>
        </div>

        <FileDrop onFiles={handleFiles} />
        {messages.map((m, i) => <p key={i} className="notice">{m}</p>)}

        <ScanList
          scans={scans}
          selectedId={selectedId}
          onSelect={select}
          onCancel={(id) => cancel(id).catch(report)}
          onRetry={(id) => retry(id).catch(report)}
          onRemove={(id) => remove(id).then(() => selectedId === id && setSelectedId(null)).catch(report)}
        />
      </section>
    </div>
  );
}