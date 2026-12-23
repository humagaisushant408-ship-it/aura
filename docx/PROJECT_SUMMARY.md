# 🤖 EMO Companion Robot - Project Overview & Demo Guide

The repo holds two software parts, plus the robot's body: `3D_PRINTING1/` is the folder for the 3D printing person, `tools/3d_body/` is the design code.

1. **Web platform** (`services/` + `frontend/`): login, dashboard, translation, robot expressions. Runs as 6 Docker containers.
2. **Robot side** (`robot/`): runs on the robot itself. `robot_agent.py` links the robot to the cloud (camera, sensors, chat, commands); `imu.py` is the standalone voice assistant.

## 📁 Layout
```
services/
  gateway/        Routes requests: serves frontend, proxies REST + WebSocket to the services.
  auth-service/   Login / register / users / roles, JWT + bcrypt. Postgres in Docker, SQLite
                  (emo_robot.db) without Docker. migrate_sqlite.py copies old accounts into Postgres.
  ai-service/     Translation: English (en), Nepali (ne), Korean (ko).
  robot-service/  Live hub: relays robot camera/telemetry/chat to every dashboard, commands back to the robot.
frontend/
  index.html      Landing page + login/register.
  portal.html     Control center: live camera (robot or this device), vitals + charts, chat,
                  expressions, movement pad, robot status, translator, team, admin.
robot/
  robot_agent.py   Runs on the robot. Streams camera + sensors to the cloud, answers chat with the
                   local Ollama brain (llama3.2:3b; qwen3-vl:4b for "what do you see?"), applies
                   expression/move commands (hooks ready for the ESP32 board).
  imu.py           Voice assistant: Whisper (ears), Piper (mouth), Ollama LLM + VLM (brain/eyes), ChromaDB memory.
  start_robot.ps1  Starts robot_agent.py against the Azure cloud (token from .env.cloud; -Voice for speech).
  voice.py         The agent's voice: Whisper hears a question, Piper says the answer out loud.
  webcam.py        InsightFace face recognition from the webcam.
  requirements.txt Robot-side Python packages (opencv, psutil, websockets, ollama, torch, whisper, ...).
3D_PRINTING1/      Give this folder to the 3D printing person: all 11 pieces as two print-bed
                   files (.3mf), STLs, PRINT_GUIDE.pdf and a picture of every piece.
tools/3d_body/     Body design code: make_parts.py builds the parts, assemble.py checks the fit
                   (servos, screws, electronics), package.py makes 3D_PRINTING1.
                   README.md = assembly guide.
docx/              All project documents: this summary, the PDF report, the build plan slides,
                   the Gantt chart and the shopping list (Coupang links for every part).
deploy/nginx/
  nginx.conf       The proxy: ports 80 + 443, WebSockets for /ws and /ws/robot, everything else to the gateway.
  make_dev_cert.py Makes a self-signed certificate for local https (certs/ is git-ignored).
docker-compose.yml       Development: 6 containers, project folder mounted for live code.
docker-compose.prod.yml  Cloud: code baked into the image, data in a volume, secrets from .env.
.env.example             Every setting and secret; copy to .env (git-ignored, never inside an image).
requirements.txt  Slim web stack for services/ (includes the Postgres driver).
emo_robot.db      Old SQLite user database: used without Docker, and the source for migrate_sqlite.py.
```

## 🔀 Request flow
```
Browser ──► proxy (Nginx, 80/443) ──► gateway ──► auth-service ──► database (Postgres)
                                                   (details below)

Browser ──► gateway ──► auth-service      /api/login, /api/register, /api/users
                   ├──► ai-service        /api/translate
                   └──► robot-service     /ws?token=<login JWT>   live dashboard channel
                              ▲
Robot (robot_agent.py) ───────┘           /ws/robot?token=<EMO_ROBOT_TOKEN>  (robot dials out)
   camera frames, telemetry, chat replies  ──►   ◄── chat, set_expression, move
```

