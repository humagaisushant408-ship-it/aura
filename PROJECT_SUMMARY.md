# 🤖 EMO Companion Robot - Project Overview & Demo Guide

## 🌐 Tech Stack & Architecture
- **Backend**: Python, FastAPI, WebSockets (`backend/server.py`)
- **AI & Translation**: Dynamic multilingual translator supporting English ('en'), Nepali ('ne'), and Korean ('ko') via the `translators` library (`backend/ai_engine/translator.py`)
- **Frontend**: Tailwind CSS responsive dark-mode dashboard with real-time logging, camera feed, and expression controls (`frontend/index.html`)
- **Hardware Integration**: WebSocket telemetry link simulating dual-laptop setup (`backend/hardware_simulator.py`)
- **Hardware Acceleration**: Local NVIDIA RTX 5060 GPU environment for VLM and vision tasks.

## 🚀 How to Run the Project for Your Live Demo
1. **Start the Backend Server**:
   ```bash
   python backend/server.py