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
    GET  /api/users        -> auth-service  /users             (admin only)
    GET  /api/me           -> auth-service  /me
    PATCH /api/users/{id}/role -> auth-service /users/{id}/role (admin only)
    POST /api/translate    -> ai-service    /translate
    WS   /ws?token=JWT     -> robot-service /ws        (dashboards)
    WS   /ws/robot?token=  -> robot-service /ws/robot  (the robot itself)

Run locally:  uvicorn main:app --port 8000   (from this directory)
"""
import asyncio
import os

import httpx
import websockets
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

AUTH_SERVICE_URL = os.getenv("AUTH_SERVICE_URL", "http://localhost:8001")
AI_SERVICE_URL = os.getenv("AI_SERVICE_URL", "http://localhost:8002")
ROBOT_SERVICE_URL = os.getenv("ROBOT_SERVICE_URL", "http://localhost:8003")

# robot-service WebSocket base (http -> ws)
ROBOT_WS_BASE = ROBOT_SERVICE_URL.replace("http://", "ws://").replace("https://", "wss://")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# services/gateway/ -> project root is two levels up
FRONTEND_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "..", "frontend"))

app = FastAPI(title="EMO API Gateway")

if os.path.isdir(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")


@app.middleware("http")
async def revalidate_static(request: Request, call_next):
    """Make browsers re-check the dashboard files so updates show up immediately
    (ETags keep it cheap: unchanged files come back as 304 Not Modified)."""
    response = await call_next(request)
    if request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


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


@app.get("/api/me")
async def me(request: Request):
    return await _forward("GET", f"{AUTH_SERVICE_URL}/me", request)


@app.patch("/api/users/{user_id}/role")
async def change_role(user_id: int, request: Request):
    return await _forward("PATCH", f"{AUTH_SERVICE_URL}/users/{user_id}/role", request)


@app.post("/api/translate")
async def translate(request: Request):
    return await _forward("POST", f"{AI_SERVICE_URL}/translate", request)


async def _proxy_ws(client_ws: WebSocket, path: str) -> None:
    """Bidirectional proxy to a robot-service socket, keeping the query string
    (auth token) and passing the upstream close code back to the client."""
    await client_ws.accept()
    query = client_ws.url.query
    url = f"{ROBOT_WS_BASE}{path}" + (f"?{query}" if query else "")
    try:
        upstream = await websockets.connect(url, max_size=16 * 1024 * 1024)
    except Exception as e:
        try:
            await client_ws.send_json({"type": "log", "level": "error",
                                       "log": f"Robot service unreachable: {e}"})
            await client_ws.close(code=1011)
        except Exception:
            pass
        return

    async def client_to_upstream():
        try:
            while True:
                msg = await client_ws.receive()
                if msg["type"] == "websocket.disconnect":
                    return
                if msg.get("text") is not None:
                    await upstream.send(msg["text"])
                elif msg.get("bytes") is not None:
                    await upstream.send(msg["bytes"])
        except Exception:
            return

    async def upstream_to_client():
        try:
            async for message in upstream:
                if isinstance(message, bytes):
                    await client_ws.send_bytes(message)
                else:
                    await client_ws.send_text(message)
        except Exception:
            return

    to_up = asyncio.create_task(client_to_upstream())
    to_client = asyncio.create_task(upstream_to_client())
    done, pending = await asyncio.wait({to_up, to_client}, return_when=asyncio.FIRST_COMPLETED)
    for task in pending:
        task.cancel()

    await upstream.close()
    if to_client in done:  # upstream ended first: forward its close code
        try:
            await client_ws.close(code=upstream.close_code or 1000,
                                  reason=upstream.close_reason or "")
        except Exception:
            pass


@app.websocket("/ws")
async def dashboard_ws(client_ws: WebSocket):
    """Dashboard live channel -> robot-service /ws."""
    await _proxy_ws(client_ws, "/ws")


@app.websocket("/ws/robot")
async def robot_ws(client_ws: WebSocket):
    """Robot device channel -> robot-service /ws/robot."""
    await _proxy_ws(client_ws, "/ws/robot")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
