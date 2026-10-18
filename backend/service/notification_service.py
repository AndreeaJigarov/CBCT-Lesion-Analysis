"""Live notifications: keeps STOMP subscriptions and publishes events.
Later this is the file that publishes to RabbitMQ instead."""
import json
from collections import defaultdict
from itertools import count

from util.clock import now_iso
from util.stomp_frames import build_frame

_subs: dict[str, set] = defaultdict(set)   # destination -> {(websocket, sub_id)}
_msg_id = count(1)


def subscribe(ws, destination, sub_id):
    _subs[destination].add((ws, sub_id))


def unsubscribe(ws, sub_id):
    for dest in list(_subs):
        _subs[dest] = {s for s in _subs[dest] if not (s[0] is ws and s[1] == sub_id)}


def remove_socket(ws):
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
                await ws.send_text(build_frame("MESSAGE", {
                    "destination": dest, "message-id": str(next(_msg_id)),
                    "subscription": sub_id, "content-type": "application/json",
                }, body))
            except Exception:
                _subs[dest].discard((ws, sub_id))