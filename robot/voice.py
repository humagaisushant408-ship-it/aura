"""
EMO Robot — Voice (ears and mouth) for robot_agent.py
------------------------------------------------------
Ears:  the microphone + faster-whisper (speech to text), on the laptop's CPU.
Mouth: Piper (a natural offline voice) when its voice file is in robot/voices/,
       otherwise the voice built into Windows, so speaking works with no download.

With the robot body (--body --voice) it uses EMO's own microphone and speaker over
Wi-Fi (a second connection to the ESP32, port 47779: 16 kHz mono, 8-bit mu-law both ways;
mu-law is the telephone format: half the size, so it fits through weak Wi-Fi).
Until the body is connected, and without --body, it uses the laptop's own.

Used by robot_agent.py when started with --voice:
    python robot/robot_agent.py --server ws://localhost --voice
    python robot/robot_agent.py --server ws://localhost --voice --wake-word emo
    python robot/robot_agent.py --server ws://localhost --body --voice
"""
import os
import queue
import socket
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


HALLUCINATIONS = ("next video", "thanks for watching", "thank you for watching", "subscribe",
                  "see you guys", "like and subscribe")   # stock phrases Whisper invents from noise
WAKE_ALIKES = ["emmo", "emma", "imo", "nemo", "elmo", "amo", "emu", "e.m.o"]   # how Whisper may write "EMO"
AUDIO_PORT = 47779  # the ESP32's voice connection (firmware/emo_robot)
LOUDNESS = 0.9      # speech is scaled so its loudest moment is 90 % of full volume
BODY_LOUDNESS = 0.6   # EMO's 28 mm speaker: lower peaks, so it never rattles
BODY_LOW_CUT = 400.0  # Hz: the tiny speaker can't play deep sounds, they only make it buzz
CUTE = 1.25  # voice pitch: 1.0 = normal, higher = a smaller, cuter robot (also a little faster)


def _level(chunk: np.ndarray) -> float:
    """Loudness of one audio block (root mean square, offset removed)."""
    return float(np.sqrt(np.mean((chunk - chunk.mean()) ** 2)))


def _ulaw_encode(audio: np.ndarray) -> np.ndarray:
    """Float sound (-1..1) to 8-bit mu-law, the format the robot's voice link uses."""
    pcm = np.clip(np.asarray(audio) * 32767, -32768, 32767).astype(np.int32)
    sign = (pcm < 0).astype(np.int32) << 7
    pcm = np.minimum(np.abs(pcm), 32635) + 0x84
    exponent = np.clip(np.floor(np.log2(pcm)).astype(np.int32) - 7, 0, 7)
    mantissa = (pcm >> (exponent + 3)) & 0x0F
    return (~(sign | (exponent << 4) | mantissa) & 0xFF).astype(np.uint8)


def _ulaw_decode(u: np.ndarray) -> np.ndarray:
    """8-bit mu-law to float sound (-1..1), shaped (n, 1) like a microphone block."""
    u = (~u.astype(np.int32)) & 0xFF
    s = (((u & 0x0F) << 3) + 0x84) << ((u >> 4) & 7)
    s = np.where(u & 0x80, -(s - 0x84), s - 0x84)
    return (s.astype(np.float32) / 32768).reshape(-1, 1)


def _to_16k(audio: np.ndarray, rate: int) -> np.ndarray:
    """Any sample rate to 16 kHz (simple linear resampling, fine for speech)."""
    if rate == SR or len(audio) == 0:
        return audio
    n = int(len(audio) * SR / rate)
    return np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio)


