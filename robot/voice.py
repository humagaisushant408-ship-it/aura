"""
EMO Robot — Voice (ears and mouth) for robot_agent.py
------------------------------------------------------
Ears:  the microphone + faster-whisper (speech to text), on the laptop's CPU.
Mouth: Piper (a natural offline voice) when its voice file is in robot/voices/,
       otherwise the voice built into Windows, so speaking works with no download.

Today it uses the laptop's own microphone and speaker. When the ESP32 body
arrives, the same listen() / speak() calls can use its I2S mic and speaker.

Used by robot_agent.py when started with --voice:
    python robot/robot_agent.py --server ws://localhost --voice
    python robot/robot_agent.py --server ws://localhost --voice --wake-word emo
"""
import os
import queue
import subprocess
import threading
import time

import numpy as np
import sounddevice as sd

SR = 16000          # Whisper expects 16 kHz mono audio
BLOCK = 0.03        # audio arrives in 30 ms blocks
SILENCE_END = 1.0   # this much quiet ends a question (seconds)
MAX_LEN = 15.0      # the longest question we record (seconds)
MIN_LEN = 0.4       # anything shorter is treated as noise (seconds)
PRE_ROLL = 0.3      # keep this much audio from just before speech started

DEFAULT_VOICE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "voices", "en_US-lessac-medium.onnx")


def _level(chunk: np.ndarray) -> float:
    """Loudness of one audio block (root mean square, offset removed)."""
    return float(np.sqrt(np.mean((chunk - chunk.mean()) ** 2)))


class Voice:
    def __init__(self, whisper_model: str = "base.en", voice_path: str = DEFAULT_VOICE,
                 wake_word: str | None = None):
        from faster_whisper import WhisperModel  # downloads the model on first use
        self.stt = WhisperModel(whisper_model, device="cpu", compute_type="int8")
        self.wake = wake_word.lower().strip() if wake_word else None
        self.speaking = threading.Event()  # set while the robot talks: ears ignore it
        self.speak_lock = threading.Lock()  # one sentence at a time
        self.threshold = 0.03
        self.piper = None
        if os.path.exists(voice_path):
            try:
                from piper import PiperVoice
                self.piper = PiperVoice.load(voice_path)
            except Exception as e:  # missing package or bad file: fall back
                print(f"[voice] Piper unavailable ({e}); using the Windows voice.")
        self.mouth = "piper" if self.piper else ("windows" if os.name == "nt" else "none")

    # ------------------------------------------------------------------ ears
    def calibrate(self, seconds: float = 2.0) -> float:
        """Measure the room's background noise; speech must be 3x louder."""
        audio = sd.rec(int(seconds * SR), samplerate=SR, channels=1, dtype="float32")
        sd.wait()
        audio = audio[int(0.5 * SR):].flatten()  # drop the start-up click
        n = int(SR * BLOCK)
        noise = float(np.median([_level(c) for c in np.array_split(audio, max(1, len(audio) // n))]))
        self.threshold = max(noise * 3, 0.02)
        return self.threshold

    def record(self) -> np.ndarray | None:
        """Wait for speech and record it until a second of quiet. None = just noise."""
        blocks: queue.Queue = queue.Queue()

        def callback(indata, frames, t, status):
            blocks.put(indata.copy())

        pre, rec, started, silent, total = [], [], False, 0.0, 0.0
        pre_max = int(PRE_ROLL / BLOCK)
        with sd.InputStream(samplerate=SR, channels=1, dtype="float32",
                            blocksize=int(SR * BLOCK), callback=callback):
            while True:
                chunk = blocks.get()
                if self.speaking.is_set():  # never record the robot's own voice
                    pre, rec, started, silent, total = [], [], False, 0.0, 0.0
                    continue
                loud = _level(chunk) > self.threshold
                if not started:
                    pre = (pre + [chunk])[-pre_max:]
                    if loud:
                        started, rec = True, pre[:]
                    continue
                rec.append(chunk)
                total += BLOCK
                silent = 0.0 if loud else silent + BLOCK
                if silent >= SILENCE_END or total >= MAX_LEN:
                    break
        if total < MIN_LEN:
            return None
        return np.concatenate(rec).flatten()

    def transcribe(self, audio: np.ndarray) -> str:
        """Speech (16 kHz float32) to text with Whisper."""
        segments, _ = self.stt.transcribe(audio, language="en", vad_filter=True)
        return " ".join(s.text for s in segments).strip()

    def listen(self) -> str:
        """The next question heard, or '' for noise (or no wake word)."""
        audio = self.record()
        if audio is None:
            return ""
        return self.after_wake_word(self.transcribe(audio))

    def after_wake_word(self, text: str) -> str:
        """With a wake word, keep only what follows it; without, keep everything."""
        if not text or not self.wake:
            return text
        at = text.lower().find(self.wake)
        if at < 0:
            return ""
        return text[at + len(self.wake):].lstrip(" ,.!?") or "Hello"

    # ----------------------------------------------------------------- mouth
    def speak(self, text: str) -> None:
        """Say the text out loud; the ears are muted meanwhile."""
        if not text:
            return
        with self.speak_lock:
            self.speaking.set()
            try:
                if self.piper:
                    self._speak_piper(text)
                elif self.mouth == "windows":
                    self._speak_windows(text)
            finally:
                time.sleep(0.3)  # let the room go quiet before listening again
                self.speaking.clear()

    def _speak_piper(self, text: str) -> None:
        audio, rate = [], None
        for chunk in self.piper.synthesize(text):
            audio.append(chunk.audio_int16_array)
            rate = chunk.sample_rate
        if audio:
            sd.play(np.concatenate(audio), rate)
            sd.wait()

    @staticmethod
    def _speak_windows(text: str) -> None:
        # The text goes in on stdin, so quotes in it can't break the command.
        subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "Add-Type -AssemblyName System.Speech; "
             "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
             "$s.Speak([Console]::In.ReadToEnd())"],
            input=text, text=True, capture_output=True, timeout=120,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
