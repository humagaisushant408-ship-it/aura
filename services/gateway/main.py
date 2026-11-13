"""
EMO Robot — API Gateway (microservice)
--------------------------------------
Single public entry point. Routes REST traffic to the auth / ai / robot
services, proxies the dashboard's WebSocket to the robot service, and serves
the existing frontend so the dashboard keeps working unchanged.

Public routes (kept identical to the old monolith so the frontend needs no edit):
    GET  /                 -> redirect to dashboard
    GET  /static/*         -> frontend assets
    GET  /health           -> gateway + downstream health
    POST /api/login        -> auth-service  /login
    POST /api/register     -> auth-service  /register
    GET  /api/users        -> auth-service  /users
    POST /api/translate    -> ai-service    /translate
    WS   /ws               -> robot-service /ws

Run locally:  uvicorn main:app --port 8000   (from this directory)
"""
import os

import httpx
import websockets
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

AUTH_SERVICE_URL = os.getenv("AUTH_SERVICE_URL", "http://localhost:8001")
AI_SERVICE_URL = os.getenv("AI_SERVICE_URL", "http://localhost:8002")
ROBOT_SERVICE_URL = os.getenv("ROBOT_SERVICE_URL", "http://localhost:8003")

# robot WS endpoint (http -> ws)
ROBOT_WS_URL = ROBOT_SERVICE_URL.replace("http://", "ws://").replace("https://", "wss://") + "/ws"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# services/gateway/ -> project root is two levels up
FRONTEND_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "..", "frontend"))

app = FastAPI(title="EMO API Gateway")

if os.path.isdir(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")


async def _forward(method: str, url: str, request: Request) -> JSONResponse:
    """Forward a REST call to a downstream service, preserving body + status."""
    body = await request.body()
    headers = {k: v for k, v in request.headers.items()
               if k.lower() not in ("host", "content-length")}
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.request(method, url, content=body, headers=headers)
        try:
            payload = resp.json()
        except Exception:
            payload = {"detail": resp.text}
        return JSONResponse(status_code=resp.status_code, content=payload)
    except Exception as e:
        return JSONResponse(status_code=502,
                            content={"detail": f"Upstream unavailable: {str(e)}"})


@app.get("/")
def read_root():
    return RedirectResponse(url="/static/index.html")


@app.get("/health")
async def health():
    downstream = {}
    async with httpx.AsyncClient(timeout=5.0) as client:
        for name, base in (("auth", AUTH_SERVICE_URL),
                           ("ai", AI_SERVICE_URL),
                           ("robot", ROBOT_SERVICE_URL)):
            try:
                r = await client.get(f"{base}/health")
                downstream[name] = r.json().get("status", "unknown")
            except Exception:
                downstream[name] = "unreachable"
    return {"service": "gateway", "status": "ok", "downstream": downstream}


@app.post("/api/login")
async def login(request: Request):
    return await _forward("POST", f"{AUTH_SERVICE_URL}/login", request)


@app.post("/api/register")
async def register(request: Request):
    return await _forward("POST", f"{AUTH_SERVICE_URL}/register", request)


@app.get("/api/users")
async def users(request: Request):
    return await _forward("GET", f"{AUTH_SERVICE_URL}/users", request)


@app.post("/api/translate")
async def translate(request: Request):
    return await _forward("POST", f"{AI_SERVICE_URL}/translate", request)


@app.websocket("/ws")
async def ws_proxy(client_ws: WebSocket):
    """Bidirectional proxy between the dashboard and the robot service socket."""
    await client_ws.accept()
    try:
        async with websockets.connect(ROBOT_WS_URL) as upstream:
            async def client_to_upstream():
                try:
                    while True:
                        await upstream.send(await client_ws.receive_text())
                except WebSocketDisconnect:
                    await upstream.close()

            async def upstream_to_client():
                try:
                    async for message in upstream:
                        await client_ws.send_text(message)
                except Exception:
                    pass

            import asyncio
            await asyncio.gather(client_to_upstream(), upstream_to_client())
    except Exception as e:
        try:
            await client_ws.send_json(
                {"status": "error", "type": "log", "log": f"Robot service unreachable: {str(e)}"}
            )
            await client_ws.close()
        except Exception:
            pass


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