def _for_small_speaker(audio16k: np.ndarray) -> np.ndarray:
    """Take out the deep sounds a small speaker can't play (they make it buzz and blur
    the words), then set the level for EMO's speaker."""
    a = np.exp(-2 * np.pi * BODY_LOW_CUT / SR)
    out = np.asarray(audio16k, dtype=np.float32)
    for _ in range(2):                               # two gentle high-pass passes
        y = np.empty_like(out)
        prev_x = prev_y = 0.0
        for i, x in enumerate(out):
            prev_y = a * (prev_y + x - prev_x)
            prev_x = x
            y[i] = prev_y
        out = y
    peak = float(np.max(np.abs(out))) or 1.0
    out = np.tanh(2.0 * out / peak) / np.tanh(2.0)   # soft limiter: round off the loudest peaks
    return out * BODY_LOUDNESS


class BodyAudio:
    """EMO's own microphone and speaker, over Wi-Fi to the ESP32 (port 47779).

    Follows the body link: when the robot is connected, it opens the voice
    connection too, and reconnects by itself if the Wi-Fi drops."""

    def __init__(self, link, log=print):
        self.link = link
        self.log = log
        self.sock: socket.socket | None = None
        self.connected = False
        self.mic: queue.Queue = queue.Queue(maxsize=400)   # 30 ms blocks, about 12 seconds
        self._send_lock = threading.Lock()
        threading.Thread(target=self._run, name="body-audio", daemon=True).start()

    def wait(self, seconds: float) -> bool:
        """Wait up to `seconds` for the voice connection; True once it is up."""
        end = time.time() + seconds
        while not self.connected and time.time() < end:
            time.sleep(0.2)
        return self.connected

    def _run(self):
        block_bytes = int(SR * BLOCK)              # mu-law: one byte per sample
        while True:
            ip = self.link.ip if self.link.connected else None
            if not ip:
                time.sleep(1)
                continue
            try:
                sock = socket.create_connection((ip, AUDIO_PORT), timeout=5)
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                sock.settimeout(30)   # the mic is quiet on purpose while EMO speaks
            except OSError:
                time.sleep(2)
                continue
            self.sock, self.connected = sock, True
            self.log("[voice] Using EMO's own microphone and speaker")
            buf = b""
            try:
                while True:
                    data = sock.recv(8192)
                    if not data:
                        raise OSError("the robot closed the voice connection")
                    buf += data
                    while len(buf) >= block_bytes:
                        block = _ulaw_decode(np.frombuffer(buf[:block_bytes], np.uint8))
                        buf = buf[block_bytes:]
                        if self.mic.full():
                            self.mic.get_nowait()          # keep the newest sound
                        self.mic.put(block)
            except OSError as e:
                self.log(f"[voice] EMO's microphone/speaker disconnected ({e}); using the laptop's")
            self.connected = False
            try:
                sock.close()
            except OSError:
                pass
            self.sock = None
            time.sleep(1)

    def play(self, audio16k: np.ndarray) -> bool:
        """Send speech (16 kHz float -1..1) to EMO's speaker and wait until it has played."""
        if not self.connected or self.sock is None:
            return False
        pcm = _ulaw_encode(audio16k).tobytes()
        start = time.time()
        try:
            with self._send_lock:
                self.sock.sendall(pcm)                     # the robot reads it as it plays
        except OSError:
            return False
        time.sleep(max(0.0, len(pcm) / SR - (time.time() - start)) + 0.6)   # + the robot's 0.5 s reserve
        return True


