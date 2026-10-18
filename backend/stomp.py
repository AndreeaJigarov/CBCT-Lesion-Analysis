import json
from collections import defaultdict
from itertools import count

from fastapi import WebSocket, WebSocketDisconnect
from store import now_iso

_subs: dict[str, set] = defaultdict(set)   # destination -> {(ws, sub_id)}
_msg_id = count(1)


def _frame(command, headers=None, body=""):
    lines = [command] + [f"{k}:{v}" for k, v in (headers or {}).items()]
    return "\n".join(lines) + "\n\n" + body + "\0"


def _parse(raw):
    raw = raw.lstrip("\n")                      # ignore heartbeats
    head, _, body = raw.partition("\n\n")
    lines = head.split("\n")
    headers = {}
    for line in lines[1:]:
        k, _, v = line.partition(":")
        headers.setdefault(k, v)
    return lines[0].strip(), headers, body.rstrip("\0")


async def stomp_endpoint(ws: WebSocket):
    await ws.accept(subprotocol="v12.stomp")
    try:
        while True:
            raw = await ws.receive_text()
            if not raw.strip():
                continue
            cmd, h, _ = _parse(raw)
            if cmd in ("CONNECT", "STOMP"):
                await ws.send_text(_frame("CONNECTED", {"version": "1.2", "heart-beat": "0,0"}))
            elif cmd == "SUBSCRIBE":
                _subs[h["destination"]].add((ws, h["id"]))
            elif cmd == "UNSUBSCRIBE":
                for dest in list(_subs):
                    _subs[dest] = {s for s in _subs[dest] if not (s[0] is ws and s[1] == h.get("id"))}
            elif cmd == "DISCONNECT":
                if "receipt" in h:
                    await ws.send_text(_frame("RECEIPT", {"receipt-id": h["receipt"]}))
                break
    except WebSocketDisconnect:
        pass
    finally:
        for dest in list(_subs):
            _subs[dest] = {s for s in _subs[dest] if s[0] is not ws}


async def publish(event, scan, data=None):
    body = json.dumps({
        "event": event, "scan_id": scan["id"], "batch_id": scan["batch_id"],
        "ts": now_iso(), "data": data or {},
    })
    for dest in (f"/topic/scans.{scan['id']}", f"/topic/batches.{scan['batch_id']}", "/topic/scans"):
        for ws, sub_id in list(_subs.get(dest, ())):
            try:
                await ws.send_text(_frame("MESSAGE", {
                    "destination": dest, "message-id": str(next(_msg_id)),
                    "subscription": sub_id, "content-type": "application/json",
                }, body))
            except Exception:
                _subs[dest].discard((ws, sub_id))