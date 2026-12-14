"""
EMO Robot — Robot Agent (runs ON the robot, not in the cloud)
-------------------------------------------------------------
Links the physical robot to the cloud dashboard.

    camera + sensors ──► robot_agent ──WebSocket──► gateway /ws/robot ──► robot-service ──► dashboards
    chat / commands  ◄──────────────── commands ◄──────────────────────────────────────────┘

The robot dials OUT to the cloud, so the robot's network needs no
port-forwarding. The AI brain runs here on the device; the cloud only relays.

What it does:
    telemetry   battery, charging, CPU load, memory, uptime (psutil)
                GPU temperature + load (nvidia-smi), CPU temperature (Linux/Pi/Jetson)
    camera      JPEG frames at --fps (or a test pattern with --simulate)
    chat        answers with the local Ollama brain (same models as imu.py);
                "what do you see?" uses the vision model on the current frame.
                Without Ollama it still answers status questions from its sensors.
    commands    set_expression, move (hook for the ESP32 motor board)

Usage:
    python robot/robot_agent.py                          # local gateway, ws://localhost:8000
    python robot/robot_agent.py --server ws://localhost  # Docker gateway on port 80
    python robot/robot_agent.py --server wss://your-cloud-host --token <robot token>
    python robot/robot_agent.py --no-camera              # telemetry only
    python robot/robot_agent.py --simulate               # no hardware: test pattern + fake battery
    python robot/robot_agent.py --voice                  # also listen on the mic and answer out loud
    python robot/robot_agent.py --voice --wake-word emo  # only answer when addressed as "EMO"
    python robot/robot_agent.py --body                   # use the robot body (ESP32) over Wi-Fi: its camera and face

Environment: EMO_SERVER, EMO_ROBOT_TOKEN, EMO_CAMERA_INDEX, EMO_BRAIN_MODEL, EMO_EYES_MODEL
Note: a camera can only be opened by one program at a time, so stop this
agent before running imu.py (or vice versa) until the two are merged.
"""
import argparse
import asyncio
import base64
import json
import math
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import time
from urllib.parse import quote

import cv2
import numpy as np
import psutil
import websockets

try:
    import ollama
except ImportError:  # brain is optional
    ollama = None

from faces import wants_to_be_remembered   # robot/faces.py (light: no model loaded here)

CLOSE_UNAUTHORIZED = 4401
BRAIN_MODEL = os.getenv("EMO_BRAIN_MODEL", "llama3.2:3b")   # same as imu.py
EYES_MODEL = os.getenv("EMO_EYES_MODEL", "qwen3-vl:4b")     # same as imu.py
GREET_EVERY_S = 300           # greet the same person at most once every 5 minutes
GREETED = False   # EMO says hello once when it comes online

# EMO opens the presentation: say or type "EMO, introduce yourself" (or "start the presentation").
INTRO_WORDS = ("introduce yourself", "start the presentation", "start presentation",
               "present yourself", "begin the presentation")
INTRO = ("Hello Professor Musa, and hello everyone! "
         "I am EMO, a little desk companion robot, built by Team EMO at Dongshin University. "
         "Let me tell you about myself. "
         "My body has an E S P thirty-two board with a camera, a screen for my eyes, "
         "a microphone, a speaker, and six motors, so I can walk and move my head. "
         "My brain runs on my team's laptop. Whisper helps me listen, Llama helps me think, "
         "and Piper gives me this voice. "
         "And right now I am connected to the cloud, on Microsoft Azure, "
         "so anyone can watch me and talk to me from a web dashboard. "
         "I am one robot for two courses: cloud computing, and embedded systems. "
         "My team will now tell you how they built me. Over to you, Suzit!")


