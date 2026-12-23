# Aura: EMO companion robot 🤖

**EMO** is a small walking companion robot. It sees you, talks to you in English and
Korean, shows its feelings on an animated face, and can be watched and controlled from
anywhere through a web dashboard in the cloud.

![EMO assembled: front, side, three-quarter and back views](tools/3d_body/assembly.png)

## Features

- 🦿 **Walks:** six servos (PCA9685 driver) give a human-like gait that leans first and rests on each foot; an MPU6050 tilt sensor checks for falls
- 🗣️ **Talks:** wake word, then Whisper speech-to-text, a local Ollama LLM (`llama3.2:3b`) and Piper text-to-speech, using EMO's own mic and speaker over Wi-Fi
- 👀 **Sees:** live camera streamed to the dashboard, "what do you see?" answered by a vision model (`qwen3-vl:4b`), and face recognition with InsightFace
- 😊 **Expresses:** animated eyes and faces on its screen, with a configurable personality
- 🌐 **Cloud dashboard:** login and roles, live camera, vitals and charts, chat, expression and movement controls, battery level, and a translator for English, Nepali and Korean
- 🔒 **Secure by design:** JWT and bcrypt accounts, a robot token for the device link, HTTPS through Nginx, and all secrets kept in a git-ignored `.env`

## Tech stack

| Part | Technology |
|---|---|
| Robot body | ESP32-S3 CAM (Arduino), PCA9685 servo driver, 6 servos, MPU6050, screen, mic and speaker |
| Robot agent | Python, OpenCV, WebSockets, Ollama, Whisper, Piper, InsightFace, ChromaDB |
| Backend | Python microservices: gateway, auth, AI (translation) and robot hub |
| Frontend | HTML, CSS and JavaScript dashboard |
| Infrastructure | Docker Compose (6 containers), Nginx, PostgreSQL 16, Azure VM |
| Body design | Python-generated 3D-printable parts (STL / 3MF) and a cardboard prototype |

## Architecture

```
                         ┌──────────────── Azure VM (Docker) ────────────────┐
 Browser ──HTTPS/WSS──▶  │ Nginx ──▶ gateway ──┬──▶ auth-service ──▶ Postgres │
 (dashboard)             │                     ├──▶ ai-service  (translate)  │
                         │                     └──▶ robot-service (live hub) │
                         └───────────────────────────────▲───────────────────┘
                                                         │ WSS + robot token
                                                         │ (the robot dials out)
              ┌──────────── Robot laptop / PC ───────────┴──┐
              │ robot_agent.py: camera, chat, commands      │
              │ Ollama LLM + VLM · Whisper · Piper          │
              └──────────────────────▲──────────────────────┘
                                     │ Wi-Fi (commands, voice, telemetry)
              ┌──────────────────────┴──────────────────────┐
              │ ESP32-S3 firmware: servos, eyes, IMU, mic   │
              └─────────────────────────────────────────────┘
```

## Repository layout

```
firmware/        ESP32-S3 code: emo_robot (the body program) and emo_parts_test (step-by-step part tests)
robot/           Robot agent: cloud link, voice, faces, face recognition, personality
services/        Backend microservices: gateway, auth-service, ai-service, robot-service
frontend/        Landing page and the control-center dashboard
deploy/nginx/    Reverse proxy config and a local dev certificate script
tools/3d_body/   Code that generates, checks and packages the 3D-printed body
3D_PRINTING1/    Ready-to-print files plus print, wiring and assembly guides (PDF)
Planning/        Requirements, project management, risk, testing and reports
docx/            Presentations, study guides and the full project summary
```

For a detailed walk-through of every folder and the request flow, see
[`docx/PROJECT_SUMMARY.md`](docx/PROJECT_SUMMARY.md).

## Getting started

### 1. Cloud platform (Docker)

```bash
cp .env.example .env                  # fill in your own secrets
python deploy/nginx/make_dev_cert.py  # self-signed cert for https://localhost
docker compose up -d --build
```

Open http://localhost and check http://localhost/health.
To deploy on Azure, use `docker-compose.prod.yml` with a real `.env` and certificate.

### 2. Robot agent

```bash
pip install -r robot/requirements.txt
ollama pull llama3.2:3b               # chat brain (optional: qwen3-vl:4b for vision)
python robot/robot_agent.py --server ws://localhost
```

On Windows, `robot/start_robot.ps1` starts the agent for you (add `-Local -Body` to use local Docker and the real body).

### 3. Firmware

Open `firmware/emo_robot/emo_robot.ino` in the Arduino IDE (ESP32 core 3.x or newer).
Copy `wifi_secrets.example.h` to `wifi_secrets.h`, add your Wi-Fi details, then upload.
New to the hardware? Follow [`firmware/README.md`](firmware/README.md) to test each part one by one.

## Documentation

| Document | Where |
|---|---|
| Requirements (SRS) and project plan | [`Planning/Requirements/`](Planning/Requirements) |
| Gantt chart, RACI matrix, roadmap | [`Planning/Project_Management/`](Planning/Project_Management) |
| Risk and test matrices | [`Planning/Risk_Management/`](Planning/Risk_Management), [`Planning/Testing/`](Planning/Testing) |
| Project report (PDF) | [`Planning/reports/`](Planning/reports) |
| Print, wiring and assembly guides | [`3D_PRINTING1/`](3D_PRINTING1) |
| Presentations and study guides | [`docx/`](docx) |

## Status

Final demo version (December 2026): walking, voice conversation, cloud dashboard
on Azure, and a 3D-printed body.
