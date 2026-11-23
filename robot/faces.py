"""
EMO face recognition: who is in front of the camera?

Photos of each person live in robot/known_faces/<Name>/*.jpg. That folder is never
uploaded to GitHub: face photos are personal data and stay on this laptop.

Teach EMO a face from the dashboard chat, looking at EMO's camera:
    "EMO, remember me, I'm Sushant"
EMO takes a few photos, saves them, and from then on greets that person by name.

Uses InsightFace (model buffalo_l, downloaded once, ~280 MB) on the laptop CPU.
"""
import os
import re
import threading
import time

import warnings

import cv2
import numpy as np

warnings.filterwarnings("ignore", category=FutureWarning, module="insightface")   # harmless library notice

FACES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "known_faces")
MATCH = 0.45            # cosine similarity: above this, it is the same person
MIN_FACE_PX = 60        # ignore faces smaller than this (too far away to be sure)

# "remember me, I'm Sushant" / "remember my face, my name is Neha" / "remember this is Bishal"
REMEMBER_RE = re.compile(
    r"\bremember\b.*?\b(?:i am|i'm|im|my name is|this is|call me|as)\s+([a-z][a-z'-]*(?:\s+[a-z][a-z'-]*)?)",
    re.IGNORECASE)


def wants_to_be_remembered(text: str) -> str | None:
    """The name in 'remember me, I'm <name>', or None."""
    m = REMEMBER_RE.search(text)
    if not m:
        return None
    name = re.sub(r"[^A-Za-z' -]", "", m.group(1)).strip()
    return name.title() if name else None


def safe_folder(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_") or "person"


class FaceBook:
    """Knows the faces in known_faces/ and recognises them in camera pictures."""

    def __init__(self, folder: str = FACES_DIR):
        from insightface.app import FaceAnalysis
        self.app = FaceAnalysis(name="buffalo_l", allowed_modules=["detection", "recognition"],
                                providers=["CPUExecutionProvider"])
        self.app.prepare(ctx_id=-1, det_size=(640, 640))
        self.folder = folder
        self.lock = threading.Lock()
        self.names: list[str] = []
        self.vectors = np.zeros((0, 512), np.float32)
        os.makedirs(folder, exist_ok=True)
        self.reload()

    # -- known faces ---------------------------------------------------------
    def reload(self):
        names, vectors = [], []
        for person in sorted(os.listdir(self.folder)):
            path = os.path.join(self.folder, person)
            if not os.path.isdir(path):
                continue
            for file in sorted(os.listdir(path)):
                img = cv2.imread(os.path.join(path, file))
                face = self._one_face(img) if img is not None else None
                if face is not None:
                    names.append(person.replace("_", " "))
                    vectors.append(face.normed_embedding)
        with self.lock:
            self.names = names
            self.vectors = np.array(vectors, np.float32) if vectors else np.zeros((0, 512), np.float32)
        people = sorted(set(names))
        print(f"[faces] I know {len(people)} people: {', '.join(people) or 'nobody yet'}")

    @property
    def people(self) -> list[str]:
        return sorted(set(self.names))

    # -- looking -------------------------------------------------------------
    def _faces(self, img):
        return [f for f in self.app.get(img)
                if min(f.bbox[2] - f.bbox[0], f.bbox[3] - f.bbox[1]) >= MIN_FACE_PX]

    def _one_face(self, img):
        faces = self._faces(img)
        return max(faces, key=lambda f: (f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1])) if faces else None

    def identify(self, jpeg: bytes) -> list[tuple[str | None, float]]:
        """Everyone in the picture: (name or None for a stranger, similarity)."""
        img = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            return []
        found = []
        with self.lock:
            names, vectors = self.names, self.vectors
        for face in self._faces(img):
            if not len(names):
                found.append((None, 0.0))
                continue
            sims = vectors @ face.normed_embedding
            best = int(np.argmax(sims))
            found.append((names[best], float(sims[best])) if sims[best] >= MATCH else (None, float(sims[best])))
        return found

    # -- learning a new face -----------------------------------------------
    def remember(self, name: str, get_jpeg, photos: int = 5, seconds: float = 12.0) -> int:
        """Save up to `photos` pictures of the one face in front of the camera.
        get_jpeg() returns the newest camera picture (JPEG bytes). Returns how many were saved."""
        path = os.path.join(self.folder, safe_folder(name))
        os.makedirs(path, exist_ok=True)
        saved, last = 0, None
        deadline = time.time() + seconds
        while saved < photos and time.time() < deadline:
            jpeg = get_jpeg()
            if jpeg is None or jpeg is last:
                time.sleep(0.1)
                continue
            last = jpeg
            img = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
            if img is None or len(self._faces(img)) != 1:      # exactly one person, close enough
                continue
            cv2.imwrite(os.path.join(path, f"{int(time.time() * 1000)}.jpg"), img)
            saved += 1
            time.sleep(0.5)                                    # a little time to move between photos
        if saved:
            self.reload()
        elif not os.listdir(path):
            os.rmdir(path)
        return saved
