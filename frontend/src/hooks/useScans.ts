import { useCallback, useEffect, useMemo, useReducer, useRef, useState } from "react";
import { Client } from "@stomp/stompjs";
import { cancelScan, deleteScan, getScan, listScans, retryScan, uploadFiles } from "../api/client";
import type { Scan, ScanEvent, UploadResponse } from "../domain/type";

const STOMP_URL = import.meta.env.VITE_STOMP_URL ?? "ws://localhost:8000/ws";

type State = Record<string, Scan>;
type Action =
  | { type: "upsert"; scans: Scan[] }
  | { type: "remove"; id: string }
  | { type: "event"; event: ScanEvent };

const isOlder = (a: string, b: string) => Date.parse(a) < Date.parse(b);

// Merge one STOMP event into the scan it belongs to.
function applyEvent(scan: Scan, ev: ScanEvent): Scan {
  const base = { ...scan, status: ev.data.status, updated_at: ev.ts };
  switch (ev.event) {
    case "scan.queued":
      return { ...base, stage: null, progress: 0, error: null };
    case "scan.status_changed":
      return { ...base, stage: ev.data.stage };
    case "scan.progress":
      return { ...base, stage: ev.data.stage, progress: ev.data.progress };
    case "scan.completed":
      return { ...base, stage: null, progress: 100, error: null };
    case "scan.failed":
      return { ...base, error: ev.data.error };
  }
}

function reducer(state: State, action: Action): State {
  switch (action.type) {
    case "upsert": {
      const next = { ...state };
      for (const s of action.scans) {
        const old = next[s.id];
        if (!old || !isOlder(s.updated_at, old.updated_at)) next[s.id] = s; // never go back in time
      }
      return next;
    }
    case "remove": {
      const next = { ...state };
      delete next[action.id];
      return next;
    }
    case "event": {
      const old = state[action.event.scan_id];
      if (!old || isOlder(action.event.ts, old.updated_at)) return state; // stale or duplicate
      return { ...state, [old.id]: applyEvent(old, action.event) };
    }
  }
}

export function useScans() {
  const [state, dispatch] = useReducer(reducer, {});
  const [connected, setConnected] = useState(false);
  const stateRef = useRef(state);
  stateRef.current = state;

  const refresh = useCallback(() => {
    listScans()
      .then((r) => dispatch({ type: "upsert", scans: r.items }))
      .catch(() => {});
  }, []);

  useEffect(() => {
    refresh();
    const client = new Client({ brokerURL: STOMP_URL, reconnectDelay: 3000 });

    client.onConnect = () => {
      setConnected(true);
      client.subscribe("/topic/scans", (msg) => {
        const ev: ScanEvent = JSON.parse(msg.body);
        if (stateRef.current[ev.scan_id]) {
          dispatch({ type: "event", event: ev });
        } else {
          // Event arrived before we knew the scan (upload response not back yet): ask REST.
          getScan(ev.scan_id)
            .then((s) => dispatch({ type: "upsert", scans: [s] }))
            .catch(() => {});
        }
      });
      refresh(); // REST is the source of truth after every (re)connect
    };
    client.onWebSocketClose = () => setConnected(false);
    client.activate();
    return () => {
      client.deactivate();
    };
  }, [refresh]);

  const scans = useMemo(
    () => Object.values(state).sort((a, b) => b.created_at.localeCompare(a.created_at)),
    [state],
  );

  const upload = useCallback(async (files: File[]): Promise<UploadResponse> => {
    const res = await uploadFiles(files);
    dispatch({ type: "upsert", scans: res.accepted });
    return res;
  }, []);

  const update = (fn: (id: string) => Promise<Scan>) => async (id: string) => {
    dispatch({ type: "upsert", scans: [await fn(id)] });
  };

  return {
    scans,
    connected,
    upload,
    cancel: useCallback(update(cancelScan), []),
    retry: useCallback(update(retryScan), []),
    remove: useCallback(async (id: string) => {
      await deleteScan(id);
      dispatch({ type: "remove", id });
    }, []),
  };
}