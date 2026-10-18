"""WebSocket endpoint speaking STOMP 1.2 (the live notifications channel)."""
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from service import notification_service as notifications
from util.stomp_frames import build_frame, parse_frame

router = APIRouter()


@router.websocket("/ws")
async def stomp_endpoint(ws: WebSocket):
    await ws.accept(subprotocol="v12.stomp")
    try:
        while True:
            raw = await ws.receive_text()
            if not raw.strip():
                continue
            cmd, h, _ = parse_frame(raw)
            if cmd in ("CONNECT", "STOMP"):
                await ws.send_text(build_frame("CONNECTED", {"version": "1.2", "heart-beat": "0,0"}))
            elif cmd == "SUBSCRIBE":
                notifications.subscribe(ws, h["destination"], h["id"])
            elif cmd == "UNSUBSCRIBE":
                notifications.unsubscribe(ws, h.get("id"))
            elif cmd == "DISCONNECT":
                if "receipt" in h:
                    await ws.send_text(build_frame("RECEIPT", {"receipt-id": h["receipt"]}))
                break
    except WebSocketDisconnect:
        pass
    finally:
        notifications.remove_socket(ws)