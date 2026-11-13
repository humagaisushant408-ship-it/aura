import subprocess, queue
import cv2, ollama
import numpy as np, sounddevice as sd
import chromadb, ollama
from sentence_transformers import SentenceTransformer
from faster_whisper import WhisperModel
from piper import PiperVoice

# ---------- settings ----------
BRAIN = "llama3.2:3b"
EYES = "qwen3-vl:4b"
LOOK_WORDS = ("look", "see", "what is this", "hold", "show", "wearing", "colour", "color")

SR = 16000
BLOCK = 0.03
SILENCE_END = 1.0
MAX_LEN = 15
MIN_LEN = 0.4
PRE_ROLL = 0.3

# ---------- mouth ----------
voice = PiperVoice.load("voices/en_US-lessac-medium.onnx")

def speak(text):
    audio, rate = [], None
    for chunk in voice.synthesize(text):
        audio.append(chunk.audio_int16_array)
        rate = chunk.sample_rate
    sd.play(np.concatenate(audio), rate)
    sd.wait()

# ---------- ears ----------
stt = WhisperModel("base.en", device="cpu", compute_type="int8")

def calibrate(seconds=2):
    print("Calibrating — stay quiet...")
    audio = sd.rec(int(seconds * SR), samplerate=SR, channels=1, dtype="float32")
    sd.wait()
    audio = audio[int(0.5 * SR):].flatten()          # drop the start-up click
    n = int(SR * BLOCK)
    chunks = np.array_split(audio, len(audio) // n)
    noise = np.median([np.sqrt(np.mean((c - c.mean()) ** 2)) for c in chunks])
    return max(noise * 3, 0.03)

def listen():
    q = queue.Queue()
    def callback(indata, frames, t, status):
        q.put(indata.copy())

    pre, recording = [], []
    started, silent, total = False, 0.0, 0.0
    pre_max = int(PRE_ROLL / BLOCK)

    with sd.InputStream(samplerate=SR, channels=1, dtype="float32",
                        blocksize=int(SR * BLOCK), callback=callback):
        while True:
            chunk = q.get()
            level = np.sqrt(np.mean((chunk - chunk.mean()) ** 2))
            loud = level > THRESHOLD
            if not started:
                pre = (pre + [chunk])[-pre_max:]
                if loud:
                    started, recording = True, pre[:]
                continue
            recording.append(chunk)
            total += BLOCK
            silent = 0.0 if loud else silent + BLOCK
            if silent >= SILENCE_END or total >= MAX_LEN:
                break

    if total < MIN_LEN:
        return ""
    audio = np.concatenate(recording).flatten()
    segments, _ = stt.transcribe(audio, language="en", vad_filter=True)
    return " ".join(s.text for s in segments).strip()

# ---------- eyes ----------
cap = cv2.VideoCapture(0)

def see(question):
    for _ in range(5):
        cap.read()
    ok, frame = cap.read()
    if not ok:
        return None
    _, buf = cv2.imencode(".jpg", cv2.resize(frame, (640, 480)))
    r = ollama.chat(model=EYES, keep_alive="30m", messages=[{
        "role": "user",
        "content": f"Describe this image factually in 1-2 sentences, focusing on what matters for: {question}",
        "images": [buf.tobytes()],
    }])
    return r["message"]["content"]

# ---------- memory ----------
# ---------- memory ----------
embedder = SentenceTransformer("all-MiniLM-L6-v2")
client = chromadb.Client()
collection = client.create_collection("memory")

facts = [
    "Ninam is a computer science student in South Korea.",
    "Ninam works a night shift at Doya Jjamppong.",
    "IMU is an AI companion robot Ninam is building.",
    "The robot uses InsightFace for face recognition.",
]
collection.add(
    documents=facts,
    embeddings=embedder.encode(facts).tolist(),
    ids=[str(i) for i in range(len(facts))],
)

def retrieve(question):
    q_emb = embedder.encode(question).tolist()
    results = collection.query(query_embeddings=[q_emb], n_results=2)
    return "\n".join(results["documents"][0])

# ---------- brain ----------
history = [{"role": "system", "content":
    "You are IMU, a small desk companion robot. Answer in 1-2 short spoken sentences. "
    "No emojis, lists, or markdown — your words are read aloud. "
    "MEMORY holds facts about the user. VISION is what your camera sees right now; "
    "treat it as your own eyesight. If there is no VISION section, you did not look — "
    "never describe what you see without it. Only mention things that appear in VISION."}]

# ---------- main loop ----------
THRESHOLD = calibrate()
print(f"threshold: {THRESHOLD:.4f}")
speak("IMU is awake.")

while True:
    print("listening...")
    q = listen()
    if not q:
        continue
    print("you:", q)
    if "goodbye" in q.lower():
        speak("Goodbye!")
        break

    context = f"MEMORY:\n{retrieve(q)}"
    if any(w in q.lower() for w in LOOK_WORDS):
        seen = see(q)
        if seen:
            context += f"\n\nVISION:\n{seen}"
            print(f"  [eyes] {seen}")

    history.append({"role": "user", "content": f"{context}\n\nUser: {q}"})
    r = ollama.chat(model=BRAIN, messages=history, keep_alive="30m")
    answer = r["message"]["content"]
    history.append({"role": "assistant", "content": answer})
    print("imu:", answer)
    speak(answer)

cap.release()