# The same introduction in Korean, said with the Windows Korean voice (Heami).
# Type "자기소개" (or "introduce yourself in Korean") in the dashboard chat.
KO_INTRO_WORDS = ("자기소개", "소개해", "소개 해", "in korean")
KO_INTRO = ("안녕하세요, 무사 교수님, 그리고 여러분! 저는 동신대학교 EMO 팀이 만든 작은 책상 친구 로봇, 에모입니다. "
            "제 소개를 해 드릴게요. "
            "제 몸에는 ESP32 보드가 있고, 카메라, 눈을 보여 주는 화면, 마이크, 스피커, "
            "그리고 여섯 개의 모터가 있어서 걷고 고개를 움직일 수 있어요. "
            "제 두뇌는 팀의 노트북에서 작동해요. 위스퍼는 제가 듣도록 도와주고, 라마는 생각하도록 도와주고, "
            "파이퍼는 제 목소리를 만들어 줘요. "
            "그리고 지금 저는 마이크로소프트 애저 클라우드에 연결되어 있어서, "
            "누구나 웹 대시보드에서 저를 보고 저와 대화할 수 있어요. "
            "저는 두 과목, 클라우드 컴퓨팅과 임베디드 시스템을 위한 하나의 로봇이에요. "
            "이제 팀원들이 저를 어떻게 만들었는지 설명해 드릴 거예요. 수짓, 부탁해요!")


def wants_korean_intro(text: str) -> bool:
    q = text.lower()
    return any(w in q for w in KO_INTRO_WORDS)


def wants_walk(text: str) -> bool:
    """'EMO, walk' / 'show us how you walk': EMO says so first, then walks."""
    q = text.lower()
    return "walk" in q and "stop" not in q


def wants_intro(text: str) -> bool:
    q = text.lower()
    return any(w in q for w in INTRO_WORDS)
PERSONALITY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "personality.txt")
LOOK_WORDS = ("look", "see", "what is this", "hold", "show", "wearing", "colour", "color")
EXPRESSION_WORDS = {
    "happy": "happy", "smile": "happy", "joy": "happy",
    "curious": "curious", "wonder": "curious",
    "surprised": "surprised", "surprise": "surprised", "shocked": "surprised", "wow": "surprised",
    "sleepy": "sleepy", "sleep": "sleepy", "tired": "sleepy",
    "processing": "processing", "think": "processing", "thinking": "processing",
    "neutral": "neutral", "normal": "neutral", "calm": "neutral",
}


# --- Sensors -----------------------------------------------------------------
_NVIDIA_SMI = shutil.which("nvidia-smi")


