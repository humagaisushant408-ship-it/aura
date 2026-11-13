# 🤖 EMO Companion Robot - Project Overview & Demo Guide

The repo holds two separate parts:

1. **Web platform** (`services/` + `frontend/`): login, dashboard, translation, robot expressions. Runs as 4 Docker containers.
2. **Robot AI** (`robot/`): the on-device brain (voice, vision, memory, face recognition). Runs by hand on the robot laptop; it is not connected to the web platform yet.

## 📁 Layout
```
services/
  gateway/        Public entry point (port 80 in Docker). Serves frontend, proxies REST + WebSocket.
  auth-service/   Login / register / users, JWT + bcrypt, SQLite (emo_robot.db).
  ai-service/     Translation: English (en), Nepali (ne), Korean (ko).
  robot-service/  Live robot state + WebSocket; hands translation off to ai-service.
frontend/
  index.html      Landing page + login/register.
  portal.html     Dashboard: users, live log, translation, expression controls.
robot/
  imu.py                 Voice assistant: Whisper (ears), Piper (mouth), Ollama LLM + VLM (brain/eyes), ChromaDB memory.
  recognition.py         InsightFace face recognition from image files.
  webcam.py              InsightFace face recognition from the webcam.
  hardware_simulator.py  Sends fake battery/temperature telemetry to ws://127.0.0.1:8000/ws.
  requirements.txt       Heavy AI stack (torch, faster-whisper, insightface, chromadb, ...).
requirements.txt  Slim web stack for services/.
emo_robot.db      User database (default admin: Sushant).
```

## 🔀 Request flow
```
Browser ──► gateway ──► auth-service      /api/login, /api/register, /api/users
                   ├──► ai-service        /api/translate
                   └──► robot-service     /ws  (translate → ai-service, set_expression, telemetry)
```

## 🚀 Run with Docker (4 containers)
```bash
docker compose up --build
```
Open http://localhost/ and check http://localhost/health (should list auth, ai and robot as "ok").

## 🧪 Run locally without Docker
Install the web stack once with `pip install -r requirements.txt`, then start each service in its own terminal from its folder:
```bash
cd services/auth-service  && python main.py   # :8001
cd services/ai-service    && python main.py   # :8002
cd services/robot-service && python main.py   # :8003
cd services/gateway       && python main.py   # :8000
```
Open http://localhost:8000/. The hardware simulator (`python robot/hardware_simulator.py`) talks to this local gateway on port 8000.

## 🧠 Robot AI
Install with `pip install -r robot/requirements.txt`. Needs Ollama (`llama3.2:3b`, `qwen3-vl:4b`), a `voices/` folder with the Piper voice and a `known_faces/<name>/` folder for face recognition. Runs on the local NVIDIA RTX 5060 GPU environment for VLM and vision tasks.
