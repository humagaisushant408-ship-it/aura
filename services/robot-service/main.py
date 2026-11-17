"""
EMO Robot — Robot Service (microservice)
----------------------------------------
Live hub between the physical robot and every open dashboard.

    robot (robot_agent.py) ──/ws/robot──►  robot-service  ──/ws──►  dashboards
                           ◄── commands ──                ◄── commands ──

The robot pushes telemetry and camera frames; the hub keeps the latest state
and a short telemetry history, and broadcasts everything to all dashboards.
Dashboard commands (set_expression) are forwarded down to the robot.
Translation requests are delegated to the AI service over HTTP.

Endpoints:
    GET  /health
    GET  /state                      robot status, expression, latest telemetry
    POST /expression {expression}    set expression (forwarded to the robot)
    WS   /ws?token=<JWT>             dashboard channel (login token required)
    WS   /ws/robot?token=<token>     robot channel (EMO_ROBOT_TOKEN required)

Robot messages: hello, telemetry, frame, ack, event, expression, chat_reply,
and voice_question (a question heard out loud, shown on every dashboard).

Run locally:  python main.py   (port 8003, from this directory)
"""
import asyncio
import json
import os
import time
import uuid
from collections import deque

import httpx
import jwt
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

AI_SERVICE_URL = os.getenv("AI_SERVICE_URL", "http://localhost:8002")
SECRET_KEY = os.getenv("EMO_SECRET_KEY", "emo_robot_super_secret_commercial_key_2026")
ROBOT_TOKEN = os.getenv("EMO_ROBOT_TOKEN", "emo-dev-robot-token")
HISTORY_LEN = 150          # telemetry samples kept (~5 min at one sample / 2 s)
CLOSE_UNAUTHORIZED = 4401  # custom close code: missing/invalid token

EXPRESSIONS = ("neutral", "happy", "curious", "surprised", "sleepy", "processing")
DIRECTIONS = ("forward", "backward", "left", "right", "stop")
CHAT_HISTORY_LEN = 60
CHAT_MAX_CHARS = 500

app = FastAPI(title="EMO Robot Service")


class Hub:
    """Holds live robot state and fans messages out to dashboards."""

    def __init__(self):
        self.viewers: dict[WebSocket, dict] = {}   # ws -> {"user": ..., "lock": Lock}
        self.robot: WebSocket | None = None
        self.robot_info: dict = {}
        self.robot_since: float | None = None
        self.expression = "neutral"
        self.telemetry: dict | None = None
        self.history: deque = deque(maxlen=HISTORY_LEN)
        self.chat: deque = deque(maxlen=CHAT_HISTORY_LEN)
        self.frames_relayed = 0

    def status(self) -> dict:
        return {
            "online": self.robot is not None,
            "info": self.robot_info,
            "since": self.robot_since,
            "viewers": len(self.viewers),
        }

    async def send(self, ws: WebSocket, msg: dict) -> bool:
        """Send to one dashboard; a per-socket lock keeps concurrent sends whole."""
        entry = self.viewers.get(ws)
        lock = entry["lock"] if entry else asyncio.Lock()
        try:
            async with lock:
                await asyncio.wait_for(ws.send_text(json.dumps(msg)), timeout=3)
            return True
        except Exception:
            self.viewers.pop(ws, None)
            return False

    async def broadcast(self, msg: dict) -> None:
        if self.viewers:
            await asyncio.gather(*(self.send(ws, msg) for ws in list(self.viewers)))

    async def log(self, text: str, level: str = "info") -> None:
        await self.broadcast({"type": "log", "level": level, "log": text, "ts": time.time()})

    async def send_to_robot(self, msg: dict) -> bool:
        if self.robot is None:
            return False
        try:
            await self.robot.send_text(json.dumps(msg))
            return True
        except Exception:
            return False

    async def set_expression(self, expression: str, by: str) -> dict:
        self.expression = expression
        delivered = await self.send_to_robot(
            {"type": "command", "command": "set_expression", "expression": expression}
        )
        msg = {"type": "expression", "expression": expression, "by": by, "delivered": delivered}
        await self.broadcast(msg)
        return msg

    async def add_chat(self, role: str, text: str, msg_id: str, by: str, error: bool = False) -> None:
        msg = {"type": "chat", "role": role, "text": text, "id": msg_id, "by": by,
               "error": error, "ts": time.time()}
        self.chat.append(msg)
        await self.broadcast(msg)


hub = Hub()


def user_from_token(token: str | None) -> str | None:
    if not token:
        return None
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=["HS256"]).get("sub")
    except jwt.PyJWTError:
        return None


# --- REST --------------------------------------------------------------------
class ExpressionRequest(BaseModel):
    expression: str = "neutral"


@app.get("/health")
def health():
    return {"service": "robot", "status": "ok", "robot_online": hub.robot is not None}


@app.get("/state")
def get_state():
    return {"status": hub.status(), "expression": hub.expression, "telemetry": hub.telemetry}


@app.post("/expression")
async def set_expression(req: ExpressionRequest):
    if req.expression not in EXPRESSIONS:
        return {"status": "error", "detail": f"Unknown expression. Use one of {EXPRESSIONS}"}
    return {"status": "success", **(await hub.set_expression(req.expression, by="api"))}


# --- Translation (delegated to ai-service) -----------------------------------
async def translate_via_ai(text: str, lang: str) -> dict:
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(f"{AI_SERVICE_URL}/translate", json={"text": text, "lang": lang})
            resp.raise_for_status()
            return resp.json()
    except Exception as e:
        return {"status": "error", "type": "translation",
                "result": f"AI service unreachable: {e}", "lang": lang}