class Voice:
    def __init__(self, whisper_model: str = "base.en", voice_path: str = DEFAULT_VOICE,
                 wake_word: str | None = None, body=None):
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
        self.body = BodyAudio(body) if body is not None else None
        if self.body:
            self.mouth += " (EMO's speaker when connected)"

    @property
    def on_body(self) -> bool:
        return bool(self.body and self.body.connected)

    # ------------------------------------------------------------------ ears
    def calibrate(self, seconds: float = 2.0) -> float:
        """Measure the room's background noise; speech must be 3x louder."""
        if self.body and self.body.wait(15):          # give the robot time to be found
            while not self.body.mic.empty():
                self.body.mic.get_nowait()
            blocks, end = [], time.time() + seconds + 4
            while len(blocks) < int(seconds / BLOCK) and time.time() < end:
                try:
                    blocks.append(self.body.mic.get(timeout=1))
                except queue.Empty:
                    pass
            if len(blocks) < int(seconds / BLOCK) // 2:    # the mic sound didn't come through
                self.threshold = 0.03                     # a safe middle value instead of crashing
                return self.threshold
            audio = np.concatenate(blocks)
        else:
            audio = sd.rec(int(seconds * SR), samplerate=SR, channels=1, dtype="float32")
            sd.wait()
        audio = audio[int(0.5 * SR):].flatten()  # drop the start-up click
        n = int(SR * BLOCK)
        noise = float(np.median([_level(c) for c in np.array_split(audio, max(1, len(audio) // n))]))
        self.threshold = min(max(noise * 3, 0.02), 0.05)   # never so high that talking is missed
        return self.threshold

    def record(self) -> np.ndarray | None:
        """Wait for speech and record it until a second of quiet. None = just noise."""
        if self.on_body:
            return self._record_from(self.body.mic)
        blocks: queue.Queue = queue.Queue()

        def callback(indata, frames, t, status):
            blocks.put(indata.copy())

        with sd.InputStream(samplerate=SR, channels=1, dtype="float32",
                            blocksize=int(SR * BLOCK), callback=callback):
            return self._record_from(blocks)

    def _record_from(self, blocks: queue.Queue) -> np.ndarray | None:
        pre, rec, started, silent, total = [], [], False, 0.0, 0.0
        pre_max = int(PRE_ROLL / BLOCK)
        while True:
            try:
                chunk = blocks.get(timeout=2)
            except queue.Empty:  # the robot's microphone went away
                return None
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
        segments, _ = self.stt.transcribe(audio, language="en", vad_filter=True,
                                          condition_on_previous_text=False)
        # Keep only what Whisper is fairly sure is speech: on noise or gappy sound it
        # tends to invent stock phrases ("see you in the next video").
        kept = [s.text for s in segments if s.no_speech_prob < 0.6 and s.avg_logprob > -1.0]
        text = " ".join(kept).strip()
        if any(p in text.lower() for p in HALLUCINATIONS):
            return ""
        return text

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
        # Whisper often writes the name EMO a little differently: accept the close ones.
        names = [self.wake] + (WAKE_ALIKES if self.wake == "emo" else [])
        low = text.lower()
        hits = [(low.find(n), n) for n in names if low.find(n) >= 0]
        if not hits:
            return ""
        at, n = min(hits)
        return text[at + len(n):].lstrip(" ,.!?") or "Hello"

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

    def speak_korean(self, text: str) -> None:
        """Say Korean text with the Windows Korean voice (Microsoft Heami) on the laptop speaker."""
        if not text:
            return
        with self.speak_lock:
            self.speaking.set()
            try:
                subprocess.run(
                    ["powershell", "-NoProfile", "-Command",
                     "[Console]::InputEncoding = [Text.Encoding]::UTF8; "
                     "Add-Type -AssemblyName System.Speech; "
                     "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                     "try { $s.SelectVoice('Microsoft Heami Desktop') } catch {}; "
                     "$s.Speak([Console]::In.ReadToEnd())"],
                    input=text, encoding="utf-8", capture_output=True, timeout=180)
            except Exception as e:
                print(f"[voice] Korean voice failed: {e}")
            finally:
                time.sleep(0.3)
                self.speaking.clear()

    def _speak_piper(self, text: str) -> None:
        audio, rate = [], None
        for chunk in self.piper.synthesize(text):
            audio.append(chunk.audio_int16_array)
            rate = chunk.sample_rate
        if not audio:
            return
        speech = np.concatenate(audio).astype(np.float32) / 32768
        peak = float(np.max(np.abs(speech))) or 1.0
        speech *= LOUDNESS / peak                        # every sentence equally loud and clear
        rate = int(rate * CUTE)                          # played faster = higher, cuter voice
        if self.on_body and self.body.play(_for_small_speaker(_to_16k(speech, rate))):
            return
        sd.play(speech, rate)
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
