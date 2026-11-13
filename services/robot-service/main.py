"""
EMO Robot — Robot Service (microservice)
----------------------------------------
Owns live robot state: expressions, actions and the real-time WebSocket channel
that the dashboard talks to.

Decomposed from the WebSocket handler in backend/server.py. Translation actions
received on the socket are delegated to the AI service over HTTP, so the robot
service stays focused on robot state.

Endpoints:
    GET       /health
    GET       /state                  -> current expression + last action
    POST      /expression {expression}-> set expression
    WS        /ws                      -> live channel (translate / set_expression / *)

Run locally:  uvicorn main:app --port 8003   (from this directory)
"""
import os

import httpx
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

AI_SERVICE_URL = os.getenv("AI_SERVICE_URL", "http://localhost:8002")

app = FastAPI(title="EMO Robot Service")

# In-memory live state (single robot demo)
STATE = {"expression": "neutral", "last_action": None}


class ExpressionRequest(BaseModel):
    expression: str = "neutral"


@app.get("/health")
def health():
    return {"service": "robot", "status": "ok"}


@app.get("/state")
def get_state():
    return STATE


@app.post("/expression")
def set_expression(req: ExpressionRequest):
    STATE["expression"] = req.expression
    return {
        "status": "success",
        "type": "expression",
        "log": f"Robot state updated to: {req.expression.upper()}",
    }


async def _translate_via_ai(text: str, lang: str) -> dict:
    """Delegate translation to the AI service."""
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                f"{AI_SERVICE_URL}/translate",
                json={"text": text, "lang": lang},
            )
            resp.raise_for_status()
            return resp.json()
    except Exception as e:
        return {
            "status": "error", "type": "translation",
            "result": f"AI service unreachable: {str(e)}", "lang": lang,
        }


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    print("[robot] Client connected to robot live channel.")
    try:
        while True:
            data = await websocket.receive_json()
            action = data.get("action")

            if action == "translate":
                result = await _translate_via_ai(
                    data.get("text", ""), data.get("lang", "en")
                )
                await websocket.send_json(result)

            elif action == "set_expression":
                expression = data.get("expression", "neutral")
                STATE["expression"] = expression
                await websocket.send_json({
                    "status": "success",
                    "type": "expression",
                    "log": f"Robot state updated to: {expression.upper()}",
                })

            else:
                STATE["last_action"] = action
                await websocket.send_json({
                    "status": "success",
                    "type": "log",
                    "log": f"Customer action executed: {action}",
                })
    except WebSocketDisconnect:
        print("[robot] Client disconnected from robot live channel.")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8003")))