def read_gpu() -> dict:
    if not _NVIDIA_SMI:
        return {}
    try:
        out = subprocess.run(
            [_NVIDIA_SMI, "--query-gpu=name,temperature.gpu,utilization.gpu",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=3,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout.strip().splitlines()[0]
        name, temp, load = [part.strip() for part in out.split(",")]
        return {"gpu_name": name, "gpu_temp": float(temp), "gpu_load": float(load)}
    except Exception:
        return {}


def read_cpu_temp() -> float | None:
    sensors = getattr(psutil, "sensors_temperatures", None)
    if not sensors:
        return None  # not available on Windows/macOS
    try:
        for entries in sensors().values():
            if entries:
                return round(entries[0].current, 1)
    except Exception:
        pass
    return None


def read_robot_body() -> dict:
    """Readings from the robot body over Wi-Fi (robot/body_link.py); they are added to the
    telemetry the dashboard shows. Empty when no body is used (--body not given)."""
    if BODY_LINK is None:
        return {}
    if not BODY_LINK.connected:
        return {"body": "searching"}
    t = BODY_LINK.telemetry
    data = {"body": "connected", "body_wifi_dbm": t.get("rssi"), "touches": t.get("touches", 0),
            "tipped": t.get("tipped", False)}
    if t.get("tilt") is not None:
        data["tilt"] = t["tilt"]
    if t.get("battery") is not None:              # EMO's own battery replaces the laptop's
        data["battery"] = t["battery"]
        data["battery_v"] = t.get("battery_v")
        data["charging"] = False                  # the robot can't tell yet
    return data


class Telemetry:
    def __init__(self, simulate: bool):
        self.simulate = simulate
        self.sim_battery = 96.0
        self.last: dict = {}
        psutil.cpu_percent(interval=None)  # prime the CPU counter

    def read(self) -> dict:
        data = {
            "cpu_load": round(psutil.cpu_percent(interval=None), 1),
            "memory": round(psutil.virtual_memory().percent, 1),
            "uptime_s": int(time.time() - psutil.boot_time()),
        }
        battery = psutil.sensors_battery()       # the computer's own battery (laptops)
        if battery is not None:
            data["battery"] = round(battery.percent)
            data["charging"] = bool(battery.power_plugged)
        data.update(read_robot_body())            # the robot body's sensors win
        if "battery" not in data and self.simulate:
            self.sim_battery = max(5.0, self.sim_battery - 0.05)
            data["battery"], data["charging"] = round(self.sim_battery), False
        cpu_temp = read_cpu_temp()
        if cpu_temp is not None:
            data["cpu_temp"] = cpu_temp
        data.update(read_gpu())
        self.last = data
        return data


# --- Camera ------------------------------------------------------------------
class Camera:
    def __init__(self, index: int, width: int, quality: int, simulate: bool):
        self.width, self.quality, self.simulate = width, quality, simulate
        self.cap = None
        self.last_jpeg: bytes | None = None
        self.started = time.time()
        if index >= 0:
            backend = cv2.CAP_DSHOW if os.name == "nt" else cv2.CAP_ANY
            cap = cv2.VideoCapture(index, backend)
            if cap.isOpened() and cap.read()[0]:
                self.cap = cap
            else:
                cap.release()

    @property
    def available(self) -> bool:
        return self.cap is not None or self.simulate

    @property
    def source(self) -> str:
        return "camera" if self.cap is not None else ("test pattern" if self.simulate else "none")

    def _test_pattern(self) -> np.ndarray:
        h, w = 360, 640
        t = time.time() - self.started
        x = np.linspace(0, 1, w, dtype=np.float32)
        frame = np.zeros((h, w, 3), np.uint8)
        frame[:] = np.stack([90 + 60 * x, 40 + 40 * x, 30 + 20 * x], axis=1).astype(np.uint8)
        cx = int(w / 2 + math.sin(t) * w / 3)
        cv2.circle(frame, (cx, h // 2), 46, (237, 217, 83), -1, cv2.LINE_AA)
        cv2.putText(frame, "EMO TEST PATTERN", (24, 44), cv2.FONT_HERSHEY_SIMPLEX, 0.9,
                    (255, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(frame, time.strftime("%H:%M:%S"), (24, h - 24), cv2.FONT_HERSHEY_SIMPLEX,
                    0.8, (255, 255, 255), 2, cv2.LINE_AA)
        return frame

    def read_jpeg(self):
        if self.cap is not None:
            ok, frame = self.cap.read()
            if not ok:
                return None
        elif self.simulate:
            frame = self._test_pattern()
        else:
            return None
        h, w = frame.shape[:2]
        if w > self.width:
            frame = cv2.resize(frame, (self.width, int(h * self.width / w)), interpolation=cv2.INTER_AREA)
        h, w = frame.shape[:2]
        ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, self.quality])
        if not ok:
            return None
        self.last_jpeg = buf.tobytes()
        return base64.b64encode(self.last_jpeg).decode("ascii"), w, h

    def release(self):
        if self.cap is not None:
            self.cap.release()


# --- Brain (chat) ------------------------------------------------------------
class Brain:
    """Answers chat. Uses local Ollama models when running; otherwise falls back
    to built-in skills that answer from the robot's own sensors."""

    def __init__(self, name: str):
        self.name = name
        self.models: set[str] = set()
        self.checked_at = 0.0
        self.warmed = False
        self.lock = threading.Lock()   # answer one message at a time, in order
        self.turns: list[dict] = []    # plain user/assistant turns (no sensor text)
        self._personality = ("", 0.0)   # (text, file time): re-read when the file changes

    # Rules that keep the answers correct; the character itself is in robot/personality.txt.
    RULES = ("Below are your live sensor readings and, sometimes, what your camera sees. Use them "
             "only when they help answer; never copy, list or quote them back. If no camera "
             "description is given, you did not look, so never describe what you see.")

    @property
    def system(self) -> str:
        """EMO's personality from robot/personality.txt (edit it any time) plus the rules."""
        path = PERSONALITY_FILE
        try:
            mtime = os.path.getmtime(path)
            if mtime != self._personality[1]:
                with open(path, encoding="utf-8") as f:
                    self._personality = (f.read().strip(), mtime)
                print(f"[agent] Personality loaded from {os.path.basename(path)}")
            character = self._personality[0]
        except OSError:
            character = (f"You are {self.name}, a small desk companion robot. "
                         "Reply in 1-3 short, friendly sentences of plain text.")
        return f"{character}\n\nYou are chatting through the web dashboard or out loud. {self.RULES}"

    def refresh(self) -> None:
        if ollama is None or time.time() - self.checked_at < 30:
            return
        self.checked_at = time.time()
        try:
            self.models = {m.model for m in ollama.list().models}
        except Exception:
            self.models = set()
        if self.status == "online" and not self.warmed:
            self.warmed = True
            threading.Thread(target=self._warm, daemon=True).start()

    def _warm(self) -> None:
        """Load the model into GPU memory now, so the first chat reply is fast."""
        try:
            ollama.generate(model=BRAIN_MODEL, prompt="", keep_alive="30m")
            print(f"[agent] AI brain ready ({BRAIN_MODEL}).")
        except Exception as e:
            self.warmed = False
            print(f"[agent] Could not warm up {BRAIN_MODEL}: {e}")

    def has(self, model: str) -> bool:
        return model in self.models or f"{model}:latest" in self.models

    @property
    def status(self) -> str:
        return "online" if self.has(BRAIN_MODEL) else "offline"

    # -- built-in skills (work without Ollama) --
    @staticmethod
    def detect_expression(text: str) -> str | None:
        words = re.findall(r"[a-z]+", text.lower())
        verbs = {"be", "look", "act", "feel", "make", "show", "get", "go", "face"}
        for word in words:
            if word in EXPRESSION_WORDS and (len(words) <= 3 or verbs & set(words)):
                return EXPRESSION_WORDS[word]
        return None

    def status_text(self, t: dict, camera: Camera) -> str:
        parts = []
        if "battery" in t:
            parts.append(f"battery {t['battery']}%" + (" and charging" if t.get("charging") else ""))
        if "cpu_load" in t:
            parts.append(f"CPU load {t['cpu_load']:.0f}%")
        if "memory" in t:
            parts.append(f"memory {t['memory']:.0f}%")
        if "gpu_temp" in t:
            parts.append(f"GPU {t['gpu_temp']:.0f}°C")
        if "cpu_temp" in t:
            parts.append(f"CPU {t['cpu_temp']:.0f}°C")
        parts.append("camera live" if camera.source == "camera" else f"camera: {camera.source}")
        return ", ".join(parts)

    def skill(self, text: str, t: dict, camera: Camera) -> str | None:
        q = text.lower()
        if re.search(r"\b(hi|hello|hey|namaste|annyeong)\b", q):
            return f"Hello! I'm {self.name}. Ask me for my status, battery or temperature."
        if re.search(r"battery|charg|power", q):
            if "battery" not in t:
                return "I can't read a battery on this device."
            return f"My battery is at {t['battery']}%" + (", and I'm charging." if t.get("charging") else ".")
        if re.search(r"temp|hot|heat|warm|cool", q):
            readings = [f"my GPU is {t['gpu_temp']:.0f}°C"] if "gpu_temp" in t else []
            if "cpu_temp" in t:
                readings.append(f"my CPU is {t['cpu_temp']:.0f}°C")
            return ("Right now " + " and ".join(readings) + ".") if readings else \
                "This device doesn't expose temperature sensors to me."
        if re.search(r"status|how are you|health|doing|system", q):
            return f"All systems running: {self.status_text(t, camera)}."
        if re.search(r"\btime\b", q):
            return f"It's {time.strftime('%H:%M')} here."
        if re.search(r"help|what can you do|command", q):
            return ("I can report my status, battery and temperature, change my face "
                    "(try 'be happy'), and with my AI brain running I can chat and describe what I see.")
        if any(w in q for w in LOOK_WORDS):
            return (f"My camera is on ({camera.source}), but my vision model isn't running, "
                    "so I can't describe what I see yet.")
        return None

    def greet(self, name: str) -> str:
        """A short greeting for someone EMO just recognised (not stored in the chat history)."""
        fallback = f"Hey {name}! Good to see you."
        if self.status != "online":
            return fallback
        with self.lock:
            try:
                r = ollama.chat(model=BRAIN_MODEL, keep_alive="30m", options={"num_predict": 60}, messages=[
                    {"role": "system", "content": self.system},
                    {"role": "user", "content": f"(You just recognised {name} with your camera. "
                                                "Greet them by name in one short, fun sentence.)"}])
                return r["message"]["content"].strip() or fallback
            except Exception:
                return fallback

    def answer(self, text: str, t: dict, camera: Camera) -> tuple[str, bool]:
        """Returns (reply, is_error). Messages are answered strictly one at a time."""
        with self.lock:
            return self._answer(text, t, camera)

    def _answer(self, text: str, t: dict, camera: Camera) -> tuple[str, bool]:
        self.refresh()
        wants_look = any(w in text.lower() for w in LOOK_WORDS)

        vision = None
        if wants_look and self.has(EYES_MODEL) and camera.last_jpeg:
            try:
                r = ollama.chat(model=EYES_MODEL, keep_alive="30m", messages=[{
                    "role": "user",
                    "content": f"Describe this image factually in 1-2 sentences, focusing on: {text}",
                    "images": [camera.last_jpeg],
                }])
                vision = r["message"]["content"]
            except Exception:
                vision = None

        if self.status == "online":
            system = f"{self.system}\n\nLive sensor readings: {self.status_text(t, camera)}."
            if vision:
                system += f"\nWhat your camera sees right now: {vision}"
            messages = ([{"role": "system", "content": system}] + self.turns[-10:]
                        + [{"role": "user", "content": text}])
            try:
                r = ollama.chat(model=BRAIN_MODEL, messages=messages, keep_alive="30m",
                                options={"num_predict": 160})
                reply = r["message"]["content"].strip()
                self.turns += [{"role": "user", "content": text},
                               {"role": "assistant", "content": reply}]
                return reply, False
            except Exception as e:
                return f"My AI brain hit an error: {e}", True

        if vision:
            return vision, False
        skill = self.skill(text, t, camera)
        if skill:
            return skill, False
        return (f"My AI brain (Ollama with {BRAIN_MODEL}) isn't running on the robot, so right "
                "now I can only answer status questions. Try 'status', 'battery', "
                "'temperature' or 'be happy'."), True


# --- Hardware hooks ----------------------------------------------------------
# The robot body (ESP32-S3) over Wi-Fi: robot/body_link.py. Set in run() with --body.
BODY_LINK = None


def apply_expression(expression: str) -> None:
    """Show the expression on the robot's face screen."""
    if BODY_LINK is not None:
        BODY_LINK.set_face(expression)
    print(f"[agent] Expression -> {expression.upper()}")


def apply_move(direction: str) -> tuple[str, str]:
    """Drive the robot. Returns (detail, level) for the dashboard log."""
    if BODY_LINK is None or not BODY_LINK.connected:
        print(f"[agent] Move {direction.upper()} requested (no robot body connected)")
        return f"Move {direction.upper()} received, but no robot body is connected.", "warn"
    BODY_LINK.move(direction)
    return f"Move {direction.upper()} sent to the robot.", "info"


# --- Main loop ---------------------------------------------------------------
async def stream(ws, args, telemetry: Telemetry, camera: Camera, brain: Brain, voice=None,
                 faces=None):
    async def send(msg: dict):
        await ws.send(json.dumps(msg))

    async def telemetry_loop():
        while True:
            data = await asyncio.to_thread(telemetry.read)
            await asyncio.to_thread(brain.refresh)
            data["camera"] = camera.source
            data["brain"] = brain.status
            data["voice"] = f"on ({voice.mouth})" if voice else "off"
            await send({"type": "telemetry", "data": data})
            await asyncio.sleep(args.telemetry_every)

    async def camera_loop():
        interval = 1.0 / args.fps
        while True:
            started = time.perf_counter()
            result = await asyncio.to_thread(camera.read_jpeg)
            if result:
                jpeg, w, h = result
                await send({"type": "frame", "jpeg": jpeg, "w": w, "h": h, "ts": time.time()})
            await asyncio.sleep(max(0.0, interval - (time.perf_counter() - started)))

    async def set_face(expression: str):
        apply_expression(expression)
        await send({"type": "expression", "expression": expression})

    async def say(text: str):
        """Speak out loud when voice is on (never blocks the caller)."""
        if not voice:
            return
        if len(text) < 300:
            await asyncio.to_thread(voice.speak, text)
            return
        # Long speeches (the presentation intro) go a few sentences at a time, so each piece
        # reaches EMO's speaker well within the voice link's 30 s send limit.
        parts, piece = [], ""
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            if piece and len(piece) + len(sentence) > 200:
                parts.append(piece)
                piece = ""
            piece = f"{piece} {sentence}".strip()
        if piece:
            parts.append(piece)
        for part in parts:
            await asyncio.to_thread(voice.speak, part)

    async def answer_question(text: str, msg_id) -> tuple[str, str | None]:
        """Shared by typed chat and spoken questions. Returns (reply, face changed to)."""
        name = wants_to_be_remembered(text) if faces else None
        if name:                                       # "remember me, I'm Sushant"
            await send({"type": "chat_reply", "id": msg_id,
                        "text": f"Okay {name}, look at my camera for a few seconds..."})
            await set_face("curious")
            saved = await asyncio.to_thread(faces.remember, name, lambda: camera.last_jpeg)
            if saved:
                reply = f"Got it, {name}! I took {saved} photos and I will remember your face."
                await set_face("happy")
                await send({"type": "event", "log": f"EMO learned the face of {name}.", "level": "good"})
            else:
                reply = (f"Sorry {name}, I couldn't see one clear face. Come a little closer to my "
                         "camera, alone, and ask me again.")
                await set_face("neutral")
            await send({"type": "chat_reply", "id": f"{msg_id}-done", "text": reply})
            return reply, "happy" if saved else None
        if wants_korean_intro(text):                   # the introduction in Korean
            await set_face("happy")
            await send({"type": "chat_reply", "id": msg_id, "text": KO_INTRO})
            if voice and hasattr(voice, "speak_korean"):
                await asyncio.to_thread(voice.speak_korean, KO_INTRO)
            return "", "happy"                         # already spoken
        if wants_intro(text):                          # EMO opens the presentation
            await set_face("happy")
            await send({"type": "chat_reply", "id": msg_id, "text": INTRO})
            return INTRO, "happy"
        if wants_walk(text) and BODY_LINK is not None:  # speak first, then walk
            reply = "Okay! Watch me walk. One small step for a robot!"
            await set_face("happy")
            await send({"type": "chat_reply", "id": msg_id, "text": reply})
            await say(reply)
            detail, level = apply_move("forward")
            await send({"type": "event", "log": detail, "level": level})
            return "", "happy"                         # already spoken
        expression = brain.detect_expression(text)
        if expression:
            await set_face(expression)
            reply = f"Okay! Switching to my {expression} face."
            await send({"type": "chat_reply", "id": msg_id, "text": reply})
            return reply, expression
        reply, is_error = await asyncio.to_thread(brain.answer, text, telemetry.last, camera)
        await send({"type": "chat_reply", "id": msg_id, "text": reply, "error": is_error})
        return reply, None

    async def handle_chat(msg: dict):
        reply, _ = await answer_question(str(msg.get("text", "")), msg.get("id"))
        asyncio.create_task(say(reply))  # typed questions are answered out loud too

    async def voice_loop():
        """Listen for spoken questions; answer on the dashboard and out loud."""
        while True:
            text = await asyncio.to_thread(voice.listen)
            if not text:
                continue
            print(f"[voice] Heard: {text}")
            msg_id = f"voice-{int(time.time() * 1000)}"
            await send({"type": "voice_question", "text": text, "id": msg_id})
            if not brain.detect_expression(text):
                await set_face("processing")  # thinking face while the brain works
            reply, changed_to = await answer_question(text, msg_id)
            await say(reply)
            if not changed_to:
                await set_face("neutral")

    async def face_loop():
        """Every 1.5 s: who is in front of the camera? Greet people EMO knows (once every 5 minutes)."""
        greeted: dict[str, float] = {}
        while True:
            await asyncio.sleep(1.5)
            jpeg = camera.last_jpeg
            if jpeg is None or not faces.people:
                continue
            for name, _score in await asyncio.to_thread(faces.identify, jpeg):
                if name and time.time() - greeted.get(name, 0) > GREET_EVERY_S:
                    greeted[name] = time.time()
                    print(f"[faces] I see {name}")
                    await set_face("happy")
                    text = await asyncio.to_thread(brain.greet, name)
                    await send({"type": "chat_reply", "id": f"face-{int(time.time() * 1000)}", "text": text})
                    await send({"type": "event", "log": f"EMO recognised {name}.", "level": "good"})
                    await say(text)

    async def command_loop():
        async for raw in ws:
            msg = json.loads(raw)
            if msg.get("type") != "command":
                continue
            command = msg.get("command")
            if command == "set_expression":
                expression = msg.get("expression", "neutral")
                apply_expression(expression)
                await send({"type": "ack", "command": "set_expression", "expression": expression})
            elif command == "move":
                detail, level = apply_move(str(msg.get("direction", "stop")))
                await send({"type": "ack", "command": "move", "detail": detail, "level": level})
            elif command == "chat":
                asyncio.create_task(handle_chat(msg))  # don't block other commands

    await asyncio.to_thread(brain.refresh)
    await send({"type": "hello", "info": {
        "name": args.name,
        "os": f"{platform.system()} {platform.release()}",
        "camera": camera.source,
        "brain": brain.status,
        "brain_model": BRAIN_MODEL,
        "voice": f"on ({voice.mouth})" if voice else "off",
        "agent": "robot_agent.py",
        "body": BODY_LINK.status if BODY_LINK else "none",
        "faces": ", ".join(faces.people) if faces else "off",
    }})
    async def greet():
        """Say hello once, out of EMO's own speaker when the body is there."""
        global GREETED
        if GREETED or not voice:
            return
        for _ in range(40):                            # wait up to 20 s for EMO's voice link
            if getattr(voice, "on_body", False):
                break
            await asyncio.sleep(0.5)
        GREETED = True
        await set_face("happy")
        await say("Hello! EMO is online and ready. Ask me anything!")
        await set_face("neutral")

    tasks = [telemetry_loop(), command_loop(), greet()]
    if camera.available:
        tasks.append(camera_loop())
    if voice:
        tasks.append(voice_loop())
    if faces:
        tasks.append(face_loop())
    await asyncio.gather(*tasks)


async def run(args):
    url = f"{args.server.rstrip('/')}/ws/robot?token={quote(args.token)}"
    telemetry = Telemetry(args.simulate)
    global BODY_LINK
    if args.body:
        from body_link import BodyCamera, BodyLink   # robot/body_link.py
        BODY_LINK = BodyLink(args.body_ip, fps=min(args.fps, 2)).start()   # 2 a second: leaves Wi-Fi room for the voice
        camera = BodyCamera(BODY_LINK)                # the robot's own eye
    else:
        camera = Camera(-1 if args.no_camera else args.camera, args.width, args.quality, args.simulate)
    brain = Brain(args.name)
    await asyncio.to_thread(brain.refresh)
    faces = None
    if not args.no_faces:
        try:
            from faces import FaceBook                 # robot/faces.py
            print("[faces] Loading face recognition...")
            faces = await asyncio.to_thread(FaceBook)
        except Exception as e:
            print(f"[faces] Face recognition off: {e}")
    voice = None
    if args.voice:
        from voice import Voice  # robot/voice.py; loads Whisper (first run downloads it)
        print("[voice] Loading speech recognition...")
        voice = await asyncio.to_thread(Voice, args.whisper_model, wake_word=args.wake_word,
                                        body=None if args.laptop_voice else BODY_LINK)
        # EMO's own mic + speaker when --body; the laptop's with --laptop-voice
        print("[voice] Calibrating: stay quiet for 2 seconds...")
        level = await asyncio.to_thread(voice.calibrate)
        wake = f" after '{args.wake_word}'" if args.wake_word else ""
        print(f"[voice] Ready (mouth: {voice.mouth}, noise level {level:.3f}). Ask me anything{wake}.")
    if BODY_LINK is not None:
        print("[agent] Robot body: looking for it on the Wi-Fi (same network as this laptop)")
    print(f"[agent] Camera: {camera.source} | GPU: {'yes' if _NVIDIA_SMI else 'no'} | "
          f"Brain: {brain.status} | Voice: {voice.mouth if voice else 'off'} | server: {args.server}")

    backoff = 1
    try:
        while True:
            try:
                async with websockets.connect(url, max_size=None, ping_interval=20,
                                              ping_timeout=20) as ws:
                    print("[agent] Connected to the cloud. Streaming...")
                    backoff = 1
                    await stream(ws, args, telemetry, camera, brain, voice, faces)
            except websockets.exceptions.ConnectionClosed as e:
                if e.rcvd and e.rcvd.code == CLOSE_UNAUTHORIZED:
                    sys.exit("[agent] Cloud rejected the robot token. Check --token / EMO_ROBOT_TOKEN.")
                print(f"[agent] Connection closed ({e.rcvd.code if e.rcvd else 'no code'}).")
            except (OSError, websockets.exceptions.WebSocketException, asyncio.TimeoutError) as e:
                print(f"[agent] Cloud unreachable: {e}")
            print(f"[agent] Reconnecting in {backoff}s...")
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 30)
    finally:
        camera.release()


def main():
    p = argparse.ArgumentParser(description="EMO robot agent: streams camera + telemetry to the cloud.")
    p.add_argument("--server", default=os.getenv("EMO_SERVER", "ws://localhost:8000"),
                   help="gateway WebSocket base URL (ws:// or wss://)")
    p.add_argument("--token", default=os.getenv("EMO_ROBOT_TOKEN", "emo-dev-robot-token"))
    p.add_argument("--name", default="EMO-01", help="robot name shown on the dashboard")
    p.add_argument("--camera", type=int, default=int(os.getenv("EMO_CAMERA_INDEX", "0")))
    p.add_argument("--no-camera", action="store_true", help="telemetry only")
    p.add_argument("--no-faces", action="store_true", help="turn off face recognition")
    p.add_argument("--body", action="store_true",
                   help="use the robot body (ESP32) over Wi-Fi: its camera, face, touch and tilt")
    p.add_argument("--body-ip", default=os.getenv("EMO_BODY_IP"),
                   help="the robot's address, if finding it automatically fails")
    p.add_argument("--fps", type=float, default=8.0, help="camera frames per second")
    p.add_argument("--width", type=int, default=640, help="max frame width in pixels")
    p.add_argument("--quality", type=int, default=70, help="JPEG quality 1-100")
    p.add_argument("--telemetry-every", type=float, default=2.0, help="seconds between telemetry")
    p.add_argument("--simulate", action="store_true",
                   help="use a test pattern if no camera, and fake battery if none")
    p.add_argument("--voice", action="store_true",
                   help="listen on the microphone and answer out loud (robot/voice.py)")
    p.add_argument("--laptop-voice", action="store_true",
                   help="with --body: hear and speak with the laptop's mic and speaker, not EMO's")
    p.add_argument("--wake-word", default=None,
                   help="only answer questions that contain this word, e.g. emo")
    p.add_argument("--whisper-model", default="base.en",
                   help="speech recognition model (tiny.en is faster, small.en more accurate)")
    args = p.parse_args()
    try:
        asyncio.run(run(args))
    except KeyboardInterrupt:
        print("\n[agent] Stopped.")


if __name__ == "__main__":
    main()