## 🚀 Run with Docker (6 containers)
| Container | Image | Job | Open to the outside |
|---|---|---|---|
| proxy | nginx:1.27-alpine | HTTPS + WebSocket front door | ports 80, 443 |
| gateway | emo app image | Routes to the services, serves the website | no |
| auth-service | emo app image | Accounts, roles, login tokens | no |
| ai-service | emo app image | Translation | no |
| robot-service | emo app image | Live hub for robot + dashboards | no |
| database | postgres:16-alpine | Stores accounts (named volume `emo-pgdata`) | no |

First time:
```bash
cp .env.example .env                  # then edit it (a local dev .env already exists on the team laptop)
python deploy/nginx/make_dev_cert.py  # self-signed certificate for https://localhost
docker compose up -d --build
docker compose exec auth-service python migrate_sqlite.py /app/emo_robot.db   # copy the old accounts once
```
Open http://localhost/ (or https://localhost/, after accepting the self-signed certificate warning) and
check http://localhost/health: auth, ai and robot should be "ok".

**Cloud (Azure for Students, free tier):** one free-hours Linux VM (1 GB RAM: add a 2 GB swap file), Docker,
then `docker compose -f docker-compose.prod.yml up -d --build` on the VM with a real `.env` and a real
certificate in `deploy/nginx/certs/`. Open only ports 80 and 443. No paid registry or managed database needed.

## 🧪 Run locally without Docker
Install the web stack once with `pip install -r requirements.txt`, then start each service in its own terminal from its folder:
```bash
cd services/auth-service  && python main.py   # :8001
cd services/ai-service    && python main.py   # :8002
cd services/robot-service && python main.py   # :8003
cd services/gateway       && python main.py   # :8000
```
Open http://localhost:8000/ and sign in.

## 👤 Accounts and roles
- Signing up always creates a **customer**. There is no way to make yourself an admin.
- Admins promote or demote people in the dashboard's **Admin** tab. It takes effect immediately, even for
  someone already signed in. You can't remove your own admin role, and there is always at least one admin.
- The first admin is created at startup from `EMO_ADMIN_USER` / `EMO_ADMIN_PASSWORD` (in `.env`)
  when no admin exists. If `EMO_ADMIN_PASSWORD` is not set, the auth service makes a random one-time
  password and prints it in its log. Always set a strong password in `.env` before deploying.
- `admin_user` in the current database became admin through an old "admin_ prefix" rule that no longer exists;
  remove its admin role in the Admin tab if it isn't a real admin.

## 🤖 Connect the robot (see its camera on the dashboard)
On the robot's computer:
```bash
pip install -r robot/requirements.txt
python robot/robot_agent.py --server ws://localhost:8000          # cloud running locally (no Docker)
python robot/robot_agent.py --server ws://localhost               # cloud in Docker on this machine (port 80)
python robot/robot_agent.py --server ws://192.168.x.x             # cloud on another PC on the same Wi-Fi
python robot/robot_agent.py --server wss://your-azure-host --token <EMO_ROBOT_TOKEN>   # cloud on Azure
```
The dashboard's **Camera** tab then shows the robot's view ("Robot camera"); "This device" uses the
viewer's own webcam instead. Other flags: `--no-camera`, `--fps 8`, `--simulate` (test pattern, no hardware).
The token must match `EMO_ROBOT_TOKEN` in `.env`; change it before deploying publicly.
To start the agent on boot: Windows Task Scheduler ("At log on" → the command above) or a systemd service on Linux/Jetson/Pi.

## 🧠 Robot AI brain
Install Ollama on the robot and pull `llama3.2:3b` (chat) and optionally `qwen3-vl:4b` (vision).
Without Ollama the robot still answers status questions (battery, temperature, status) from its sensors.
`imu.py` additionally needs a `voices/` folder (Piper voice) and `known_faces/<name>/` for face recognition.
A camera can only be used by one program at a time: stop `robot_agent.py` before running `imu.py`.