# --- Dashboard channel -------------------------------------------------------
@app.websocket("/ws")
async def dashboard_ws(websocket: WebSocket):
    await websocket.accept()
    user = user_from_token(websocket.query_params.get("token"))
    if user is None:
        await websocket.close(code=CLOSE_UNAUTHORIZED, reason="Login required")
        return

    hub.viewers[websocket] = {"user": user, "lock": asyncio.Lock()}
    print(f"[robot] Dashboard connected: {user} ({len(hub.viewers)} open)")
    await hub.send(websocket, {
        "type": "snapshot",
        "status": hub.status(),
        "expression": hub.expression,
        "telemetry": hub.telemetry,
        "history": list(hub.history),
        "chat": list(hub.chat),
        "expressions": list(EXPRESSIONS),
    })

    try:
        while True:
            data = await websocket.receive_json()
            action = data.get("action")

            if action == "translate":
                result = await translate_via_ai(data.get("text", ""), data.get("lang", "en"))
                await hub.send(websocket, result)

            elif action == "set_expression":
                expression = str(data.get("expression", "neutral"))
                if expression not in EXPRESSIONS:
                    await hub.send(websocket, {"type": "log", "level": "warn",
                                               "log": f"Unknown expression: {expression}"})
                    continue
                await hub.set_expression(expression, by=user)

            elif action == "chat":
                text = str(data.get("text", "")).strip()[:CHAT_MAX_CHARS]
                if not text:
                    continue
                msg_id = str(data.get("id") or uuid.uuid4().hex)
                await hub.add_chat("user", text, msg_id, by=user)
                sent = await hub.send_to_robot({"type": "command", "command": "chat",
                                                "text": text, "id": msg_id, "by": user})
                if not sent:
                    await hub.add_chat("robot", "I'm offline right now. Start robot_agent.py on "
                                       "the robot and ask me again.", msg_id, by="system", error=True)

            elif action == "move":
                direction = str(data.get("direction", ""))
                if direction not in DIRECTIONS:
                    continue
                sent = await hub.send_to_robot({"type": "command", "command": "move",
                                                "direction": direction, "by": user})
                if sent:
                    await hub.log(f"{user} sent move: {direction.upper()}")
                else:
                    await hub.send(websocket, {"type": "log", "level": "warn",
                                               "log": "Move not sent: robot is offline."})

            else:
                await hub.send(websocket, {"type": "log", "level": "warn",
                                           "log": f"Unknown action: {action}"})
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        hub.viewers.pop(websocket, None)
        print(f"[robot] Dashboard disconnected: {user} ({len(hub.viewers)} open)")


# --- Robot channel -----------------------------------------------------------
@app.websocket("/ws/robot")
async def robot_ws(websocket: WebSocket):
    await websocket.accept()
    if websocket.query_params.get("token") != ROBOT_TOKEN:
        await websocket.close(code=CLOSE_UNAUTHORIZED, reason="Invalid robot token")
        return

    if hub.robot is not None:  # a newer connection replaces a stale one
        try:
            await hub.robot.close(code=1012, reason="Replaced by a new robot connection")
        except Exception:
            pass

    hub.robot, hub.robot_since, hub.robot_info = websocket, time.time(), {}
    print("[robot] Robot connected.")
    # Re-apply the current expression so the robot matches the dashboards.
    await hub.send_to_robot({"type": "command", "command": "set_expression",
                             "expression": hub.expression})

    try:
        while True:
            data = json.loads(await websocket.receive_text())
            kind = data.get("type")

            if kind == "frame":
                hub.frames_relayed += 1
                if hub.viewers:
                    await hub.broadcast({"type": "frame", "jpeg": data.get("jpeg"),
                                         "w": data.get("w"), "h": data.get("h"),
                                         "ts": data.get("ts")})

            elif kind == "telemetry":
                sample = {**(data.get("data") or {}), "ts": time.time()}
                hub.telemetry = sample
                hub.history.append(sample)
                await hub.broadcast({"type": "telemetry", "data": sample})

            elif kind == "hello":
                hub.robot_info = data.get("info") or {}
                await hub.broadcast({"type": "robot_status", "status": hub.status()})
                name = hub.robot_info.get("name", "Robot")
                await hub.log(f"{name} connected to the cloud.", "good")

            elif kind == "ack":
                if data.get("detail"):
                    await hub.log(str(data["detail"]), data.get("level", "good"))
                elif data.get("command") == "set_expression":
                    await hub.log(f"Robot applied expression: "
                                  f"{str(data.get('expression', '?')).upper()}", "good")

            elif kind == "chat_reply":
                await hub.add_chat("robot", str(data.get("text", ""))[:4000],
                                   str(data.get("id", "")), by=hub.robot_info.get("name", "robot"),
                                   error=bool(data.get("error")))

            elif kind == "voice_question":  # someone asked the robot out loud
                text = str(data.get("text", "")).strip()[:CHAT_MAX_CHARS]
                if text:
                    await hub.add_chat("user", text, str(data.get("id") or uuid.uuid4().hex),
                                       by="Voice (in person)")

            elif kind == "expression":  # the robot changed its own expression
                expression = str(data.get("expression", ""))
                if expression in EXPRESSIONS:
                    hub.expression = expression
                    await hub.broadcast({"type": "expression", "expression": expression,
                                         "by": "robot", "delivered": True})

            elif kind == "event":
                await hub.log(str(data.get("log", "")), data.get("level", "info"))
    except (WebSocketDisconnect, RuntimeError, json.JSONDecodeError):
        pass
    finally:
        if hub.robot is websocket:
            hub.robot, hub.robot_since = None, None
            print("[robot] Robot disconnected.")
            await hub.broadcast({"type": "robot_status", "status": hub.status()})
            await hub.log("Robot disconnected.", "warn")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8003")))
